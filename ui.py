from __future__ import annotations

import ctypes
import math
import os
from pathlib import Path
import queue
import random
import threading
import time
import tkinter as tk
from ctypes import wintypes
from tkinter import ttk

import config
import pc
import memes
import router
import shows
import sprites
import store as memory_store
import stt
import tts
from agents import AgentManager
from llm import LLMClient

TRANSPARENT = "#010203"
BG = "#0c0c10"
HEAD = "#141419"
CARD = "#181820"
BORDER = "#26262f"
FG = "#ececf1"
MUTED = "#8b8b99"
ACCENT = "#39ffcf"
AMBER = "#ffb545"
GREEN = "#4ade80"
RED = "#ff5f6d"
BLUE = "#8ecbff"

FONT = ("Segoe UI", 10)
FONT_B = ("Segoe UI", 10, "bold")
MONO = ("Consolas", 9)

SCALE = 4
SPRITE_W = 40 * SCALE
SPRITE_H = 40 * SCALE
SPRITE_X = (190 - SPRITE_W) // 2
SPRITE_Y = 16

STATUS_TR = {
    "idle": "boşta",
    "thinking": "düşünüyor",
    "acting": "çalışıyor",
    "done": "bitti",
    "error": "hata",
    "stopped": "durdu",
}

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

_DEBUG_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug.log")


