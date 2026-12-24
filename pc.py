from __future__ import annotations

import ctypes
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from datetime import datetime

try:
    import mss
except ImportError:
    mss = None  # type: ignore[assignment]
from PIL import Image

from config import BASE_DIR, SHOTS_DIR

IS_WINDOWS = sys.platform == "win32" and hasattr(ctypes, "windll")
user32 = ctypes.windll.user32 if IS_WINDOWS else None
kernel32 = ctypes.windll.kernel32 if IS_WINDOWS else None
shell32 = ctypes.windll.shell32 if IS_WINDOWS else None

IS64 = ctypes.sizeof(ctypes.c_void_p) == 8
ULONG_PTR = ctypes.c_ulonglong if IS64 else ctypes.c_ulong

if IS_WINDOWS:
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    shell32.ShellExecuteW.restype = wintypes.HINSTANCE


class Interrupted(RuntimeError):
    pass


class Guard:
    stop = threading.Event()
    ghost_target: tuple[int, int] | None = None
    ghost_visible = True
    last_shot: str | None = None


def check() -> None:
    if Guard.stop.is_set():
        raise Interrupted("Acil durdurma etkin")


# ---------------------------------------------------------------- input structs
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUTUNION)]


MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

BUTTONS = {
    "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79


def _send_input(inp: INPUT) -> None:
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def _mouse_event(flag: int, data: int = 0) -> None:
    inp = INPUT()
    inp.type = 0
    inp.union.mi = MOUSEINPUT(0, 0, data, flag, 0, 0)
    _send_input(inp)


def _key_event(vk: int, up: bool = False, scan: int = 0, flags: int = 0) -> None:
    inp = INPUT()
    inp.type = 1
    inp.union.ki = KEYBDINPUT(vk, scan, flags | (KEYEVENTF_KEYUP if up else 0), 0, 0)
    _send_input(inp)


# ---------------------------------------------------------------- screen / mouse
def get_cursor() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def virtual_screen() -> tuple[int, int, int, int]:
    x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    y = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    w = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    h = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    return int(x), int(y), int(w), int(h)


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


if IS_WINDOWS:
    user32.MonitorFromPoint.restype = wintypes.HMONITOR
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]


def work_area(x: int, y: int) -> tuple[int, int, int, int]:
    """Monitor work area (taskbar excluded) containing the given point."""
    try:
        mon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if mon and user32.GetMonitorInfoW(mon, ctypes.byref(info)):
            rc = info.rcWork
            return int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)
    except Exception:
        pass
    vx, vy, vw, vh = virtual_screen()
    return vx, vy, vx + vw, vy + vh


def monitor_at(x: int, y: int) -> tuple[int, int, int, int] | None:
    """Work area of the monitor under the point, or None if the point is in a gap."""
    try:
        mon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 0)
        if not mon:
            return None
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(mon, ctypes.byref(info)):
            rc = info.rcWork
            return int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)
    except Exception:
        pass
    return None


def monitors() -> list[dict]:
    """All monitors with their full and work rectangles, primary first."""
    items: list[dict] = []

    @ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )
    def _cb(hmon, _hdc, _rect, _data):
        try:
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
                mon, work = info.rcMonitor, info.rcWork
                items.append(
                    {
                        "primary": bool(info.dwFlags & 1),
                        "rect": [int(mon.left), int(mon.top), int(mon.right), int(mon.bottom)],
                        "work": [int(work.left), int(work.top), int(work.right), int(work.bottom)],
                        "width": int(mon.right - mon.left),
                        "height": int(mon.bottom - mon.top),
                    }
                )
        except Exception:
            pass
        return True

    try:
        user32.EnumDisplayMonitors(None, None, _cb, 0)
    except Exception:
        pass

    items.sort(key=lambda m: (not m["primary"], m["rect"][0]))
    if not items:
        vx, vy, vw, vh = virtual_screen()
        items.append({"primary": True, "rect": [vx, vy, vx + vw, vy + vh], "work": [vx, vy, vx + vw, vy + vh], "width": vw, "height": vh})
    return items



class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", wintypes.BYTE),
        ("BatteryFlag", wintypes.BYTE),
        ("BatteryLifePercent", wintypes.BYTE),
        ("SystemStatusFlag", wintypes.BYTE),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


