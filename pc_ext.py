"""pc_ext.py – Genişletilmiş PC yetkileri (pc.py'ye ek)
Dosya sistemi, sistem izleme, bildirimler, uygulama kontrolü,
internet/HTTP ve Windows registry araçları.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import ctypes
import time
from ctypes import wintypes
from pathlib import Path
from datetime import datetime

try:
    import winreg
except ImportError:  # Windows dışı ortamlar (CI / Linux)
    winreg = None  # type: ignore[assignment]

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


# ---------------------------------------------------------------------------
# 1. DOSYA SİSTEMİ
# ---------------------------------------------------------------------------

def file_read(path: str, encoding: str = "utf-8", max_chars: int = 50_000) -> dict:
    """Dosya içeriğini okur (metin veya binary özet)."""
    try:
        p = Path(path).expanduser()
        if not p.exists():
            return {"ok": False, "error": "Dosya bulunamadı"}
        size = p.stat().st_size
        try:
            text = p.read_text(encoding=encoding, errors="replace")
            return {"ok": True, "text": text[:max_chars], "size": size,
                    "truncated": len(text) > max_chars}
        except Exception:
            return {"ok": True, "binary": True, "size": size,
                    "note": "İkili dosya, metin olarak okunamadı"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def file_write(path: str, content: str, encoding: str = "utf-8", append: bool = False) -> dict:
    """Dosyaya metin yazar (append=True → sona ekler)."""
    try:
        p = Path(path).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with open(p, mode, encoding=encoding) as fh:
            fh.write(content)
        return {"ok": True, "path": str(p), "bytes": len(content.encode(encoding))}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def file_delete(path: str) -> dict:
    """Dosya veya boş dizini siler."""
    try:
        p = Path(path).expanduser()
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink(missing_ok=True)
        return {"ok": True, "deleted": str(p)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def file_copy(src: str, dst: str) -> dict:
    """Dosya veya dizini kopyalar."""
    try:
        s, d = Path(src).expanduser(), Path(dst).expanduser()
        d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, d, dirs_exist_ok=True)
        else:
            shutil.copy2(s, d)
        return {"ok": True, "src": str(s), "dst": str(d)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def file_move(src: str, dst: str) -> dict:
    """Dosya veya dizini taşır / yeniden adlandırır."""
    try:
        s, d = Path(src).expanduser(), Path(dst).expanduser()
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(s), str(d))
        return {"ok": True, "src": str(s), "dst": str(d)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def dir_list(path: str = ".", pattern: str = "*", recursive: bool = False) -> dict:
    """Dizin içeriğini listeler."""
    try:
        p = Path(path).expanduser()
        if recursive:
            items = list(p.rglob(pattern))
        else:
            items = list(p.glob(pattern))
        entries = []
        for item in items[:500]:
            try:
                stat = item.stat()
                entries.append({
                    "name": item.name,
                    "path": str(item),
                    "type": "dir" if item.is_dir() else "file",
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
                })
            except Exception:
                entries.append({"name": item.name, "path": str(item), "type": "unknown"})
        return {"ok": True, "count": len(entries), "items": entries}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def file_search(directory: str, keyword: str, extension: str = "", max_results: int = 50) -> dict:
    """Dosya içeriğinde anahtar kelime arar."""
    try:
        results = []
        base = Path(directory).expanduser()
        pattern = f"**/*{extension}" if extension else "**/*"
        for fp in base.rglob(pattern if extension else "*"):
            if len(results) >= max_results:
                break
            if not fp.is_file():
                continue
            try:
                text = fp.read_text(encoding="utf-8", errors="replace")
                if keyword.lower() in text.lower():
                    lines = [f"{i+1}: {l.strip()}" for i, l in enumerate(text.splitlines())
                             if keyword.lower() in l.lower()][:5]
                    results.append({"file": str(fp), "matches": lines})
            except Exception:
                pass
        return {"ok": True, "count": len(results), "results": results}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 2. SİSTEM İZLEME
# ---------------------------------------------------------------------------

def system_stats() -> dict:
    """CPU, RAM, disk ve ağ kullanım istatistiklerini döndürür."""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        net = psutil.net_io_counters()
        return {
            "ok": True,
            "cpu_percent": cpu,
            "ram_total_gb": round(mem.total / 1e9, 2),
            "ram_used_gb": round(mem.used / 1e9, 2),
            "ram_percent": mem.percent,
            "disk_total_gb": round(disk.total / 1e9, 2),
            "disk_used_gb": round(disk.used / 1e9, 2),
            "disk_percent": disk.percent,
            "net_sent_mb": round(net.bytes_sent / 1e6, 2),
            "net_recv_mb": round(net.bytes_recv / 1e6, 2),
        }
    except ImportError:
        # psutil yoksa PowerShell fallback
        try:
            ps = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-WmiObject Win32_OperatingSystem | Select FreePhysicalMemory,TotalVisibleMemorySize) | ConvertTo-Json"],
                check=False, capture_output=True, text=True, timeout=10, creationflags=_NO_WINDOW,
            )
            import json
            data = json.loads(ps.stdout)
            total = data["TotalVisibleMemorySize"] * 1024
            free = data["FreePhysicalMemory"] * 1024
            used = total - free
            return {
                "ok": True,
                "ram_total_gb": round(total / 1e9, 2),
                "ram_used_gb": round(used / 1e9, 2),
                "ram_percent": round(used / total * 100, 1),
                "note": "psutil yüklü değil; sınırlı veri"
            }
        except Exception as exc2:
            return {"ok": False, "error": str(exc2)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def process_list(filter_name: str = "") -> dict:
    """Çalışan süreçleri listeler."""
    try:
        import psutil
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info", "status"]):
            try:
                info = p.info
                mem = info.pop("memory_info", None)
                info["memory_mb"] = round(mem.rss / 1e6, 1) if mem else 0.0
                if not filter_name or filter_name.lower() in (info.get("name") or "").lower():
                    procs.append(info)
            except Exception:
                pass
        procs.sort(key=lambda x: x.get("memory_mb", 0), reverse=True)
        return {"ok": True, "count": len(procs), "processes": procs[:60]}
    except ImportError:
        ps = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process | Select-Object Id,Name,CPU,WorkingSet | ConvertTo-Json -Depth 1"],
            check=False, capture_output=True, text=True, timeout=15, creationflags=_NO_WINDOW,
        )
        return {"ok": True, "raw": ps.stdout[:6000], "note": "psutil yüklü değil"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def process_kill(pid: int | None = None, name: str = "") -> dict:
    """PID veya isimle süreci sonlandırır (KILO'nun kendisi ve kritik süreçler korumalı)."""
    try:
        import psutil
        protected_hit = is_protected_process(pid, name)
        if protected_hit:
            return {"ok": False, "blocked": True, "error": f"'{protected_hit}' kritik bir sistem süreci; sonlandırılamaz."}
        killed = []
        skipped_protected = []
        if pid:
            proc = psutil.Process(pid)
            pname = proc.name()
            if is_protected_process(pid, pname):
                return {"ok": False, "blocked": True, "error": f"'{pname}' kritik bir sistem süreci; sonlandırılamaz."}
            proc.terminate()
            killed.append({"pid": pid, "name": pname})
        elif name:
            needle = name.lower()
            for p in psutil.process_iter(["pid", "name"]):
                pname = p.info.get("name") or ""
                if needle in pname.lower():
                    prot = is_protected_process(p.pid, pname)
                    if prot:
                        skipped_protected.append(pname or str(p.pid))
                        continue
                    p.terminate()
                    killed.append({"pid": p.pid, "name": pname})
        if not killed and skipped_protected:
            return {"ok": False, "blocked": True, "error": f"Kritik süreçler korundu: {', '.join(skipped_protected[:5])}"}
        return {"ok": bool(killed), "killed": killed, **({"skipped_protected": skipped_protected} if skipped_protected else {})}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def network_info() -> dict:
    """Ağ arayüzleri ve bağlantı bilgisini döndürür."""
    try:
        import psutil
        addrs = {}
        for iface, addr_list in psutil.net_if_addrs().items():
            addrs[iface] = [{"family": str(a.family), "address": a.address} for a in addr_list]
        conns = []
        for c in psutil.net_connections(kind="tcp")[:20]:
            conns.append({
                "laddr": f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "",
                "raddr": f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "",
                "status": c.status,
                "pid": c.pid,
            })
        return {"ok": True, "interfaces": addrs, "connections": conns}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 3. BİLDİRİMLER VE GÖREV ÇUBUĞU
# ---------------------------------------------------------------------------

def toast_notify(title: str, message: str, duration: int = 5) -> dict:
    """Windows 10/11 toast bildirimi gönderir."""
    try:
        from win11toast import toast  # type: ignore
        toast(title, message, duration="long" if duration >= 10 else "short")
        return {"ok": True, "method": "win11toast"}
    except ImportError:
        pass
    # Fallback: PowerShell WinRT Toast
    try:
        safe_title = str(title).replace("'", "''")
        safe_msg = str(message).replace("'", "''")
        script = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
            "$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
            f"$template.GetElementsByTagName('text')[0].AppendChild($template.CreateTextNode('{safe_title}')) | Out-Null;"
            f"$template.GetElementsByTagName('text')[1].AppendChild($template.CreateTextNode('{safe_msg}')) | Out-Null;"
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($template);"
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('KILO').Show($toast)"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            check=False, capture_output=True, timeout=10, creationflags=_NO_WINDOW,
        )
        return {"ok": True, "method": "powershell"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def taskbar_flash(hwnd: int | None = None) -> dict:
    """Görev çubuğunda pencereyi yanıp söndürür (dikkat çekmek için)."""
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        if hwnd is None:
            hwnd = user32.GetForegroundWindow()
        FLASHW_TRAY = 0x00000002
        FLASHW_TIMERNOFG = 0x0000000C

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_uint),
                ("hwnd", ctypes.c_void_p),
                ("dwFlags", ctypes.c_uint),
                ("uCount", ctypes.c_uint),
                ("dwTimeout", ctypes.c_uint),
            ]

        fi = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, FLASHW_TRAY | FLASHW_TIMERNOFG, 5, 0)
        user32.FlashWindowEx(ctypes.byref(fi))
        return {"ok": True, "hwnd": hwnd}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 4. UYGULAMA KONTROLÜ
