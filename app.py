from __future__ import annotations

import ctypes
import sys
import tkinter as tk


def set_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def run_console_task(task: str) -> None:
    import config
    from agents import AgentManager
    from llm import LLMClient

    cfg = config.load()
    llm = LLMClient(cfg)
    manager = AgentManager(cfg, llm)

    def on_event(kind, meta, data):
        if kind == "tool":
            print(f"[{meta['id']}] ⚙ {data.get('name')} {data.get('args', '')}")
        elif kind == "message":
            print(f"[{meta['id']}] {data.get('text')}")
        elif kind in ("error", "child_done", "halt"):
            print(f"[{kind}] {data}")
        elif kind == "spawn":
            print(f"[spawn] {meta['id']} {meta['name']}")

    manager.on_event = on_event
    agent = manager.create_agent("Kilo", "maskot", cfg.get("model"), orchestrator=True)
    agent.submit(task)
    if agent.thread:
        agent.thread.join()
    print("--- durum:", agent.status)


def main() -> None:
    set_dpi_awareness()
    argv = [a for a in sys.argv[1:] if a]

    if argv and argv[0] == "--console":
        task = " ".join(argv[1:]) or "Ekran bilgisini al ve bana tek cümleyle bildir."
        run_console_task(task)
        return

    import config
    from single_instance import SingleInstance

    guard = SingleInstance()
    if not guard.acquire():
        if "--quit" in argv:
            command = "quit"
        elif "--restart" in argv:
            command = "restart"
        elif "--toggle" in argv:
            command = "toggle"
        else:
            command = "show"
        if guard.notify_existing(command):
            print("KILO zaten calisiyor; sohbet penceresi one getirildi.")
            return
        # Yükseltme/yeniden başlatma sırasında eski örnek kapanıyor olabilir: birkaç kez bekle.
        import time as _time

        deadline = _time.time() + 20.0
        while _time.time() < deadline:
            _time.sleep(0.5)
            if guard.acquire():
                break
            if guard.notify_existing(command):
                print("KILO zaten calisiyor; sohbet penceresi one getirildi.")
                return
        else:
            print("KILO calisiyor ama yanit vermedi (IPC portu mesgul).")
            return

    from ui import MascotUI

    cfg = config.load()
    root = tk.Tk()
    app = MascotUI(root, cfg)

    def on_ipc(command: str) -> None:
        root.after(0, lambda: app.handle_ipc(command))

    app.guard = guard
    if guard.bind():
        guard.start_listener(on_ipc, bind_if_needed=False)
    else:
        print("Uyari: IPC portu kullanilamiyor; kisayol mevcut ornegi one getiremez.")
        try:
            app._chat_append("err", "IPC portu kullanılamıyor: masaüstü kısayolu bu örneği öne getiremez.")
        except Exception:
            pass

    if "--smoke" in argv:
        root.after(2200, app.quit)
    if "--admin" in argv:
        root.after(1200, lambda: app._chat_append("sys", "Yönetici modunda çalışıyorum 🛡"))

    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.quit()
    finally:
        guard.close()


if __name__ == "__main__":
    main()
