from __future__ import annotations

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
SHOTS_DIR = BASE_DIR / "shots"

DEFAULTS = {
    "base_url": "https://evren-llmapi.ssyz.org.tr/v1",
    "api_key": "",
    "model": "deepseek-v4.1-flash",
    "worker_model": "deepseek-v4.1-flash",
    "auto_quota_switch": True,
    "auto_route": True,
    "model_profile": "auto",
    "gemini_api_keys": [],
    "ocr_model": "dots-ocr",
    "stt_model": "qwen3-asr-1.7b",
    "stt_language": "tr",
    "stt_device": None,
    "stt_auto_send": False,
    "stt_max_seconds": 20,
    "stt_min_speech": 0.9,
    "stt_rms": 400,
    "stt_silence_stop": 1.05,
    "stt_no_speech_timeout": 3.0,
    "max_agents": 8,
    "max_steps": 30,
    "reasoning_effort": "low",
    "temperature": 0.35,
    "timeout": 300,
    "api_concurrency": 2,
    "tts_enabled": True,
    "tts_model": "voxcpm2",
    "tts_voice": "default",
    "tts_speed": 1.0,
    "tts_volume": 1.0,
    "tts_max_chars": 400,
    "tts_device": None,
    "conversation_mode": False,
    "wake_word": "kilo",
    "auto_elevate": False,
    "show_ghost_cursor": True,
    "open_chat_on_start": True,
    "roam": False,
    "roam_speed": 135,
    "tantrums": True,
    "gets_tired": True,
    "plays_games": True,
    "teleports": True,
    "asks_about_you": True,
    "watches_windows": True,
    "peeks_at_cursor": True,
    "perches": True,
    "watches_battery": True,
    "suggests_breaks": True,
    "reminders": True,
    "focus": True,
    "costume_shows": True,
    "memes_enabled": True,
    "auto_entertain": True,
    "entertain_min_seconds": 70,
    "entertain_max_seconds": 150,
    "restore_chat": True,
    "chat_context": True,
    "memory_context": True,
    "history_limit": 34,
    "language": "tr",
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    env_key = os.environ.get("EVREN_API_KEY")
    if env_key:
        cfg["api_key"] = env_key
    SHOTS_DIR.mkdir(exist_ok=True)
    return cfg


def _write_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except Exception:
        pass
    os.replace(tmp, path)


def update(**values) -> Path:
    """Sadece verilen alanları diske yazar; dosyadaki diğer değerleri (ör. yeni API anahtarı) korur."""
    data: dict = {}
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data.update(raw)
        except Exception:
            pass
    data.update(values)
    ordered = {k: data.get(k, DEFAULTS.get(k)) for k in DEFAULTS}
    for key, value in data.items():
        if key not in ordered:
            ordered[key] = value
    _write_atomic(CONFIG_PATH, ordered)
    return CONFIG_PATH


def save(cfg: dict) -> Path:
    data = {k: cfg.get(k, DEFAULTS[k]) for k in DEFAULTS}
    _write_atomic(CONFIG_PATH, data)
    return CONFIG_PATH