# ---------------------------------------------------------------------------

def app_launch(path: str, args: str = "", admin: bool = False) -> dict:
    """Uygulama başlatır. admin=True → yüksek yetkiyle."""
    try:
        if admin:
            ctypes.windll.shell32.ShellExecuteW(None, "runas", path, args or None, None, 1)
            return {"ok": True, "launched": path, "admin": True}
        extra = shlex.split(args, posix=False) if args else []
        proc = subprocess.Popen(
            [path] + extra,
            creationflags=subprocess.DETACHED_PROCESS | _NO_WINDOW if sys.platform == "win32" else 0,
        )
        return {"ok": True, "launched": path, "pid": proc.pid}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# GÜVENLİK: kritik süreç / servis / sistem yolu korumaları
# ---------------------------------------------------------------------------

PROTECTED_PROCESSES = {
    # Öldürülürse Windows çöker (BSOD) veya oturum düşer
    "system", "system idle process", "registry", "memory compression",
    "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe",
    "lsass.exe", "lsm.exe", "fontdrvhost.exe", "dwm.exe",
}

PROTECTED_SERVICES = {
    # Durdurulursa sistem kullanılamaz hâle gelir
    "rpcss", "rpcendpointmapper", "dcomlaunch", "plugplay", "power",
    "gpsvc", "samss", "lsm", "winmgmt", "eventlog",
    "windefend", "securityhealthservice", "trustedinstaller",
}