def power_status() -> dict:
    """Pil/şarj durumu. Masaüstünde battery=-1 döner."""
    try:
        status = SYSTEM_POWER_STATUS()
        if kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            percent = int(status.BatteryLifePercent)
            return {
                "ac": bool(status.ACLineStatus),
                "battery": percent if percent <= 100 else -1,
                "minutes_left": int(status.BatteryLifeTime // 60) if status.BatteryLifeTime != 0xFFFFFFFF else None,
                "no_battery": bool(status.BatteryFlag & 128),
            }
    except Exception:
        pass
    return {"ac": True, "battery": -1, "minutes_left": None, "no_battery": True}


def active_window() -> dict:
    if not IS_WINDOWS:
        return {"hwnd": 0, "title": "", "rect": [0, 0, 0, 0]}
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return {"hwnd": 0, "title": "", "rect": [0, 0, 0, 0]}
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return {
        "hwnd": int(hwnd),
        "title": buf.value,
        "rect": [int(rect.left), int(rect.top), int(rect.right - rect.left), int(rect.bottom - rect.top)],
    }


def screen_info() -> dict:
    vx, vy, vw, vh = virtual_screen()
    try:
        dpi = int(user32.GetDpiForSystem())
    except Exception:
        dpi = 96
    return {
        "screen": {"width": user32.GetSystemMetrics(0), "height": user32.GetSystemMetrics(1)},
        "virtual_screen": {"x": vx, "y": vy, "width": vw, "height": vh},
        "monitors": monitors(),
        "dpi": dpi,
        "scale": round(dpi / 96.0, 2),
        "cursor": list(get_cursor()),
        "active_window": active_window(),
        "power": power_status(),
    }


def mouse_move(x, y, duration: float = 0.25) -> dict:
    check()
    x, y = int(x), int(y)
    Guard.ghost_target = (x, y)
    if duration and duration > 0:
        sx, sy = get_cursor()
        steps = max(2, min(120, int(duration * 60)))
        for i in range(1, steps + 1):
            check()
            t = i / steps
            e = t * t * (3 - 2 * t)
            user32.SetCursorPos(int(round(sx + (x - sx) * e)), int(round(sy + (y - sy) * e)))
            time.sleep(duration / steps)
    else:
        user32.SetCursorPos(x, y)
    return {"ok": True, "cursor": [x, y]}


def mouse_click(x=None, y=None, button: str = "left", count: int = 1, duration: float = 0.2) -> dict:
    check()
    if x is not None and y is not None:
        mouse_move(x, y, duration)
    down, up = BUTTONS.get(str(button).lower(), BUTTONS["left"])
    count = max(1, min(3, int(count or 1)))
    for _ in range(count):
        check()
        _mouse_event(down)
        time.sleep(0.02)
        _mouse_event(up)
        if count > 1:
            time.sleep(0.06)
    return {"ok": True, "cursor": list(get_cursor()), "button": button, "count": count}


def mouse_drag(x1, y1, x2, y2, duration: float = 0.6, button: str = "left") -> dict:
    check()
    mouse_move(x1, y1, 0.15)
    down, up = BUTTONS.get(str(button).lower(), BUTTONS["left"])
    _mouse_event(down)
    time.sleep(0.05)
    try:
        sx, sy = int(x1), int(y1)
        ex, ey = int(x2), int(y2)
        steps = max(4, min(120, int(duration * 60)))
        for i in range(1, steps + 1):
            check()
            t = i / steps
            e = t * t * (3 - 2 * t)
            user32.SetCursorPos(int(round(sx + (ex - sx) * e)), int(round(sy + (ey - sy) * e)))
            time.sleep(duration / steps)
    finally:
        _mouse_event(up)
    Guard.ghost_target = (int(x2), int(y2))
    return {"ok": True, "cursor": list(get_cursor())}


def scroll(amount: int, x=None, y=None) -> dict:
    check()
    if x is not None and y is not None:
        mouse_move(x, y, 0.15)
    amount = int(amount)
    steps = max(1, min(10, abs(amount)))
    chunk = int((amount * 120) / steps)
    for _ in range(steps):
        check()
        _mouse_event(MOUSEEVENTF_WHEEL, chunk & 0xFFFFFFFF)
        time.sleep(0.03)
    return {"ok": True, "amount": amount}


# ---------------------------------------------------------------- keyboard
SPECIAL_VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pgup": 0x21, "pagedown": 0x22,
    "pgdn": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "capslock": 0x14, "printscreen": 0x2C, "apps": 0x5D, "menu": 0x5D,
    "ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B,
    "cmd": 0x5B, "super": 0x5B,
}
for _i, _ch in enumerate("abcdefghijklmnopqrstuvwxyz"):
    SPECIAL_VK[_ch] = ord(_ch.upper())
