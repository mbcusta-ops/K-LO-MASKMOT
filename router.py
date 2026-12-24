"""Göreve uygun model seçici ve otomatik yedekleme.

Amaç: kullanıcı "hangi modeli seçeyim" diye düşünmesin. Görev türüne göre
(en hızlı / ekran görseli / araç otomasyonu / derin akıl yürütme) bir model
zinciri kurulur; bir model kota, 404 veya hata verirse sıradakine geçilir.
"""

from __future__ import annotations

import time

# profil anahtarı -> (etiket, açıklama, model zinciri)
PROFILES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "hizli": (
        "Hızlı sohbet",
        "Kısa cevaplar, en düşük gecikme",
        ("gemma-4-31b", "qwen3-vl-30b", "auto"),
    ),
    "ekran": (
        "Ekran / görsel",
        "Ekran görüntüsünü yorumlar, tıklanacak yeri bulur",
        ("gemma-4-31b", "qwen3-vl-30b", "deepseek-v4.1-flash", "auto"),
    ),
    "ajan": (
        "Ajan / araç",
        "Araç çağırma ağırlıklı otomasyon",
        ("gemma-4-31b", "deepseek-v4.1-flash", "glm-5.3", "auto"),
    ),
    "derin": (
        "Derin düşünme",
        "Uzun metin, karmaşık planlama",
        ("glm-5.3", "deepseek-v4.1-flash", "gemma-4-31b", "auto"),
    ),
}

PROFILE_ORDER = tuple(PROFILES.keys())

# Metin üretmeyen (karar/embedding/ocr/tts) modeller hiç denenmez
NEVER_ROUTE = (
    "clef",
    "laya",
    "dots-ocr",
    "deepseek-ocr-2",
    "qwen3-embedding-8b",
    "qwen3-reranker-8b",
    "qwen3-guard-4b",
    "qwen3-asr-1.7b",
    "voxcpm2",
)

QUOTA_HINTS = ("429", "503", "quota", "rate limit", "exhausted", "overloaded", "unavailable")
GONE_HINTS = ("404", "not found", "no longer available", "invalid model", "does not exist",
              "not supported", "decision model", "karar modeli")


def is_chat_model(name: str) -> bool:
    low = str(name or "").strip().lower()
    if not low:
        return False
    return not any(low == bad or low.startswith(bad) for bad in NEVER_ROUTE)


def detect_task(messages: list, tools: list | None = None, model: str = "") -> str:
    """Görev türünü tahmin eder: ekran / ajan / derin / hizli."""
    has_image = False
    text_len = 0
    for msg in messages or []:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    if part.get("type") == "image_url":
                        has_image = True
                    elif part.get("type") == "text":
                        text_len += len(str(part.get("text") or ""))
        else:
            text_len += len(str(content or ""))

    if has_image:
        return "ekran"
    if tools and len(tools) >= 12:
        return "ajan"
    if text_len > 6000:
        return "derin"
    return "hizli"


def profile_for(task: str) -> tuple[str, str]:
    entry = PROFILES.get(task) or PROFILES["hizli"]
    return entry[0], entry[1]


def chain_for(task: str, extra: list[str] | None = None) -> list[str]:
    """Profil zinciri, sonra ek yedekler (tekrarsız, filtreli)."""
    out: list[str] = []
    for raw_name in list((PROFILES.get(task) or PROFILES["hizli"])[2]) + (extra or []):
        name = str(raw_name or "").strip()
        if not name or name in out:
            continue
        out.append(name)
    return out


def classify_error(message: str) -> str:
    """'quota' | 'gone' | 'error'"""
    low = str(message or "").lower()
    if any(h in low for h in QUOTA_HINTS):
        return "quota"
    if any(h in low for h in GONE_HINTS):
        return "gone"
    return "error"


COOLDOWN = {"quota": 180.0, "gone": 3600.0, "error": 45.0}


class Cooldowns:
    """Başarısız modelleri geçici olarak devre dışı bırakır."""

    def __init__(self) -> None:
        self._until: dict[str, tuple[float, str]] = {}

    def mark(self, model: str, kind: str, detail: str = "") -> float:
        seconds = COOLDOWN.get(kind, 45.0)
        self._until[model] = (time.time() + seconds, detail[:120])
        return seconds

    def down(self, model: str) -> bool:
        item = self._until.get(model)
        if not item:
            return False
        if time.time() >= item[0]:
            self._until.pop(model, None)
            return False
        return True

    def remaining(self, model: str) -> float:
        item = self._until.get(model)
        if not item:
            return 0.0
        return max(0.0, item[0] - time.time())

    def clear(self) -> None:
        self._until.clear()

    def snapshot(self) -> dict[str, float]:
        return {m: round(self.remaining(m)) for m in list(self._until) if self.down(m)}
