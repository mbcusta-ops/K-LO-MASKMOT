"""Tek örnek (single-instance) kilidi ve küçük yerel IPC köprüsü.

Kısayoldan ikinci kez açıldığında yeni bir maskot doğurmak yerine çalışan örneğe
"sohbeti aç" komutu gönderilir ve süreç hemen kapanır.

Kilit Windows adlandırılmış mutex ile tutulur (SO_REUSEADDR Windows'ta portu
çalmaya izin verdiği için soket tek başına güvenilir değil).
"""

from __future__ import annotations

import ctypes
import socket
import sys
import threading
from ctypes import wintypes

HOST = "127.0.0.1"
PORT = 51789
MUTEX_NAME = "Local\\KILO_Mascot_Asistan_SingleInstance"

ERROR_ALREADY_EXISTS = 183

IS_WINDOWS = sys.platform == "win32" and hasattr(ctypes, "WinDLL")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if IS_WINDOWS else None
if IS_WINDOWS:
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [wintypes.LPCVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.ReleaseMutex.restype = wintypes.BOOL
    kernel32.ReleaseMutex.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


class SingleInstance:
    def __init__(self, host: str = HOST, port: int = PORT, name: str = MUTEX_NAME):
        self.host = host
        self.port = port
        self.name = name
        self._mutex: int | None = None
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopped = False

    # ---------------------------------------------------------------- mutex
    def acquire(self) -> bool:
        """True when this process is the primary instance."""
        if not IS_WINDOWS:
            return True
        try:
            ctypes.set_last_error(0)
            handle = kernel32.CreateMutexW(None, True, self.name)
            if not handle:
                return True
            if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
                kernel32.CloseHandle(handle)
                return False
            self._mutex = handle
            return True
        except Exception:
            return True

    def close(self) -> None:
        self._stopped = True
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._mutex and IS_WINDOWS:
            try:
                kernel32.ReleaseMutex(self._mutex)
                kernel32.CloseHandle(self._mutex)
            except Exception:
                pass
            self._mutex = None

    # ---------------------------------------------------------------- ipc
    def notify_existing(self, command: str = "show", timeout: float = 3.0) -> bool:
        """Asks the running instance to show its chat window."""
        import time

        deadline = time.time() + max(0.5, timeout)
        while time.time() < deadline:
            try:
                with socket.create_connection((self.host, self.port), timeout=1.5) as conn:
                    conn.sendall((command + "\n").encode("utf-8"))
                return True
            except OSError:
                time.sleep(0.25)
        return False

    def bind(self, retries: int = 12, delay: float = 0.5) -> bool:
        """Binds the IPC port (primary instance only).

        Bir önceki örnek kapanırken port TIME_WAIT'te kalabiliyor; bu yüzden
        kısa süre yeniden denenir, sonunda paylaşımlı bind'e düşülür (mutex zaten
        tek örneği garanti ediyor).
        """
        if self._sock is not None:
            return True
        import time

        modes = (True, False) if hasattr(socket, "SO_EXCLUSIVEADDRUSE") else (False,)
        for attempt in range(max(1, retries)):
            for exclusive in modes:
                sock: socket.socket | None = None
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    if exclusive:
                        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    else:
                        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    sock.bind((self.host, self.port))
                    sock.listen(4)
                    sock.settimeout(0.5)
                    self._sock = sock
                    return True
                except OSError:
                    if sock is not None:
                        try:
                            sock.close()
                        except OSError:
                            pass
                    continue
            if attempt < retries - 1:
                time.sleep(delay)
        self._sock = None
        return False

    def start_listener(self, handler, bind_if_needed: bool = True) -> None:
        """handler(command: str) is called from the listener thread."""
        if self._sock is None:
            if not bind_if_needed or not self.bind():
                return

        def loop() -> None:
            while not self._stopped and self._sock is not None:
                try:
                    conn, _addr = self._sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                data = ""
                try:
                    conn.settimeout(1.0)
                    data = conn.recv(256).decode("utf-8", "replace").strip()
                except OSError:
                    data = ""
                try:
                    conn.close()
                except OSError:
                    pass
                if data:
                    try:
                        handler(data)
                    except Exception:
                        pass

        self._thread = threading.Thread(target=loop, name="kilo-ipc", daemon=True)
        self._thread.start()