for _d in "0123456789":
    SPECIAL_VK[_d] = ord(_d)
for _i in range(1, 13):
    SPECIAL_VK[f"f{_i}"] = 0x6F + _i


def _vk_for(name: str) -> tuple[int, bool]:
    name = name.strip().lower()
    if name in SPECIAL_VK:
        return SPECIAL_VK[name], False
    if len(name) == 1:
        res = user32.VkKeyScanW(ord(name))
        vk = res & 0xFF
        shift = bool((res >> 8) & 1)
        if vk != 0xFF and vk != 0:
            return vk, shift
    raise ValueError(f"Bilinmeyen tuş: {name}")


def press_keys(combo: str) -> dict:
    check()
    raw = [p for p in str(combo).replace(" ", "+").split("+") if p.strip()]
    if not raw:
        raise ValueError("Tuş kombinasyonu boş")
    mods = []
    keys = []
    for part in raw:
        vk, shift = _vk_for(part)
        if part.strip().lower() in ("ctrl", "control", "shift", "alt", "win", "cmd", "super"):
            mods.append(vk)
        else:
            keys.append((vk, shift))
    if not keys:
        keys = [(mods.pop(), False)] if mods else []
    for vk in mods:
        _key_event(vk)
        time.sleep(0.01)
    for vk, shift in keys:
        check()
        if shift:
            _key_event(0x10)
            time.sleep(0.01)
        _key_event(vk)
        time.sleep(0.02)
        _key_event(vk, up=True)
        if shift:
            _key_event(0x10, up=True)
        time.sleep(0.02)
    for vk in reversed(mods):
        _key_event(vk, up=True)
        time.sleep(0.01)
    return {"ok": True, "keys": combo}


def _type_unicode_unit(unit: int) -> None:
    _key_event(0, scan=unit, flags=KEYEVENTF_UNICODE)
    _key_event(0, up=True, scan=unit, flags=KEYEVENTF_UNICODE)


def type_text(text: str, interval: float = 0.005) -> dict:
    check()
    text = str(text)
    for ch in text:
        check()
        if ch in ("\n", "\r"):
            press_keys("enter")
            continue
        if ch == "\t":
            press_keys("tab")
            continue
        data = ch.encode("utf-16-le")
        for i in range(0, len(data), 2):
            unit = data[i] | (data[i + 1] << 8)
            _type_unicode_unit(unit)
        time.sleep(max(0.0, interval))
    return {"ok": True, "length": len(text)}


# ---------------------------------------------------------------- screen capture
def capture(region: str | None = None) -> dict:
    check()
    SHOTS_DIR.mkdir(exist_ok=True)
    with mss.mss() as sct:
        if region:
            parts = [int(v.strip()) for v in str(region).replace(";", ",").split(",") if v.strip()]
            if len(parts) != 4:
                raise ValueError("Bölge 'x,y,genişlik,yükseklik' biçiminde olmalı")
            bbox = {"left": parts[0], "top": parts[1], "width": max(1, parts[2]), "height": max(1, parts[3])}
        else:
            bbox = sct.monitors[0]
        raw = sct.grab(bbox)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        name = "shot_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".png"
        path = str(SHOTS_DIR / name)
        img.save(path)
    Guard.last_shot = path
    return {
        "ok": True,
        "path": path,
        "width": img.width,
        "height": img.height,
        "region": [int(bbox["left"]), int(bbox["top"]), int(bbox["width"]), int(bbox["height"])],
        "cursor": list(get_cursor()),
        "active_window": active_window(),
        "power": power_status(),
    }


# ---------------------------------------------------------------- windows
def list_windows() -> dict:
    items: list[dict] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _cb(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title:
                return True
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            w = int(rect.right - rect.left)
            h = int(rect.bottom - rect.top)
            if w < 40 or h < 30:
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            items.append(
                {
                    "hwnd": int(hwnd),
                    "title": title,
                    "rect": [int(rect.left), int(rect.top), w, h],
                    "pid": int(pid.value),
                }
            )
        except Exception:
            pass
        return True

    user32.EnumWindows(_cb, 0)
    return {"count": len(items), "windows": items[:60]}


def _find_window(title: str):
    title_l = str(title).lower().strip()
    data = list_windows()["windows"]
    exact = [w for w in data if w["title"].lower() == title_l]
    if exact:
        return exact[0]
    partial = [w for w in data if title_l in w["title"].lower()]
    return partial[0] if partial else None


def window_focus(title: str) -> dict:
    check()
    win = _find_window(title)
    if not win:
        return {"ok": False, "error": f"Pencere bulunamadı: {title}"}
    hwnd = win["hwnd"]
    user32.ShowWindow(hwnd, 9)
    time.sleep(0.05)
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)
    time.sleep(0.05)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.15)
    return {"ok": True, "window": win, "active": active_window()["title"]}