SYSTEM_WRITE_ROOTS = (
    "c:\\windows",
    "c:\\program files",
    "c:\\program files (x86)",
    "c:\\programdata\\microsoft\\windows\\start menu",
    "c:\\users\\public",
)


def is_protected_process(pid: int | None = None, name: str = "") -> str:
    """Kritik süreçse adını döndürür; değilse boş string."""
    if pid and int(pid) == os.getpid():
        return "kilo (kendi sürecim)"
    target = (name or "").strip().lower()
    if not target and pid:
        try:
            import psutil

            target = (psutil.Process(pid).name() or "").strip().lower()
        except Exception:
            target = ""
    if target and (target in PROTECTED_PROCESSES or f"{target}.exe" in PROTECTED_PROCESSES):
        return target
    return ""


def is_protected_service(name: str) -> str:
    """Kritik Windows servisi ise adını döndürür."""
    key = (name or "").strip().lower()
    return key if key in PROTECTED_SERVICES else ""


def is_system_path(path: str) -> str:
    """Sistem klasörlerinde bir yolsa eşleşen kökü döndürür."""
    raw = str(path or "").strip()
    if sys.platform == "win32":
        try:
            full = str(Path(raw).expanduser().resolve()).lower()
        except Exception:
            full = raw.lower()
    else:
        full = raw.lower()
    full_norm = full.replace("/", "\\").rstrip("\\")
    for root in SYSTEM_WRITE_ROOTS:
        if full_norm == root or full_norm.startswith(root + "\\"):
            return root
    return ""