def _dbg(msg: str) -> None:
    try:
        with open(_DEBUG_LOG, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


class MascotUI:
    def __init__(self, root: tk.Tk, cfg: dict):
        self.root = root
        self.cfg = cfg
        self.llm = LLMClient(cfg)
        self.manager = AgentManager(cfg, self.llm)
        self.events: queue.Queue = queue.Queue()
        self.manager.on_event = self._on_event

        self.orchestrator = self.manager.create_agent("Kilo", "kara kare maskot", cfg.get("model"), orchestrator=True)

        self.panel: tk.Toplevel | None = None
        self.chat: tk.Toplevel | None = None
        self.chat_history: list[tuple[str, str]] = []
        self._chat_after = None
        self._persist_job = None
        self._model_ui_queue: queue.Queue = queue.Queue()
        self._model_list: list[str] = []
        self._models_loading = False
        self._bubble_after = None
        self._frame = 0
        self._blink_until = 0.0
        self._cursor = (0, 0)
        self._cursor_tick = 0
        self._ghost_pos = [0.0, 0.0]
        self._ghost_shown = False
        self._ghost_target: tuple[int, int] | None = None
        self._ghost_until = 0.0
        self._chat_dx: int | None = None
        self._chat_dy = 0
        self._chat_drag_origin = (0, 0, 0, 0)
        self._chat_abs: tuple[int, int] | None = None
        self._chat_docked = True
        self._chat_size: tuple[int, int] | None = None
        self._bubble_size: tuple[int, int] | None = None
        self._dragged = False
        self._drag_origin = (0, 0)
        self._menu_origin: tuple[int, int] | None = None
        self._halt_until = 0.0
        self._energy = 100.0
        self._tired = False
        self._angry_until = 0.0
        self._angry_kicks = 0.0
        self._play_until = 0.0
        self._play_target: tuple[int, int] | None = None
        self._play_next_at = time.time() + random.uniform(60.0, 120.0)
        self._roam_teleport_next = time.time() + random.uniform(90.0, 200.0)
        self._play_window = ""
        self._play_prop = "pad"
        self._shake = 0
        self._teleport_phase = 0
        self._teleport_stage = 0
        self._teleport_until = 0.0
        self._teleport_from = (0, 0)
        self._teleport_to = (0, 0)
        self._ask_next_at = time.time() + random.uniform(300.0, 600.0)
        self._ask_topic = ""
        self._known_windows: set[str] = set()
        self._window_scan_at = time.time() + 20.0
        self._notice_until = 0.0
        self._perch_until = 0.0
        self._peek_until = 0.0
        self._battery_scan_at = time.time() + 30.0
        self._battery_warned = False
        self._work_started = 0.0
        self._break_offered = False
        self._puff_until = 0.0
        self._listening = False
        self._transcribing = False
        self._recorder = None
        self._listen_thread: threading.Thread | None = None
        self._stt_devices: dict[str, int] = {}
        self.speaker = tts.Speaker(cfg)
        self._mouth_open = 0.0
        self._conv_enabled = False
        self._conv_thread: threading.Thread | None = None
        self._conv_stop = threading.Event()
        self._conv_after_speak = False
        self.manager.speaker = self.speaker
        self.manager.ui = self
        self.llm.on_model_event = self._on_model_event
        self.store = memory_store.Store()
        self.store.bump("launches")
        self.manager.store = self.store
        self._reminder_scan_at = 0.0
        self._focus_notified = False
        self._heart_until = 0.0
        self._pets = 0
        self._tool_spoke_at = 0.0
        self._tool_spoke_text = ""
        self._show = ""
        self._show_until = 0.0
        self._show_next_at = time.time() + random.uniform(240.0, 480.0)
        self._show_phase = 0
        self._lazer_until = 0.0
        self._last_show = ""
        self._meme = ""
        self._meme_until = 0.0
        self._meme_kind = ""
        self._meme_speed = 1.0
        self._last_meme = ""
        self._meme_next_at = time.time() + random.uniform(300.0, 660.0)
        self._entertain_next_at = time.time() + random.uniform(25.0, 45.0)
        self._entertain_last = "show"
        self._meme_phase = 0
        self._mascot_x = 0
        self._mascot_y = 0
        self._hotkey_tid: int | None = None
        self._last_status = ""

        self._roam_enabled = bool(cfg.get("roam", False))
        self._roam_speed = float(cfg.get("roam_speed", 135) or 135)
        self._roam_target: tuple[int, int] | None = None
        self._roam_last_dist = 1e9
        self._roam_stall = 0.0
        self._roam_pause_until = time.time() + 4.0
        self._walk_phase = 0.0
        self._facing = 1
        self._last_anim = time.time()
        self._last_touch = time.time()
        self._sleeping = False
        self._sleep_until = 0.0
        self._hop_start = 0.0
        self._hop_until = 0.0
        self._idle_emote_until = 0.0
        self._gesture_until = 0.0
        self._gesture = ""
        self._idle_mood = "calm"
        self._idle_mood_until = 0.0
        self._idle_mood_next = time.time() + 2.5
        self._idle_look_dir = "open"
        self._clipboard_history: list[str] = []
        self._last_clip = ""
        self._follow_tick = 0
        self._last_frame_key = None
        self._last_chat_input = 0.0
        self._busy_since = 0.0
        self._spark_until = 0.0
        self._sprite_cache: dict = {}
        self._vbounds: tuple[int, int, int, int] | None = None
        self._vbounds_at = 0.0

        self._build_mascot()
        self._build_bubble()
        self._build_ghost()
        self._install_hotkey()

        self._fast_tick()
        self._anim_tick()
        self._refresh_tick()

        self.root.after(900, self._greet)

    def _greet(self) -> None:
        self._restore_chat()
        self._chat_append("kilo", "Merhaba! Görevini yaz, ekranı ve fareyi ben hallederim.")
        if self.cfg.get("open_chat_on_start", True):
            self.show_chat(focus=False)
        else:
            self.show_bubble("Merhaba! Bana tıkla → sohbet.")
        self.speak(f"{self._greeting_for_time()} Ben Kilo; buradayım, seni dinliyorum.")
        if self.cfg.get("conversation_mode", False) and stt.HAS_AUDIO:
            self.root.after(2500, self.start_conversation)
        self.root.after(1500, self.refresh_models_async)
        self.root.after(2600, self._audio_startup_hint)

    # ------------------------------------------------------------ windows
    def _build_mascot(self) -> None:
        root = self.root
        root.title("KILO")
        root.overrideredirect(True)
        try:
            root.wm_attributes("-topmost", True)
        except Exception:
            pass
        try:
            root.wm_attributes("-transparentcolor", TRANSPARENT)
        except Exception:
            pass
        root.configure(bg=TRANSPARENT)

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        self._mascot_x = max(0, sw - 250)
        self._mascot_y = max(0, sh - 320)
        root.geometry(self._geo(190, 190, self._mascot_x, self._mascot_y))

        self.canvas = tk.Canvas(root, width=190, height=190, bg=TRANSPARENT, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self._sprite_photo = self._make_photo(sprites.render_mascot())
        self.sprite_id = self.canvas.create_image(SPRITE_X, SPRITE_Y, anchor="nw", image=self._sprite_photo)

        self._fx_zzz = [
            self.canvas.create_text(
                0, 0, text="z", fill=MUTED, font=("Consolas", 8, "bold"), state="hidden"
            )
            for _ in range(3)
        ]
        self._fx_dots = [
            self.canvas.create_text(
                0, 0, text="•", fill=AMBER, font=("Consolas", 9, "bold"), state="hidden"
            )
            for _ in range(3)
        ]
        self._fx_spark = self.canvas.create_text(
            0, 0, text="✦", fill=ACCENT, font=("Segoe UI", 12), state="hidden"
        )
        self._fx_lazers = [
            self.canvas.create_line(0, 0, 0, 0, fill="#ff3b5c", width=2, state="hidden", capstyle="round")
            for _ in range(2)
        ]
        self._fx_shuriken = [
            self.canvas.create_text(0, 0, text="✳", fill="#c9d3e0", font=("Segoe UI", 9), state="hidden")
            for _ in range(3)
        ]
        self._fx_hearts = [
            self.canvas.create_text(0, 0, text="♥", fill=RED, font=("Segoe UI", 9), state="hidden")
            for _ in range(4)
        ]
        self._fx_steam = [
            self.canvas.create_text(0, 0, text="~", fill=RED, font=("Consolas", 10, "bold"), state="hidden")
            for _ in range(3)
        ]
        self._fx_game = [
            self.canvas.create_text(0, 0, text="✦", fill=ACCENT, font=("Segoe UI", 9), state="hidden")
            for _ in range(4)
        ]
        self._fx_wave = [
            self.canvas.create_line(0, 0, 0, 0, fill=ACCENT, width=3, state="hidden", capstyle="round")
            for _ in range(5)
        ]
        self._fx_dust = [
            self.canvas.create_text(
                0, 0, text="·", fill="#5b5b6e", font=("Consolas", 9, "bold"), state="hidden"
            )
            for _ in range(4)
        ]

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Control-Button-1>", self._on_ctrl_click)
        self.canvas.bind("<ButtonPress-3>", self._on_right_press)
        self.canvas.bind("<ButtonRelease-3>", self._on_right_release)

        self._roam_var = tk.BooleanVar(value=self._roam_enabled)
        self._menu_popup: tk.Toplevel | None = None

    # ------------------------------------------------------------ context menu
    @staticmethod
    def _round_window(win: tk.Toplevel) -> None:
        """Windows 11'de pencere köşelerini yumuşatır (eski sürümlerde sessizce geçer)."""
        try:
            win.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
            # DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2
            pref = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
            )
        except Exception:
            pass

    def _menu_items(self) -> list[dict]:
        roam_on = bool(getattr(self, "_roam_enabled", True))
        auto_ent = bool(self.cfg.get("auto_entertain", True))
        conv_on = bool(self.cfg.get("conversation_mode", False))
        muted = bool(self.speaker.muted)
        is_adm = bool(self._is_admin())
        return [
            {"section": "ETKİLEŞİM"},
            {"icon": "💬", "label": "Sohbet balonu", "action": self.show_chat},
            {"icon": "🎛", "label": "Kontrol merkezi", "action": self.show_panel},
            {"icon": "⚡", "label": "Görev ver…", "action": lambda: (self.show_panel(), self.mission_entry.focus_set())},
            {"icon": "👁", "label": "Ekranı oku (OCR)", "action": lambda: self.send_text("Ekranda ne olduğunu OCR ile oku ve kısaca özetle.")},
            {"icon": "🎙", "label": "Konuşarak yaz", "action": self.toggle_listen},
            {"icon": "🎧", "label": "Sohbet modu", "badge": ("AÇIK", GREEN) if conv_on else ("KAPALI", MUTED), "action": self.toggle_conversation},
            {"icon": "🔊" if not muted else "🔇", "label": "Ses çıkışı", "badge": ("KAPALI", AMBER) if muted else ("AÇIK", GREEN), "action": self.toggle_mute},
            {"icon": "❓", "label": "Ne yapıyorsun? sor", "action": self.ask_user},

            {"section": "EĞLENCE & HAREKET"},
            {"icon": "🎭", "label": "Gösteri yap", "action": self.start_show},
            {"icon": "🐸", "label": "Meme yap", "action": lambda: self.do_meme()},
            {"icon": "✨", "label": "Oto eğlence", "badge": ("AÇIK", GREEN) if auto_ent else ("KAPALI", MUTED), "action": self._toggle_auto_entertain},
            {"icon": "🎮", "label": "Oyun oyna", "action": self._force_play},
            {"icon": "⚡", "label": "Işınlan", "action": self._force_teleport},
            {"icon": "🤍", "label": "Sev (okşa)", "action": self.pet},
            {"icon": "😴", "label": "Uzan ve dinlen", "action": self._force_rest},
            {"icon": "🐾", "label": "Serbest gezinme", "badge": ("AÇIK", GREEN) if roam_on else ("KAPALI", MUTED), "action": self._toggle_roam_from_panel},

            {"section": "ARAÇLAR & SİSTEM"},
            {"icon": "📝", "label": "Notlar", "action": self._notes_dialog},
            {"icon": "📋", "label": "Pano geçmişi", "action": self._clipboard_dialog},
            {"icon": "📅", "label": "Görev planla", "action": self._plan_dialog},
            {"icon": "⏱", "label": "Odak sayacı", "badge": ("25 dk", BLUE), "action": lambda: self.start_focus(25)},
            {"icon": "📊", "label": "İstatistikler", "action": self._stats_dialog},
            {"icon": "🔋", "label": "Pil durumu", "action": self.say_battery},
            {"icon": "🛡", "label": "Yönetici modu", "badge": ("AKTİF", AMBER) if is_adm else ("BAŞLAT", MUTED), "action": self.elevate_now},
            {"icon": "■", "label": "Ajanları durdur", "danger": True, "action": self.halt},
            {"icon": "✕", "label": "Çıkış", "danger": True, "action": self.quit},
        ]

    def _build_menu_row(self, parent: tk.Widget, item: dict) -> tk.Frame:
        danger = bool(item.get("danger", False))
        base_bg = "#12121a"
        hover_bg = "#2a141b" if danger else "#162d28"
        hover_fg = RED if danger else ACCENT
        normal_fg = "#ff8590" if danger else FG

        row = tk.Frame(parent, bg=base_bg, cursor="hand2")
        bar = tk.Frame(row, bg=base_bg, width=3)
        bar.pack(side="left", fill="y")

        icon_lbl = tk.Label(
            row, text=item.get("icon", "•"), bg=base_bg, fg=hover_fg if danger else MUTED,
            font=("Segoe UI Emoji", 9), width=2, anchor="center", padx=4, pady=5,
        )
        icon_lbl.pack(side="left")

        text_lbl = tk.Label(
            row, text=item.get("label", ""), bg=base_bg, fg=normal_fg,
            font=FONT, anchor="w", padx=4, pady=5,
        )
        text_lbl.pack(side="left", fill="x", expand=True)

        badge = item.get("badge")
        badge_lbl = None
        if badge:
            b_text, b_color = badge
            badge_lbl = tk.Label(
                row, text=b_text, bg="#1b1b26", fg=b_color,
                font=("Segoe UI", 7, "bold"), padx=6, pady=2,
            )
            badge_lbl.pack(side="right", padx=(6, 8), pady=4)

        widgets = [row, icon_lbl, text_lbl] + ([badge_lbl] if badge_lbl else [])

        def on_enter(_e):
            for w in widgets:
                if w is badge_lbl:
                    w.configure(bg="#242433")
                else:
                    w.configure(bg=hover_bg)
            bar.configure(bg=hover_fg)
            text_lbl.configure(fg=hover_fg)
            icon_lbl.configure(fg=hover_fg)

        def on_leave(_e):
            for w in widgets:
                if w is badge_lbl:
                    w.configure(bg="#1b1b26")
                else:
                    w.configure(bg=base_bg)
            bar.configure(bg=base_bg)
            text_lbl.configure(fg=normal_fg)
            icon_lbl.configure(fg=hover_fg if danger else MUTED)

        fn = item.get("action")
        for w in [row, bar, icon_lbl, text_lbl] + ([badge_lbl] if badge_lbl else []):
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            if fn is not None:
                w.bind("<Button-1>", lambda _e, f=fn: self._run_menu_action(f))
        return row

    def _open_menu(
        self,
        x: int,
        y: int,
        items=None,
        title: str = "KILO  •  HIZLI MENÜ",
        columns: int = 2,
        anchor_widget=None,
        prefer_up: bool = False,
    ) -> None:
        self._close_menu()
        raw_items = items if items is not None else self._menu_items()

        # Eski tuple formatını da destekle
        norm_items: list[dict] = []
        for it in raw_items:
            if isinstance(it, dict):
                norm_items.append(it)
            else:
                label, action, _flag = it
                if action is None:
                    norm_items.append({"separator": True})
                else:
                    norm_items.append({"icon": "•", "label": label, "action": action})

        win = tk.Toplevel(self.root)
        win.title("KILO Menu")
        win.overrideredirect(True)
        try:
            win.wm_attributes("-topmost", True)
        except Exception:
            pass
        win.configure(bg="#2b2b38")

        outer = tk.Frame(win, bg="#12121a")
        outer.pack(padx=1, pady=1, fill="both", expand=True)

        # Başlık şeridi
        hdr = tk.Frame(outer, bg="#171722")
        hdr.pack(fill="x")
        tk.Label(
            hdr, text=title, bg="#171722", fg=ACCENT,
            font=("Segoe UI", 8, "bold"), anchor="w", padx=12, pady=6,
        ).pack(side="left", fill="x", expand=True)
        close_lbl = tk.Label(
            hdr, text="✕", bg="#171722", fg=MUTED,
            font=("Segoe UI", 8, "bold"), padx=10, pady=6, cursor="hand2",
        )
        close_lbl.pack(side="right")
        close_lbl.bind("<Enter>", lambda _e: close_lbl.configure(fg=RED))
        close_lbl.bind("<Leave>", lambda _e: close_lbl.configure(fg=MUTED))
        close_lbl.bind("<Button-1>", lambda _e: self._close_menu())
        tk.Frame(outer, bg="#223e38", height=1).pack(fill="x")

        body = tk.Frame(outer, bg="#12121a")
        body.pack(fill="both", expand=True, padx=4, pady=4)

        self._menu_buttons = []
        if columns == 2:
            # Bölümleri 2 dengeli sütuna dağıt
            groups: list[list[dict]] = []
            cur: list[dict] = []
            for it in norm_items:
                if it.get("section") and cur:
                    groups.append(cur)
                    cur = [it]
                else:
                    cur.append(it)
            if cur:
                groups.append(cur)

            left_col = tk.Frame(body, bg="#12121a")
            left_col.pack(side="left", fill="both", expand=True)
            tk.Frame(body, bg="#232330", width=1).pack(side="left", fill="y", padx=4, pady=4)
            right_col = tk.Frame(body, bg="#12121a")
            right_col.pack(side="left", fill="both", expand=True)

            # İlk 2 grup sola, kalanı sağa (veya yarı yarıya)
            split_idx = max(1, (len(groups) + 1) // 2)
            for col_frame, col_groups in ((left_col, groups[:split_idx]), (right_col, groups[split_idx:])):
                for g_idx, grp in enumerate(col_groups):
                    if g_idx > 0:
                        tk.Frame(col_frame, bg="#20202b", height=1).pack(fill="x", padx=8, pady=4)
                    for it in grp:
                        if it.get("section"):
                            tk.Label(
                                col_frame, text=it["section"], bg="#12121a", fg=MUTED,
                                font=("Segoe UI", 7, "bold"), anchor="w", padx=10, pady=3,
                            ).pack(fill="x")
                        elif it.get("separator"):
                            tk.Frame(col_frame, bg="#20202b", height=1).pack(fill="x", padx=8, pady=4)
                        else:
                            r = self._build_menu_row(col_frame, it)
                            r.pack(fill="x", pady=1)
                            self._menu_buttons.append(r)
        else:
            for it in norm_items:
                if it.get("section"):
                    tk.Label(
                        body, text=it["section"], bg="#12121a", fg=MUTED,
                        font=("Segoe UI", 7, "bold"), anchor="w", padx=10, pady=3,
                    ).pack(fill="x")
                elif it.get("separator"):
                    tk.Frame(body, bg="#20202b", height=1).pack(fill="x", padx=8, pady=4)
                else:
                    r = self._build_menu_row(body, it)
                    r.pack(fill="x", pady=1)
                    self._menu_buttons.append(r)

        win.update_idletasks()
        w = max(230 if columns == 1 else 450, win.winfo_reqwidth())
        h = max(48, win.winfo_reqheight())
        vx, vy, vw, vh = self._screen_bounds()
        if anchor_widget is not None:
            try:
                ax = anchor_widget.winfo_rootx()
                ay = anchor_widget.winfo_rooty()
                ah = anchor_widget.winfo_height()
                px = ax
                py = (ay - h - 6) if prefer_up else (ay + ah + 6)
            except Exception:
                px, py = int(x), int(y)
        else:
            px, py = int(x), int(y)
        px = max(vx + 6, min(px, vx + vw - w - 6))
        py = max(vy + 6, min(py, vy + vh - h - 6))
        win.geometry(self._geo(w, h, px, py))
        self._round_window(win)

        def _on_click_outside(event):
            try:
                rx, ry = event.x_root, event.y_root
                wx, wy = win.winfo_rootx(), win.winfo_rooty()
                ww, wh = win.winfo_width(), win.winfo_height()
                if not (wx <= rx <= wx + ww and wy <= ry <= wy + wh):
                    self._close_menu()
            except Exception:
                self._close_menu()

        win.bind("<Escape>", lambda e: self._close_menu())
        win.bind("<FocusOut>", lambda e: self._close_menu())
        win.bind("<Button-1>", _on_click_outside)
        win.deiconify()
        win.lift()
        self._menu_popup = win
        try:
            win.grab_set()
        except Exception:
            pass

    def _run_menu_action(self, fn) -> None:
        self._close_menu()
        try:
            fn()
        except Exception:
            pass

    def _close_menu(self) -> None:
        win = self._menu_popup
        self._menu_popup = None
        if not win:
            return
        try:
            win.grab_release()
        except Exception:
            pass
        try:
            win.destroy()
        except Exception:
            pass

    def _build_bubble(self) -> None:
        self.bubble = tk.Toplevel(self.root)
        self.bubble.title("KILO Bubble")
        self.bubble.overrideredirect(True)
        try:
            self.bubble.wm_attributes("-topmost", True)
        except Exception:
            pass
        self.bubble.configure(bg=BORDER)
        self.bubble_label = tk.Label(
            self.bubble,
            text="",
            bg="#101016",
            fg=FG,
            font=FONT,
            justify="left",
            wraplength=280,
            padx=14,
            pady=10,
        )
        self.bubble_label.pack(padx=1, pady=1)
        self.bubble_label.bind("<Button-1>", lambda e: self.show_chat())
        self.bubble.withdraw()

    def _build_chat(self) -> None:
        c = tk.Toplevel(self.root)
        self.chat = c
        c.title("KILO Sohbet")
        c.overrideredirect(True)
        try:
            c.wm_attributes("-topmost", True)
        except Exception:
            pass
        c.configure(bg="#2b2b38")
        c.withdraw()

        shell = tk.Frame(c, bg="#12121a")
        shell.pack(padx=1, pady=1, fill="both", expand=True)

        head = tk.Frame(shell, bg="#171722")
        head.pack(fill="x")
        tk.Label(head, text="●", bg="#171722", fg=ACCENT, font=("Segoe UI", 9)).pack(side="left", padx=(12, 0), pady=6)
        tk.Label(head, text="KILO", bg="#171722", fg=FG, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(5, 0), pady=6)
        self.chat_status = tk.Label(head, text="hazır", bg="#171722", fg=MUTED, font=("Segoe UI", 8))
        self.chat_status.pack(side="left", padx=(8, 6), pady=6)
        self.model_chip = tk.Label(
            head,
            text=self._model_short(),
            bg="#162d28",
            fg=ACCENT,
            font=("Consolas", 8, "bold"),
            cursor="hand2",
            padx=7,
            pady=2,
        )
        self.model_chip.pack(side="left", pady=5)
        self.model_chip.bind("<Enter>", lambda e: self.model_chip.configure(bg="#1f423a"))
        self.model_chip.bind("<Leave>", lambda e: self.model_chip.configure(bg="#162d28"))
        self.model_chip.bind("<Button-1>", lambda e: self.show_model_menu(self.model_chip))

        def _hdr_btn(parent, text, fg_col, hover_fg, cmd, font=("Segoe UI Emoji", 9), padx=7):
            lbl = tk.Label(parent, text=text, bg="#171722", fg=fg_col, font=font, cursor="hand2", padx=padx, pady=5)
            lbl.pack(side="right")
            lbl.bind("<Enter>", lambda _e: lbl.configure(bg="#20202e", fg=hover_fg))
            lbl.bind("<Leave>", lambda _e: lbl.configure(bg="#171722", fg=fg_col))
            lbl.bind("<Button-1>", lambda _e: cmd())
            return lbl

        close = _hdr_btn(head, "✕", MUTED, RED, self.hide_chat, font=("Segoe UI", 9, "bold"), padx=10)
        self.mic_btn = _hdr_btn(head, "🎙", MUTED, ACCENT, self.toggle_listen)
        self.speaker_btn = tk.Label(
            head,
            text="🔊" if not self.speaker.muted else "🔇",
            bg="#171722",
            fg=MUTED if self.speaker.muted else ACCENT,
            font=("Segoe UI Emoji", 9),
            cursor="hand2",
            padx=7,
            pady=5,
        )
        self.speaker_btn.pack(side="right")
        self.speaker_btn.bind("<Enter>", lambda _e: self.speaker_btn.configure(bg="#20202e"))
        self.speaker_btn.bind("<Leave>", lambda _e: self.speaker_btn.configure(bg="#171722"))
        self.speaker_btn.bind("<Button-1>", lambda e: self.toggle_mute())
        expand = _hdr_btn(head, "🎛", MUTED, BLUE, self.show_panel)
        self.copy_btn_chat = _hdr_btn(head, "📋", MUTED, ACCENT, self._copy_last_reply)
        self.stop_btn_chat = _hdr_btn(head, "■", "#5c5c6e", RED, self.stop_current, font=("Segoe UI", 8, "bold"))

        tk.Frame(shell, bg="#223e38", height=1).pack(fill="x")

        body = tk.Frame(shell, bg="#12121a")
        body.pack(fill="both", expand=True, padx=12, pady=(10, 6))
        self.chat_text = tk.Text(
            body,
            width=48,
            height=7,
            bg="#12121a",
            fg=FG,
            relief="flat",
            bd=0,
            highlightthickness=0,
            wrap="word",
            font=("Segoe UI", 9),
            padx=2,
            pady=2,
            cursor="arrow",
            state="disabled",
            spacing3=3,
        )
        self.chat_text.pack(fill="both", expand=True)
        self.chat_text.tag_configure("user", foreground=BLUE, spacing1=7)
        self.chat_text.tag_configure("kilo", foreground=ACCENT, spacing1=7)
        self.chat_text.tag_configure("agent", foreground=GREEN, spacing1=7)
        self.chat_text.tag_configure("err", foreground=RED, spacing1=7)
        self.chat_text.tag_configure("sys", foreground=AMBER, spacing1=7)
        self.chat_text.tag_configure("tool", foreground="#6b6b7c", font=("Consolas", 8), spacing1=2)
        self.chat_text.tag_configure("who", foreground="#6e6e82", font=("Segoe UI", 8, "bold"))

        tk.Frame(shell, bg="#20202b", height=1).pack(fill="x", padx=12, pady=(0, 8))

        foot = tk.Frame(shell, bg="#12121a")
        foot.pack(fill="x", padx=12, pady=(0, 4))
        wrap = tk.Frame(foot, bg="#2b2b38")
        wrap.pack(side="left", fill="x", expand=True)
        inner_wrap = tk.Frame(wrap, bg="#171722")
        inner_wrap.pack(fill="both", expand=True, padx=1, pady=1)
        self.chat_var = tk.StringVar()
        self.chat_entry = tk.Entry(
            inner_wrap,
            textvariable=self.chat_var,
            bg="#171722",
            fg=FG,
            insertbackground=ACCENT,
            relief="flat",
            bd=0,
            font=FONT,
        )
        self.chat_entry.pack(fill="x", expand=True, padx=10, pady=7)
        self.chat_entry.bind("<Return>", self._chat_send)
        self.chat_entry.bind("<Key>", lambda e: setattr(self, "_last_chat_input", time.time()))
        self.chat_entry.bind("<Escape>", lambda e: self.hide_chat())
        self.chat_entry.bind("<FocusIn>", lambda e: wrap.configure(bg=ACCENT))
        self.chat_entry.bind("<FocusOut>", lambda e: wrap.configure(bg="#2b2b38"))
        send = tk.Label(
            foot, text="↑", bg=ACCENT, fg="#04120f",
            font=("Segoe UI", 11, "bold"), cursor="hand2", padx=12, pady=6,
        )
        send.pack(side="left", padx=(8, 0))
        send.bind("<Enter>", lambda e: send.configure(bg="#63ffdc"))
        send.bind("<Leave>", lambda e: send.configure(bg=ACCENT))
        send.bind("<Button-1>", lambda e: self._chat_send())

        self.chat_hint = tk.Label(
            shell,
            text="Enter gönder  •  🎙 konuş  •  model chip'ine tıkla  •  Esc kapat",
            bg="#12121a",
            fg="#5e5e70",
            font=("Segoe UI", 7),
            anchor="w",
        )
        self.chat_hint.pack(fill="x", padx=13, pady=(3, 8))
        self._chat_head = head
        self._chat_body = body
        self._chat_foot = foot

        for widget in (shell, head, *head.winfo_children()):
            widget.bind("<ButtonPress-1>", self._chat_press, add="+")
            widget.bind("<B1-Motion>", self._chat_drag, add="+")
        c.bind("<Escape>", lambda e: self.hide_chat())
        self._round_window(c)

    def _build_ghost(self) -> None:
        self.ghost = tk.Toplevel(self.root)
        self.ghost.title("KILO Ghost")
        self.ghost.overrideredirect(True)
        try:
            self.ghost.wm_attributes("-topmost", True)
        except Exception:
            pass
        try:
            self.ghost.wm_attributes("-transparentcolor", TRANSPARENT)
        except Exception:
            pass
        self.ghost.configure(bg=TRANSPARENT)
        self.ghost.geometry("64x64+0+0")
        self.ghost_canvas = tk.Canvas(self.ghost, width=64, height=64, bg=TRANSPARENT, highlightthickness=0, bd=0)
        self.ghost_canvas.pack()
        photo = self._make_photo(sprites.render_ghost(ACCENT), scale=2)
        self._ghost_photo = photo
        self.ghost_canvas.create_image(4, 4, anchor="nw", image=photo)
        self.ghost.withdraw()
        self.ghost.update_idletasks()
        self._make_clickthrough(self.ghost)

    def _make_clickthrough(self, win: tk.Toplevel) -> None:
        try:
            hwnd = int(win.wm_frame(), 16)
        except Exception:
            hwnd = win.winfo_id()
        try:
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOOLWINDOW = 0x00000080
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(
                hwnd,
                GWL_EXSTYLE,
                ex | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
            )
        except Exception:
            pass

    # ------------------------------------------------------------ helpers
    def _geo(self, w: int, h: int, x: int, y: int) -> str:
        # Tk treats "-500" as an offset from the right edge; "+-500" is a negative absolute X,
        # which is what the second monitor needs.
        def fmt(value: int) -> str:
            value = int(value)
            return f"+{value}" if value >= 0 else f"+-{abs(value)}"

        return f"{int(w)}x{int(h)}{fmt(x)}{fmt(y)}"

    def _make_photo(self, grid, scale: int = SCALE) -> tk.PhotoImage:
        img = tk.PhotoImage(width=len(grid[0]), height=len(grid))
        rows = []
        for row in grid:
            rows.append("{" + " ".join(c if c else TRANSPARENT for c in row) + "}")
        img.put(" ".join(rows))
        return img.zoom(scale)

    def _cached_photo(self, eyes, mouth, antenna, legs="stand", arms="down", prop="none", blush=False) -> tk.PhotoImage:
        key = (eyes, mouth, antenna, legs, arms, prop, blush)
        photo = self._sprite_cache.get(key)
        if photo is None:
            photo = self._make_photo(
                sprites.render_mascot(eyes, mouth, antenna, legs=legs, arms=arms, prop=prop, blush=blush)
            )
            self._sprite_cache[key] = photo
        return photo

    def _screen_bounds(self) -> tuple[int, int, int, int]:
        now = time.time()
        if self._vbounds is None or now > self._vbounds_at:
            try:
                self._vbounds = pc.virtual_screen()
            except Exception:
                self._vbounds = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
            self._vbounds_at = now + 8.0
        return self._vbounds

    def _touch(self) -> None:
        self._last_touch = time.time()
        self._sleeping = False

    def _toggle_roam(self) -> None:
        self._roam_enabled = bool(self._roam_var.get())
        self.cfg["roam"] = self._roam_enabled
        try:
            config.update(roam=self._roam_enabled)
        except Exception:
            pass
        self._roam_target = None
        self._roam_pause_until = time.time() + (0.2 if self._roam_enabled else 1e9)
        try:
            self._roam_btn.config(text=self._roam_btn_text())
        except Exception:
            pass
        if not self._roam_enabled:
            self._walk_phase = 0.0

    def _roam_btn_text(self) -> str:
        return "Gezinme: açık" if self._roam_enabled else "Gezinme: kapalı"

    def _toggle_roam_from_panel(self) -> None:
        self._roam_var.set(not self._roam_enabled)
        self._toggle_roam()

    def _on_event(self, kind: str, meta: dict, data: dict) -> None:
        self.events.put((kind, meta, data))

    # ------------------------------------------------------------ mascot input
    def _on_press(self, event) -> None:
        self._touch()
        self._drag_origin = (event.x_root, event.y_root)
        self._win_origin = (self._mascot_x, self._mascot_y)
        self._dragged = False

    def _on_drag(self, event) -> None:
        dx = event.x_root - self._drag_origin[0]
        dy = event.y_root - self._drag_origin[1]
        if abs(dx) + abs(dy) > 4 and not self._dragged:
            self._dragged = True
            # Kullanıcı maskotu sürüklerken gösteri/meme/oyun onu geri çekmemeli.
            if self._show:
                self.end_show(silent=True)
            if self._meme:
                self.end_meme(silent=True)
            if self._play_until:
                self._play_until = 0.0
                self._play_target = None
            if self._teleport_phase:
                self._teleport_phase = 0
                self._teleport_stage = 0
            if self.cfg.get("tantrums", True):
                self._get_angry(silent=False)
        self._mascot_x = self._win_origin[0] + dx
        self._mascot_y = self._win_origin[1] + dy
        self._roam_target = None
        self._play_target = None
        self._sync_mascot()

    def _on_release(self, event) -> None:
        if self._dragged:
            self._roam_pause_until = time.time() + 12.0
            if self.cfg.get("tantrums", True):
                self._get_angry(silent=True)
        else:
            self.toggle_chat()
        self._dragged = False

    # ------------------------------------------------------------ moods
    def _get_angry(self, silent: bool = True) -> None:
        """Sürüklenmekten hoşlanmaz: kızar, titrer, bağırır."""
        now = time.time()
        self._angry_until = max(self._angry_until, now + 3.2)
        self._angry_kicks += 1
        self._puff_until = now + 2.4
        self._energy = max(6.0, self._energy - 4.0)
        self._roam_target = None
        self._play_target = None
        self._sleeping = False
        if not silent:
            return
        if self._angry_kicks <= 1:
            self.show_bubble("Hey! Beni öyle sürükleme!", 4000)
            self.speak("Hey, beni öyle sürükleme!")
        elif self._angry_kicks == 2:
            self.show_bubble("Bırak beni!", 3500)
            self.speak("Bırak beni!")
        else:
            self.show_bubble("Yeter! Kafam karıştı.", 3500)
            self.speak("Yeter artık.")

    def is_angry(self) -> bool:
        return time.time() < self._angry_until

    def _start_rest(self) -> None:
        """Yorulunca yere uzanır ve bir süre kıpırdamaz."""
        self._tired = True
        self._roam_target = None
        self._play_target = None
        self._roam_pause_until = time.time() + 1e9
        self._sleeping = False
        self._gesture_until = 0.0
        self._rest_until = time.time() + random.uniform(18.0, 34.0)
        self.store.bump("rests")
        self.show_bubble("Çok yoruldum… biraz uzanacağım.", 5000)

    def _wake_from_rest(self) -> None:
        self._tired = False
        self._energy = max(self._energy, 55.0)
        self._last_touch = time.time()
        self._roam_pause_until = time.time() + 1.2
        self.show_bubble("Tamam, dinlendim!", 3500)

    def handle_ipc(self, command: str) -> None:
        """Called when the desktop shortcut (or another instance) talks to this one."""
        cmd = str(command or "").strip().lower()
        self._touch()
        try:
            self.root.deiconify()
            self.root.lift()
        except Exception:
            pass
        if cmd in ("quit", "exit", "close"):
            # Uzaktan kapatma: yönetici olarak açılmış örnek UAC istemeden kapanabilsin.
            self.quit()
            return
        if cmd == "restart":
            self.restart_app()
            return
        if cmd == "toggle":
            self.toggle_chat()
        else:
            self.show_chat()
        try:
            self._force_foreground(self.chat if self.chat and self.chat.winfo_ismapped() else self.root)
        except Exception:
            pass

    def _on_ctrl_click(self, event) -> None:
        """Ctrl + tık = okşama: maskot sevinir, kalpler çıkar."""
        self.pet()
        return "break"

    def pet(self) -> None:
        now = time.time()
        self._pets += 1
        self.store.bump("pettings")
        self._heart_until = now + 1.8
        self._idle_emote_until = now + 2.6
        self._angry_until = 0.0
        self._energy = min(100.0, self._energy + 6.0)
        self._touch()
        if self._pets % 5 == 0:
            line = random.choice(("Mırıl mırıl…", "Bunu sevdim!", "Devam et!", "En sevdiğim şey bu."))
            self.show_bubble(line, 3500)
            self.speak(line)

    def _on_right_press(self, event) -> None:
        # Menü basma anında değil bırakma anında açılır; aksi halde Windows Tk
        # imlecin altındaki ilk girdiyi ("Ajanları durdur") tetikliyordu.
        self._touch()
        self._menu_origin = (event.x_root, event.y_root)

    def _on_right_release(self, event) -> None:
        x, y = self._menu_origin or (event.x_root, event.y_root)
        self._menu_origin = None
        self._open_menu(x, y)

    # ------------------------------------------------------------ animation
    def _state(self) -> str:
        if self._listening:
            return "listen"
        if self._transcribing:
            return "think"
        if self.manager.halted and time.time() < self._halt_until:
            return "stopped"
        running = [a for a in self.manager.agents.values() if a.running]
        if any(a.status == "acting" for a in running):
            return "act"
        if running:
            return "think"
        return "idle"

    def _anim_tick(self) -> None:
        try:
            now = time.time()
            # Aynı anda iki tik zinciri çalışırsa enerji/hareket iki kat hızlanır; tekilleştir.
            if now - self._last_anim < 0.03:
                self.root.after(45, self._anim_tick)
                return
            dt = min(0.3, max(0.0, now - self._last_anim))
            self._last_anim = now
            self._frame += 1
            self._cursor_tick += 1
            if self._cursor_tick % 5 == 0:
                try:
                    self._cursor = pc.get_cursor()
                except Exception:
                    pass

            state = self._state()
            if state != "idle":
                self._last_touch = now
                self._sleeping = False

            self._update_energy(dt, state, now)

            if state == "idle" and not self._tired and now - self._last_touch > 60 and self._roam_target is None:
                if not self._sleeping:
                    self._sleeping = True
                    self._sleep_until = now + random.uniform(10.0, 22.0)

            self._tick_reminders(now)
            self._watch_windows(now)
            self._watch_power(now)
            self._watch_breaks(now, state)
            self._maybe_peek(state, now)
            self._maybe_entertain(state, now)
            self._maybe_play(state, now)
            self._maybe_ask(state, now)
            self._maybe_perch(state, now)
            teleporting = self._maybe_teleport(state, now)

            if self._meme:
                moving = self._meme_step(dt, now)
            elif self._show:
                moving = self._show_step(dt, now)
            elif teleporting:
                moving = False
            elif self._play_target is not None:
                moving = self._play_walk(dt, state, now)
            elif self._tired:
                moving = False
            else:
                moving = self._roam_step(dt, state, now)
            self._render_frame(state, moving, now)
        except Exception:
            if os.environ.get("KILO_DEBUG"):
                try:
                    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "anim_err.log"), "a", encoding="utf-8") as fh:
                        import traceback as _tb
                        fh.write(time.strftime("%H:%M:%S ") + _tb.format_exc() + "\n")
                except Exception:
                    pass
        self.root.after(45, self._anim_tick)

    # ------------------------------------------------------------ energy & play
    def _update_energy(self, dt: float, state: str, now: float) -> None:
        if self._dragged:
            self._energy = max(0.0, self._energy - dt * 3.0)
        if self._tired:
            self._energy = min(100.0, self._energy + dt * 9.0)
            if now > self._rest_until or self._energy >= 92.0:
                self._wake_from_rest()
            return
        if self._state() == "idle" and self._roam_target is None and not self._sleeping:
            self._energy = min(100.0, self._energy + dt * 2.2)
        elif self._play_target is not None or self._roam_target is not None:
            drain = 1.6 if state in ("think", "act") else 1.1
            self._energy = max(0.0, self._energy - dt * drain)
            if self._energy < 18.0 and not self._tired and self.cfg.get("gets_tired", True):
                self._start_rest()

    def _maybe_play(self, state: str, now: float) -> None:
        if not self.cfg.get("plays_games", True):
            return
        if self._tired or self._dragged or self.is_angry() or state != "idle":
            return
        if self._show or self._meme or self._teleport_phase:
            return
        if now < self._play_until:
            return
        if self._play_target is not None:
            return
        if now < self._play_next_at:
            return
        self._play_next_at = now + random.uniform(120.0, 260.0)
        if self._energy < 45.0:
            return
        spots = self._window_spots()
        if not spots:
            return
        title, x, y = random.choice(spots)
        self._play_window = title
        self._play_target = (x, y)
        self._roam_target = None
        self._play_until = now + random.uniform(12.0, 20.0)
        self._play_prop = random.choice(("pad", "phone"))
        self.store.bump("games")
        self.show_bubble(f"'{title[:22]}' ile biraz oynayacağım.", 4000)
        self.speak("Biraz oyun oynayacağım.")

    def _window_spots(self) -> list[tuple[str, int, int]]:
        """Ekrandaki uygulama pencerelerinin yanına oturulacak noktalar."""
        try:
            data = pc.list_windows()["windows"]
        except Exception:
            return []
        ignore = ("Program Manager", "KILO", "Windows Input Experience", "Settings")
        spots: list[tuple[str, int, int]] = []
        for win in data:
            title = str(win.get("title") or "").strip()
            if not title or any(title.startswith(i) for i in ignore):
                continue
            x, y, w, h = win["rect"]
            if w < 240 or h < 160:
                continue
            if w >= pc.screen_info()["virtual_screen"]["width"] - 40:
                continue
            spot_x = x + w - 208 if x + w - 208 > x else x + 10
            spot_y = y + h - 214 if y + h - 214 > y else y + 10
            spots.append((title, spot_x, spot_y))
        return spots[:8]

    def _play_walk(self, dt: float, state: str, now: float) -> bool:
        tx, ty = self._play_target
        cx, cy = self._mascot_x + 95, self._mascot_y + 95
        dx, dy = tx - cx, ty - cy
        dist = math.hypot(dx, dy)
        if dist < 6:
            self._play_target = None
            self._roam_pause_until = now + 2.0
            self._celebrate()
            return False
        step = self._roam_speed * 1.5 * dt
        self._facing = 1 if dx > 0 else -1
        if step >= dist:
            self._mascot_x, self._mascot_y = self._clamp_to_screen(int(tx), int(ty))
        else:
            nx = int(round(cx + dx / dist * step - 95))
            ny = int(round(cy + dy / dist * step - 95))
            self._mascot_x, self._mascot_y = self._clamp_to_screen(nx, ny)
        self._walk_phase += dt * 9.0
        self._sync_mascot()
        return True

    # ------------------------------------------------------------ teleport & curiosity
    def _maybe_teleport(self, state: str, now: float) -> bool:
        """Bazen kısa bir ışınlanma: çözülür, başka bir noktada yeniden belirir."""
        if self._teleport_phase:
            return self._teleport_tick(now)
        if not self.cfg.get("teleports", True):
            return False
        if self._tired or self._dragged or self.is_angry() or state != "idle":
            return False
        if self._show or self._meme:
            return False
        if self._play_target is not None or now < self._roam_teleport_next:
            return False
        if self._energy < 35:
            return False
        spans = self._window_spots()
        if not spans:
            self._roam_teleport_next = now + 120.0
            return False
        title, wx, wy = random.choice(spans)
        self._teleport_from = (self._mascot_x, self._mascot_y)
        self._teleport_to = self._clamp_to_screen(wx, wy)
        self._teleport_phase = 1
        self._teleport_stage = 0
        self._teleport_until = now + 0.18
        self._roam_target = None
        self._play_target = None
        self._roam_teleport_next = now + random.uniform(180.0, 420.0)
        self._show_fx_burst()
        self.store.bump("teleports")
        return True

    def _teleport_tick(self, now: float) -> bool:
        if now < self._teleport_until:
            return False
        if self._teleport_phase == 1:
            self._teleport_stage += 1
            self._teleport_until = now + 0.13
            if self._teleport_stage >= 3:
                self._teleport_phase = 2
                self._teleport_stage = 0
                self._mascot_x, self._mascot_y = self._teleport_to
                self._sync_mascot()
                self._show_fx_burst()
                self._teleport_until = now + 0.05
            return True
        if self._teleport_phase == 2:
            self._teleport_stage += 1
            self._teleport_until = now + 0.11
            if self._teleport_stage >= 3:
                self._teleport_phase = 0
                self._teleport_stage = 0
                self._celebrate()
            return True
        self._teleport_phase = 0
        return False

    def _show_fx_burst(self) -> None:
        self._spark_until = time.time() + 0.9
        try:
            self.canvas.itemconfigure(self._fx_spark, state="normal", fill=BLUE)
        except Exception:
            pass

    def _maybe_ask(self, state: str, now: float) -> None:
        """Arada bir gelip 'ne yapıyorsun?' diye sorar."""
        if not self.cfg.get("asks_about_you", True):
            return
        if state != "idle" or self._tired or self._dragged or self._teleport_phase:
            return
        if self._show or self._meme:
            return
        if self.is_angry() or now < self._ask_next_at:
            return
        self._ask_next_at = now + random.uniform(420.0, 900.0)
        question = self._pick_question()
        self.show_bubble(question, 9000)
        self.speak(question)
        self._chat_append("kilo", question)
        self._idle_emote_until = now + 2.6

    # ------------------------------------------------------------ observations
    def _watch_windows(self, now: float) -> None:
        """Yeni bir pencere açılınca fark eder ve yorum yapar."""
        if not self.cfg.get("watches_windows", True):
            return
        if now < self._window_scan_at:
            return
        self._window_scan_at = now + 25.0
        try:
            windows = pc.list_windows()["windows"]
        except Exception:
            return
        titles = {
            str(w.get("title") or "").strip()
            for w in windows
            if str(w.get("title") or "").strip()
            and not str(w.get("title")).startswith("KILO")
            and w.get("rect", [0, 0, 0, 0])[2] > 300
        }
        if not self._known_windows:
            self._known_windows = titles
            return
        new = titles - self._known_windows
        gone = self._known_windows - titles
        self._known_windows = titles
        if gone and self._play_window and self._play_window not in titles:
            # Oynadığım pencere kapandıysa oyunu bitir.
            self._play_window = ""
            self._play_target = None
            self._play_until = 0.0
        if not new or self.is_angry() or self._tired or self._teleport_phase:
            return
        title = sorted(new)[0][:36]
        if title in ("Program Manager", "Windows Input Experience"):
            return
        if random.random() < 0.55:
            line = random.choice(
                (
                    f"'{title}' açıldı, bakıyorum.",
                    f"Yeni pencere: '{title}'.",
                    f"'{title}' ile ne yapacaksın?",
                )
            )
            self.show_bubble(line, 6000)
            self._notice_until = time.time() + 2.4

    def _maybe_peek(self, state: str, now: float) -> None:
        """Canı sıkılınca imlece doğru birkaç adım atıp bakar."""
        if not self.cfg.get("peeks_at_cursor", True):
            return
        if state != "idle" or self._tired or self._dragged or self._teleport_phase:
            return
        if self._show or self._meme:
            return
        if self._play_target or self._roam_target or self.is_angry():
            return
        if now < self._peek_until:
            return
        self._peek_until = now + random.uniform(90.0, 180.0)
        if random.random() > 0.45:
            return
        try:
            cx, cy = pc.get_cursor()
        except Exception:
            return
        mx, my = self._mascot_x + 95, self._mascot_y + 95
        if math.hypot(cx - mx, cy - my) > 700:
            return
        lean_x = mx + (60 if cx > mx else -60)
        lean_y = my + (24 if cy > my else -24)
        self._roam_target = self._clamp_to_screen(int(lean_x), int(lean_y))
        self._idle_emote_until = now + 1.8

    def _maybe_perch(self, state: str, now: float) -> bool:
        """Bazen aktif pencerenin başlık çubuğuna tüner."""
        if not self.cfg.get("perches", True):
            return False
        if now < self._perch_until or state != "idle":
            return False
        if self._tired or self._dragged or self._teleport_phase or self._play_target:
            return False
        if self._show or self._meme:
            return False
        if self.is_angry() or self._energy < 45:
            return False
        self._perch_until = now + random.uniform(240.0, 480.0)
        if random.random() > 0.4:
            return False
        try:
            win = pc.active_window()
            x, y, w, h = win["rect"]
        except Exception:
            return False
        if w < 380 or h < 220:
            return False
        if str(win.get("title", "")).startswith("KILO"):
            return False
        spot_x = x + w // 2
        spot_y = y + 6
        self._roam_target = self._clamp_to_screen(int(spot_x), int(spot_y))
        self.show_bubble("Başlık çubuğuna tünedim.", 4000)
        return True

    def _watch_power(self, now: float) -> None:
        """Pil azalınca haber verir, şarja takılınca rahatlar."""
        if not self.cfg.get("watches_battery", True):
            return
        if now < self._battery_scan_at:
            return
        self._battery_scan_at = now + 120.0
        try:
            info = pc.power_status()
        except Exception:
            return
        pct = info.get("battery", -1)
        if pct is None or pct < 0 or info.get("no_battery"):
            return
        if not info.get("ac") and pct <= 20 and not self._battery_warned:
            self._battery_warned = True
            msg = f"Pil %{pct}. Şarja takmazsan uyuyakalabilirim."
            self.show_bubble(msg, 9000)
            self.speak(msg)
            self._chat_append("sys", msg)
        elif info.get("ac") and pct >= 35 and self._battery_warned:
            self._battery_warned = False
            self.show_bubble("Şarja takıldı, rahatladım.", 5000)

    def _watch_breaks(self, now: float, state: str) -> None:
        """Uzun süre kesintisiz çalışınca mola önerir."""
        if not self.cfg.get("suggests_breaks", True):
            return
        running = any(a.running for a in self.manager.agents.values())
        if running:
            if not self._work_started:
                self._work_started = now
                self._break_offered = False
            elif not self._break_offered and now - self._work_started > 900:
                self._break_offered = True
                msg = "Uzun süredir çalışıyoruz. Bir yudum su iyi gelir."
                self.show_bubble(msg, 9000)
                self.speak(msg)
                self._chat_append("sys", msg)
        else:
            if self._break_offered and now - self._work_started > 3600:
                self._work_started = 0.0
                self._break_offered = False

    def say_battery(self) -> None:
        info = pc.power_status()
        if info.get("battery", -1) < 0 or info.get("no_battery"):
            line = "Bu makinede pil yok, prizdeyiz."
        elif info.get("ac"):
            line = f"Pil %{info['battery']}, şarjda."
        else:
            left = info.get("minutes_left")
            line = f"Pil %{info['battery']}" + (f", yaklaşık {left} dakika." if left else ".")
        self.show_bubble(line, 6000)
        self.speak(line)
        self._chat_append("sys", line)

    def _greeting_for_time(self) -> str:
        hour = time.localtime().tm_hour
        if hour < 6:
            return "Hâlâ ayaktasın, geç oldu."
        if hour < 12:
            return "Günaydın!"
        if hour < 18:
            return "İyi günler!"
        if hour < 22:
            return "İyi akşamlar!"
        return "İyi geceler, geç oldu."

    def _pick_question(self) -> str:
        try:
            win = pc.active_window().get("title", "")
        except Exception:
            win = ""
        win = (win or "").strip()
        if win and len(win) > 3:
            short = win[:34]
            options = [
                f"'{short}' ile ne yapıyorsun?",
                f"'{short}' açık, bir şeye mi bakıyorsun?",
                f"'{short}' tarafında takılıyorsun, yardım lazım mı?",
            ]
        else:
            options = [
                "Ne yapıyorsun?",
                "Bir şeye mi bakıyorsun?",
                "Sıkıldım… sen ne yapıyorsun?",
                "Bugün neyle uğraşıyoruz?",
            ]
        return random.choice(options)

    def ask_user(self) -> None:
        """Menüden elle soru sorma."""
        question = self._pick_question()
        self.show_bubble(question, 9000)
        self.speak(question)
        self._chat_append("kilo", question)

    def _force_teleport(self) -> None:
        spots = self._window_spots()
        if not spots:
            self.show_bubble("Işınlanacak yer bulamadım.", 3000)
            return
        title, x, y = random.choice(spots)
        self._teleport_from = (self._mascot_x, self._mascot_y)
        self._teleport_to = self._clamp_to_screen(x, y)
        self._teleport_phase = 1
        self._teleport_stage = 0
        self._teleport_until = time.time() + 0.15
        self._show_fx_burst()
        self.show_bubble("Işınlanıyorum!", 2500)

    # ------------------------------------------------------------ gösteriler
    def start_show(self, show: str | None = None) -> None:
        """Kostümlü gösteri: replik + özel hareket + efekt."""
        if self._show:
            self.end_show(silent=True)
        if self._meme:
            self.end_meme(silent=True)
        show = str(show or shows.pick_show(self._last_show)).lower()
        if show not in shows.LINES:
            show = "superman"
        duration, speed, lazer, kind = shows.move_for(show)
        self._last_show = show
        self._show = show
        self._show_kind = kind
        self._show_speed = speed
        self._show_until = time.time() + duration
        self._show_phase = 0
        self._tired = False
        self._angry_until = 0.0
        self._sleeping = False
        self._roam_target = None
        self._play_target = None
        self._teleport_phase = 0
        self._last_frame_key = None
        self._touch()
        line = shows.pick_line(show)
        self.show_bubble(line, 6000)
        self._chat_append("kilo", line)
        self.speak(line)
        if lazer:
            self._lazer_until = time.time() + min(3.2, duration * 0.55)
        try:
            self.store.bump("shows")
        except Exception:
            pass
        self._chat_append("sys", f"Gösteri: {shows.SHOW_NAMES.get(show, show)}")
        self._set_status(f"gösteri · {shows.SHOW_NAMES.get(show, show)}", ACCENT)

    def end_show(self, silent: bool = False) -> None:
        if not self._show:
            return
        self._show = ""
        self._show_until = 0.0
        self._lazer_until = 0.0
        self._show_kind = ""
        self._last_frame_key = None
        self._roam_pause_until = time.time() + 1.2
        if not silent:
            self._celebrate()
            self.show_bubble("Gösteri bitti. Yine çağırırsan gelirim.", 4000)
        self._show_next_at = time.time() + random.uniform(360.0, 720.0)

    def is_showing(self) -> bool:
        return bool(self._show) and time.time() < self._show_until

    # ------------------------------------------------------------ meme'ler
    def do_meme(self, name: str | None = None) -> None:
        """Rastgele (veya seçilen) internet meme'ini canlandırır."""
        if self._meme:
            self.end_meme(silent=True)
        if self._show:
            self.end_show(silent=True)
        key = str(name or memes.pick_meme(self._last_meme)).strip().lower()
        if key not in memes.MEMES:
            match = next((m for m in memes.MEME_ORDER if key and key in m), "")
            key = match or memes.pick_meme(self._last_meme)
        duration, speed, _lazer, kind = memes.move_for(key)
        self._last_meme = key
        self._meme = key
        self._meme_kind = kind
        self._meme_speed = speed
        self._meme_until = time.time() + duration
        self._meme_phase = 0
        self._tired = False
        self._angry_until = 0.0
        self._sleeping = False
        self._roam_target = None
        self._play_target = None
        self._teleport_phase = 0
        self._last_frame_key = None
        self._touch()

        line = memes.pick_line(key)
        self.show_bubble(f"{line}", 7000)
        self._chat_append("kilo", line)
        self.speak(line)
        try:
            self.store.bump("memes")
        except Exception:
            pass
        self._chat_append("sys", f"Meme: {memes.title(key)} — {memes.subtitle(key)}")
        self._set_status(f"meme · {memes.title(key)}", BLUE)

    def end_meme(self, silent: bool = False) -> None:
        if not self._meme:
            return
        self._meme = ""
        self._meme_until = 0.0
        self._meme_kind = ""
        self._last_frame_key = None
        self._roam_pause_until = time.time() + 1.0
        if not silent:
            self._celebrate()
            self.show_bubble("Meme bitti. Bir dahakine daha iyisini yaparım.", 4000)
        self._meme_next_at = time.time() + random.uniform(420.0, 840.0)

    def is_memeing(self) -> bool:
        return bool(self._meme) and time.time() < self._meme_until

    def _maybe_meme(self, state: str, now: float) -> None:
        """Geriye dönük uyumluluk: eğlence zamanlayıcısına devreder."""
        self._maybe_entertain(state, now)

    def _maybe_entertain(self, state: str, now: float) -> None:
        """Kendiliğinden eğlence: sırayla meme ve kostümlü gösteri yapar."""
        if not self.cfg.get("auto_entertain", True):
            return
        if self._meme or self._show or self._tired or self._dragged or self._teleport_phase:
            return
        if self.is_angry() or self._play_target is not None:
            return
        if state != "idle":
            return
        if now - self._last_chat_input < 8.0:
            return
        if now < self._entertain_next_at:
            return

        lo = float(self.cfg.get("entertain_min_seconds", 70) or 70)
        hi = float(self.cfg.get("entertain_max_seconds", 150) or 150)
        if hi < lo:
            lo, hi = hi, lo
        self._entertain_next_at = now + random.uniform(lo, hi)

        wants_meme = bool(self.cfg.get("memes_enabled", True))
        wants_show = bool(self.cfg.get("costume_shows", True))
        if not (wants_meme or wants_show):
            return
        if wants_meme and not wants_show:
            pick_meme = True
        elif wants_show and not wants_meme:
            pick_meme = False
        else:
            pick_meme = self._entertain_last != "meme"

        self._entertain_last = "meme" if pick_meme else "show"
        if pick_meme:
            self.do_meme()
        else:
            self.start_show()

    def _meme_step(self, dt: float, now: float) -> bool:
        """Meme'e özel hareket."""
        if not self.is_memeing():
            if self._meme:
                self.end_meme()
            return False
        kind = self._meme_kind
        speed = self._meme_speed
        self._meme_phase += dt * (10.0 if kind in ("fly", "dash", "dance") else 5.0)

        if kind in ("shake", "sway", "rise", "hop", "crouch"):
            return False

        cx, cy = self._mascot_x + 95, self._mascot_y + 95
        if self._roam_target is None or math.hypot(self._roam_target[0] - cx, self._roam_target[1] - cy) < 40:
            self._roam_target = self._pick_roam_target("idle")
        if not self._roam_target:
            return False
        tx, ty = self._roam_target
        dx, dy = tx - cx, ty - cy
        dist = math.hypot(dx, dy) or 1.0
        step = max(60.0, self._roam_speed * speed) * dt
        self._facing = 1 if dx > 0 else -1
        if step >= dist:
            self._mascot_x, self._mascot_y = self._clamp_to_screen(int(tx - 95), int(ty - 95))
            self._roam_target = None
        else:
            nx = int(round(cx + dx / dist * step - 95))
            ny = int(round(cy + dy / dist * step - 95))
            self._mascot_x, self._mascot_y = self._clamp_to_screen(nx, ny)
        self._walk_phase += dt * speed * 5.0
        self._sync_mascot()
        return True

    def _maybe_show(self, state: str, now: float) -> None:
        """Geriye dönük uyumluluk: eğlence zamanlayıcısına devreder."""
        self._maybe_entertain(state, now)

    def _show_step(self, dt: float, now: float) -> bool:
        """Gösteri hareketi: kostüme göre uçar, dalar, süzülür veya zıplar."""
        if not self.is_showing():
            if self._show:
                self.end_show()
            return False
        kind = getattr(self, "_show_kind", "fly")
        speed = float(getattr(self, "_show_speed", 2.0))
        self._show_phase += dt * (10.0 if kind in ("fly", "dash", "drift") else 5.0)

        cx, cy = self._mascot_x + 95, self._mascot_y + 95
        if self._roam_target is None or math.hypot(self._roam_target[0] - cx, self._roam_target[1] - cy) < 40:
            self._roam_target = self._pick_roam_target("idle")

        if kind in ("bounce", "stretch", "scan"):
            return False

        target = self._roam_target
        if not target:
            return False
        tx, ty = target
        dx, dy = tx - cx, ty - cy
        dist = math.hypot(dx, dy) or 1.0
        step = max(60.0, self._roam_speed * speed) * dt
        self._facing = 1 if dx > 0 else -1
        if step >= dist:
            self._mascot_x, self._mascot_y = self._clamp_to_screen(int(tx - 95), int(ty - 95))
            self._roam_target = None
        else:
            nx = int(round(cx + dx / dist * step - 95))
            ny = int(round(cy + dy / dist * step - 95))
            self._mascot_x, self._mascot_y = self._clamp_to_screen(nx, ny)
        self._walk_phase += dt * speed * 5.0
        self._sync_mascot()
        return True

    def _force_play(self) -> None:
        spots = self._window_spots()
        if not spots:
            self.show_bubble("Oynayacak bir pencere bulamadım.", 4000)
            return
        title, x, y = random.choice(spots)
        self._tired = False
        self._angry_until = 0.0
        self._play_window = title
        self._play_target = (x, y)
        self._play_until = time.time() + random.uniform(10.0, 16.0)
        self._roam_target = None
        self.show_bubble(f"'{title[:22]}' ile oynuyorum!", 4000)

    def _force_rest(self) -> None:
        self._energy = min(self._energy, 15.0)
        self._start_rest()

    def is_playing(self) -> bool:
        return time.time() < self._play_until and self._tired is False

    # ------------------------------------------------------------ roaming
    def _user_busy(self) -> bool:
        """True only while the user is really using the chat: typing recently, or the chat is the
        foreground window with the cursor over it. A cursor merely resting on a docked chat window
        must not freeze the mascot forever."""
        try:
            if time.time() - self._last_chat_input < 3.0:
                return True
            if not (self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped()):
                return False
            hwnd = int(self.chat.wm_frame(), 16)
            if user32.GetForegroundWindow() != hwnd:
                return False
            pt = wintypes.POINT()
            user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
            user32.WindowFromPoint.restype = wintypes.HWND
            user32.WindowFromPoint.argtypes = [wintypes.POINT]
            user32.GetAncestor.restype = wintypes.HWND
            user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
            if user32.GetCursorPos(ctypes.byref(pt)):
                under = user32.WindowFromPoint(pt)
                if under and user32.GetAncestor(under, 2) == hwnd:
                    return True
        except Exception:
            pass
        return False

    def _roam_step(self, dt: float, state: str, now: float) -> bool:
        if self._user_busy():
            if not self._busy_since:
                self._busy_since = now
            if now - self._busy_since > 25.0:
                self._busy_since = 0.0
                self._roam_pause_until = now
            else:
                self._roam_target = None
                self._roam_pause_until = max(self._roam_pause_until, now + 0.6)
                return False
        else:
            self._busy_since = 0.0
        if self._sleeping:
            if now > self._sleep_until:
                self._sleeping = False
                self._last_touch = now
                self._roam_pause_until = now + 1.2
            else:
                return False
        if not self._roam_enabled or self._dragged:
            return False
        if self._roam_target is None:
            if now < self._roam_pause_until:
                return False
            target = self._pick_roam_target(state)
            if target is None:
                self._roam_pause_until = now + 1.5
                return False
            self._roam_target = target
            self._roam_last_dist = 1e9
            self._roam_stall = 0.0

        tx, ty = self._roam_target
        if not hasattr(self, "_pos_x") or abs(self._pos_x - self._mascot_x) > 3 or abs(self._pos_y - self._mascot_y) > 3:
            self._pos_x = float(self._mascot_x)
            self._pos_y = float(self._mascot_y)

        cx, cy = self._pos_x + 95.0, self._pos_y + 95.0
        dx, dy = tx - cx, ty - cy
        dist = math.hypot(dx, dy)
        if dist < 4:
            self._arrive(now)
            return False

        speed = self._roam_speed * (1.45 if state in ("think", "act") else 1.0)
        step = speed * dt
        if step >= dist:
            self._mascot_x, self._mascot_y = self._clamp_to_screen(int(round(tx - 95)), int(round(ty - 95)))
            self._pos_x, self._pos_y = float(self._mascot_x), float(self._mascot_y)
            self._arrive(now)
            self._sync_mascot()
            return False

        self._facing = 1 if dx > 0 else -1
        self._pos_x += (dx / dist) * step
        self._pos_y += (dy / dist) * step
        nx, ny = self._clamp_to_screen(int(round(self._pos_x)), int(round(self._pos_y)))
        if nx == self._mascot_x and ny == self._mascot_y:
            self._roam_stall += dt
            if self._roam_stall > 0.6:
                self._roam_target = None
                self._roam_stall = 0.0
                self._roam_last_dist = 1e9
                self._roam_pause_until = now + 0.3
                return False
        else:
            self._roam_stall = 0.0
            self._roam_last_dist = dist
        self._mascot_x, self._mascot_y = nx, ny
        self._walk_phase += dt * (7.5 if state in ("think", "act") else 5.2)
        self._sync_mascot()
        return True

    def _clamp_to_screen(self, x: int, y: int) -> tuple[int, int]:
        """Keeps the mascot inside the monitors; X spans the whole virtual desktop so it can
        walk from one screen to the other, Y follows the monitor it is standing on."""
        try:
            vx, vy, vw, vh = pc.virtual_screen()
        except Exception:
            vx, vy, vw, vh = 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x = max(vx + 4, min(x, vx + vw - 194))
        area = None
        try:
            area = pc.monitor_at(x + 95, y + 95)
        except Exception:
            area = None
        if area:
            top, bottom = area[1], area[3]
        else:
            top, bottom = vy, vy + vh
        y = max(top + 4, min(y, bottom - 194))
        return int(x), int(y)

    def _arrive(self, now: float) -> None:
        state = self._state()
        self._roam_target = None
        self._walk_phase = 0.0
        if state in ("think", "act"):
            self._roam_pause_until = now + random.uniform(0.6, 1.8)
        else:
            self._roam_pause_until = now + random.uniform(1.6, 4.8)
            roll = random.random()
            if roll < 0.3:
                self._idle_emote_until = now + 1.6
            elif roll < 0.55:
                self._gesture = "wave" if random.random() < 0.5 else "stretch"
                self._gesture_until = now + random.uniform(1.1, 1.9)

    def _pick_roam_target(self, state: str) -> tuple[int, int] | None:
        cx, cy = self._mascot_x + 95, self._mascot_y + 95
        try:
            mons = pc.monitors()
        except Exception:
            mons = []

        ghost = pc.Guard.ghost_target
        if state in ("think", "act") and ghost and mons:
            gx, gy = ghost
            area = None
            try:
                area = pc.monitor_at(gx, gy)
            except Exception:
                area = None
            left, top, right, bottom = area or (mons[0]["work"][0], mons[0]["work"][1], mons[0]["work"][2], mons[0]["work"][3])
            ox = 165 if cx <= gx else -165
            oy = 130 if cy <= gy else -130
            return (
                int(max(left + 99, min(gx + ox, right - 99))),
                int(max(top + 99, min(gy + oy, bottom - 103))),
            )

        if not mons:
            vx, vy, vw, vh = pc.virtual_screen()
            mons = [{"work": [vx, vy, vx + vw, vy + vh]}]

        cur = None
        try:
            cur_area = pc.monitor_at(cx, cy)
            if cur_area:
                cur = next((m for m in mons if m["work"] == list(cur_area)), None)
        except Exception:
            cur = None

        others = [m for m in mons if m is not cur]
        if others and random.random() < 0.45:
            mon = random.choice(others)
        else:
            mon = cur or random.choice(mons)

        left, top, right, bottom = mon["work"]
        minx, maxx = left + 99, right - 99
        miny, maxy = top + 99, bottom - 103
        if maxx <= minx or maxy <= miny:
            return None

        avoid = self._chat_rect()
        nearby = mon is cur and state not in ("think", "act") and random.random() < 0.6
        tx = ty = 0.0
        for _ in range(10):
            if nearby:
                tx = max(minx, min(maxx, cx + random.uniform(-360, 360)))
                ty = max(miny, min(maxy, cy + random.uniform(-240, 240)))
            else:
                tx = random.uniform(minx, maxx)
                ty = random.uniform(miny, maxy)
            if math.hypot(tx - cx, ty - cy) <= 140:
                continue
            if avoid and avoid[0] - 20 < tx < avoid[2] + 20 and avoid[1] - 20 < ty < avoid[3] + 20:
                continue
            break
        return (int(max(minx, min(tx, maxx))), int(max(miny, min(ty, maxy))))

    def _chat_rect(self):
        try:
            if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
                return (
                    self.chat.winfo_x(),
                    self.chat.winfo_y(),
                    self.chat.winfo_x() + self.chat.winfo_width(),
                    self.chat.winfo_y() + self.chat.winfo_height(),
                )
        except Exception:
            pass
        return None

    def _sync_mascot(self) -> None:
        self._follow_tick += 1
        try:
            self.root.geometry(self._geo(190, 190, self._mascot_x, self._mascot_y))
        except Exception:
            return
        if self._follow_tick % 3:
            return
        try:
            if self.bubble.winfo_ismapped():
                self._position_bubble(measure=False)
        except Exception:
            pass
        try:
            if (
                self.chat
                and self.chat.winfo_exists()
                and self.chat.winfo_ismapped()
                and self._chat_docked
            ):
                self._position_chat(measure=False)
        except Exception:
            pass

    def _cached_teleport(self, stage: int):
        key = ("teleport", stage)
        photo = self._sprite_cache.get(key)
        if photo is None:
            photo = self._make_photo(sprites.render_dissolve(stage, antenna=BLUE))
            self._sprite_cache[key] = photo
        return photo

    def _cached_lying(self, breathing: int, sweat: bool):
        key = ("lying", breathing, sweat)
        photo = self._sprite_cache.get(key)
        if photo is None:
            photo = self._make_photo(sprites.render_lying(breathing=breathing, sweat=sweat))
            self._sprite_cache[key] = photo
        return photo

    def _render_frame(self, state: str, moving: bool, now: float) -> None:
        eyes = "open"
        mouth = "smile"
        antenna = ACCENT
        legs = "stand"
        arms = "down"
        jump = 0
        sleeping = self._sleeping
        speaking = self.speaker.speaking or self.speaker.level > 0.02
        angry = self.is_angry()
        playing = self.is_playing() and not self._tired and not angry
        if self.is_memeing():
            self._render_meme_frame(now, moving)
            return
        showing = self.is_showing()

        if showing:
            self._render_show_frame(now, moving)
            return
        prop = "none"

        if self._teleport_phase:
            stage = self._teleport_stage if self._teleport_phase == 1 else 3 - self._teleport_stage
            stage = max(0, min(3, stage))
            key = ("teleport", stage)
            if key != self._last_frame_key:
                self._last_frame_key = key
                photo = self._cached_teleport(stage)
                self._sprite_photo = photo
                self.canvas.itemconfigure(self.sprite_id, image=photo)
                self.canvas.coords(self.sprite_id, SPRITE_X, SPRITE_Y)
            if self._frame % 2 == 0:
                self._update_fx("teleport", False, now, 0)
            return

        if self._tired:
            breathing = 1 if (self._frame // 18) % 2 == 0 else 0
            sweat = bool(self._energy < 40)
            key = ("lying", breathing, sweat)
            if key != self._last_frame_key:
                self._last_frame_key = key
                photo = self._cached_lying(breathing, sweat=sweat)
                self._sprite_photo = photo
                self.canvas.itemconfigure(self.sprite_id, image=photo)
                self.canvas.coords(self.sprite_id, SPRITE_X, SPRITE_Y + 2)
            if self._frame % 4 == 0:
                self._update_fx("tired", True, now, 0)
            return

        if speaking:
            self._mouth_open += ((self.speaker.level * 1.6) - self._mouth_open) * 0.5
            self._mouth_open = max(0.0, min(1.0, self._mouth_open))
        else:
            self._mouth_open *= 0.55
            if self._mouth_open < 0.03:
                self._mouth_open = 0.0

        if angry:
            eyes, mouth, antenna = "angry", "grit", RED
            arms = "up" if (self._frame // 2) % 2 == 0 else "down"
            legs = "tuck"
            jump = -2 if (self._frame // 2) % 2 == 0 else 0
            self._shake = 2 if (self._frame // 2) % 2 == 0 else -2
        elif playing:
            eyes = "happy" if (self._frame // 8) % 3 else "right"
            mouth = "big" if (self._frame // 3) % 2 == 0 else "grin"
            antenna = BLUE
            arms = "type_a" if (self._frame // 2) % 2 == 0 else "type_b"
            jump = -3 if (self._frame // 3) % 2 == 0 else 0
            legs = "walk_a" if (self._frame // 4) % 2 == 0 else "stand"
            prop = getattr(self, "_play_prop", "pad")
        elif sleeping:
            eyes, mouth, antenna = "closed", "flat", "#4a4a5e"
        elif state == "listen":
            eyes, mouth = "up", "o"
            pulse = (self._frame // 3) % 2 == 0
            antenna = GREEN if pulse else ACCENT
            arms = "up" if pulse else "down"
            jump = -1 if pulse else 0
        elif state == "stopped":
            eyes, mouth, antenna = "dead", "flat", RED
        elif moving:
            eyes = "right" if self._facing > 0 else "left"
            antenna = {"think": AMBER, "act": GREEN}.get(state, ACCENT)
            mouth = "open" if state in ("act", "think") else "smile"
            phase = int(self._walk_phase * 2) % 4
            legs = ("walk_a", "walk_b", "walk_c", "walk_d")[phase]
            arms = ("swing_a", "swing_b", "swing_c", "swing_d")[phase]
            jump = -2 if phase in (0, 2) else 0
        elif state == "act":
            eyes, mouth, antenna = "down", "open", GREEN
            phase = (self._frame // 3) % 2
            arms = "type_a" if phase == 0 else "type_b"
            jump = -1 if phase == 0 else 0
        elif state == "think":
            eyes, mouth = "up", "flat"
            antenna = AMBER if (self._frame // 4) % 2 == 0 else "#ffd480"
            jump = -2 if (self._frame // 6) % 2 == 0 else 0
        elif now < self._gesture_until:
            if self._gesture == "wave":
                arms = "wave" if (self._frame // 4) % 2 == 0 else "wave2"
                eyes, mouth = "happy", "grin"
                jump = -2 if (self._frame // 4) % 2 == 0 else 0
            else:
                eyes, mouth, arms = "happy", "big", "up"
                legs = "tuck"
                jump = -3 if (self._frame // 5) % 2 == 0 else -1
        else:
            # Boşta rastgele kişilik ve canlı mikro-animasyonlar
            jump = int(round(math.sin(now * 2.6)))

            if now >= getattr(self, "_idle_mood_next", 0.0):
                moods = (
                    "calm", "calm",
                    "look", "look",
                    "groove", "stretch", "yawn", "curious", "wave", "phone", "wink", "hop",
                )
                choice = random.choice(moods)
                if choice == getattr(self, "_idle_mood", "calm") and len(moods) > 1:
                    choice = random.choice(moods)
                self._idle_mood = choice
                dur = random.uniform(2.0, 4.2) if choice != "calm" else random.uniform(2.5, 5.0)
                self._idle_mood_until = now + dur
                self._idle_mood_next = now + dur + random.uniform(1.0, 3.5)
                if choice == "look":
                    self._idle_look_dir = random.choice(("left", "right", "up", "down"))
                elif choice == "hop":
                    self._hop_start = now
                    self._hop_until = now + 0.5

            mood = self._idle_mood if now < self._idle_mood_until else "calm"
            if mood == "groove":
                ph = (self._frame // 5) % 4
                eyes = "happy"
                mouth = "grin" if ph % 2 == 0 else "smile"
                legs = ("walk_a", "walk_b", "walk_c", "walk_d")[ph]
                arms = ("swing_a", "swing_b", "swing_c", "swing_d")[ph]
                antenna = BLUE if ph % 2 == 0 else ACCENT
                jump = -2 if ph in (0, 2) else 0
            elif mood == "stretch":
                eyes, mouth = "closed", "o"
                arms = "up"
                legs = "stand"
                antenna = GREEN
                jump = -2
            elif mood == "yawn":
                eyes = "tired"
                mouth = "wide" if (self._frame // 10) % 2 == 0 else "o"
                arms = "down"
                antenna = MUTED
                jump = 1
            elif mood == "curious":
                eyes = "up" if (self._frame // 16) % 2 == 0 else "right"
                mouth = "o"
                arms = "type_a" if (self._frame // 10) % 2 == 0 else "down"
                antenna = AMBER
            elif mood == "wave":
                eyes, mouth = "happy", "grin"
                arms = "wave" if (self._frame // 4) % 2 == 0 else "wave2"
                jump = -2 if (self._frame // 4) % 2 == 0 else 0
            elif mood == "phone":
                eyes = "down"
                mouth = "smile" if (self._frame // 14) % 2 == 0 else "flat"
                prop = "phone"
                antenna = BLUE
            elif mood == "wink":
                eyes = "half" if (self._frame // 8) % 2 == 0 else "happy"
                mouth = "grin"
                antenna = "#ff7a9e"
            elif mood == "look":
                eyes = self._idle_look_dir
                mouth = "flat"
            else:
                if now < self._blink_until:
                    rem = self._blink_until - now
                    eyes = "half" if (rem > 0.11 or rem < 0.04) else "blink"
                elif now < self._heart_until:
                    eyes, mouth = "happy", "big"
                elif now < self._notice_until:
                    eyes = "right"
                elif now < self._idle_emote_until:
                    eyes = "happy"
                else:
                    dxc = self._cursor[0] - (self._mascot_x + 95)
                    if dxc > 120:
                        eyes = "right"
                    elif dxc < -120:
                        eyes = "left"

            if now > self._blink_until and random.random() < 0.022:
                self._blink_until = now + 0.16
            if self._hop_start <= now < self._hop_until:
                legs = "tuck"
                arms = "up"
                mouth = "big"

        if self._hop_start <= now < self._hop_until:
            t = 1.0 - (self._hop_until - now) / 0.5
            jump -= int(math.sin(t * math.pi) * 10)

        if self._mouth_open > 0.05 and not sleeping and state != "stopped":
            if self._mouth_open > 0.7:
                mouth = "big"
            elif self._mouth_open > 0.45:
                mouth = "wide"
            elif self._mouth_open > 0.22:
                mouth = "mid"
            else:
                mouth = "o"
            if state in ("idle", "listen") and self._mouth_open > 0.15:
                eyes = "happy"
            if antenna in (ACCENT, GREEN):
                antenna = BLUE
            jump += -1 if (self._frame // 2) % 2 == 0 and self._mouth_open > 0.45 else 0

        if not angry:
            self._shake = 0
        blush = bool(now < self._heart_until or eyes == "happy")
        key = (eyes, mouth, antenna, legs, arms, jump, self._shake, prop, blush)
        if key != self._last_frame_key:
            self._last_frame_key = key
            photo = self._cached_photo(eyes, mouth, antenna, legs, arms, prop, blush=blush)
            self._sprite_photo = photo
            self.canvas.itemconfigure(self.sprite_id, image=photo)
            self.canvas.coords(self.sprite_id, SPRITE_X + self._shake, SPRITE_Y + jump)
        if self._frame % 2 == 0 or sleeping or state in ("think", "act"):
            self._update_fx(state, sleeping, now, jump)

    def _cached_meme(self, meme: str, phase: int, eyes: str, mouth: str, arms: str, legs: str,
                     antenna: str = ACCENT):
        key = ("meme", meme, phase, eyes, mouth, arms, legs, antenna)
        photo = self._sprite_cache.get(key)
        if photo is None:
            photo = self._make_photo(
                sprites.render_meme(
                    meme, phase=phase, eyes=eyes, mouth=mouth, arms=arms, legs=legs, antenna=antenna
                )
            )
            self._sprite_cache[key] = photo
        return photo

    def _render_meme_frame(self, now: float, moving: bool) -> None:
        """Meme karesi: meme'e özel ifade ve mikro-hareket."""
        meme = self._meme
        kind = self._meme_kind
        phase = int(self._meme_phase) % 4
        eyes, mouth, arms, legs = "open", "smile", "down", "stand"
        jump = 0
        shake = 0

        if meme == "fine":
            eyes, mouth = "happy", "smile"
            jump = -1 if phase % 2 else 0
        elif meme == "stonks":
            eyes, mouth = "happy", "grin"
            jump = -2 if phase % 2 else 0
        elif meme == "doge":
            eyes, mouth = "happy", "big"
            jump = -5 if phase % 2 else 0
            legs = "tuck"
        elif meme == "nyan":
            eyes, mouth = "happy", "grin"
            jump = -4
            legs = "tuck"
            arms = "up"
        elif meme == "drake":
            eyes, mouth = "half", "flat"
            arms = "up" if phase < 2 else "down"
        elif meme == "troll":
            eyes, mouth = "happy", "grin"
            jump = -3 if phase % 2 else 0
        elif meme == "rage":
            eyes, mouth = "angry", "grit"
            shake = 2 if phase % 2 else -2
        elif meme == "coffin":
            eyes, mouth = "happy", "smile"
            legs = "walk_a" if phase % 2 else "walk_b"
            jump = -2 if phase % 2 else 0
        elif meme == "chad":
            eyes, mouth = "open", "flat"
            jump = -1
        elif meme == "cheems":
            eyes, mouth = "tired", "frown"
            legs = "tuck"
            jump = 2

        if kind in ("fly", "dash", "dance") and moving:
            eyes = "right" if self._facing > 0 else "left"
            legs = "walk_a" if phase % 2 else "walk_b"
            arms = "swing_a" if phase % 2 else "swing_b"

        antenna = BLUE if meme in ("nyan", "doge", "stonks") else ACCENT
        key = ("meme", meme, phase, eyes, mouth, arms, legs, jump, shake, antenna)
        if key != self._last_frame_key:
            self._last_frame_key = key
            photo = self._cached_meme(meme, phase, eyes, mouth, arms, legs, antenna)
            self._sprite_photo = photo
            self.canvas.itemconfigure(self.sprite_id, image=photo)
            self.canvas.coords(self.sprite_id, SPRITE_X + shake, SPRITE_Y + jump)
        self._update_fx("meme", False, now, jump)
        self._update_meme_fx(now, jump)

    def _update_meme_fx(self, now: float, jump: int) -> None:
        sx, sy = SPRITE_X, SPRITE_Y + jump
        meme = self._meme

        # nyan: gökkuşağı izi
        if meme == "nyan":
            for i, color in enumerate(("#ff5f6d", "#ffb545", "#ffe066", "#4ade80", "#4bcffa")):
                item = self._fx_dust[i]
                y = sy + 74 + i * 7
                self.canvas.coords(item, sx - 6, y)
                self.canvas.itemconfigure(item, state="normal", fill=color)
            return

        # fine: alevler (mevcut karelerde çiziliyor) + duman noktaları
        if meme == "fine":
            for i, item in enumerate(self._fx_dust):
                if i < 2:
                    lift = int((now * 18 + i * 20) % 40)
                    self.canvas.coords(item, sx + 14 + i * 8, sy + 100 - lift)
                    self.canvas.itemconfigure(item, state="normal", fill="#ff9f43")
                else:
                    self.canvas.itemconfigure(item, state="hidden")
            return

        # doge/stonks: parıltılar
        if meme in ("doge", "stonks", "chad"):
            for i, item in enumerate(self._fx_game):
                if i < 3:
                    bx = sx + 8 + (i * 31) % 104
                    by = sy + 4 + ((self._frame * 2 + i * 11) % 60)
                    self.canvas.coords(item, bx, by)
                    self.canvas.itemconfigure(item, state="normal", fill="#ffd34d" if meme != "stonks" else "#3ddc84")
                else:
                    self.canvas.itemconfigure(item, state="hidden")
            return

        for item in self._fx_dust:
            self.canvas.itemconfigure(item, state="hidden")
        for item in self._fx_game:
            self.canvas.itemconfigure(item, state="hidden")

    def _cached_show(self, show: str, phase: int, eyes: str, mouth: str, arms: str, legs: str):
        key = ("show", show, phase, eyes, mouth, arms, legs)
        photo = self._sprite_cache.get(key)
        if photo is None:
            photo = self._make_photo(
                sprites.render_show(show, phase=phase, eyes=eyes, mouth=mouth, arms=arms, legs=legs)
            )
            self._sprite_cache[key] = photo
        return photo

    def _render_show_frame(self, now: float, moving: bool) -> None:
        """Kostümlü kare: uçuş pozu, lazer gözler, ritim zıplaması."""
        show = self._show
        kind = getattr(self, "_show_kind", "fly")
        phase = int(self._show_phase) % 4
        eyes = "happy" if kind in ("fly", "bounce") else "open"
        mouth = "big"
        arms = "up" if kind in ("fly", "dash") else "wave" if kind == "bounce" else "type_a"
        legs = "tuck" if kind in ("fly", "dash") else "stand"
        jump = 0

        if kind in ("fly", "dash", "drift"):
            jump = -4 - (phase % 2) * 2
            arms = "up"
            legs = "tuck"
        elif kind == "float":
            jump = -2 + int(math.sin(now * 2.0) * 2)
            arms = "wave"
            legs = "tuck"
        elif kind == "bounce":
            jump = -6 if phase % 2 == 0 else 0
            eyes = "happy"
        elif kind == "stretch":
            jump = -3 if phase % 2 == 0 else 0
            legs = "tuck"
        elif kind == "scan":
            eyes = "right" if (self._frame // 6) % 2 else "left"
            arms = "type_a" if phase % 2 == 0 else "type_b"
            jump = -1

        if self._lazer_until > now:
            eyes = "dead"  # kırmızı X gözler lazer anında

        photo = self._cached_show(show, phase, eyes, mouth, arms, legs)
        self._sprite_photo = photo
        self.canvas.itemconfigure(self.sprite_id, image=photo)
        self.canvas.coords(self.sprite_id, SPRITE_X, SPRITE_Y + jump)
        self._update_fx("show", False, now, jump)
        self._update_show_fx(now, jump)

    def _update_show_fx(self, now: float, jump: int) -> None:
        sx, sy = SPRITE_X, SPRITE_Y + jump
        laser_on = self._lazer_until > now
        for i, item in enumerate(self._fx_lazers):
            if laser_on:
                # Her gözden dışa ve aşağı doğru (ısı görüşü) iki ayrı ışın
                side = -1 if i == 0 else 1
                eye_x = sx + (62 if i == 0 else 90)
                eye_y = sy + 60
                length = 34 + int(abs(math.sin(now * 11.0 + i * 1.7)) * 22)
                end_x = eye_x + side * length
                end_y = eye_y + int(length * 0.55)
                self.canvas.coords(item, eye_x, eye_y, end_x, end_y)
                self.canvas.itemconfigure(item, state="normal", fill="#ff3b5c" if i % 2 == 0 else "#ffd34d")
            else:
                self.canvas.itemconfigure(item, state="hidden")

        spinning = getattr(self, "_show_kind", "") in ("dash", "drift")
        for i, item in enumerate(self._fx_shuriken):
            if spinning:
                ang = now * 7.0 + i * 2.0
                bx = sx - 10 - int(abs(math.sin(ang)) * 50)
                by = sy + 48 + int(math.cos(ang) * 16) + i * 14
                self.canvas.coords(item, bx, by)
                self.canvas.itemconfigure(item, state="normal")
            else:
                self.canvas.itemconfigure(item, state="hidden")

    def _update_fx(self, state: str, sleeping: bool, now: float, jump: int) -> None:
        sx, sy = SPRITE_X, SPRITE_Y + jump

        z_colors = ("#8b8b99", "#6f6f80", "#52525f")
        for i, item in enumerate(self._fx_zzz):
            if sleeping:
                bob = int(math.sin(now * 2.4 + i * 0.9) * 3)
                self.canvas.coords(item, sx + 104 + i * 11, sy + 16 - i * 13 + bob)
                self.canvas.itemconfigure(
                    item, state="normal", fill=z_colors[i], font=("Consolas", 8 + i, "bold")
                )
            else:
                self.canvas.itemconfigure(item, state="hidden")

        show_think = state == "think" and not sleeping
        for i, item in enumerate(self._fx_dots):
            if show_think:
                on = (self._frame // 6) % 3 >= i
                self.canvas.coords(item, sx + 113 + i * 6, sy + 34 - i * 3)
                self.canvas.itemconfigure(item, state="normal" if on else "hidden")
            else:
                self.canvas.itemconfigure(item, state="hidden")

        listening = self._state() == "listen"
        for i, item in enumerate(self._fx_wave):
            if listening:
                amp = 4 + int(abs(math.sin(now * 7.0 + i * 0.85)) * 13)
                bx = sx + 46 + i * 8
                by = sy + 128
                self.canvas.coords(item, bx, by - amp // 2, bx, by + amp // 2)
                self.canvas.itemconfigure(item, state="normal", fill=GREEN if i % 2 == 0 else ACCENT)
            elif self.canvas.itemcget(item, "state") != "hidden":
                self.canvas.itemconfigure(item, state="hidden")

        if now < self._heart_until:
            for i, item in enumerate(self._fx_hearts):
                lift = int(((now * 34) + i * 17) % 46)
                bx = sx + 26 + (i * 23) % 88
                by = sy + 96 - lift
                self.canvas.coords(item, bx, by)
                self.canvas.itemconfigure(item, state="normal", fill=RED if i % 2 == 0 else "#ff8fa3")
        else:
            for item in self._fx_hearts:
                self.canvas.itemconfigure(item, state="hidden")

        if self.is_angry():
            for i, item in enumerate(self._fx_steam):
                side = -1 if i % 2 == 0 else 1
                bx = sx + 95 + side * (34 + i * 6)
                by = sy + 22 - ((self._frame * 2 + i * 9) % 34)
                self.canvas.coords(item, bx, by)
                self.canvas.itemconfigure(item, state="normal", fill=RED)
        else:
            for item in self._fx_steam:
                self.canvas.itemconfigure(item, state="hidden")

        if self.is_playing() and not self._tired:
            for i, item in enumerate(self._fx_game):
                bx = sx + 18 + (i * 37) % 110
                by = sy + 6 + ((self._frame * 3 + i * 13) % 74)
                self.canvas.coords(item, bx, by)
                self.canvas.itemconfigure(item, state="normal", fill=BLUE if i % 2 else ACCENT)
        else:
            for item in self._fx_game:
                self.canvas.itemconfigure(item, state="hidden")

        if now < self._spark_until:
            drift = int((1.2 - max(0.0, self._spark_until - now)) * 12)
            self.canvas.coords(self._fx_spark, sx + 107, sy + 10 - drift)
            self.canvas.itemconfigure(self._fx_spark, state="normal")
        else:
            self.canvas.itemconfigure(self._fx_spark, state="hidden")

        if self._walk_phase > 0:
            phase = int(self._walk_phase) % 2
            for i, item in enumerate(self._fx_dust):
                on = i < 2 and (i == phase)
                if on:
                    dx = 8 - i * 7 if self._facing > 0 else 104 + i * 7
                    self.canvas.coords(item, sx + dx, sy + 112 + i * 2)
                    self.canvas.itemconfigure(item, state="normal")
                else:
                    self.canvas.itemconfigure(item, state="hidden")
        else:
            for item in self._fx_dust:
                self.canvas.itemconfigure(item, state="hidden")

    def _celebrate(self) -> None:
        now = time.time()
        self._hop_start = now
        self._hop_until = now + 0.55
        self._spark_until = now + 1.2
        self._idle_emote_until = now + 2.2
        self._touch()

    def _fast_tick(self) -> None:
        for _ in range(60):
            try:
                kind, meta, data = self.events.get_nowait()
            except queue.Empty:
                break
            try:
                self._handle_event(kind, meta, data)
            except Exception:
                pass

        try:
            self._drain_model_results()
        except Exception:
            pass
        try:
            self._update_ghost()
        except Exception:
            pass

        self.root.after(33, self._fast_tick)

    def _update_ghost(self) -> None:
        now = time.time()
        target = pc.Guard.ghost_target
        enabled = bool(self.cfg.get("show_ghost_cursor", True))

        if target and target != self._ghost_target:
            self._ghost_target = target
            self._ghost_until = now + 9.0
            if not self._ghost_shown:
                self._ghost_pos = [float(self._mascot_x + 95), float(self._mascot_y + 70)]
                self._ghost_shown = True
                self.ghost.deiconify()
                self.ghost.lift()

        if self._ghost_shown and (not enabled or not self._ghost_target or now > self._ghost_until):
            self.ghost.withdraw()
            self._ghost_shown = False
            return

        if not self._ghost_shown:
            return

        tx, ty = float(self._ghost_target[0]), float(self._ghost_target[1])
        dx = tx - self._ghost_pos[0]
        dy = ty - self._ghost_pos[1]
        dist = (dx * dx + dy * dy) ** 0.5
        speed = 46.0 if dist > 220 else max(6.0, dist * 0.22)
        if dist <= speed:
            self._ghost_pos = [tx, ty]
        else:
            self._ghost_pos[0] += dx / dist * speed
            self._ghost_pos[1] += dy / dist * speed

        gx = int(self._ghost_pos[0]) - 4
        gy = int(self._ghost_pos[1]) - 4
        self.ghost.geometry(f"+{gx}+{gy}")
        self.ghost.lift()

    def _poll_clipboard(self) -> None:
        try:
            txt = self.root.clipboard_get()
        except Exception:
            return
        if not isinstance(txt, str):
            return
        txt = txt.strip()
        if not txt or len(txt) > 4000 or txt == self._last_clip:
            return
        self._last_clip = txt
        if txt in self._clipboard_history:
            self._clipboard_history.remove(txt)
        self._clipboard_history.insert(0, txt)
        if len(self._clipboard_history) > 15:
            self._clipboard_history = self._clipboard_history[:15]

    def _copy_last_reply(self) -> None:
        import re as _re
        last_text = ""
        for who, text in reversed(getattr(self, "chat_history", [])):
            if who == "kilo" and str(text).strip():
                last_text = str(text).strip()
                break
        if not last_text:
            return
        blocks = _re.findall(r"```(?:\w+)?\n([\s\S]*?)```", last_text)
        payload = blocks[-1].strip() if blocks else last_text
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(payload)
            self._last_clip = payload
            if self.chat and self.chat.winfo_exists() and self.chat_status.winfo_exists():
                self.chat_status.config(text="kopyalandı ✓", fg=GREEN)
        except Exception:
            pass

    def _clipboard_dialog(self) -> None:
        self._poll_clipboard()
        win = tk.Toplevel(self.root)
        win.title("KILO • Pano Geçmişi")
        win.configure(bg="#12121a")
        win.geometry("460x420")
        try:
            win.wm_attributes("-topmost", True)
        except Exception:
            pass

        hdr = tk.Frame(win, bg="#171722")
        hdr.pack(fill="x")
        tk.Label(
            hdr, text=f"📋  PANO GEÇMİŞİ ({len(self._clipboard_history)})",
            bg="#171722", fg=ACCENT, font=("Segoe UI", 9, "bold"), anchor="w", padx=12, pady=8,
        ).pack(side="left", fill="x", expand=True)
        tk.Frame(win, bg="#223e38", height=1).pack(fill="x")

        body = tk.Frame(win, bg="#12121a")
        body.pack(fill="both", expand=True, padx=10, pady=8)

        if not self._clipboard_history:
            tk.Label(body, text="Henüz kopyalanan metin yok.", bg="#12121a", fg=MUTED, font=FONT).pack(pady=30)
            return

        canvas = tk.Canvas(body, bg="#12121a", highlightthickness=0, bd=0)
        sb = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg="#12121a")
        inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(inner_id, width=e.width))

        def _copy(t: str):
            self.root.clipboard_clear()
            self.root.clipboard_append(t)
            self._last_clip = t
            win.destroy()

        def _ask(prefix: str, t: str):
            win.destroy()
            self.show_chat()
            self.send_text(f"{prefix}:\n\n{t[:3000]}")

        for item in self._clipboard_history:
            card = tk.Frame(inner, bg="#171722", highlightbackground="#2b2b38", highlightthickness=1)
            card.pack(fill="x", pady=4)
            preview = item.replace("\n", " ")[:120] + ("…" if len(item) > 120 else "")
            tk.Label(
                card, text=preview, bg="#171722", fg=FG, font=("Segoe UI", 9),
                anchor="w", justify="left", wraplength=400, padx=10, pady=6,
            ).pack(fill="x")
            btns = tk.Frame(card, bg="#171722")
            btns.pack(fill="x", padx=8, pady=(0, 6))
            for txt, col, fn in (
                ("Kopyala", ACCENT, lambda t=item: _copy(t)),
                ("Özetle", BLUE, lambda t=item: _ask("Şunu kısaca özetle", t)),
                ("Çevir", GREEN, lambda t=item: _ask("Şunu Türkçeye/İngilizceye çevir", t)),
            ):
                b = tk.Label(btns, text=txt, bg="#20202e", fg=col, font=("Segoe UI", 8, "bold"), padx=8, pady=2, cursor="hand2")
                b.pack(side="left", padx=(0, 6))
                b.bind("<Button-1>", lambda _e, f=fn: f())

        inner.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))

    def _refresh_tick(self) -> None:
        try:
            self._poll_clipboard()
            self._refresh_agents()
            state = self._state()
            if state != self._last_status:
                self._last_status = state
                running = sum(1 for a in self.manager.agents.values() if a.running)
                if self._teleport_phase:
                    text = "ışınlanıyor"
                elif self._tired:
                    text = "dinleniyor"
                elif self.is_angry():
                    text = "kızgın"
                elif self.is_playing():
                    text = "oyun oynuyor"
                elif state == "stopped":
                    text = "DURDURULDU"
                elif running:
                    text = f"çalışıyor · {running} ajan"
                else:
                    text = "hazır"
                if self.panel and self.status_label.winfo_exists():
                    self.status_label.config(text=text, fg=RED if state == "stopped" else (ACCENT if running else MUTED))
                if self.chat and self.chat.winfo_exists() and self.chat_status.winfo_exists():
                    self.chat_status.config(text=text, fg=RED if state == "stopped" else (AMBER if running else MUTED))
                try:
                    if self.chat and self.chat.winfo_exists():
                        self.stop_btn_chat.config(fg=RED if running else "#5c5c6e")
                except Exception:
                    pass
        except Exception:
            pass
        self.root.after(700, self._refresh_tick)

    # ------------------------------------------------------------ events -> UI
    def _handle_event(self, kind: str, meta: dict, data: dict) -> None:
        aid = meta.get("id", "-")
        aname = meta.get("name", "-")

        if kind == "status":
            self._refresh_agents()
            return

        if kind == "message":
            text = (data.get("text") or "").strip()
            if not text:
                return
            if data.get("incoming"):
                self._log("sys", f"→ {aid}: {text}")
                self._chat_append("sys", f"→ {aid}: {text}")
                return
            if aid == "K":
                self._log("kilo", f"Kilo: {text}")
                self._chat_append("kilo", text)
                if data.get("final"):
                    self._celebrate()
                self.show_bubble(text)
                if self.cfg.get("tts_enabled", True):
                    # Ajan zaten speak aracıyla söylediyse tekrar okuma (çift ses → titreşim).
                    spoke_recently = time.time() - getattr(self, "_tool_spoke_at", 0.0) < 20.0
                    if not spoke_recently:
                        self.speaker.say(text)
                        self.store.bump("spoken_replies")
            else:
                self._log("agent", f"{aid} · {aname}: {text}")
                self._chat_append("agent", f"{aid} · {aname}: {text}")
            return

        if kind == "tool":
            if data.get("name") == "speak":
                self._tool_spoke_at = time.time()
                self._tool_spoke_text = str(data.get("args") or "")[:200]
            self._log("tool", f"  ⚙ {aid} {data.get('name')} {data.get('args', '')}")
            if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
                self._chat_append("tool", f"⚙ {aid} {data.get('name')} {data.get('args', '')}".rstrip())
            return

        if kind == "tool_done":
            result = str(data.get("result", ""))
            if result and not result.startswith('{"ok": true'):
                self._log("tool", f"     ↳ {result[:180]}")
            return

        if kind == "error":
            text = data.get("text", "bilinmeyen hata")
            self._log("err", f"✖ {aid}: {text}")
            self._chat_append("err", f"✖ Hata ({aid}): {text}")
            self.show_bubble(f"Hata: {text}", 9000)
            return

        if kind == "spawn":
            self._log("sys", f"+ {aid} · {aname} ({meta.get('role', '')}) katıldı")
            if aid != "K":
                self._chat_append("sys", f"+ {aid} · {aname} ({meta.get('role', '')}) katıldı")
            self._refresh_targets()
            self._refresh_agents()
            return

        if kind == "model_event":
            ev_kind = str(data.get("kind") or "")
            model = str(data.get("model") or "")
            detail = str(data.get("detail") or "")
            if ev_kind == "failed":
                self._log("err", f"model {model}: {detail}")
                self._model_fail_count = getattr(self, "_model_fail_count", 0) + 1
            elif ev_kind == "switched":
                self._log("sys", f"model değişti: {detail}")
                self._chat_append("sys", f"Model otomatik değişti: {detail}")
            elif ev_kind == "exhausted":
                self._chat_append("err", "Tüm modeller denendi ve başarısız oldu. /model ile elle seçebilirsin.")
            elif ev_kind == "used":
                try:
                    if self.chat and self.chat.winfo_exists():
                        self.model_chip.config(text=self._model_short())
                except Exception:
                    pass
            return

        if kind == "sysmsg":
            text = str(data.get("text") or "").strip()
            if text:
                self._chat_append("sys", text)
                self._log("sys", text[:400])
            return

        if kind == "stt_status":
            self._set_status(str(data.get("text") or ""), AMBER)
            return

        if kind == "stt":
            self._update_mic_ui()
            if data.get("error"):
                self._chat_append("err", f"✖ Mikrofon: {data['error']}")
                self._set_status("mikrofon hatası", RED)
                return
            if data.get("empty"):
                self._chat_append("sys", "Sesini duyamadım — mikrofon kapalı olabilir ya da çok sessiz. /ses ile kontrol edebilirsin.")
                self._set_status("ses algılanmadı", AMBER)
                self.show_bubble("Sesini duyamadım.", 4000)
                return
            text = str(data.get("text") or "").strip()
            if not text:
                self._chat_append("sys", "Konuşma anlaşılamadı.")
                self._set_status("anlaşılamadı", AMBER)
                return
            self._chat_append("user", f"[ses] {text}")
            self.store.bump("voice_commands")
            self._insert_transcript(text)
            return

        if kind == "child_done":
            text = data.get("text", "")
            self._log("sys", text[:400])
            self._chat_append("agent", text[:400])
            self._celebrate()
            self.show_bubble(text[:260], 6000)
            self._refresh_agents()
            return

        if kind == "halt":
            self.speaker.stop()
            self._log("err", "Tüm ajanlar durduruldu (acil stop).")
            self._chat_append("err", "Tüm ajanlar durduruldu. Yeni görev gönderince devam ederim.")
            self.show_bubble("Durduruldu. Yeni görev gönderince devam ederim.", 6000)
            self._refresh_agents()
            return

        if kind == "hotkey":
            self.halt()
            return

        if kind == "listen":
            self.toggle_listen()
            return

        if kind == "hotkey_fail":
            keys = data.get("keys") or []
            if keys:
                text = "Kısayol kullanılamıyor (başka bir uygulama tutuyor): " + ", ".join(keys)
                self._log("err", text)
                self._chat_append("err", text)
            return

        if kind == "conv_toggle":
            self.toggle_conversation()
            return

        if kind == "conv_heard":
            text = str(data.get("text") or "").strip()
            if not text:
                return
            self._chat_append("user", f"[ses] {text}")
            self._chat_append("sys", "sohbet modu · cevap hazırlanıyor")
            self.send_text(text, target_id="K")
            return

    def _log(self, tag: str, text: str) -> None:
        if not self.panel:
            return
        try:
            self.log.configure(state="normal")
            self.log.insert("end", text.rstrip() + "\n", tag)
            lines = int(self.log.index("end-1c").split(".")[0])
            if lines > 1400:
                self.log.delete("1.0", f"{lines - 1000}.0")
            self.log.see("end")
            self.log.configure(state="disabled")
        except Exception:
            pass

    # ------------------------------------------------------------ bubble
    def show_bubble(self, text: str, ms: int = 7000) -> None:
        text = str(text or "").strip()
        if not text:
            return
        if len(text) > 300:
            text = text[:297].rstrip() + "…"
        if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
            return
        try:
            self.bubble_label.config(text=text)
            self._bubble_size = None
            self._position_bubble()
            self.bubble.deiconify()
            self.bubble.lift()
            if self._bubble_after:
                self.root.after_cancel(self._bubble_after)
            self._bubble_after = self.root.after(ms, self._hide_bubble)
        except Exception:
            pass

    def _position_bubble(self, measure: bool = True) -> None:
        try:
            if measure or not self._bubble_size:
                self.bubble.update_idletasks()
                w = max(140, self.bubble.winfo_reqwidth())
                h = max(40, self.bubble.winfo_reqheight())
                self._bubble_size = (w, h)
            w, h = self._bubble_size
            vx, vy, vw, vh = self._screen_bounds()
            x = self._mascot_x + 8
            y = self._mascot_y - h - 8
            if y < vy + 8:
                y = self._mascot_y + 150
            if x + w > vx + vw - 8:
                x = vx + vw - w - 8
            x = max(vx + 8, x)
            y = max(vy + 8, min(y, vy + vh - h - 8))
            self.bubble.geometry(self._geo(w, h, x, y))
        except Exception:
            pass

    def _hide_bubble(self) -> None:
        try:
            self.bubble.withdraw()
        except Exception:
            pass
        self._bubble_after = None

    # ------------------------------------------------------------ model picker
    def _model_short(self) -> str:
        name = str(self.cfg.get("model", "") or "auto")
        if name.lower() in ("auto", "") and bool(self.cfg.get("auto_route", True)):
            prof = str(self.cfg.get("model_profile", "auto") or "auto").lower()
            if prof in router.PROFILES:
                return "otomatik · " + router.PROFILES[prof][0].split()[0].lower()
            last = str(getattr(self.llm, "last_model", "") or "")
            return "otomatik" + (f" · {last}" if last else "")
        return name if len(name) <= 20 else name[:19] + "…"

    SKIP_MODEL_HINTS = ("ocr", "asr", "embedding", "reranker", "voxcpm", "guard", "clef", "laya")

    def _filter_models(self, models: list[dict]) -> list[str]:
        ids = [
            m["id"]
            for m in models
            if m.get("id") and not any(h in m["id"].lower() for h in self.SKIP_MODEL_HINTS)
        ]
        current = str(self.cfg.get("model", "") or "")
        if current and current not in ids:
            ids.insert(0, current)
        for fallback in ("deepseek-v4.1-flash", "qwen3.8-flash-next", "auto"):
            if fallback not in ids:
                ids.append(fallback)
        return ids

    def _model_candidates(self) -> list[str]:
        """Ağ beklemeden model listesi; gateway + Gemini modellerini içerir."""
        cached = getattr(self, "_model_list", None)
        if cached:
            ids = list(cached)
        else:
            current = str(self.cfg.get("model", "") or "")
            ids = [current] if current else []
            for fallback in ("deepseek-v4.1-flash", "qwen3.8-flash-next", "auto"):
                if fallback not in ids:
                    ids.append(fallback)
        # Gemini modellerini de ekle (config veya _GeminiRotator üzerinden)
        gemini_models = list(self.cfg.get("gemini_fallback_models") or [])
        if not gemini_models and getattr(self.llm, "_gemini", None) is not None:
            gemini_models = list(self.llm._gemini.models)
        for gm in gemini_models:
            if gm and gm not in ids:
                ids.append(gm)
        return ids

    def refresh_models_async(self, callback=None) -> None:
        """Model listesini arka planda çeker; Tk döngüsünü bloklamaz."""
        if getattr(self, "_models_loading", False):
            return
        self._models_loading = True

        def worker() -> None:
            try:
                models = self.llm.list_models()
            except Exception:
                models = []
            self._model_list = self._filter_models(models) if models else []
            self._models_loading = False
            # Tk nesnelerine asla iş parçacığından dokunma; sonucu kuyruğa bırak.
            self._model_ui_queue.put(callback)

        threading.Thread(target=worker, name="kilo-models", daemon=True).start()

    def _drain_model_results(self) -> None:
        """Arka plandaki model fetch'i bittiğinde Tk tarafında uygular."""
        cb = None
        while True:
            try:
                cb = self._model_ui_queue.get_nowait()
            except queue.Empty:
                break
        if cb is None and not getattr(self, "_model_list", None):
            return
        try:
            if self.panel and self.panel.winfo_exists() and hasattr(self, "model_box"):
                self.model_box["values"] = self._model_candidates()
        except Exception:
            pass
        if cb:
            try:
                cb()
            except Exception:
                pass

    def _on_profile_pick(self, _e=None) -> None:
        wanted = self.profile_box_var.get()
        for key, label in getattr(self, "_profile_labels", {}).items():
            if label == wanted:
                self.set_profile(key)
                return

    def set_profile(self, key: str) -> None:
        """Görev profili seçer: auto / hizli / ekran / ajan / derin."""
        key = str(key or "auto").strip().lower()
        if key not in ("auto",) + tuple(router.PROFILE_ORDER):
            key = "auto"
        self.cfg["model_profile"] = key
        self.cfg["auto_route"] = True
        # Profil seçildiğinde modeli "auto"ya çek ki yönlendirici devreye girsin
        self.cfg["model"] = "auto"
        self.llm.cfg = self.cfg
        if self.orchestrator:
            self.orchestrator.model = "auto"
        try:
            config.update(model_profile=key, auto_route=True, model="auto")
        except Exception:
            pass
        label = "Otomatik algıla" if key == "auto" else router.PROFILES[key][0]
        self._set_status(f"profil: {label}", ACCENT)
        self._chat_append("sys", f"Model profili: {label}")
        try:
            if self.chat and self.chat.winfo_exists():
                self.model_chip.config(text=self._model_short())
            if self.panel and self.panel.winfo_exists():
                self.model_box_var.set(self.cfg["model"])
                self._refresh_profile_box()
        except Exception:
            pass

    def _refresh_profile_box(self) -> None:
        try:
            if not (self.panel and self.panel.winfo_exists() and hasattr(self, "profile_box_var")):
                return
            cur = str(self.cfg.get("model_profile", "auto") or "auto").lower()
            labels = {"auto": "Otomatik algıla"}
            for k in router.PROFILE_ORDER:
                labels[k] = router.PROFILES[k][0]
            self.profile_box_var.set(labels.get(cur, "Otomatik algıla"))
            self.profile_box["values"] = list(labels.values())
        except Exception:
            pass

    def set_model(self, name: str, persist: bool = True) -> None:
        name = str(name or "").strip()
        if not name:
            return
        self.cfg["model"] = name
        self.llm.cfg = self.cfg
        if hasattr(self, "orchestrator") and self.orchestrator:
            self.orchestrator.model = name
        if persist:
            try:
                config.update(model=name)
            except Exception:
                pass
        try:
            if self.chat and self.chat.winfo_exists():
                self.model_chip.config(text=self._model_short())
        except Exception:
            pass
        try:
            if self.panel and self.panel.winfo_exists() and hasattr(self, "model_box_var"):
                self.model_box_var.set(name)
        except Exception:
            pass
        self._set_status(f"model: {name}", ACCENT)
        self._chat_append("sys", f"Model değişti: {name}")
        self._log("sys", f"Model: {name}")

    def _toggle_auto_quota_switch(self, widget=None) -> None:
        val = not bool(self.cfg.get("auto_quota_switch", True))
        self.cfg["auto_quota_switch"] = val
        self.llm.cfg = self.cfg
        try:
            config.update(auto_quota_switch=val)
        except Exception:
            pass
        self._set_status("Oto kota geçişi: " + ("açık" if val else "kapalı"), ACCENT if val else MUTED)
        self._log("sys", "Oto kota geçişi: " + ("açık" if val else "kapalı"))
        self.show_model_menu(widget)

    def _reset_gemini_quotas(self, widget=None) -> None:
        gem = getattr(self.llm, "_gemini", None)
        if gem is not None:
            gem.reset()
        self._set_status("Gemini kota sayaçları sıfırlandı", GREEN)
        self._log("sys", "Gemini kota sayaçları sıfırlandı.")
        self.show_model_menu(widget)

    def show_model_menu(self, widget=None) -> None:
        names = self._model_candidates()
        self._close_menu()
        win = tk.Toplevel(self.root)
        win.title("KILO Model")
        win.overrideredirect(True)
        try:
            win.wm_attributes("-topmost", True)
        except Exception:
            pass
        win.configure(bg="#2b2b38")
        outer = tk.Frame(win, bg="#12121a")
        outer.pack(padx=1, pady=1, fill="both", expand=True)

        hdr = tk.Frame(outer, bg="#171722")
        hdr.pack(fill="x")
        tk.Label(
            hdr, text=f"MODEL SEÇİMİ ({len(names)})", bg="#171722", fg=ACCENT,
            font=("Segoe UI", 8, "bold"), anchor="w", padx=12, pady=6,
        ).pack(side="left", fill="x", expand=True)
        close_lbl = tk.Label(
            hdr, text="✕", bg="#171722", fg=MUTED,
            font=("Segoe UI", 8, "bold"), padx=10, pady=6, cursor="hand2",
        )
        close_lbl.pack(side="right")
        close_lbl.bind("<Enter>", lambda _e: close_lbl.configure(fg=RED))
        close_lbl.bind("<Leave>", lambda _e: close_lbl.configure(fg=MUTED))
        close_lbl.bind("<Button-1>", lambda _e: self._close_menu())
        tk.Frame(outer, bg="#223e38", height=1).pack(fill="x")

        # Oto Kota Geçişi & Kota Sıfırlama kontrolleri
        ctrl_wrap = tk.Frame(outer, bg="#14141e")
        ctrl_wrap.pack(fill="x", padx=4, pady=(4, 2))
        auto_sw = bool(self.cfg.get("auto_quota_switch", True))
        sw_row = self._build_menu_row(
            ctrl_wrap,
            {
                "icon": "🔄",
                "label": "Kota dolunca değiş",
                "badge": ("AÇIK", GREEN) if auto_sw else ("KAPALI", MUTED),
                "action": (lambda: self._toggle_auto_quota_switch(widget)),
            },
        )
        sw_row.pack(fill="x", pady=1)

        gem_obj = getattr(self.llm, "_gemini", None)
        exhausted = set(gem_obj._exhausted) if gem_obj is not None else set()
        if exhausted:
            rst_row = self._build_menu_row(
                ctrl_wrap,
                {
                    "icon": "♻",
                    "label": "Kota sayaçlarını sıfırla",
                    "badge": (f"{len(exhausted)} dolu", AMBER),
                    "action": (lambda: self._reset_gemini_quotas(widget)),
                },
            )
            rst_row.pack(fill="x", pady=1)

        # Görev profili (otomatik model seçici)
        self._menu_buttons = []
        prof_wrap = tk.Frame(outer, bg="#14141e")
        prof_wrap.pack(fill="x", padx=4, pady=(2, 2))
        tk.Label(
            prof_wrap, text="GÖREVE GÖRE OTOMATİK", bg="#14141e", fg=MUTED,
            font=("Segoe UI", 7, "bold"), anchor="w", padx=10, pady=2,
        ).pack(fill="x")
        cur_profile = str(self.cfg.get("model_profile", "auto") or "auto").lower()
        auto_route = bool(self.cfg.get("auto_route", True))
        profile_rows = [("auto", "Otomatik algıla", "görevi analiz eder")]
        for key in router.PROFILE_ORDER:
            label, desc, _chain = router.PROFILES[key]
            profile_rows.append((key, label, desc))
        for key, label, desc in profile_rows:
            is_cur = (key == cur_profile) and auto_route
            row = self._build_menu_row(
                prof_wrap,
                {
                    "icon": "●" if is_cur else "○",
                    "label": label,
                    "badge": ("AKTİF", ACCENT) if is_cur else (desc[:22], MUTED),
                    "action": (lambda k=key: self.set_profile(k)),
                },
            )
            row.pack(fill="x", pady=1)
            self._menu_buttons.append(row)

        # Son kullanılan model + devre dışı olanlar
        info_bits = []
        if getattr(self.llm, "last_model", ""):
            info_bits.append(f"son: {self.llm.last_model}")
        if getattr(self.llm, "last_task", ""):
            info_bits.append(f"görev: {self.llm.last_task}")
        cd_snap = {}
        try:
            cd_snap = self.llm.cooldowns.snapshot()
        except Exception:
            cd_snap = {}
        if cd_snap:
            info_bits.append("devre dışı: " + ", ".join(f"{m}({s}s)" for m, s in list(cd_snap.items())[:3]))
        if info_bits:
            tk.Label(
                prof_wrap, text=" · ".join(info_bits), bg="#14141e", fg=AMBER,
                font=("Segoe UI", 7), anchor="w", padx=10, pady=2, wraplength=280, justify="left",
            ).pack(fill="x")

        tk.Frame(outer, bg="#20202b", height=1).pack(fill="x", padx=8, pady=(2, 2))

        # Kaydırılabilir model listesi
        scroll_wrap = tk.Frame(outer, bg="#12121a")
        scroll_wrap.pack(fill="both", expand=True, padx=4, pady=4)
        canvas = tk.Canvas(scroll_wrap, bg="#12121a", highlightthickness=0, bd=0)
        vbar = tk.Scrollbar(scroll_wrap, orient="vertical", command=canvas.yview)
        items_frame = tk.Frame(canvas, bg="#12121a")
        items_frame_id = canvas.create_window((0, 0), window=items_frame, anchor="nw")
        canvas.configure(yscrollcommand=vbar.set)
        canvas.pack(side="left", fill="both", expand=True)

        current = str(self.cfg.get("model", ""))
        gw_models = [n for n in names if not n.lower().startswith("gemini-")]
        gem_models = [n for n in names if n.lower().startswith("gemini-")]

        sections = []
        if gw_models:
            sections.append(("GATEWAY MODELLERİ", gw_models))
        if gem_models:
            sections.append(("GEMINI MODELLERİ", gem_models))

        for s_idx, (sec_title, sec_list) in enumerate(sections):
            if s_idx > 0:
                tk.Frame(items_frame, bg="#20202b", height=1).pack(fill="x", padx=8, pady=4)
            tk.Label(
                items_frame, text=sec_title, bg="#12121a", fg=MUTED,
                font=("Segoe UI", 7, "bold"), anchor="w", padx=10, pady=3,
            ).pack(fill="x")
            for name in sec_list:
                is_cur = (name == current)
                is_exh = (name in exhausted)
                badge = ("AKTİF", ACCENT) if is_cur else (("KOTA", RED) if is_exh else None)
                row = self._build_menu_row(
                    items_frame,
                    {
                        "icon": "●" if is_cur else ("✕" if is_exh else "○"),
                        "label": name,
                        "badge": badge,
                        "action": (lambda n=name: self.set_model(n)),
                    },
                )
                row.pack(fill="x", pady=1)
                self._menu_buttons.append(row)

        items_frame.update_idletasks()
        content_h = items_frame.winfo_reqheight()
        content_w = max(270, items_frame.winfo_reqwidth() + 18)
        max_list_h = 380
        list_h = min(max_list_h, max(80, content_h))
        if content_h > max_list_h:
            vbar.pack(side="right", fill="y")
        canvas.configure(width=content_w, height=list_h, scrollregion=(0, 0, content_w, content_h))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(items_frame_id, width=e.width))

        def _on_wheel(e):
            if content_h > max_list_h:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        canvas.bind_all("<MouseWheel>", _on_wheel)

        tk.Frame(outer, bg="#20202b", height=1).pack(fill="x", padx=8, pady=(2, 4))
        refresh = tk.Label(
            outer, text="↻  Listeyi Yenile", bg="#151520", fg=MUTED,
            font=("Segoe UI", 8, "bold"), anchor="center", padx=10, pady=6, cursor="hand2",
        )
        refresh.pack(fill="x", padx=4, pady=(0, 4))
        refresh.bind("<Enter>", lambda _e: refresh.configure(bg="#162d28", fg=ACCENT))
        refresh.bind("<Leave>", lambda _e: refresh.configure(bg="#151520", fg=MUTED))
        refresh.bind(
            "<Button-1>",
            lambda e: (
                setattr(self.llm, "_models_cache", None),
                self._close_menu(),
                self.refresh_models_async(lambda: self.show_model_menu(widget)),
            ),
        )

        win.update_idletasks()
        w = max(280, win.winfo_reqwidth())
        h = max(80, win.winfo_reqheight())
        vx, vy, vw, vh = self._screen_bounds()
        if widget is not None:
            try:
                px = widget.winfo_rootx()
                py = widget.winfo_rooty() + widget.winfo_height() + 4
            except Exception:
                px, py = self._mascot_x, self._mascot_y + 40
        else:
            px, py = self._mascot_x, self._mascot_y + 40
        px = max(vx + 6, min(px, vx + vw - w - 6))
        py = max(vy + 6, min(py, vy + vh - h - 6))
        win.geometry(self._geo(w, h, px, py))
        self._round_window(win)

        def _cleanup_close(_e=None):
            try:
                canvas.unbind_all("<MouseWheel>")
            except Exception:
                pass
            self._close_menu()

        def _on_click_outside(event):
            try:
                rx, ry = event.x_root, event.y_root
                wx, wy = win.winfo_rootx(), win.winfo_rooty()
                ww, wh = win.winfo_width(), win.winfo_height()
                if not (wx <= rx <= wx + ww and wy <= ry <= wy + wh):
                    _cleanup_close()
            except Exception:
                _cleanup_close()

        win.bind("<Escape>", _cleanup_close)
        win.bind("<FocusOut>", _cleanup_close)
        win.bind("<Button-1>", _on_click_outside)
        win.deiconify()
        win.lift()
        self._menu_popup = win
        try:
            win.grab_set()
        except Exception:
            pass

    # ------------------------------------------------------------ chat bubble
    def show_chat(self, focus: bool = True) -> None:
        self._touch()
        if self.chat is None or not self.chat.winfo_exists():
            self._build_chat()
        self._chat_render()
        self._position_chat()
        try:
            self.chat.deiconify()
            self.chat.lift()
        except Exception:
            return
        self.chat.after_idle(self._chat_autosize)
        self._hide_bubble()
        if focus:
            self._force_foreground(self.chat)
            self.chat_entry.focus_set()

    def hide_chat(self) -> None:
        if not self.chat:
            return
        try:
            self.chat.withdraw()
        except Exception:
            pass

    def toggle_chat(self) -> None:
        if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
            self.hide_chat()
        else:
            self.show_chat()

    def _chat_press(self, event) -> None:
        self._touch()
        try:
            self._chat_drag_origin = (
                event.x_root,
                event.y_root,
                self.chat.winfo_x(),
                self.chat.winfo_y(),
            )
        except Exception:
            pass

    def _chat_drag(self, event) -> None:
        try:
            ox, oy, wx, wy = self._chat_drag_origin
            nx = wx + (event.x_root - ox)
            ny = wy + (event.y_root - oy)
            self.chat.geometry(self._geo(self.chat.winfo_width(), self.chat.winfo_height(), nx, ny))
            self._chat_abs = (nx, ny)
            self._chat_docked = False
        except Exception:
            pass

    def _position_chat(self, measure: bool = True) -> None:
        c = self.chat
        if not c:
            return
        try:
            if measure or not self._chat_size:
                c.update_idletasks()
                w = max(300, c.winfo_reqwidth())
                h = (
                    self._chat_head.winfo_reqheight()
                    + self.chat_text.winfo_reqheight()
                    + self._chat_foot.winfo_reqheight()
                    + self.chat_hint.winfo_reqheight()
                    + 22
                )
                self._chat_size = (w, h)
            w, h = self._chat_size
            vx, vy, vw, vh = self._screen_bounds()
            if self._chat_docked or self._chat_abs is None:
                x = self._mascot_x + 190 - w + 46
                y = self._mascot_y - h - 14
                if y < vy + 8:
                    y = self._mascot_y + 190 + 8
            else:
                x, y = self._chat_abs
            x = max(vx + 8, min(x, vx + vw - w - 8))
            y = max(vy + 8, min(y, vy + vh - h - 48))
            c.geometry(self._geo(w, h, x, y))
        except Exception:
            pass

    def _restore_chat(self) -> None:
        """Önceki oturumun son mesajlarını geri yükler (bağlam sürekliliği)."""
        if not self.cfg.get("restore_chat", True):
            return
        try:
            items = self.store.chat_log()
        except Exception:
            return
        if not items:
            return
        self.chat_history = [(it.get("tag", "sys"), it.get("text", "")) for it in items if it.get("text")]
        if self.chat_history:
            self.chat_history.append(("sys", "— önceki oturumdan devam —"))

    def _persist_chat(self) -> None:
        if not self.cfg.get("restore_chat", True):
            return
        try:
            self.store.save_chat(self.chat_history)
        except Exception:
            pass

    def _chat_append(self, tag: str, text: str) -> None:
        text = str(text or "").strip()
        if not text:
            return
        self.chat_history.append((tag, text))
        if len(self.chat_history) > 240:
            self.chat_history = self.chat_history[-240:]
        if self._persist_job is None:
            self._persist_job = self.root.after(3000, self._flush_persist)
        if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
            self._chat_render()

    def _flush_persist(self) -> None:
        self._persist_job = None
        self._persist_chat()

    def _chat_render(self) -> None:
        if not self.chat or not self.chat.winfo_exists():
            return
        try:
            widget = self.chat_text
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            if not self.chat_history:
                widget.insert("end", "Merhaba. Bir görev yaz, ekranı ben hallederim.\n", "kilo")
            for tag, text in self.chat_history[-120:]:
                if tag == "user":
                    widget.insert("end", "sen  ", "who")
                    widget.insert("end", text + "\n", "user")
                elif tag == "kilo":
                    widget.insert("end", "KILO  ", "who")
                    widget.insert("end", text + "\n", "kilo")
                elif tag in ("agent", "tool", "err", "sys"):
                    widget.insert("end", text + "\n", tag)
                else:
                    widget.insert("end", text + "\n", "sys")
            widget.configure(state="disabled")
            widget.see("end")
            self._chat_autosize()
        except Exception:
            pass

    def _chat_autosize(self) -> None:
        try:
            if not (self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped()):
                return
            self.chat.update_idletasks()
            lines = int(self.chat_text.count("1.0", "end-1c", "displaylines")[0])
            if lines <= 0 or lines > 40:
                lines = 3
            lines = max(3, min(12, lines))
            if int(self.chat_text.cget("height")) != lines:
                self.chat_text.configure(height=lines)
                self._chat_size = None
            self._position_chat()
        except Exception:
            pass

    def _chat_send(self, event=None) -> str:
        self._last_chat_input = time.time()
        text = self.chat_var.get().strip()
        if not text:
            return "break"
        self.chat_var.set("")
        if text.startswith("/") and self.handle_command(text):
            return "break"
        self.store.bump("missions")
        self.send_text(text, target_id="K")
        return "break"

    # ------------------------------------------------------------ commands
    COMMANDS = (
        ("/not <metin>", "not kaydeder"),
        ("/notlar [kelime]", "notları listeler"),
        ("/sil <id>", "notu siler"),
        ("/hatirlat <dk> <metin>", "hatırlatıcı kurar"),
        ("/hatirlaticilar", "bekleyen hatırlatıcılar"),
        ("/odak [dk]", "odak sayacını başlatır (varsayılan 25)"),
        ("/odakbitir", "odağı bitirir"),
        ("/istatistik", "kullanım özeti"),
        ("/sessiz", "sesi açar/kapatır"),
        ("/ekran", "ekran bilgisi"),
        ("/pil", "pil durumu"),
        ("/ses", "ses tanılama: mikrofon, hoparlör, gürültü tabanı"),
        ("/profil [ad]", "göreve göre model profili: auto/hizli/ekran/ajan/derin"),
        ("/model-durum", "aktif model, profil ve devre dışı modeller"),
        ("/model", "model listesi / model değiştir"),
        ("/ajan-model <id> <model>", "belirli ajanın modelini değiştirir"),
        ("/dur", "çalışan ajanları durdurur"),
        ("/temizle", "sohbet geçmişini siler"),
        ("/gosteri [ad]", "kostümlü gösteri (superman, ninja, dj…)"),
        ("/gosteriler", "tüm gösterileri listeler"),
        ("/meme [ad]", "rastgele bir internet meme'i canlandırır"),
        ("/eğlence", "otomatik meme/gösteri akışını açar-kapatır"),
        ("/memeler", "tüm meme'leri listeler"),
        ("/zamanla <dk> <görev>", "görevi ileri bir zamana planlar"),
        ("/planlar", "zamanlanmış görevleri listeler"),
        ("/yardim", "bu listeyi gösterir"),
    )

    def handle_command(self, text: str) -> bool:
        """Sohbette / ile başlayan komutlar; True dönerse ajan çağrılmaz."""
        parts = text.strip().split(None, 1)
        cmd = parts[0].lstrip("/").lower()
        rest = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("yardim", "help", "komutlar"):
            lines = "\n".join(f"{c} — {d}" for c, d in self.COMMANDS)
            self._chat_append("sys", "Komutlar:\n" + lines)
            self.show_bubble("Komut listesini sohbete yazdım.", 4000)
            return True

        if cmd in ("not", "note"):
            if not rest:
                self._chat_append("err", "Kullanım: /not <metin>")
                return True
            note = self.store.add_note(rest)
            self._chat_append("sys", f"Not kaydedildi (#{note.get('id')}): {note.get('text')}")
            self.show_bubble("Not aldım.", 3000)
            return True

        if cmd in ("notlar", "notes"):
            items = self.store.notes(rest)
            if not items:
                self._chat_append("sys", "Not bulunamadı." + (f" (arama: {rest})" if rest else ""))
            else:
                body = "\n".join(f"#{n['id']} · {n['at']} · {n['text']}" for n in items[:12])
                self._chat_append("sys", "Notlar:\n" + body)
            return True

        if cmd in ("sil", "delete"):
            try:
                note_id = int(rest)
            except ValueError:
                self._chat_append("err", "Kullanım: /sil <not id>")
                return True
            ok = self.store.delete_note(note_id)
            self._chat_append("sys", "Not silindi." if ok else "O id ile not bulunamadı.")
            return True

        if cmd in ("hatirlat", "remind"):
            bits = rest.split(None, 1)
            if len(bits) < 2:
                self._chat_append("err", "Kullanım: /hatirlat <dakika> <metin>")
                return True
            try:
                minutes = float(bits[0].replace(",", "."))
            except ValueError:
                self._chat_append("err", "Süre sayı olmalı (dakika).")
                return True
            item = self.store.add_reminder(bits[1], minutes)
            self._chat_append("sys", f"{minutes:g} dk sonra hatırlatacağım: {item.get('text')}")
            self.show_bubble(f"Tamam, {minutes:g} dk sonra hatırlatırım.", 4000)
            return True

        if cmd in ("hatirlaticilar", "reminders"):
            items = self.store.reminders()
            if not items:
                self._chat_append("sys", "Bekleyen hatırlatıcı yok.")
            else:
                now = time.time()
                body = "\n".join(
                    f"#{r['id']} · {max(0, int((float(r['due']) - now) / 60))} dk · {r['text']}" for r in items[:12]
                )
                self._chat_append("sys", "Hatırlatıcılar:\n" + body)
            return True

        if cmd in ("odak", "focus"):
            try:
                minutes = int(float(rest)) if rest else 25
            except ValueError:
                minutes = 25
            self.start_focus(minutes)
            return True

        if cmd in ("odakbitir", "focusstop"):
            self.stop_focus(completed=False)
            return True

        if cmd in ("istatistik", "stats"):
            data = self.store.stats()
            focus = self.store.focus_state()
            lines = [
                f"Görev: {data.get('missions', 0)} · Araç çağrısı: {data.get('tool_calls', 0)}",
                f"Sesli komut: {data.get('voice_commands', 0)} · Sesli yanıt: {data.get('spoken_replies', 0)}",
                f"Işınlanma: {data.get('teleports', 0)} · Oyun: {data.get('games', 0)} · Dinlenme: {data.get('rests', 0)}",
                f"Gösteri: {data.get('shows', 0)} · Meme: {data.get('memes', 0)} · Okşama: {data.get('pettings', 0)}",
                f"Odak: {data.get('focus_minutes', 0)} dk ({focus.get('completed', 0)} seans)",
                f"API: {data.get('requests', 0)} istek · {data.get('tokens_in', 0)} giren / {data.get('tokens_out', 0)} çıkan token",
            ]
            seen = data.get("windows_seen") or []
            if seen:
                lines.append("Görülen uygulamalar: " + ", ".join(seen[-6:]))
            self._chat_append("sys", "İstatistik:\n" + "\n".join(lines))
            return True

        if cmd in ("model", "modeller"):
            names = self._model_candidates()
            if not rest:
                cur = str(self.cfg.get("model", ""))
                body = "\n".join(("● " if n == cur else "  ") + n for n in names)
                self._chat_append("sys", "Modeller:\n" + body + "\nDeğiştirmek için: /model <ad>")
                return True
            match = next((n for n in names if n.lower() == rest.lower()), None)
            if not match:
                match = next((n for n in names if rest.lower() in n.lower()), None)
            if not match:
                self._chat_append("err", f"Model bulunamadı: {rest}")
                return True
            self.set_model(match)
            self.show_bubble(f"Model: {match}", 4000)
            return True

        if cmd in ("ajan-model", "agentmodel"):
            bits = rest.split()
            if len(bits) < 2:
                self._chat_append("err", "Kullanım: /ajan-model <id> <model>")
                return True
            agent = self.manager.get(bits[0])
            if not agent:
                self._chat_append("err", f"Ajan bulunamadı: {bits[0]}")
                return True
            names = self._model_candidates()
            wanted = bits[1]
            match = next((n for n in names if n.lower() == wanted.lower()), wanted)
            agent.model = match
            self._chat_append("sys", f"{agent.id} modeli: {match}")
            return True

        if cmd in ("zamanla", "schedule"):
            bits = rest.split(None, 1)
            if len(bits) < 2:
                self._chat_append("err", "Kullanım: /zamanla <dakika> <görev>")
                return True
            try:
                minutes = float(bits[0].replace(",", "."))
            except ValueError:
                self._chat_append("err", "Süre sayı olmalı (dakika).")
                return True
            job = self.store.add_job(bits[1], minutes)
            self._chat_append("sys", f"{minutes:g} dk sonra çalışacak: {job.get('task')}")
            self.show_bubble(f"Tamam, {minutes:g} dk sonra yapacağım.", 4000)
            return True

        if cmd in ("planlar", "jobs"):
            items = self.store.jobs()
            done = len(self.store.jobs(include_done=True)) - len(items)
            if not items:
                note = f" ({done} tamamlanmış plan var)" if done else ""
                self._chat_append("sys", "Bekleyen zamanlanmış görev yok." + note)
            else:
                now = time.time()
                body = "\n".join(
                    f"#{j['id']} · {max(0, int((float(j['due']) - now) / 60))} dk · {j['task'][:60]}"
                    + (" (tekrar)" if float(j.get("repeat_minutes") or 0) > 0 else "")
                    for j in items[:12]
                )
                self._chat_append("sys", "Planlar:\n" + body)
            return True

        if cmd in ("gosteri", "gösteri", "show"):
            if not rest:
                self.start_show()
                return True
            key = rest.strip().lower()
            if key not in shows.LINES:
                match = next((s for s in shows.SHOW_ORDER if key in s), None)
                if not match:
                    self._chat_append("err", f"Gösteri bulunamadı: {rest} · /gosteriler")
                    return True
                key = match
            self.start_show(key)
            return True

        if cmd in ("gosteriler", "gösteriler", "shows"):
            body = "\n".join(f"/gosteri {k} — {shows.SHOW_NAMES[k]}" for k in shows.SHOW_ORDER)
            self._chat_append("sys", "Gösteriler:\n" + body)
            return True

        if cmd in ("eglence", "eğlence", "entertain"):
            self._toggle_auto_entertain()
            return True

        if cmd in ("meme", "memeler"):
            if cmd == "memeler":
                body = "\n".join(
                    f"/meme {k} — {memes.title(k)}: {memes.subtitle(k)}" for k in memes.MEME_ORDER
                )
                self._chat_append("sys", "Meme'ler:\n" + body)
                return True
            self.do_meme(rest or None)
            return True

        if cmd in ("temizle", "clear"):
            self.chat_history = []
            try:
                self.store.clear_chat()
            except Exception:
                pass
            self._chat_render()
            self._chat_append("sys", "Sohbet geçmişi temizlendi.")
            return True

        if cmd in ("dur", "stop"):
            if not self.stop_current():
                self._chat_append("sys", "Çalışan ajan yok.")
            return True

        if cmd in ("sessiz", "mute"):
            self.toggle_mute()
            return True

        if cmd in ("ekran", "screen"):
            info = pc.screen_info()
            mon = info["monitors"]
            self._chat_append(
                "sys",
                f"Ekran: {info['screen']['width']}x{info['screen']['height']} · "
                f"{len(mon)} monitör · imleç {info['cursor']} · aktif: {info['active_window']['title'][:40]}",
            )
            return True

        if cmd in ("pil", "battery"):
            self.say_battery()
            return True

        if cmd in ("ses", "audio"):
            self._audio_report()
            return True

        if cmd in ("profil", "profile"):
            if not rest:
                cur = str(self.cfg.get("model_profile", "auto") or "auto")
                lines = [f"Şu an: {cur}"]
                for k in ("auto",) + tuple(router.PROFILE_ORDER):
                    if k == "auto":
                        lines.append("  auto — görevi otomatik algılar")
                    else:
                        label, desc, chain = router.PROFILES[k]
                        lines.append(f"  {k} — {label}: {desc} · {' → '.join(chain)}")
                lines.append("Değiştirmek için: /profil ekran")
                self._chat_append("sys", "Model profilleri:\n" + "\n".join(lines))
                return True
            key = rest.strip().lower()
            aliases = {"hızlı": "hizli", "görsel": "ekran", "gorsel": "ekran", "araç": "ajan", "arac": "ajan", "derin": "derin"}
            key = aliases.get(key, key)
            if key != "auto" and key not in router.PROFILES:
                self._chat_append("err", f"Profil bulunamadı: {rest}")
                return True
            self.set_profile(key)
            return True

        if cmd in ("model-durum", "modeldurum"):
            last = getattr(self.llm, "last_model", "") or "-"
            task = getattr(self.llm, "last_task", "") or "-"
            cd = {}
            try:
                cd = self.llm.cooldowns.snapshot()
            except Exception:
                pass
            lines = [
                f"Aktif model: {last} · son görev: {task}",
                f"Profil: {self.cfg.get('model_profile', 'auto')} · otomatik yönlendirme: "
                + ("açık" if self.cfg.get("auto_route", True) else "kapalı"),
            ]
            if cd:
                lines.append("Devre dışı (kota/hata): " + ", ".join(f"{m} {s}s" for m, s in cd.items()))
            else:
                lines.append("Devre dışı model yok.")
            self._chat_append("sys", "\n".join(lines))
            return True

        self._chat_append("err", f"Bilinmeyen komut: /{cmd} · /yardim yazabilirsin.")
        return True

    # ------------------------------------------------------------ focus & reminders
    def start_focus(self, minutes: int = 25) -> None:
        self.store.focus_start(minutes)
        self._focus_notified = False
        self._chat_append("sys", f"Odak modu: {minutes} dakika. Seni rahatsız etmeyeceğim.")
        self.show_bubble(f"Odak modu {minutes} dk. Kolay gelsin!", 5000)
        self.speak(f"Odak modu başladı, {minutes} dakika.")
        self._update_focus_ui()

    def stop_focus(self, completed: bool = False) -> None:
        result = self.store.focus_stop(completed=completed)
        if completed:
            self._celebrate()
            self.show_bubble(f"Odak tamam! {result['elapsed_minutes']:g} dk çalıştın.", 8000)
            self.speak("Odak seansı tamamlandı. Mola zamanı.")
            self._chat_append("sys", f"Odak tamamlandı: {result['elapsed_minutes']:g} dk.")
        else:
            self.show_bubble("Odak modu kapandı.", 3000)
        self._update_focus_ui()

    def _actions_items(self) -> list[dict]:
        auto_ent = bool(self.cfg.get("auto_entertain", True))
        roam_on = bool(self._roam_enabled)
        muted = bool(self.speaker.muted)
        is_adm = bool(self._is_admin())
        return [
            {"section": "EĞLENCE & ARAÇLAR"},
            {"icon": "🖼", "label": "Ekran görüntüsü", "action": self._open_shot},
            {"icon": "📝", "label": "Notlar", "action": self._notes_dialog},
            {"icon": "📋", "label": "Pano geçmişi", "action": self._clipboard_dialog},
            {"icon": "📊", "label": "İstatistik", "action": self._stats_dialog},
            {"icon": "🎭", "label": "Gösteri yap", "action": self.start_show},
            {"icon": "🐸", "label": "Meme yap", "action": lambda: self.do_meme()},
            {"icon": "✨", "label": "Oto eğlence", "badge": ("AÇIK", GREEN) if auto_ent else ("KAPALI", MUTED), "action": self._toggle_auto_entertain},
            {"icon": "🎮", "label": "Oyun oyna", "action": self._force_play},
            {"icon": "😴", "label": "Dinlen", "action": self._force_rest},
            {"icon": "⚡", "label": "Işınlan", "action": self._force_teleport},

            {"section": "AYARLAR & YÖNETİM"},
            {"icon": "🐾", "label": "Serbest gezinme", "badge": ("AÇIK", GREEN) if roam_on else ("KAPALI", MUTED), "action": self._toggle_roam_from_panel},
            {"icon": "🔊" if not muted else "🔇", "label": "Ses çıkışı", "badge": ("KAPALI", AMBER) if muted else ("AÇIK", GREEN), "action": self.toggle_mute},
            {"icon": "🎙", "label": "Ses ayarları", "action": self._voice_dialog},
            {"icon": "🛡", "label": "Yönetici modu", "badge": ("AÇIK", AMBER) if is_adm else ("OL", MUTED), "action": self.elevate_now},
            {"icon": "⚙", "label": "Ayarlar", "action": self._settings_dialog},
            {"icon": "🧹", "label": "Günlüğü temizle", "danger": True, "action": self._clear_log},
        ]

    def _open_actions_menu(self, widget=None) -> None:
        self._open_menu(
            0, 0,
            items=self._actions_items(),
            title="KILO  •  DİĞER İŞLEMLER",
            columns=1,
            anchor_widget=widget,
            prefer_up=True,
        )

    def _toggle_auto_entertain(self) -> None:
        """Kendiliğinden meme/gösteri akışını açar-kapatır."""
        value = not bool(self.cfg.get("auto_entertain", True))
        self.cfg["auto_entertain"] = value
        try:
            config.update(auto_entertain=value)
        except Exception:
            pass
        if value:
            self._entertain_next_at = time.time() + 10.0
            self.show_bubble("Otomatik eğlence açıldı: arada bir meme ve gösteri yapacağım.", 5000)
            self._chat_append("sys", "Otomatik eğlence: açık")
        else:
            self.show_bubble("Tamam, sakin duracağım.", 4000)
            self._chat_append("sys", "Otomatik eğlence: kapalı")

    def _toggle_focus(self) -> None:
        if self.store.focus_state().get("active"):
            self.stop_focus(completed=False)
        else:
            self.start_focus(25)

    def _update_focus_ui(self) -> None:
        state = self.store.focus_state()
        label = "Odak" if not state.get("active") else f"Odak {int(state['remaining'] // 60)}dk"
        try:
            if self.panel and self.panel.winfo_exists() and hasattr(self, "focus_btn"):
                self.focus_btn.config(text=label)
        except Exception:
            pass
        try:
            if self.chat and self.chat.winfo_exists() and state.get("active"):
                mins = int(state["remaining"] // 60) + 1
                self.chat_status.config(text=f"odak · {mins} dk", fg=AMBER)
        except Exception:
            pass

    def _tick_reminders(self, now: float) -> None:
        if now < self._reminder_scan_at:
            return
        self._reminder_scan_at = now + 5.0
        try:
            due = self.store.due_reminders(now)
        except Exception:
            return
        for item in due:
            text = str(item.get("text") or "")
            if not text:
                continue
            self.show_bubble(f"Hatırlatma: {text}", 10000)
            self.speak(f"Hatırlatma. {text}")
            self._chat_append("sys", f"Hatırlatma: {text}")
            self._celebrate()
        try:
            jobs = self.store.due_jobs(now)
        except Exception:
            jobs = []
        for job in jobs:
            task = str(job.get("task") or "").strip()
            if not task:
                continue
            self._chat_append("sys", f"Zamanlanmış görev çalışıyor: {task}")
            self.show_bubble(f"Zamanı geldi: {task[:70]}", 7000)
            self.speak("Zamanlanmış görev başlıyor.")
            self.manager.resume()
            self.store.bump("missions")
            self.orchestrator.submit(task)

        focus = self.store.focus_state()
        if focus.get("active"):
            if focus["remaining"] <= 0 and not self._focus_notified:
                self._focus_notified = True
                self.stop_focus(completed=True)
        elif self._focus_notified:
            self._focus_notified = False
        self._update_focus_ui()

    def _on_model_event(self, kind: str, model: str, detail: str = "") -> None:
        """Yönlendirici olaylarını arayüze taşır (arka plandan gelir, kuyruğa bırakır)."""
        self.events.put(("model_event", {"id": "-", "name": "-", "role": "-"},
                         {"kind": kind, "model": model, "detail": detail}))

    def _audio_startup_hint(self) -> None:
        """Ses yönlendirmesi şüpheliyse tek satırlık, doğru bilgi ver."""
        try:
            import sounddevice as _sd

            dev = stt.windows_default_output()
            if dev is None:
                return
            name = _sd.query_devices(dev)["name"]
            low = name.lower()
            looks_display = any(h in low for h in ("fhd", "hdmi", "display", "dp out", "monitör", "ips"))
            if not looks_display:
                return
            alt = None
            for cand in stt.output_devices():
                cl = cand["name"].lower()
                if any(h in cl for h in ("speaker", "hoparlör", "headphone", "kulaklık", "usb")):
                    if stt.probe_output(cand["index"]):
                        alt = cand["name"]
                        break
            if alt:
                msg = (
                    f"Ses notu: varsayılan çıkış monitör ({name[:30]}). "
                    f"Hoparlörden duymuyorsan Ses ayarları → '{alt[:32]}' seç."
                )
            else:
                msg = (
                    f"Ses notu: Windows varsayılan çıkışı monitör gibi görünüyor ({name[:30]}). "
                    "Ses duymuyorsan Windows'ta veya KILO → Ses ayarları'nda başka bir hoparlör seç."
                )
            self._chat_append("sys", msg)
        except Exception:
            pass

    def _audio_report(self) -> None:
        """Ses zincirini teşhis eder. Ağır cihaz testleri arka planda çalışır (UI donmaz)."""
        if not stt.HAS_AUDIO:
            self._chat_append("err", "sounddevice/numpy yüklü değil: pip install sounddevice numpy")
            return
        self._chat_append("sys", "Ses teşhisi başladı…")

        def worker() -> None:
            lines: list[str] = []
            try:
                cfg_dev = self.cfg.get("stt_device")
                dev = int(cfg_dev) if cfg_dev not in (None, "", "auto") else stt.default_device()
                rec = stt.Recorder(device=dev)
                floor = rec.calibrate(0.5)
                lines.append(f"Mikrofon: {dev} · gürültü {floor:.0f} · eşik {max(400.0, floor * 2.4):.0f}")
            except Exception as exc:
                lines.append(f"Mikrofon hatası: {exc}")
            try:
                import numpy as _np
                import sounddevice as _sd

                cfg_out = self.cfg.get("tts_device")
                chosen = int(cfg_out) if cfg_out not in (None, "", "auto") else stt.default_output_device()
                ok_dev = None
                for cand in [chosen] + [d["index"] for d in stt.output_devices()][:4]:
                    if cand is None:
                        continue
                    try:
                        with _sd.OutputStream(samplerate=48000, channels=1, dtype="float32", device=cand) as st:
                            st.write(_np.zeros((2400, 1), dtype="float32"))
                        ok_dev = cand
                        break
                    except Exception:
                        continue
                name = ""
                if ok_dev is not None:
                    try:
                        name = _sd.query_devices(ok_dev)["name"][:32]
                    except Exception:
                        name = ""
                lines.append(f"Hoparlör: seçili {chosen} → çalışan {ok_dev} {name}")
                if ok_dev is None:
                    lines.append("UYARI: hiçbir çıkış açılmadı; ses duyulmuyor olabilir.")
            except Exception as exc:
                lines.append(f"Hoparlör hatası: {exc}")
            lines.append("TTS: " + ("açık" if not self.speaker.muted else "kapalı") + f" · model {self.cfg.get('tts_model')}")
            if self.speaker.error:
                lines.append(f"Son hata: {self.speaker.error[:110]}")
            self.events.put(("sysmsg", {"id": "-", "name": "-", "role": "-"}, {"text": "Ses durumu:\n" + "\n".join(lines)}))

        threading.Thread(target=worker, name="kilo-audio-diag", daemon=True).start()

    def stop_current(self) -> bool:
        """Çalışan ajanları durdurur; acil stop gibi araçları kilitlemez."""
        running = [a for a in self.manager.agents.values() if a.running]
        if not running:
            return False
        for agent in running:
            agent.stop()
        self.speaker.stop()
        self._chat_append("sys", "Durduruldu: " + ", ".join(a.id for a in running))
        self._set_status("durduruldu", AMBER)
        self._refresh_agents()
        return True

    # ------------------------------------------------------------ voice
    def toggle_mute(self) -> None:
        muted = not self.speaker.muted
        self.speaker.set_muted(muted)
        self.cfg["tts_enabled"] = not muted
        try:
            config.update(tts_enabled=not muted)
        except Exception:
            pass
        self._update_speaker_ui()
        self._set_status("ses kapalı" if muted else "ses açık", MUTED if muted else ACCENT)
        if not muted:
            self.speaker.say("Sesim geri geldi.")

    def _update_speaker_ui(self) -> None:
        muted = self.speaker.muted
        try:
            if self.chat and self.chat.winfo_exists():
                self.speaker_btn.config(text="🔇" if muted else "🔊", fg=MUTED if muted else ACCENT)
        except Exception:
            pass
        try:
            if self.panel and self.panel.winfo_exists() and hasattr(self, "speaker_footer_btn"):
                self.speaker_footer_btn.config(text="Ses kapalı" if muted else "Ses açık")
        except Exception:
            pass

    def speak(self, text: str) -> None:
        if not self.speaker.muted:
            self.speaker.say(text)

    # ------------------------------------------------------------ conversation mode
    def toggle_conversation(self) -> None:
        if self._conv_enabled:
            self.stop_conversation()
        else:
            self.start_conversation()

    def start_conversation(self) -> None:
        if self._conv_enabled:
            return
        if not stt.HAS_AUDIO:
            self._chat_append("err", "Sohbet modu için mikrofon gerekli (pip install sounddevice)")
            return
        self._conv_enabled = True
        self._conv_stop.clear()
        self._set_status("sohbet modu · dinliyorum", GREEN)
        self._chat_append("sys", "Sohbet modu açıldı. Konuş, susunca cevap vereceğim. (Ctrl+Alt+Space kapatır)")
        self.show_bubble("Sohbet modu açık. Konuşmanı bekliyorum.", 7000)
        self.speak("Sohbet modu açık. Seni dinliyorum.")
        self._conv_thread = threading.Thread(target=self._conversation_loop, name="kilo-conv", daemon=True)
        self._conv_thread.start()
        self._update_conv_ui()
        self._touch()

    def stop_conversation(self, say: bool = True) -> None:
        if not self._conv_enabled:
            return
        self._conv_enabled = False
        self._conv_stop.set()
        self.speaker.stop()
        self._set_status("sohbet modu kapandı", MUTED)
        self._chat_append("sys", "Sohbet modu kapandı.")
        if say:
            self.speak("Sohbet modu kapandı.")
        self._update_conv_ui()

    def elevate_now(self) -> None:
        import admin

        if admin.is_admin():
            self._chat_append("sys", "Zaten yönetici modunda çalışıyorum.")
            self.speak("Zaten yönetici modundayım.")
            return
        self._chat_append("sys", "Yönetici olarak yeniden başlatmak için UAC onayı isteyeceğim.")
        self.speak("Yönetici izni istiyorum.")
        ok = admin.relaunch_as_admin("--replace")
        if ok:
            self.quit(restart=True)
        else:
            self._chat_append("err", "Yönetici izni verilmedi.")

    @staticmethod
    def _is_admin() -> bool:
        import admin

        try:
            return admin.is_admin()
        except Exception:
            return False

    def _admin_label(self) -> str:
        import admin

        return "yönetici" if admin.is_admin() else "kullanıcı"

    def _update_conv_ui(self) -> None:
        label = "Sohbeti bitir" if self._conv_enabled else "Sohbet modu"
        try:
            if self.panel and self.panel.winfo_exists() and hasattr(self, "conv_footer_btn"):
                self.conv_footer_btn.config(text=label)
        except Exception:
            pass
        try:
            if self.chat and self.chat.winfo_exists():
                self.chat_hint.config(
                    text="Sohbet modu açık · konuş · Esc kapat" if self._conv_enabled else "Enter gönder · mic ile konuş · Esc kapat"
                )
        except Exception:
            pass

    def _conversation_loop(self) -> None:
        wake = str(self.cfg.get("wake_word", "") or "").strip().lower()
        grace = 1.0
        while not self._conv_stop.is_set():
            try:
                # Kendi sesimizi duymayalım
                while self.speaker.speaking or self.speaker.level > 0.02:
                    if self._conv_stop.wait(0.2):
                        return
                    grace = 0.6
                if self._conv_stop.wait(grace):
                    return
                grace = 0.4

                if self.orchestrator.running or self._listening or self._transcribing:
                    if self._conv_stop.wait(0.4):
                        return
                    continue

                audio = self._conv_record()
                if audio is None or self._conv_stop.is_set():
                    continue
                self._transcribing = True
                try:
                    result = stt.transcribe(
                        self.cfg,
                        audio=audio,
                        language=str(self.cfg.get("stt_language", "tr") or "tr"),
                    )
                finally:
                    self._transcribing = False
                text = str(result.get("text") or "").strip()
                if not text or self._conv_stop.is_set():
                    continue

                hear = text
                low = text.lower()
                if wake and low.startswith(wake):
                    hear = text[len(wake):].lstrip(" ,.:;-")
                elif wake and wake in low:
                    hear = low.split(wake, 1)[1].lstrip(" ,.:;-")
                if not hear:
                    self.speak("Buradayım.")
                    continue

                self.events.put(
                    ("conv_heard", {"id": "K", "name": "Kilo", "role": "-"}, {"text": hear})
                )
            except Exception:
                if self._conv_stop.wait(0.8):
                    return

    def _conv_record(self):
        device = self.cfg.get("stt_device")
        recorder = stt.Recorder(device=device)
        try:
            return recorder.record_auto(
                max_seconds=float(self.cfg.get("stt_max_seconds", 20) or 20),
                silence_stop=float(self.cfg.get("stt_silence_stop", 1.05) or 1.05),
                min_speech=float(self.cfg.get("stt_min_speech", 0.9) or 0.9),
                rms_threshold=float(self.cfg.get("stt_rms", 400) or 400),
                no_speech_timeout=float(self.cfg.get("stt_no_speech_timeout", 3.0) or 3.0),
            )
        except Exception:
            return None

    def toggle_listen(self) -> None:
        """Mikrofonu açar/kapatır. Açıkken konuşma bitince kendiliğinden durur."""
        self._touch()
        if self._listening:
            try:
                if self._recorder is not None:
                    self._recorder.cancel()
            except Exception:
                pass
            self._listening = False
            self._set_status("iptal edildi", MUTED)
            self._update_mic_ui()
            return
        if not stt.HAS_AUDIO:
            self._chat_append("err", "Mikrofon için 'sounddevice' paketi gerekli: pip install sounddevice")
            self._set_status("mikrofon yok", RED)
            return
        if self._transcribing:
            self._set_status("hâlâ yazıya çeviriyorum…", AMBER)
            return
        self._listening = True
        self._update_mic_ui()
        self._set_status("dinliyorum…", GREEN)
        self.show_bubble("Dinliyorum… konuş, bitince kendim dururum.", 6000)
        self._listen_thread = threading.Thread(target=self._listen_worker, name="kilo-stt", daemon=True)
        self._listen_thread.start()

    def _listen_worker(self) -> None:
        cfg = self.cfg
        device = cfg.get("stt_device")
        audio = None
        error = ""
        try:
            recorder = stt.Recorder(device=device)
            self._recorder = recorder
            audio = recorder.record_auto(
                max_seconds=float(cfg.get("stt_max_seconds", 20) or 20),
            )
        except stt.STTError as exc:
            error = str(exc)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        finally:
            self._recorder = None
            self._listening = False

        if error:
            self.events.put(("stt", {"id": "K", "name": "Kilo", "role": "-"}, {"error": error}))
            return
        if audio is None:
            self.events.put(("stt", {"id": "K", "name": "Kilo", "role": "-"}, {"empty": True}))
            return

        self._transcribing = True
        self.events.put(("stt_status", {"id": "K", "name": "Kilo", "role": "-"}, {"text": "yazıya çeviriyorum…"}))
        try:
            result = stt.transcribe(
                cfg,
                audio=audio,
                language=str(cfg.get("stt_language", "tr") or "tr"),
            )
            self.events.put(
                ("stt", {"id": "K", "name": "Kilo", "role": "-"}, {"text": result.get("text", ""), "path": result.get("path")})
            )
        except Exception as exc:
            self.events.put(("stt", {"id": "K", "name": "Kilo", "role": "-"}, {"error": str(exc)}))
        finally:
            self._transcribing = False

    def _update_mic_ui(self) -> None:
        try:
            if self.chat and self.chat.winfo_exists():
                self.mic_btn.config(
                    text="Dur" if self._listening else "Mic",
                    fg=RED if self._listening else MUTED,
                )
        except Exception:
            pass
        try:
            if self.panel and self.panel.winfo_exists() and hasattr(self, "mic_footer_btn"):
                self.mic_footer_btn.config(
                    text="Dinlemeyi bitir" if self._listening else "Dinle",
                )
        except Exception:
            pass

    def _set_status(self, text: str, color: str = MUTED) -> None:
        try:
            if self.chat and self.chat.winfo_exists() and self.chat_status.winfo_exists():
                self.chat_status.config(text=text, fg=color)
        except Exception:
            pass
        try:
            if self.panel and self.panel.winfo_exists() and self.status_label.winfo_exists():
                self.status_label.config(text=text, fg=color)
        except Exception:
            pass

    def _insert_transcript(self, text: str) -> None:
        text = str(text or "").strip()
        if not text:
            return
        if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
            existing = self.chat_var.get().strip()
            self.chat_var.set((existing + " " + text).strip() if existing else text)
            self.chat_entry.icursor("end")
            self.chat_entry.focus_set()
        else:
            self.show_chat(focus=False)
            self.chat_var.set(text)
            self.chat_entry.icursor("end")
        self._last_chat_input = time.time()
        if self.cfg.get("stt_auto_send", False):
            self._chat_send()
        else:
            self._set_status("metne çevrildi · Enter ile gönder", ACCENT)
            self.show_bubble("Duydum: " + text[:160] + ("…" if len(text) > 160 else ""), 5000)

    # ------------------------------------------------------------ panel
    def show_panel(self) -> None:
        self._touch()
        if self.panel is None or not self.panel.winfo_exists():
            try:
                self._build_panel()
            except Exception:
                import traceback
                traceback.print_exc()
                raise
        self.panel.deiconify()
        self.panel.lift()
        try:
            self.panel.attributes("-topmost", True)
            self.panel.after(
                1600,
                lambda: self.panel.attributes("-topmost", False) if self.panel and self.panel.winfo_exists() else None,
            )
        except Exception:
            pass
        self._force_foreground(self.panel)
        try:
            self.mission_entry.focus_set()
        except Exception:
            pass

    def _force_foreground(self, win) -> None:
        """Pencereyi öne getirir.

        Sahte Alt tuşu göndermek Tk'yı menü moduna sokup olay döngüsünü kilitliyordu;
        bunun yerine ShowWindow + SetForegroundWindow + Tk focus_force kullanılır.
        """
        try:
            hwnd = int(win.wm_frame(), 16)
            user32.ShowWindow(hwnd, 5)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        try:
            win.focus_force()
        except Exception:
            pass

    def _build_panel(self) -> None:
        p = tk.Toplevel(self.root)
        self.panel = p
        p.title("KILO — Kontrol Merkezi")
        sw, sh = p.winfo_screenwidth(), p.winfo_screenheight()
        p.geometry(f"850x640+{max(0, (sw - 850) // 2)}+{max(0, (sh - 640) // 2)}")
        p.configure(bg=BG)
        try:
            p.iconbitmap(str(config.BASE_DIR / "mascot.ico"))
        except Exception:
            pass
        p.protocol("WM_DELETE_WINDOW", p.withdraw)
        p.minsize(720, 520)

        header = tk.Frame(p, bg=BG)
        header.pack(fill="x", padx=18, pady=(16, 8))
        logo_canvas = tk.Canvas(header, width=36, height=36, bg=BG, highlightthickness=0, bd=0)
        logo_canvas.pack(side="left", padx=(0, 10))
        icon_grid = sprites.render_mascot("happy", "smile")
        self._logo_photo = tk.PhotoImage(width=36, height=36)
        rows_n, cols_n = len(icon_grid), len(icon_grid[0])
        for r, row in enumerate(icon_grid):
            for c, color in enumerate(row):
                if color:
                    self._logo_photo.put(
                        color,
                        to=(c * 36 // cols_n, r * 36 // rows_n, (c + 1) * 36 // cols_n, (r + 1) * 36 // rows_n),
                    )
        logo_canvas.create_image(0, 0, anchor="nw", image=self._logo_photo)
        tk.Label(header, text="KILO", bg=BG, fg=ACCENT, font=("Consolas", 20, "bold")).pack(side="left")
        mode = "yönetici" if self._is_admin() else "kullanıcı"
        tk.Label(header, text=f"  kara kare ajan · {mode}", bg=BG, fg=MUTED, font=FONT).pack(side="left")
        self.model_box_var = tk.StringVar(value=str(self.cfg.get("model", "")))
        self.model_box = ttk.Combobox(
            header,
            textvariable=self.model_box_var,
            state="readonly",
            width=20,
            font=("Consolas", 9),
            style="Kilo.TCombobox",
        )
        self.model_box.pack(side="left", padx=(14, 0), ipady=2)
        self.model_box["values"] = self._model_candidates()
        self.model_box.bind("<<ComboboxSelected>>", lambda e: self.set_model(self.model_box_var.get()))

        self.profile_box_var = tk.StringVar(value="Otomatik algıla")
        self.profile_box = ttk.Combobox(
            header,
            textvariable=self.profile_box_var,
            state="readonly",
            width=16,
            font=("Segoe UI", 9),
            style="Kilo.TCombobox",
        )
        self.profile_box.pack(side="left", padx=(6, 0), ipady=2)
        self._profile_labels = {"auto": "Otomatik algıla"}
        for _k in router.PROFILE_ORDER:
            self._profile_labels[_k] = router.PROFILES[_k][0]
        self.profile_box["values"] = list(self._profile_labels.values())
        self.profile_box.bind("<<ComboboxSelected>>", self._on_profile_pick)
        self._refresh_profile_box()
        self.refresh_models_async()
        self.status_label = tk.Label(header, text="hazır", bg=BG, fg=MUTED, font=FONT)
        self.status_label.pack(side="right")
        stop_btn = tk.Button(
            header,
            text="DURDUR",
            command=self.halt,
            bg="#3a1216",
            fg="#ff8a93",
            activebackground="#5a1a20",
            activeforeground="#ffd0d4",
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            font=FONT_B,
            cursor="hand2",
        )
        stop_btn.pack(side="right", padx=(0, 12))

        style = ttk.Style(p)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Kilo.Treeview",
            background=CARD,
            fieldbackground=CARD,
            foreground=FG,
            rowheight=28,
            borderwidth=0,
            font=FONT,
        )
        style.configure("Kilo.Treeview.Heading", background=HEAD, foreground=MUTED, borderwidth=0, font=("Segoe UI", 9, "bold"))
        style.map("Kilo.Treeview", background=[("selected", "#1d3b34")], foreground=[("selected", ACCENT)])
        style.layout("Kilo.Treeview", [("Kilo.Treeview.treearea", {"sticky": "nswe"})])
        style.configure(
            "Kilo.TCombobox",
            fieldbackground=CARD,
            background=CARD,
            foreground=FG,
            arrowcolor=MUTED,
            bordercolor=BORDER,
            lightcolor=CARD,
            darkcolor=CARD,
            selectbackground=CARD,
            selectforeground=FG,
            padding=4,
        )
        style.map(
            "Kilo.TCombobox",
            fieldbackground=[("readonly", CARD)],
            foreground=[("readonly", FG)],
            background=[("readonly", CARD)],
            bordercolor=[("focus", ACCENT)],
        )
        style.configure(
            "Kilo.Vertical.TScrollbar",
            background=CARD,
            troughcolor="#08080b",
            bordercolor="#08080b",
            arrowcolor=MUTED,
            gripcount=0,
            relief="flat",
        )

        mid = tk.Frame(p, bg=BG)
        mid.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        tree_frame = tk.Frame(mid, bg=BG)
        tree_frame.pack(fill="x", pady=(0, 8))
        self.tree = ttk.Treeview(
            tree_frame,
            columns=("id", "name", "team", "role", "status", "last"),
            show="headings",
            height=8,
            style="Kilo.Treeview",
        )
        for col, label, width in (
            ("id", "ID", 46),
            ("name", "Ad", 128),
            ("team", "Takım", 96),
            ("role", "Rol", 96),
            ("status", "Durum", 84),
            ("last", "Son işlem", 300),
        ):
            self.tree.heading(col, text=label, anchor="w")
            self.tree.column(col, width=width, anchor="w", stretch=(col == "last"))
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Button-3>", self._on_tree_menu)

        self.tree_menu = tk.Menu(
            p,
            tearoff=0,
            bg=CARD,
            fg=FG,
            activebackground=ACCENT,
            activeforeground="#04120f",
            bd=0,
            font=FONT,
        )
        self.tree_menu.add_command(label="Bu ajanı durdur", command=lambda: self._stop_selected(team=False))
        self.tree_menu.add_command(label="Takımı durdur", command=lambda: self._stop_selected(team=True))
        self.tree_menu.add_separator()
        self.tree_menu.add_command(label="Bu ajana görev ver", command=lambda: self._focus_selected(team=False))
        self.tree_menu.add_command(label="Takıma görev ver", command=lambda: self._focus_selected(team=True))

        log_frame = tk.Frame(mid, bg=CARD)
        log_frame.pack(fill="both", expand=True)
        self.log = tk.Text(
            log_frame,
            bg="#08080b",
            fg=FG,
            insertbackground=FG,
            font=MONO,
            wrap="word",
            relief="flat",
            padx=12,
            pady=10,
            state="disabled",
            height=12,
        )
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview, style="Kilo.Vertical.TScrollbar")
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.tag_configure("user", foreground=BLUE)
        self.log.tag_configure("kilo", foreground=ACCENT)
        self.log.tag_configure("agent", foreground=GREEN)
        self.log.tag_configure("tool", foreground="#6f6f80")
        self.log.tag_configure("err", foreground=RED)
        self.log.tag_configure("sys", foreground=AMBER)

        mission = tk.Frame(p, bg=BG)
        mission.pack(fill="x", padx=18, pady=(0, 6))
        self.target_var = tk.StringVar(value="K · Kilo (maskot)")
        self.target_box = ttk.Combobox(
            mission,
            textvariable=self.target_var,
            state="readonly",
            width=21,
            font=("Segoe UI", 9),
            style="Kilo.TCombobox",
        )
        self.target_box.pack(side="left", ipady=3)
        self.mission_var = tk.StringVar()
        entry_wrap = tk.Frame(mission, bg=BORDER)
        entry_wrap.pack(side="left", fill="x", expand=True, padx=8)
        self.mission_entry = tk.Entry(
            entry_wrap,
            textvariable=self.mission_var,
            bg=CARD,
            fg=FG,
            insertbackground=ACCENT,
            relief="flat",
            font=FONT,
            bd=0,
        )
        self.mission_entry.pack(fill="x", expand=True, padx=1, pady=1, ipady=6)
        self.mission_entry.bind("<Return>", lambda e: self._send_mission())
        self.mission_entry.bind("<FocusIn>", lambda e: entry_wrap.configure(bg=ACCENT))
        self.mission_entry.bind("<FocusOut>", lambda e: entry_wrap.configure(bg=BORDER))
        send_btn = tk.Button(
            mission,
            text="Gönder",
            command=self._send_mission,
            bg=ACCENT,
            fg="#04120f",
            activebackground="#7dffe4",
            activeforeground="#04120f",
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=FONT_B,
            cursor="hand2",
        )
        send_btn.pack(side="left")

        footer = tk.Frame(p, bg=BG)
        footer.pack(fill="x", padx=18, pady=(0, 16))
        for text, cmd in (
            ("+ Yeni ajan", self._new_agent_dialog),
            ("+ Takım kur", self._new_team_dialog),
        ):
            self._small_button(footer, text, cmd).pack(side="left", padx=(0, 8))
        self.mic_footer_btn = self._small_button(footer, "Dinle", self.toggle_listen)
        self.mic_footer_btn.pack(side="left", padx=(0, 8))
        self.conv_footer_btn = self._small_button(footer, "Sohbet modu", self.toggle_conversation)
        self.conv_footer_btn.pack(side="left", padx=(0, 8))
        self.focus_btn = self._small_button(footer, "Odak", lambda: self._toggle_focus())
        self.focus_btn.pack(side="left", padx=(0, 8))
        self._small_button(footer, "Planla", self._plan_dialog).pack(side="left", padx=(0, 8))
        more = self._small_button(footer, "Diğer ▾", lambda: self._open_actions_menu(more))
        more.pack(side="left", padx=(0, 8))

        tk.Label(footer, text="Acil stop: Ctrl+Alt+Shift+K", bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(side="right")

        self._refresh_targets()
        self._refresh_agents()
        try:
            self.model_box["values"] = self._model_candidates()
        except Exception:
            pass
        self._log("sys", "KILO hazır. Soldaki maskota tıkla, sağ tık menüsünü kullan veya doğrudan görev yaz.")

    def _small_button(self, parent, text: str, cmd) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=cmd,
            bg=CARD,
            fg=FG,
            activebackground=BORDER,
            activeforeground=ACCENT,
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            font=("Segoe UI", 9),
            cursor="hand2",
        )

    def _on_tree_menu(self, event) -> None:
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
        items = [
            {"section": "AJAN KONTROLÜ"},
            {"icon": "⚡", "label": "Bu ajana görev ver", "action": lambda: self._focus_selected(team=False)},
            {"icon": "👥", "label": "Takıma görev ver", "action": lambda: self._focus_selected(team=True)},
            {"separator": True},
            {"icon": "■", "label": "Bu ajanı durdur", "danger": True, "action": lambda: self._stop_selected(team=False)},
            {"icon": "⛔", "label": "Takımı durdur", "danger": True, "action": lambda: self._stop_selected(team=True)},
        ]
        self._open_menu(event.x_root, event.y_root, items=items, title="AJAN İŞLEMLERİ", columns=1)

    def _selected_agent(self):
        sel = self.tree.selection()
        return self.manager.get(sel[0]) if sel else None

    def _stop_selected(self, team: bool = False) -> None:
        agent = self._selected_agent()
        if not agent:
            return
        if team and agent.team:
            result = self.manager.stop_agent(f"team:{agent.team}")
            self._log("err", f"■ Takım durduruldu: {agent.team} ({', '.join(result.get('stopped', []))})")
        else:
            self.manager.stop_agent(agent.id)
            self._log("err", f"■ {agent.id} durduruldu.")
        self._refresh_agents()

    def _focus_selected(self, team: bool = False) -> None:
        agent = self._selected_agent()
        if not agent:
            return
        if team and agent.team:
            label = f"team:{agent.team}"
        else:
            label = f"{agent.id} · {agent.name}"
        if label in self.target_box["values"]:
            self.target_var.set(label)
        self.mission_entry.focus_set()

    def _on_tree_select(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        aid = sel[0]
        agent = self.manager.get(aid)
        if agent:
            label = f"{agent.id} · {agent.name}"
            if label in self.target_box["values"]:
                self.target_var.set(label)

    def _refresh_targets(self) -> None:
        if not self.panel or not hasattr(self, "target_box"):
            return
        values = ["K · Kilo (maskot)"]
        for team in self.manager.teams():
            values.append(f"team:{team['team']}")
        values += [f"{a.id} · {a.name}" for a in self.manager.agents.values() if not a.orchestrator]
        self.target_box["values"] = values
        if self.target_var.get() not in values:
            self.target_var.set(values[0])

    def _refresh_agents(self) -> None:
        if not self.panel or not hasattr(self, "tree"):
            return
        try:
            selected = self.tree.selection()
            self.tree.delete(*self.tree.get_children())
            for a in self.manager.agents.values():
                last = a.last_action or a.task or ""
                self.tree.insert(
                    "",
                    "end",
                    iid=a.id,
                    values=(
                        a.id,
                        a.name,
                        a.team or "—",
                        a.role,
                        STATUS_TR.get(a.status, a.status),
                        last[:70],
                    ),
                )
            if selected:
                existing = [s for s in selected if self.tree.exists(s)]
                if existing:
                    self.tree.selection_set(existing)
        except Exception:
            pass

    def _clear_log(self) -> None:
        try:
            self.log.configure(state="normal")
            self.log.delete("1.0", "end")
            self.log.configure(state="disabled")
        except Exception:
            pass

    # ------------------------------------------------------------ actions
    def _send_mission(self) -> None:
        text = self.mission_var.get().strip()
        if not text:
            return
        self.mission_var.set("")
        self.send_text(text)

    def send_text(self, text: str, target_id: str | None = None) -> None:
        text = str(text).strip()
        if not text:
            return
        self._touch()
        self.manager.resume()
        if target_id is None:
            target = self.target_var.get() if self.panel and hasattr(self, "target_var") else "K · Kilo (maskot)"
            # Takım adları boşluk içerebilir: "team:Saha Ekibi" bütün olarak korunmalı.
            aid = target if target.lower().startswith("team:") else target.split(" ")[0]
        else:
            aid = str(target_id)
        self._log("user", f"Sen → {aid}: {text}")
        self._roam_target = None
        self._roam_pause_until = time.time() + 0.2

        team_name = self.manager._team_ref(aid)
        if team_name:
            result = self.manager.tell(aid, text)
            members = result.get("members") or []
            self._chat_append("user", f"{text}  (takım: {team_name})")
            if not members:
                self._chat_append("err", f"Takım bulunamadı: {team_name}")
            if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
                self.chat_status.config(text=f"takım {team_name} · {len(members)} ajan", fg=AMBER)
            return

        agent = self.orchestrator if aid == "K" else self.manager.get(aid)
        if not agent:
            agent = self.orchestrator
        label = "" if agent is self.orchestrator else f" → {agent.id}"
        self._chat_append("user", text + label)
        agent.submit(text)
        if self.chat and self.chat.winfo_exists() and self.chat.winfo_ismapped():
            self.chat_status.config(text=f"{agent.id} düşünüyor…", fg=AMBER)

    def halt(self) -> None:
        had_running = any(a.running for a in self.manager.agents.values())
        self._halt_until = time.time() + (14.0 if had_running else 0.0)
        self.manager.halt_all()
        try:
            self._ghost_shown = False
            self.ghost.withdraw()
        except Exception:
            pass

    def _open_shot(self) -> None:
        if pc.Guard.last_shot and os.path.exists(pc.Guard.last_shot):
            try:
                os.startfile(pc.Guard.last_shot)
            except Exception:
                pass
        else:
            shot = pc.capture()
            try:
                os.startfile(shot["path"])
            except Exception:
                pass

    def _new_agent_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("Yeni ajan")
        win.configure(bg=BG)
        win.geometry(f"360x220+{self.panel.winfo_x() + 200}+{self.panel.winfo_y() + 150}")
        win.transient(self.panel)

        fields = {}
        for i, (key, label, default) in enumerate(
            (("name", "Ad", f"Ajan {len(self.manager.agents)}"), ("role", "Rol", "genel"), ("task", "İlk görev", ""))
        ):
            tk.Label(win, text=label, bg=BG, fg=MUTED, font=FONT).grid(row=i, column=0, sticky="w", padx=14, pady=(14 if i == 0 else 6, 0))
            var = tk.StringVar(value=default)
            entry = tk.Entry(win, textvariable=var, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat", font=FONT)
            entry.grid(row=i, column=1, sticky="we", padx=(8, 14), pady=(14 if i == 0 else 6, 0), ipady=5)
            fields[key] = var
        win.grid_columnconfigure(1, weight=1)

        def create():
            task = fields["task"].get().strip()
            agent = self.manager.create_agent(fields["name"].get().strip() or "Ajan", fields["role"].get().strip() or "genel")
            if task:
                agent.submit(task)
            self._refresh_targets()
            self._refresh_agents()
            win.destroy()

        tk.Button(
            win,
            text="Oluştur",
            command=create,
            bg=ACCENT,
            fg="#04120f",
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=FONT_B,
            cursor="hand2",
        ).grid(row=3, column=1, sticky="e", padx=14, pady=14)

    def _new_team_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("Takım kur")
        win.configure(bg=BG)
        win.geometry(f"460x330+{self.panel.winfo_x() + 170}+{self.panel.winfo_y() + 90}")
        win.transient(self.panel)

        rows = (
            ("team", "Takım adı", f"Takım {len(self.manager.teams()) + 1}"),
            ("count", "Ajan sayısı (1-8)", "3"),
            ("roles", "Roller (virgülle)", "araştırmacı, uygulayıcı, denetçi"),
            ("mission", "Ortak görev", ""),
            ("model", "Model (boş = varsayılan)", ""),
        )
        fields = {}
        for i, (key, label, default) in enumerate(rows):
            tk.Label(win, text=label, bg=BG, fg=MUTED, font=FONT).grid(
                row=i, column=0, sticky="w", padx=14, pady=(14 if i == 0 else 6, 0)
            )
            var = tk.StringVar(value=default)
            entry = tk.Entry(win, textvariable=var, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat", font=FONT)
            entry.grid(
                row=i, column=1, sticky="we", padx=(8, 14), pady=(14 if i == 0 else 6, 0), ipady=5
            )
            fields[key] = var
        win.grid_columnconfigure(1, weight=1)

        hint = tk.Label(
            win,
            text="Ajanlar aynı görevle paralel başlar; panelden takımı seçip ek talimat gönderebilirsin.",
            bg=BG,
            fg="#5c5c6e",
            font=("Segoe UI", 8),
            wraplength=420,
            justify="left",
        )
        hint.grid(row=len(rows), column=0, columnspan=2, sticky="w", padx=14, pady=(10, 0))

        def create():
            try:
                count = max(1, min(8, int(fields["count"].get().strip() or "3")))
            except ValueError:
                count = 3
            roles = [r.strip() for r in fields["roles"].get().split(",") if r.strip()]
            result = self.manager.spawn_team(
                team=fields["team"].get().strip(),
                mission=fields["mission"].get().strip() or "Takım görevini orkestratörden bekle.",
                count=count,
                roles=roles,
                model=fields["model"].get().strip() or None,
                parent=self.orchestrator,
            )
            names = ", ".join(a["id"] for a in result.get("agents", []))
            self._log("sys", f"Takım kuruldu: {result.get('team')} → {names}")
            self._chat_append("sys", f"+ Takım kuruldu: {result.get('team')} ({names})")
            self._refresh_targets()
            self._refresh_agents()
            win.destroy()

        tk.Button(
            win,
            text="Takımı başlat",
            command=create,
            bg=ACCENT,
            fg="#04120f",
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=FONT_B,
            cursor="hand2",
        ).grid(row=len(rows) + 1, column=1, sticky="e", padx=14, pady=14)

    def _plan_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("Görev planla")
        win.configure(bg=BG)
        win.geometry(f"480x300+{self.panel.winfo_x() + 190}+{self.panel.winfo_y() + 130}")
        win.transient(self.panel)

        tk.Label(win, text="Görev", bg=BG, fg=MUTED, font=FONT).pack(anchor="w", padx=14, pady=(14, 4))
        task_var = tk.StringVar()
        task_entry = tk.Entry(
            win, textvariable=task_var, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat", font=FONT
        )
        task_entry.pack(fill="x", padx=14, ipady=6)

        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=14, pady=(10, 0))
        tk.Label(row, text="Kaç dakika sonra", bg=BG, fg=MUTED, font=FONT).pack(side="left")
        minutes_var = tk.StringVar(value="30")
        tk.Entry(
            row, textvariable=minutes_var, width=6, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat"
        ).pack(side="left", padx=8, ipady=3)
        repeat_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            row, text="Aynı aralıkla tekrarla", variable=repeat_var, bg=BG, fg=FG, selectcolor=CARD,
            activebackground=BG, activeforeground=ACCENT, font=("Segoe UI", 9), highlightthickness=0,
        ).pack(side="left", padx=(6, 0))

        status = tk.Label(win, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        status.pack(fill="x", padx=14, pady=(10, 0))

        def create() -> None:
            task = task_var.get().strip()
            if not task:
                status.config(text="Görev boş olamaz.", fg=RED)
                return
            try:
                minutes = max(0.1, float(minutes_var.get().replace(",", ".")))
            except ValueError:
                minutes = 30.0
            job = self.store.add_job(task, minutes, bool(repeat_var.get()))
            if not job:
                status.config(text="Plan kurulamadı.", fg=RED)
                return
            self._chat_append("sys", f"Planlandı: {task} · {minutes:g} dk sonra")
            self.show_bubble(f"Tamam, {minutes:g} dk sonra yapacağım.", 4000)
            win.destroy()

        task_entry.bind("<Return>", lambda e: create())
        btns = tk.Frame(win, bg=BG)
        btns.pack(fill="x", padx=14, pady=12)
        self._small_button(btns, "Planları gör", lambda: (win.destroy(), self.handle_command("/planlar"))).pack(side="left")
        tk.Button(
            btns, text="Planla", command=create, bg=ACCENT, fg="#04120f", relief="flat", bd=0,
            padx=18, pady=6, font=FONT_B, cursor="hand2",
        ).pack(side="right")
        task_entry.focus_set()

    def _notes_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("Notlar ve hatırlatıcılar")
        win.configure(bg=BG)
        win.geometry(f"620x520+{self.panel.winfo_x() + 120}+{self.panel.winfo_y() + 60}")
        win.transient(self.panel)

        tk.Label(win, text="Yeni not", bg=BG, fg=MUTED, font=FONT).pack(anchor="w", padx=14, pady=(14, 4))
        entry_row = tk.Frame(win, bg=BG)
        entry_row.pack(fill="x", padx=14)
        note_var = tk.StringVar()
        note_entry = tk.Entry(
            entry_row, textvariable=note_var, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat", font=FONT
        )
        note_entry.pack(side="left", fill="x", expand=True, ipady=5)
        tk.Button(
            entry_row, text="Not ekle", command=lambda: add_note(), bg=ACCENT, fg="#04120f",
            relief="flat", bd=0, padx=12, pady=4, font=FONT_B, cursor="hand2",
        ).pack(side="left", padx=(6, 0))

        rem_row = tk.Frame(win, bg=BG)
        rem_row.pack(fill="x", padx=14, pady=(8, 0))
        tk.Label(rem_row, text="Hatırlat", bg=BG, fg=MUTED, font=FONT).pack(side="left")
        minutes_var = tk.StringVar(value="10")
        tk.Entry(rem_row, textvariable=minutes_var, width=5, bg=CARD, fg=FG, insertbackground=ACCENT,
                 relief="flat").pack(side="left", padx=6, ipady=3)
        tk.Label(rem_row, text="dk sonra:", bg=BG, fg=MUTED, font=FONT).pack(side="left")
        rem_text = tk.StringVar()
        tk.Entry(rem_row, textvariable=rem_text, bg=CARD, fg=FG, insertbackground=ACCENT,
                 relief="flat").pack(side="left", fill="x", expand=True, padx=6, ipady=3)
        tk.Button(
            rem_row, text="Kur", command=lambda: add_reminder(), bg=CARD, fg=FG,
            relief="flat", bd=0, padx=12, pady=4, font=("Segoe UI", 9), cursor="hand2",
        ).pack(side="left")

        body = tk.Frame(win, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=(10, 6))
        box = tk.Text(
            body, bg="#08080b", fg=FG, font=MONO, wrap="word", relief="flat",
            padx=10, pady=8, state="disabled", highlightthickness=0,
        )
        box.pack(side="left", fill="both", expand=True)
        bar = ttk.Scrollbar(body, orient="vertical", command=box.yview, style="Kilo.Vertical.TScrollbar")
        box.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")

        def refresh() -> None:
            notes = self.store.notes()
            rems = self.store.reminders()
            now = time.time()
            lines = ["NOTLAR", "------"]
            if notes:
                lines += [f"#{n['id']}  {n['at']}  {n['text']}" for n in notes]
            else:
                lines.append("(henüz not yok)")
            lines += ["", "HATIRLATICILAR", "-------------"]
            if rems:
                lines += [
                    f"#{r['id']}  {max(0, int((float(r['due']) - now) / 60))} dk  {r['text']}" for r in rems
                ]
            else:
                lines.append("(bekleyen yok)")
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.insert("1.0", "\n".join(lines))
            box.configure(state="disabled")

        def add_note() -> None:
            text = note_var.get().strip()
            if not text:
                return
            self.store.add_note(text)
            note_var.set("")
            self._chat_append("sys", f"Not kaydedildi: {text}")
            refresh()

        def add_reminder() -> None:
            text = rem_text.get().strip()
            if not text:
                return
            try:
                minutes = float(minutes_var.get().replace(",", "."))
            except ValueError:
                minutes = 10
            self.store.add_reminder(text, minutes)
            rem_text.set("")
            refresh()
            self.show_bubble(f"{minutes:g} dk sonra hatırlatacağım.", 3000)

        note_entry.bind("<Return>", lambda e: add_note())
        refresh()
        win.after(3000, refresh)

    def _stats_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("İstatistikler")
        win.configure(bg=BG)
        win.geometry(f"480x440+{self.panel.winfo_x() + 200}+{self.panel.winfo_y() + 100}")
        win.transient(self.panel)

        data = self.store.stats()
        focus = self.store.focus_state()
        rows = [
            ("Görev", data.get("missions", 0)),
            ("Araç çağrısı", data.get("tool_calls", 0)),
            ("Sesli komut", data.get("voice_commands", 0)),
            ("Sesli yanıt", data.get("spoken_replies", 0)),
            ("Işınlanma", data.get("teleports", 0)),
            ("Gösteri", data.get("shows", 0)),
            ("Meme", data.get("memes", 0)),
            ("Oyun", data.get("games", 0)),
            ("Dinlenme", data.get("rests", 0)),
            ("Okşama", data.get("pettings", 0)),
            ("Odak dakikası", data.get("focus_minutes", 0)),
            ("Tamamlanan odak", focus.get("completed", 0)),
            ("API isteği", data.get("requests", 0)),
            ("Giren token", data.get("tokens_in", 0)),
            ("Çıkan token", data.get("tokens_out", 0)),
            ("Not", len(self.store.notes())),
            ("Bekleyen hatırlatıcı", len(self.store.reminders())),
        ]
        for i, (label, value) in enumerate(rows):
            tk.Label(win, text=label, bg=BG, fg=MUTED, font=FONT).grid(row=i, column=0, sticky="w", padx=16, pady=5)
            tk.Label(win, text=str(value), bg=BG, fg=ACCENT, font=("Consolas", 12, "bold")).grid(
                row=i, column=1, sticky="e", padx=16, pady=5
            )
        seen = data.get("windows_seen") or []
        if seen:
            tk.Label(
                win,
                text="Görülen uygulamalar: " + ", ".join(seen[-8:]),
                bg=BG, fg="#5c5c6e", font=("Segoe UI", 8), wraplength=430, justify="left",
            ).grid(row=len(rows), column=0, columnspan=2, sticky="w", padx=16, pady=(10, 0))
        win.grid_columnconfigure(1, weight=1)

    def _voice_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("Ses ayarları")
        win.configure(bg=BG)
        win.geometry(f"580x520+{self.panel.winfo_x() + 140}+{self.panel.winfo_y() + 50}")
        win.transient(self.panel)

        cols = tk.Frame(win, bg=BG)
        cols.pack(fill="both", expand=True, padx=14, pady=(12, 0))
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)

        mic_col = tk.Frame(cols, bg=BG)
        mic_col.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(mic_col, text="Mikrofon (giriş)", bg=BG, fg=MUTED, font=FONT).pack(anchor="w", pady=(0, 4))
        listbox = tk.Listbox(
            mic_col, bg=CARD, fg=FG, selectbackground="#1d3b34", selectforeground=ACCENT,
            relief="flat", bd=0, highlightthickness=0, font=("Segoe UI", 9), height=7,
        )
        listbox.pack(fill="both", expand=True)

        spk_col = tk.Frame(cols, bg=BG)
        spk_col.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(spk_col, text="Hoparlör (çıkış)", bg=BG, fg=MUTED, font=FONT).pack(anchor="w", pady=(0, 4))
        outbox = tk.Listbox(
            spk_col, bg=CARD, fg=FG, selectbackground="#1d3b34", selectforeground=ACCENT,
            relief="flat", bd=0, highlightthickness=0, font=("Segoe UI", 9), height=7,
        )
        outbox.pack(fill="both", expand=True)

        devices = stt.input_devices()
        listbox.insert("end", "otomatik (en iyi mikrofon)")
        for dev in devices:
            listbox.insert("end", f"{dev['index']:>3} · {dev['name'][:40]}")

        outputs = stt.output_devices()
        outbox.insert("end", "otomatik (en iyi hoparlör)")
        for dev in outputs:
            outbox.insert("end", f"{dev['index']:>3} · {dev['name'][:40]}")

        current = self.cfg.get("stt_device")
        picked = [None]
        try:
            resolved = stt.resolve_input(current) if current not in (None, "", "auto") else None
            if resolved is not None:
                idx = next((i for i, d in enumerate(devices) if d["index"] == resolved), None)
                if idx is not None:
                    listbox.selection_set(idx + 1)
                    picked[0] = devices[idx]["name"]
        except Exception:
            pass
        if not listbox.curselection():
            listbox.selection_set(0)

        current_out = self.cfg.get("tts_device")
        picked_out = [None]
        try:
            resolved_out = stt.resolve_output(current_out) if current_out not in (None, "", "auto") else None
            if resolved_out is not None:
                idx = next((i for i, d in enumerate(outputs) if d["index"] == resolved_out), None)
                if idx is not None:
                    outbox.selection_set(idx + 1)
                    picked_out[0] = outputs[idx]["name"]
        except Exception:
            pass
        if not outbox.curselection():
            outbox.selection_set(0)

        def on_pick(_e=None):
            sel = listbox.curselection()
            picked[0] = None if (not sel or sel[0] == 0) else devices[sel[0] - 1]["name"]

        def on_pick_out(_e=None):
            sel = outbox.curselection()
            picked_out[0] = None if (not sel or sel[0] == 0) else outputs[sel[0] - 1]["name"]

        listbox.bind("<<ListboxSelect>>", on_pick)
        outbox.bind("<<ListboxSelect>>", on_pick_out)

        opts = tk.Frame(win, bg=BG)
        opts.pack(fill="x", padx=14, pady=(10, 0))
        auto_var = tk.BooleanVar(value=bool(self.cfg.get("stt_auto_send", False)))
        tk.Checkbutton(
            opts,
            text="Duyduğumu hemen gönder (kapalıysa metin kutuya yazılır)",
            variable=auto_var,
            bg=BG,
            fg=FG,
            selectcolor=CARD,
            activebackground=BG,
            activeforeground=ACCENT,
            font=("Segoe UI", 9),
            anchor="w",
            highlightthickness=0,
        ).pack(anchor="w")

        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=14, pady=(8, 0))
        tk.Label(row, text="Dil", bg=BG, fg=MUTED, font=FONT).pack(side="left")
        lang_var = tk.StringVar(value=str(self.cfg.get("stt_language", "tr")))
        tk.Entry(row, textvariable=lang_var, width=6, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat").pack(side="left", padx=6, ipady=3)
        tk.Label(row, text="Model", bg=BG, fg=MUTED, font=FONT).pack(side="left", padx=(14, 0))
        model_var = tk.StringVar(value=str(self.cfg.get("stt_model", "qwen3-asr-1.7b")))
        tk.Entry(row, textvariable=model_var, width=18, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat").pack(side="left", padx=6, ipady=3)

        status = tk.Label(win, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        status.pack(fill="x", padx=14, pady=(10, 0))

        def test_record():
            dev = picked[0]
            status.config(text="2 saniye kaydediliyor… konuş", fg=AMBER)
            win.update_idletasks()

            def worker():
                try:
                    rec = stt.Recorder(device=dev)
                    audio = rec.record_auto(max_seconds=8, silence_stop=1.0)
                    if audio is None:
                        floor = round(getattr(rec, "noise_floor", 0))
                        thr = round(getattr(rec, "threshold", 0))
                        peak = round(getattr(rec, "peak_rms", 0))
                        msg = (
                            f"Ses algılanmadı (gürültü {floor} · eşik {thr} · duyulan tepe {peak}). "
                            "Mikrofona yaklaş ya da Ses ayarları'ndan başka mikrofon seç."
                        )
                        win.after(0, lambda: status.config(text=msg, fg=RED))
                        return
                    out = stt.transcribe(self.cfg, audio=audio, language=lang_var.get().strip() or "tr")
                    text = out.get("text") or "(boş)"
                    win.after(0, lambda: status.config(text="Duydum: " + text[:120], fg=ACCENT))
                except Exception as exc:
                    err_text = f"Hata: {exc}"
                    win.after(0, lambda m=err_text: status.config(text=m, fg=RED))

            threading.Thread(target=worker, daemon=True).start()

        tts_row = tk.Frame(win, bg=BG)
        tts_row.pack(fill="x", padx=14, pady=(10, 0))
        tts_on = tk.BooleanVar(value=bool(self.cfg.get("tts_enabled", True)))
        tk.Checkbutton(
            tts_row,
            text="Sesli yanıt (TTS)",
            variable=tts_on,
            bg=BG,
            fg=FG,
            selectcolor=CARD,
            activebackground=BG,
            activeforeground=ACCENT,
            font=("Segoe UI", 9),
            highlightthickness=0,
        ).pack(side="left")
        tk.Label(tts_row, text="Ses", bg=BG, fg=MUTED, font=FONT).pack(side="left", padx=(14, 0))
        voice_var = tk.StringVar(value=str(self.cfg.get("tts_voice", "default")))
        tk.Entry(tts_row, textvariable=voice_var, width=9, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat").pack(side="left", padx=6, ipady=3)
        tk.Label(tts_row, text="Hız", bg=BG, fg=MUTED, font=FONT).pack(side="left", padx=(8, 0))
        speed_var = tk.StringVar(value=str(self.cfg.get("tts_speed", 1.0)))
        tk.Entry(tts_row, textvariable=speed_var, width=5, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat").pack(side="left", padx=6, ipady=3)

        btns = tk.Frame(win, bg=BG)
        btns.pack(fill="x", padx=14, pady=12)
        self._small_button(btns, "Test et", test_record).pack(side="left")
        def test_speaker() -> None:
            previous = self.cfg.get("tts_device")
            self.cfg["tts_device"] = picked_out[0]
            status.config(text="Hoparlör deneniyor…", fg=AMBER)
            win.update_idletasks()

            def worker() -> None:
                try:
                    self.speaker.say("Merhaba, ben Kilo. Bu benim sesim.")
                    if self.speaker.error:
                        err = self.speaker.error
                        win.after(0, lambda: status.config(text=f"Ses çalınamadı: {err[:110]}", fg=RED))
                    else:
                        dev = self.speaker.last_device
                        label = "Windows varsayılanı" if dev == "windows-default" else f"cihaz {dev}"
                        win.after(0, lambda: status.config(text=f"Çalındı ({label}). Duydun mu?", fg=ACCENT))
                finally:
                    self.cfg["tts_device"] = previous

            threading.Thread(target=worker, daemon=True).start()

        def diagnose() -> None:
            status.config(text="Teşhis ediliyor…", fg=AMBER)
            win.update_idletasks()

            def worker() -> None:
                lines = []
                try:
                    mic = picked[0] if picked[0] is not None else stt.default_device()
                    rec = stt.Recorder(device=picked[0])
                    floor = rec.calibrate(0.5)
                    lines.append(f"Mikrofon: {mic} · gürültü {floor:.0f} · eşik {max(400.0, floor * 2.4):.0f}")
                except Exception as exc:
                    lines.append(f"Mikrofon hatası: {exc}")
                try:
                    outs = stt.output_devices()
                    chosen = picked_out[0] if picked_out[0] is not None else stt.default_output_device()
                    ok_dev = None
                    import numpy as _np
                    import sounddevice as _sd

                    for cand in [chosen] + [d["index"] for d in outs][:6]:
                        if cand is None:
                            continue
                        try:
                            with _sd.OutputStream(samplerate=48000, channels=1, dtype="float32", device=cand) as st:
                                st.write(_np.zeros((2400, 1), dtype="float32"))
                            ok_dev = cand
                            break
                        except Exception:
                            continue
                    lines.append(f"Hoparlör: seçili {chosen} · açılabilen {ok_dev}")
                    if ok_dev is None:
                        lines.append("UYARI: hiçbir çıkış cihazı açılamadı — ses duyulmaz.")
                except Exception as exc:
                    lines.append(f"Hoparlör hatası: {exc}")
                if not stt.HAS_AUDIO:
                    lines.append("UYARI: sounddevice/numpy yüklü değil.")
                text = " | ".join(lines)
                win.after(0, lambda: status.config(text=text[:240], fg=AMBER))

            threading.Thread(target=worker, daemon=True).start()

        self._small_button(btns, "Sesi dene", test_speaker).pack(side="left", padx=(8, 0))
        self._small_button(btns, "Teşhis", diagnose).pack(side="left", padx=(8, 0))

        def save():
            self.cfg["tts_enabled"] = bool(tts_on.get())
            self.cfg["tts_voice"] = voice_var.get().strip() or "default"
            try:
                self.cfg["tts_speed"] = max(0.25, min(4.0, float(speed_var.get())))
            except ValueError:
                pass
            self.speaker.set_muted(not self.cfg["tts_enabled"])
            self._update_speaker_ui()
            self.cfg["stt_device"] = picked[0]
            self.cfg["tts_device"] = picked_out[0]
            self.cfg["stt_auto_send"] = bool(auto_var.get())
            self.cfg["stt_language"] = lang_var.get().strip() or "tr"
            self.cfg["stt_model"] = model_var.get().strip() or "qwen3-asr-1.7b"
            config.update(
                tts_enabled=bool(tts_on.get()),
                tts_voice=voice_var.get().strip() or "default",
                tts_speed=self.cfg.get("tts_speed", 1.0),
                stt_device=picked[0],
                tts_device=picked_out[0],
                stt_auto_send=bool(auto_var.get()),
                stt_language=lang_var.get().strip() or "tr",
                stt_model=model_var.get().strip() or "qwen3-asr-1.7b",
            )
            self._log("sys", "Ses ayarları kaydedildi.")
            win.destroy()

        save_btn = tk.Button(
            btns,
            text="Kaydet",
            command=save,
            bg=ACCENT,
            fg="#04120f",
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=FONT_B,
            cursor="hand2",
        )
        save_btn.pack(side="right")

    def _settings_dialog(self) -> None:
        win = tk.Toplevel(self.panel)
        win.title("Ayarlar")
        win.configure(bg=BG)
        win.geometry(f"560x620+{self.panel.winfo_x() + 150}+{self.panel.winfo_y() + 40}")
        win.transient(self.panel)

        keys = [
            ("base_url", "API adresi"),
            ("api_key", "API anahtarı"),
            ("model", "Ana model"),
            ("worker_model", "Alt ajan modeli"),
            ("ocr_model", "OCR modeli"),
            ("max_agents", "Maks. ajan"),
            ("max_steps", "Maks. adım"),
            ("reasoning_effort", "Düşünme (low/high)"),
            ("roam", "Serbest gezinme (e/h)"),
            ("roam_speed", "Gezinme hızı (px/s)"),
            ("show_ghost_cursor", "Hayalet imleç (e/h)"),
        ]
        vars_ = {}
        for i, (key, label) in enumerate(keys):
            tk.Label(win, text=label, bg=BG, fg=MUTED, font=FONT).grid(row=i, column=0, sticky="w", padx=14, pady=5)
            var = tk.StringVar(value=str(self.cfg.get(key, "")))
            entry = tk.Entry(win, textvariable=var, bg=CARD, fg=FG, insertbackground=ACCENT, relief="flat", font=FONT)
            entry.grid(row=i, column=1, sticky="we", padx=(8, 14), pady=5, ipady=5)
            if key == "api_key":
                entry.configure(show="•")
            vars_[key] = var
        win.grid_columnconfigure(1, weight=1)

        def save():
            changes = {}
            for key, var in vars_.items():
                raw = var.get()
                if key in ("max_agents", "max_steps"):
                    try:
                        self.cfg[key] = int(raw)
                        changes[key] = self.cfg[key]
                    except ValueError:
                        pass
                elif key == "roam_speed":
                    try:
                        self._roam_speed = max(20.0, min(600.0, float(raw)))
                        self.cfg[key] = self._roam_speed
                        changes[key] = self._roam_speed
                    except ValueError:
                        pass
                elif key in ("show_ghost_cursor", "roam"):
                    self.cfg[key] = raw.strip().lower() in ("e", "evet", "true", "1", "y", "yes")
                    changes[key] = self.cfg[key]
                else:
                    self.cfg[key] = raw.strip()
                    changes[key] = self.cfg[key]
            self._roam_enabled = bool(self.cfg.get("roam", True))
            try:
                self._roam_var.set(self._roam_enabled)
                self._roam_btn.config(text=self._roam_btn_text())
            except Exception:
                pass
            self._roam_target = None
            self._roam_pause_until = time.time() + (0.2 if self._roam_enabled else 1e9)
            config.update(**changes)
            self.llm.cfg = self.cfg
            self.manager.cfg = self.cfg
            if changes.get("model"):
                self.set_model(changes["model"], persist=False)
            self._log("sys", "Ayarlar kaydedildi.")
            win.destroy()

        tk.Button(
            win,
            text="Kaydet",
            command=save,
            bg=ACCENT,
            fg="#04120f",
            relief="flat",
            bd=0,
            padx=18,
            pady=6,
            font=FONT_B,
            cursor="hand2",
        ).grid(row=len(keys), column=1, sticky="e", padx=14, pady=14)

    # ------------------------------------------------------------ hotkey / quit
    def _install_hotkey(self) -> None:
        def worker():
            try:
                ok = user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, ord("K"))
                mic_ok = user32.RegisterHotKey(None, 2, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("M"))
                conv_ok = user32.RegisterHotKey(None, 3, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x20)
                failed = []
                if not ok:
                    failed.append("Ctrl+Alt+Shift+K (acil stop)")
                if not mic_ok:
                    failed.append("Ctrl+Alt+M (mikrofon)")
                if not conv_ok:
                    failed.append("Ctrl+Alt+Space (sohbet modu)")
                if failed:
                    self.events.put(("hotkey_fail", {"id": "-", "name": "-", "role": "-"}, {"keys": failed}))
                if not ok and not mic_ok and not conv_ok:
                    return
                self._hotkey_tid = kernel32.GetCurrentThreadId()
                user32.GetAsyncKeyState.restype = ctypes.c_short
                msg = wintypes.MSG()
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message != WM_HOTKEY:
                        continue
                    if msg.wParam == 2:
                        self.events.put(("listen", {"id": "K", "name": "Kilo", "role": "-"}, {}))
                        continue
                    if msg.wParam == 3:
                        self.events.put(("conv_toggle", {"id": "K", "name": "Kilo", "role": "-"}, {}))
                        continue
                    # Windows occasionally posts a stale WM_HOTKEY; require the keys to be
                    # physically down right now so a phantom message cannot stop the agents.
                    down = all(
                        user32.GetAsyncKeyState(vk) & 0x8000
                        for vk in (0x11, 0x12, 0x10, ord("K"))
                    )
                    if down:
                        self.events.put(("hotkey", {"id": "-", "name": "-", "role": "-"}, {}))
            except Exception:
                pass

        threading.Thread(target=worker, name="hotkey", daemon=True).start()

    def restart_app(self) -> None:
        """Kendini yeniden başlatır (yeni kodu yüklemek için; UAC gerekmez)."""
        import subprocess
        import sys

        exe = sys.executable
        pyw = Path(exe).with_name("pythonw.exe")
        launcher = str(pyw) if pyw.exists() else exe
        script = str(Path(__file__).resolve().parent / "app.py")
        try:
            subprocess.Popen([launcher, script], cwd=str(Path(script).parent), close_fds=True)
        except Exception:
            pass
        self.quit()

    def quit(self, restart: bool = False) -> None:
        self._quit_restart = bool(restart)
        try:
            self.stop_conversation(say=False)
            self.speaker.stop()
        except Exception:
            pass
        try:
            if self._persist_job is not None:
                try:
                    self.root.after_cancel(self._persist_job)
                except Exception:
                    pass
                self._persist_job = None
            self._persist_chat()
            self.store.flush(min_interval=0.0)
        except Exception:
            pass
        try:
            self.manager.halt_all()
            user32.UnregisterHotKey(None, 1)
            user32.UnregisterHotKey(None, 2)
            user32.UnregisterHotKey(None, 3)
            if self._hotkey_tid:
                user32.PostThreadMessageW(self._hotkey_tid, WM_QUIT, 0, 0)
        except Exception:
            pass
        guard = getattr(self, "guard", None)
        if guard is not None:
            try:
                guard.close()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass
        os._exit(0)