def window_close(title: str) -> dict:
    check()
    win = _find_window(title)
    if not win:
        return {"ok": False, "error": f"Pencere bulunamadı: {title}"}
    WM_CLOSE = 0x0010
    user32.PostMessageW(win["hwnd"], WM_CLOSE, 0, 0)
    return {"ok": True, "closed": win["title"]}


# ---------------------------------------------------------------- misc system
def clipboard_get() -> dict:
    if not IS_WINDOWS:
        return {"ok": False, "error": "Pano yalnızca Windows'ta desteklenir"}
    CF_UNICODETEXT = 13
    if not user32.OpenClipboard(None):
        return {"ok": False, "error": "Pano açılamadı (başka bir uygulama kullanıyor olabilir)"}
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return {"ok": True, "text": ""}
        ptr = kernel32.GlobalLock(handle)
        try:
            text = ctypes.wstring_at(ptr) if ptr else ""
        finally:
            if ptr:
                kernel32.GlobalUnlock(handle)
        return {"ok": True, "text": text}
    finally:
        user32.CloseClipboard()


def clipboard_set(text: str) -> dict:
    if not IS_WINDOWS:
        return {"ok": False, "error": "Pano yalnızca Windows'ta desteklenir"}
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    data = str(text)
    encoded = (data + "\x00").encode("utf-16-le")
    if not user32.OpenClipboard(None):
        return {"ok": False, "error": "Pano açılamadı (başka bir uygulama kullanıyor olabilir)"}
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
        if not handle:
            return {"ok": False, "error": "Pano belleği ayrılamadı"}
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return {"ok": False, "error": "Pano belleği kilitlenemedi"}
        try:
            ctypes.memmove(ptr, encoded, len(encoded))
        finally:
            kernel32.GlobalUnlock(handle)
        user32.SetClipboardData(CF_UNICODETEXT, handle)
    finally:
        user32.CloseClipboard()
    return {"ok": True, "length": len(data)}


def open_url(url: str) -> dict:
    check()
    if not IS_WINDOWS:
        return {"ok": False, "error": "open_url yalnızca Windows'ta desteklenir"}
    res = shell32.ShellExecuteW(None, "open", str(url), None, None, 1)
    return {"ok": bool(res) and int(res) > 32, "url": url}


DANGEROUS_PATTERNS = (
    "format ",
    "diskpart",
    "cipher /w",
    "rd /s",
    "rmdir /s",
    "del /f /s /q c:\\",
    "bcdedit",
    "reg delete",
    "vssadmin delete",
    "shutdown /s",
    "shutdown /r",
    "stop-computer",
    "restart-computer",
    "net user",
    "takeown /f c:\\",
    "icacls c:\\",
    "wmic diskdrive",
)


def is_dangerous(command: str) -> str:
    """Yıkıcı/sistem komutlarını Yakalar; eşleşen kalıbı döndürür."""
    text = " ".join(str(command or "").lower().split())
    for pattern in DANGEROUS_PATTERNS:
        if pattern in text:
            return pattern.strip()
    return ""


def run_command(command: str, timeout: int = 60, cwd: str | None = None, confirm: bool = False) -> dict:
    check()
    danger = is_dangerous(command)
    if danger and not confirm:
        return {
            "ok": False,
            "needs_confirmation": True,
            "reason": f"Bu komut yıkıcı olabilir ({danger}). Kullanıcıdan açık onay al ve confirm=true ile tekrar çağır.",
            "command": str(command)[:200],
        }
    timeout = max(1, min(300, int(timeout)))
    try:
        proc = subprocess.run(
            str(command),
            shell=True,
            check=False,
            cwd=cwd or str(BASE_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=0x08000000 if IS_WINDOWS else 0,
        )
        out = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
        return {"ok": proc.returncode == 0, "exit_code": proc.returncode, "output": out[-8000:]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Komut {timeout}s içinde bitmedi"}


def sleep(seconds: float = 1.0) -> dict:
    secs = max(0.0, min(30.0, float(seconds)))
    end = time.time() + secs
    while time.time() < end:
        check()
        time.sleep(min(0.2, end - time.time()))
    return {"ok": True, "waited": secs}
