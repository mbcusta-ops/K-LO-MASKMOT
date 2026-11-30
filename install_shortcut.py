"""Masaüstü kısayolu / otomatik başlatma kurulumu.

Kullanım:
    python install_shortcut.py              # masaüstü kısayolu (sorular sorulmadan)
    python install_shortcut.py --autostart  # ek olarak açılışta otomatik başlat
    python install_shortcut.py --remove     # kısayolları kaldır
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
APP = BASE / "app.py"
ICON = BASE / "mascot.ico"
NAME = "KILO Asistan.lnk"
ADMIN_NAME = "KILO Asistan (Yonetici).lnk"


def pythonw() -> Path:
    exe = Path(sys.executable)
    candidate = exe.with_name("pythonw.exe")
    return candidate if candidate.exists() else exe


def shortcut(path: Path, arguments: str = "", run_as_admin: bool = False) -> None:
    target = str(pythonw())
    args = f'"{APP}" {arguments}'.strip()
    icon = str(ICON) if ICON.exists() else str(pythonw())
    ps = f"""
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut("{path}")
$lnk.TargetPath = "{target}"
$lnk.Arguments = '{args}'
$lnk.WorkingDirectory = "{BASE}"
$lnk.IconLocation = "{icon}"
$lnk.WindowStyle = 7
$lnk.Description = "KILO - kara kare pixel asistan"
$lnk.Save()
"""
    if run_as_admin:
        # Kaydedildikten SONRA bayt 0x15'teki "Run as administrator" bitini aç.
        ps += f"""
$bytes = [System.IO.File]::ReadAllBytes("{path}")
$bytes[0x15] = $bytes[0x15] -bor 0x20
[System.IO.File]::WriteAllBytes("{path}", $bytes)
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        check=True,
        capture_output=True,
    )


def desktop_dir() -> Path:
    try:
        raw = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if raw:
            return Path(raw)
    except Exception:
        pass
    return Path(os.environ.get("USERPROFILE", "")) / "Desktop"


def startup_dir() -> Path:
    return (
        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
    )


def install(autostart: bool = False) -> None:
    desktop = desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    link = desktop / NAME
    shortcut(link)
    print(f"Masaüstü kısayolu: {link}")

    admin_link = desktop / ADMIN_NAME
    try:
        shortcut(admin_link, run_as_admin=True)
        print(f"Yönetici kısayolu: {admin_link}")
    except Exception as exc:
        print(f"Yönetici kısayolu oluşturulamadı: {exc}")

    start_link = startup_dir() / NAME
    if autostart:
        start_link.parent.mkdir(parents=True, exist_ok=True)
        shortcut(start_link)
        print(f"Otomatik başlatma: {start_link}")
    elif start_link.exists():
        start_link.unlink()
        print("Otomatik başlatma kaldırıldı.")


def remove() -> None:
    for path in (
        desktop_dir() / NAME,
        desktop_dir() / ADMIN_NAME,
        startup_dir() / NAME,
        desktop_dir() / "KILO.lnk",
    ):
        if path.exists():
            path.unlink()
            print(f"Silindi: {path}")
        else:
            print(f"Yok: {path}")


def main() -> None:
    args = {a.lower() for a in sys.argv[1:]}
    if "--remove" in args:
        remove()
        return

    autostart = "--autostart" in args
    if "--ask" in args and not autostart:
        answer = input("Bilgisayar acilinca otomatik baslasin mi? (e/h): ").strip().lower()
        autostart = answer in ("e", "evet", "y", "yes")
    install(autostart)


if __name__ == "__main__":
    main()
