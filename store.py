"""Kalıcı küçük veri katmanı: notlar, hatırlatıcılar, istatistikler, odak seansları.

Tek bir JSON dosyasında tutulur (`memory.json`), böylece ajanlar da erişebilir.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

from config import BASE_DIR

STORE_PATH = BASE_DIR / "memory.json"

DEFAULTS = {
    "notes": [],
    "reminders": [],
    "stats": {
        "launches": 0,
        "missions": 0,
        "tool_calls": 0,
        "voice_commands": 0,
        "spoken_replies": 0,
        "teleports": 0,
        "games": 0,
        "rests": 0,
        "pettings": 0,
        "focus_minutes": 0,
        "windows_seen": [],
        "first_seen": "",
        "last_seen": "",
    },
    "focus": {"started_at": 0.0, "minutes": 25, "completed": 0},
    "chat": [],
    "jobs": [],
}


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or STORE_PATH
        self._lock = threading.RLock()
        self.data = json.loads(json.dumps(DEFAULTS))
        self._dirty = False
        self._last_write = 0.0
        self._last_id = 0
        self.load()

    def _next_id(self) -> int:
        candidate = int(time.time() * 1000) % 10**9
        with self._lock:
            if candidate <= self._last_id:
                candidate = (self._last_id + 1) % 10**9
            self._last_id = candidate
            return candidate

    # ---------------------------------------------------------------- io
    def load(self) -> None:
        with self._lock:
            if not self.path.exists():
                return
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                return
            if isinstance(raw, dict):
                for key in ("notes", "reminders"):
                    if isinstance(raw.get(key), list):
                        self.data[key] = raw[key]
                if isinstance(raw.get("stats"), dict):
                    self.data["stats"].update(raw["stats"])
                if isinstance(raw.get("focus"), dict):
                    self.data["focus"].update(raw["focus"])
                if isinstance(raw.get("chat"), list):
                    self.data["chat"] = raw["chat"][-60:]
                if isinstance(raw.get("jobs"), list):
                    self.data["jobs"] = raw["jobs"][-50:]

    def save(self) -> None:
        """Diske hemen yazar (not/hatırlatıcı gibi seyrek ve önemli değişiklikler)."""
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_suffix(self.path.suffix + ".tmp")
                tmp.write_text(
                    json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                os.replace(tmp, self.path)
                self._dirty = False
                self._last_write = time.time()
            except Exception:
                pass

    def flush(self, min_interval: float = 2.0) -> None:
        """Kirli veriyi en fazla `min_interval` saniyede bir yazar.

        Sayaçlar (`bump`) her araç çağrısında tetiklendiği için her seferinde
        4-8 KB JSON yazmak gereksiz disk trafiği ve donma yapıyordu.
        """
        with self._lock:
            if not self._dirty:
                return
            if time.time() - self._last_write < min_interval:
                return
        self.save()

    # ---------------------------------------------------------------- stats
    def bump(self, key: str, amount: int = 1) -> int:
        with self._lock:
            stats = self.data["stats"]
            stats[key] = int(stats.get(key, 0)) + int(amount)
            stats["last_seen"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            if not stats.get("first_seen"):
                stats["first_seen"] = stats["last_seen"]
            self._dirty = True
            return stats[key]

    def see_window(self, title: str) -> None:
        title = (title or "").strip()
        if not title:
            return
        with self._lock:
            seen = self.data["stats"].setdefault("windows_seen", [])
            if title in seen:
                return
            seen.append(title)
            self.data["stats"]["windows_seen"] = seen[-40:]
            self._dirty = True

    def stats(self) -> dict:
        with self._lock:
            return dict(self.data["stats"])

    # ---------------------------------------------------------------- notes
    def add_note(self, text: str, tag: str = "") -> dict:
        text = (text or "").strip()
        if not text:
            return {}
        with self._lock:
            note = {
                "id": self._next_id(),
                "text": text[:500],
                "tag": (tag or "")[:24],
                "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            self.data["notes"].append(note)
            self.data["notes"] = self.data["notes"][-200:]
            self.save()
        return note

    def notes(self, query: str = "", limit: int = 20) -> list[dict]:
        q = (query or "").strip().lower()
        with self._lock:
            items = list(self.data["notes"])
        if q:
            items = [n for n in items if q in str(n.get("text", "")).lower() or q in str(n.get("tag", "")).lower()]
        return items[-limit:][::-1]

    def delete_note(self, note_id: int) -> bool:
        with self._lock:
            before = len(self.data["notes"])
            self.data["notes"] = [n for n in self.data["notes"] if int(n.get("id", 0)) != int(note_id)]
            changed = len(self.data["notes"]) != before
            if changed:
                self.save()
            return changed

    # ---------------------------------------------------------------- reminders
    def add_reminder(self, text: str, minutes: float, repeat: bool = False) -> dict:
        text = (text or "").strip()
        if not text:
            return {}
        minutes = max(0.0, float(minutes))
        with self._lock:
            item = {
                "id": self._next_id(),
                "text": text[:300],
                "due": time.time() + minutes * 60.0,
                "repeat_minutes": float(minutes) if repeat else 0.0,
                "done": False,
                "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            self.data["reminders"].append(item)
            self.data["reminders"] = self.data["reminders"][-100:]
            self.save()
        return item

    def due_reminders(self, now: float | None = None) -> list[dict]:
        now = time.time() if now is None else now
        out: list[dict] = []
        with self._lock:
            changed = False
            for item in self.data["reminders"]:
                if item.get("done"):
                    continue
                if float(item.get("due", 0)) <= now:
                    out.append(dict(item))
                    repeat = float(item.get("repeat_minutes") or 0)
                    if repeat > 0:
                        item["due"] = now + repeat * 60.0
                    else:
                        item["done"] = True
                    changed = True
            if changed:
                self.save()
        return out

    def reminders(self, include_done: bool = False) -> list[dict]:
        with self._lock:
            items = [dict(r) for r in self.data["reminders"]]
        if not include_done:
            items = [r for r in items if not r.get("done")]
        items.sort(key=lambda r: float(r.get("due", 0)))
        return items

    # ---------------------------------------------------------------- focus
    def focus_start(self, minutes: int = 25) -> dict:
        with self._lock:
            self.data["focus"] = {
                "started_at": time.time(),
                "minutes": max(1, int(minutes)),
                "completed": int(self.data["focus"].get("completed", 0)),
            }
            self.save()
            return dict(self.data["focus"])

    def focus_stop(self, completed: bool = False) -> dict:
        with self._lock:
            focus = self.data["focus"]
            started = float(focus.get("started_at") or 0)
            elapsed = max(0.0, (time.time() - started) / 60.0) if started else 0.0
            focus["started_at"] = 0.0
            did_complete = bool(completed and started > 0)
            if did_complete:
                focus["completed"] = int(focus.get("completed", 0)) + 1
                self.data["stats"]["focus_minutes"] = int(self.data["stats"].get("focus_minutes", 0)) + round(elapsed)
            self.save()
            return {"elapsed_minutes": round(elapsed, 1), "completed": did_complete}

    def focus_state(self) -> dict:
        with self._lock:
            focus = dict(self.data["focus"])
        started = float(focus.get("started_at") or 0)
        if not started:
            return {"active": False, "remaining": 0.0, "minutes": int(focus.get("minutes", 25)), "completed": int(focus.get("completed", 0))}
        total = float(focus.get("minutes", 25)) * 60.0
        remaining = max(0.0, total - (time.time() - started))
        return {
            "active": remaining > 0,
            "remaining": remaining,
            "minutes": int(focus.get("minutes", 25)),
            "completed": int(focus.get("completed", 0)),
        }

    # ---------------------------------------------------------------- chat log
    def save_chat(self, messages: list) -> None:
        trimmed = [
            {"tag": str(t), "text": str(x)[:600]}
            for t, x in messages[-40:]
            if str(x).strip()
        ]
        with self._lock:
            self.data["chat"] = trimmed
            self.save()

    def chat_log(self) -> list[dict]:
        with self._lock:
            return [dict(item) for item in self.data.get("chat", [])]

    def clear_chat(self) -> None:
        with self._lock:
            self.data["chat"] = []
            self.save()

    # ---------------------------------------------------------------- jobs
    def add_job(self, task: str, minutes: float, repeat: bool = False) -> dict:
        task = (task or "").strip()
        if not task:
            return {}
        minutes = max(0.0, float(minutes))
        with self._lock:
            job = {
                "id": self._next_id(),
                "task": task[:400],
                "due": time.time() + minutes * 60.0,
                "repeat_minutes": float(minutes) if repeat else 0.0,
                "runs": 0,
                "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            self.data["jobs"].append(job)
            self.data["jobs"] = self.data["jobs"][-50:]
            self.save()
        return job

    def due_jobs(self, now: float | None = None) -> list[dict]:
        now = time.time() if now is None else now
        out: list[dict] = []
        with self._lock:
            changed = False
            for job in self.data["jobs"]:
                if job.get("done") or float(job.get("due", 0)) > now:
                    continue
                repeat = float(job.get("repeat_minutes") or 0)
                if repeat > 0:
                    job["due"] = now + repeat * 60.0
                else:
                    job["done"] = True
                job["runs"] = int(job.get("runs", 0)) + 1
                out.append(dict(job))
                changed = True
            if changed:
                self.save()
        return out

    def jobs(self, include_done: bool = False) -> list[dict]:
        with self._lock:
            items = [dict(j) for j in self.data["jobs"]]
        if not include_done:
            items = [j for j in items if not j.get("done")]
        items.sort(key=lambda j: float(j.get("due", 0)))
        return items

    def remove_job(self, job_id: int) -> bool:
        with self._lock:
            before = len(self.data["jobs"])
            self.data["jobs"] = [j for j in self.data["jobs"] if int(j.get("id", 0)) != int(job_id)]
            changed = len(self.data["jobs"]) != before
            if changed:
                self.save()
            return changed

    # ---------------------------------------------------------------- misc
    def summary(self) -> dict:
        stats = self.stats()
        return {
            "notes": len(self.data["notes"]),
            "reminders": len(self.reminders()),
            "focus": self.focus_state(),
            "stats": stats,
        }