def service_control(name: str, action: str = "query") -> dict:
    """Windows servisini yönetir: query / start / stop / restart."""
    try:
        actions = {
            "start": ["sc", "start", name],
            "stop": ["sc", "stop", name],
            "restart": None,  # özel işlem
            "query": ["sc", "query", name],
        }
        if action == "restart":
            subprocess.run(["sc", "stop", name], check=False, capture_output=True, timeout=15, creationflags=_NO_WINDOW)
            time.sleep(2)
            r = subprocess.run(["sc", "start", name], check=False, capture_output=True, text=True, timeout=15, creationflags=_NO_WINDOW)
        elif action in actions:
            r = subprocess.run(actions[action], check=False, capture_output=True, text=True, timeout=15, creationflags=_NO_WINDOW)
        else:
            return {"ok": False, "error": f"Geçersiz eylem: {action}"}
        return {"ok": r.returncode == 0, "output": r.stdout[:2000], "action": action, "service": name}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def installed_apps(search: str = "") -> dict:
    """Yüklü programları listeler (registry'den)."""
    if winreg is None:
        return {"ok": False, "error": "Registry yalnızca Windows'ta kullanılabilir"}
    try:
        apps = []
        keys = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER,  r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for root, subkey in keys:
            try:
                with winreg.OpenKey(root, subkey) as k:
                    for i in range(winreg.QueryInfoKey(k)[0]):
                        try:
                            with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sk:
                                name = winreg.QueryValueEx(sk, "DisplayName")[0]
                                ver  = ""
                                try:
                                    ver = winreg.QueryValueEx(sk, "DisplayVersion")[0]
                                except Exception:
                                    pass
                                if search and search.lower() not in name.lower():
                                    continue
                                apps.append({"name": name, "version": ver})
                        except Exception:
                            pass
            except Exception:
                pass
        apps = sorted({a["name"]: a for a in apps}.values(), key=lambda x: x["name"])
        return {"ok": True, "count": len(apps), "apps": apps[:200]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 5. İNTERNET / HTTP
# ---------------------------------------------------------------------------

def http_get(url: str, headers: dict | None = None, timeout: int = 20) -> dict:
    """HTTP GET isteği gönderir."""
    try:
        import requests
        r = requests.get(url, headers=headers or {}, timeout=timeout)
        ct = r.headers.get("content-type", "").lower()
        if "json" in ct:
            try:
                return {"ok": True, "status": r.status_code, "json": r.json()}
            except Exception:
                pass
        return {"ok": True, "status": r.status_code, "text": r.text[:10000]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def http_post(url: str, json_body: dict | None = None, form_body: dict | None = None,
              headers: dict | None = None, timeout: int = 30) -> dict:
    """HTTP POST isteği gönderir (JSON veya form verisi)."""
    try:
        import requests
        kwargs: dict = {"headers": headers or {}, "timeout": timeout}
        if json_body is not None:
            kwargs["json"] = json_body
        elif form_body is not None:
            kwargs["data"] = form_body
        r = requests.post(url, **kwargs)
        try:
            return {"ok": True, "status": r.status_code, "json": r.json()}
        except Exception:
            return {"ok": True, "status": r.status_code, "text": r.text[:5000]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def file_download(url: str, save_path: str, timeout: int = 60) -> dict:
    """URL'den dosya indirir."""
    try:
        import requests
        p = Path(save_path).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, stream=True, timeout=timeout)
        r.raise_for_status()
        size = 0
        with open(p, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                f.write(chunk)
                size += len(chunk)
        return {"ok": True, "path": str(p), "size_bytes": size}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def web_scrape(url: str, selector: str = "", timeout: int = 20) -> dict:
    """Web sayfasını metin olarak çeker (opsiyonel CSS selector)."""
    try:
        import requests
        from html.parser import HTMLParser

        class _Stripper(HTMLParser):
            def __init__(self):
                super().__init__()
                self.result = []
                self._skip = False
            def handle_starttag(self, tag, attrs):
                if tag in ("script", "style", "noscript"):
                    self._skip = True
            def handle_endtag(self, tag):
                if tag in ("script", "style", "noscript"):
                    self._skip = False
            def handle_data(self, data):
                if not self._skip:
                    self.result.append(data)

        r = requests.get(url, timeout=timeout,
                         headers={"User-Agent": "Mozilla/5.0 KILO-Mascot/1.0"})
        r.raise_for_status()
        parser = _Stripper()
        parser.feed(r.text)
        text = " ".join(parser.result).strip()
        # Çok boşlukları temizle
        import re
        text = re.sub(r"\s{3,}", "\n\n", text)
        return {"ok": True, "url": url, "text": text[:15000]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 6. WINDOWS REGISTRY
# ---------------------------------------------------------------------------

_HIVE_MAP = (
    {
        "HKEY_LOCAL_MACHINE": winreg.HKEY_LOCAL_MACHINE,
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKEY_CURRENT_USER": winreg.HKEY_CURRENT_USER,
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKEY_CLASSES_ROOT": winreg.HKEY_CLASSES_ROOT,
        "HKCR": winreg.HKEY_CLASSES_ROOT,
        "HKEY_USERS": winreg.HKEY_USERS,
        "HKU": winreg.HKEY_USERS,
    }
    if winreg is not None
    else {}
)

_TYPE_MAP = (
    {
        "REG_SZ": winreg.REG_SZ,
        "REG_DWORD": winreg.REG_DWORD,
        "REG_QWORD": winreg.REG_QWORD,
        "REG_EXPAND_SZ": winreg.REG_EXPAND_SZ,
        "REG_MULTI_SZ": winreg.REG_MULTI_SZ,
        "REG_BINARY": winreg.REG_BINARY,
    }
    if winreg is not None
    else {}
)


def _split_hive(path: str):
    parts = path.replace("\\", "/").split("/", 1)
    hive_str = parts[0].upper()
    subkey = parts[1].replace("/", "\\") if len(parts) > 1 else ""
    hive = _HIVE_MAP.get(hive_str)
    if hive is None:
        raise ValueError(f"Bilinmeyen hive: {hive_str}")
    return hive, subkey


def registry_read(path: str, value_name: str = "") -> dict:
    """Registry anahtarı veya değerini okur.
    path örn: 'HKCU\\Software\\MyApp'
    """
    if winreg is None:
        return {"ok": False, "error": "Registry yalnızca Windows'ta kullanılabilir"}
    try:
        hive, subkey = _split_hive(path)
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as k:
            if value_name:
                data, dtype = winreg.QueryValueEx(k, value_name)
                return {"ok": True, "value": data, "type": dtype}
            else:
                # Alt anahtarları ve değerleri listele
                info = winreg.QueryInfoKey(k)
                subkeys = [winreg.EnumKey(k, i) for i in range(info[0])]
                values = []
                for i in range(info[1]):
                    try:
                        name, data, dtype = winreg.EnumValue(k, i)
                        values.append({"name": name, "data": str(data)[:200], "type": dtype})
                    except Exception:
                        pass
                return {"ok": True, "subkeys": subkeys, "values": values}
    except FileNotFoundError:
        return {"ok": False, "error": "Anahtar bulunamadı"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def registry_write(path: str, value_name: str, data, reg_type: str = "REG_SZ") -> dict:
    """Registry değeri yazar / günceller.
    reg_type: REG_SZ, REG_DWORD, REG_QWORD, REG_EXPAND_SZ, REG_BINARY
    """
    if winreg is None:
        return {"ok": False, "error": "Registry yalnızca Windows'ta kullanılabilir"}
    try:
        hive, subkey = _split_hive(path)
        dtype = _TYPE_MAP.get(reg_type.upper(), winreg.REG_SZ)
        if dtype in (winreg.REG_DWORD, winreg.REG_QWORD):
            data = int(data)
        with winreg.CreateKeyEx(hive, subkey, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, value_name, 0, dtype, data)
        return {"ok": True, "path": path, "name": value_name, "data": data}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def registry_delete(path: str, value_name: str = "", delete_key: bool = False) -> dict:
    """Registry değer veya (boş) anahtarı siler."""
    if winreg is None:
        return {"ok": False, "error": "Registry yalnızca Windows'ta kullanılabilir"}
    try:
        hive, subkey = _split_hive(path)
        if delete_key:
            winreg.DeleteKey(hive, subkey)
            return {"ok": True, "deleted_key": path}
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, value_name)
        return {"ok": True, "deleted_value": value_name}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# 7. MEDYA, SES VE PARLAKLIK KONTROLÜ
# ---------------------------------------------------------------------------

_MEDIA_VKEYS = {
    "play_pause": 0xB3,  # VK_MEDIA_PLAY_PAUSE
    "next": 0xB0,        # VK_MEDIA_NEXT_TRACK
    "prev": 0xB1,        # VK_MEDIA_PREV_TRACK
    "stop": 0xB2,        # VK_MEDIA_STOP
    "vol_up": 0xAF,      # VK_VOLUME_UP
    "vol_down": 0xAE,    # VK_VOLUME_DOWN
    "mute": 0xAD,        # VK_VOLUME_MUTE
}


def media_control(action: str, steps: int = 1) -> dict:
    """Medya oynatıcıyı ve sistem sesini kontrol eder.
    action: play_pause / next / prev / stop / vol_up / vol_down / mute
    """
    vk = _MEDIA_VKEYS.get(str(action or "").lower().strip())
    if vk is None:
        return {"ok": False, "error": f"Geçersiz medya komutu: {action}"}
    try:
        count = max(1, min(20, int(steps or 1)))
        for _ in range(count):
            ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
            ctypes.windll.user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP
            time.sleep(0.03)
        return {"ok": True, "action": action, "steps": count}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def brightness_set(level: int) -> dict:
    """Ekran parlaklığını ayarlar (0-100, destekleyen monitörlerde)."""
    try:
        val = max(0, min(100, int(level)))
        ps = subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{val})",
            ],
            check=False, capture_output=True, text=True, timeout=10, creationflags=_NO_WINDOW,
        )
        if ps.returncode != 0:
            return {"ok": False, "error": (ps.stderr or "Parlaklık ayarlanamadı (harici monitör olabilir)").strip()[:300]}
        return {"ok": True, "brightness": val}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
