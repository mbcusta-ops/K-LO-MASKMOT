"""Metin → konuşma (TTS) ve oynatma.

Öncelik: EVREN API `/v1/audio/speech` (voxcpm2). API akmazsa Windows SAPI'ye düşer.
Oynatma sırasında `speaker.level` 0..1 arası anlık ses seviyesini tutar; UI ağzı bununla
senkron oynatır (lip-sync).
"""

from __future__ import annotations

import hashlib
import os
import queue
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path

import requests

from config import BASE_DIR

CACHE_DIR = BASE_DIR / "audio" / "tts"


class Speaker:
    """Tek konuşmacı: kuyruk + oynatma + seviye yayını."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.level = 0.0
        self.speaking = False
        self._queue: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._muted = not bool(cfg.get("tts_enabled", True))
        self._lock = threading.Lock()
        self._current_proc: subprocess.Popen | None = None
        self.last_device: int | str | None = None
        self.error = ""
        self._worker_running = False
        self._last_text = ""
        self._last_said_at = 0.0
        self._abort = threading.Event()
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- public
    def set_muted(self, muted: bool) -> None:
        with self._lock:
            self._muted = bool(muted)
        if muted:
            self.stop()

    @property
    def muted(self) -> bool:
        return self._muted

    def say(self, text: str, blocking: bool = False) -> None:
        text = clean_for_speech(text)
        if not text or self._muted:
            return
        limit = int(self.cfg.get("tts_max_chars", 400) or 400)
        if len(text) > limit:
            cut = text[:limit]
            end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
            text = cut[: end + 1] if end > limit * 0.4 else cut.rstrip() + "…"

        now = time.time()
        with self._lock:
            # Aynı cümleyi 4 saniye içinde ikinci kez söyleme (araç + arayüz çift çağırıyordu)
            if text == self._last_text and now - self._last_said_at < 4.0:
                return
            self._last_text = text
            self._last_said_at = now
            self._stop.clear()
            self._abort.clear()
            self._queue.put(text)
            # Tek tüketici: iki iş parçacığı aynı kuyruğu paylaşırsa ses iç içe geçip titriyordu.
            if self._worker_running:
                worker = self._thread
            else:
                self._worker_running = True
                worker = threading.Thread(target=self._worker, name="kilo-tts", daemon=True)
                self._thread = worker
                worker.start()
        if blocking and worker is not None:
            worker.join()

    def stop(self) -> None:
        # Çalan sesi de kes (eskiden yalnızca kuyruk boşaltılıyordu, ses devam ediyordu)
        self._abort.set()
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        proc = self._current_proc
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
        self.level = 0.0
        self.speaking = False

    # ---------------------------------------------------------------- worker
    def _worker(self) -> None:
        while True:
            try:
                text = self._queue.get(timeout=0.25)
            except queue.Empty:
                # Kuyruk boşaldı: işçiyi kapat (kilit altında, yeni iş gelirse yeniden açılır)
                with self._lock:
                    if self._queue.empty():
                        self._worker_running = False
                        self.speaking = False
                        self.level = 0.0
                        return
                continue
            if self._muted:
                continue
            self.speaking = True
            try:
                self._speak_once(text)
            except Exception:
                pass
            finally:
                self.speaking = False
                self.level = 0.0

    def _speak_once(self, text: str) -> None:
        if self._abort.is_set():
            return
        path, is_temp = self._synthesize(text)
        if not path or self._abort.is_set():
            if is_temp and path:
                try:
                    os.remove(path)
                except OSError:
                    pass
            return
        try:
            self._play(path, text)
        except Exception:
            pass
        finally:
            if is_temp:
                try:
                    os.remove(path)
                except OSError:
                    pass

    # ---------------------------------------------------------------- synth
    def _cache_key(self, text: str) -> Path:
        model = str(self.cfg.get("tts_model", "voxcpm2"))
        voice = str(self.cfg.get("tts_voice", "default"))
        speed = str(self.cfg.get("tts_speed", 1.0))
        digest = hashlib.sha1(f"{model}|{voice}|{speed}|{text}".encode("utf-8")).hexdigest()[:16]
        return CACHE_DIR / f"{digest}.wav"

    def _synthesize(self, text: str) -> tuple[str | None, bool]:
        cached = self._cache_key(text)
        if cached.exists() and cached.stat().st_size > 1000:
            return str(cached), False

        api_path = self._synth_api(text)
        if api_path:
            try:
                data = Path(api_path).read_bytes()
                if len(data) > 1000:
                    cached.write_bytes(data)
                    try:
                        os.remove(api_path)
                    except OSError:
                        pass
                    return str(cached), False
            except OSError:
                return api_path, True

        return self._synth_sapi(text), True

    def _synth_api(self, text: str) -> str | None:
        base = str(self.cfg.get("base_url", "")).rstrip("/")
        if not base:
            return None
        url = base + "/audio/speech"
        body = {
            "model": str(self.cfg.get("tts_model", "voxcpm2")),
            "input": text,
            "voice": str(self.cfg.get("tts_voice", "default")),
            "response_format": "wav",
            "speed": float(self.cfg.get("tts_speed", 1.0) or 1.0),
        }
        try:
            resp = requests.post(
                url,
                headers={"Authorization": "Bearer " + str(self.cfg.get("api_key", ""))},
                json=body,
                timeout=float(self.cfg.get("tts_timeout", 60) or 60),
            )
        except requests.RequestException:
            return None
        if resp.status_code != 200 or len(resp.content) < 1000:
            return None
        fd, path = tempfile.mkstemp(suffix=".wav", dir=str(CACHE_DIR))
        with os.fdopen(fd, "wb") as fh:
            fh.write(resp.content)
        return path

    def _synth_sapi(self, text: str) -> str | None:
        """Windows'un yerleşik sesi: API kapalıysa konuşmaya devam et."""
        fd, path = tempfile.mkstemp(suffix=".wav", dir=str(CACHE_DIR))
        os.close(fd)
        safe_path = path.replace("'", "''")
        safe_text = text.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.SetOutputToWaveFile('{safe_path}'); "
            "$s.Rate = 1; "
            f"$s.Speak('{safe_text}'); $s.Dispose()"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                check=False,
                capture_output=True,
                timeout=90,
                creationflags=0x08000000,
            )
        except Exception:
            try:
                os.remove(path)
            except OSError:
                pass
            return None
        if proc.returncode != 0 or not Path(path).exists() or Path(path).stat().st_size < 1000:
            try:
                os.remove(path)
            except OSError:
                pass
            return None
        return path

    # ---------------------------------------------------------------- play
    def _device_candidates(self) -> list[int | None]:
        """Oynatma için aday cihazlar: seçili > Windows varsayılanı > diğer çıkışlar."""
        import stt

        candidates: list[int | None] = []
        configured = self.cfg.get("tts_device")
        explicit = None
        if configured not in (None, "", "auto"):
            try:
                explicit = stt.resolve_output(configured)
            except Exception:
                explicit = None
        # Kullanıcı cihaz seçtiyse o; seçmediyse Windows varsayılanı (bilinen sorunsuz yol)
        if explicit is not None:
            candidates.append(explicit)
        candidates.append(None)
        try:
            for dev in stt.output_devices():
                candidates.append(dev["index"])
        except Exception:
            pass
        seen: set = set()
        out: list[int | None] = []
        for dev in candidates:
            if dev in seen:
                continue
            seen.add(dev)
            out.append(dev)
        return out

    def _play(self, path: str, text: str) -> None:
        try:
            import numpy as np
            import sounddevice as sd

            with wave.open(path, "rb") as fh:
                rate = fh.getframerate()
                channels = fh.getnchannels()
                width = fh.getsampwidth()
                raw = fh.readframes(fh.getnframes())
            if width != 2:
                raise ValueError("desteklenmeyen örnek genişliği")
            data = np.frombuffer(raw, dtype="int16")
            if channels > 1:
                data = data.reshape(-1, channels)
            audio = data.astype("float32") / 32768.0
            volume = float(self.cfg.get("tts_volume", 1.0) or 1.0)
            # Ölçülü normalizasyon: en fazla 1.6× — aşırı yükseltme cızırtı/titreşim yapıyordu.
            peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
            if 0.05 < peak < 0.6:
                audio = audio * min(1.6, 0.6 / peak)
            audio = np.clip(audio * max(0.0, min(1.5, volume)), -1.0, 1.0)

            last_err = ""
            for device in self._device_candidates():
                try:
                    if device is None:
                        target_rate, play_channels, play_audio = rate, channels, audio
                    else:
                        info = sd.query_devices(device)
                        target_rate = int(info["default_samplerate"] or rate)
                        want_ch = int(info["max_output_channels"] or channels)
                        play_audio = audio
                        play_channels = channels
                        if want_ch and want_ch != channels:
                            # WASAPI mono akışı yanlış eşleyebiliyor: kanal sayısını cihaza uydur
                            play_channels = 1 if want_ch == 1 else 2
                            if play_channels == 2 and channels == 1:
                                play_audio = np.repeat(audio.reshape(-1, 1), 2, axis=1)
                            elif play_channels == 1 and channels > 1:
                                play_audio = audio.mean(axis=1, keepdims=True)
                        if target_rate != rate:
                            play_audio = _resample_audio(play_audio, rate, target_rate)
                    # Blok boyutunu PortAudio'ya bırak; yalnızca seviye ölçümü için parçalara böl.
                    chunk_frames = max(1024, int(target_rate * 0.10))
                    with sd.OutputStream(
                        samplerate=target_rate,
                        channels=play_channels,
                        dtype="float32",
                        device=device,
                        latency="high",
                    ) as stream:
                        for offset in range(0, len(play_audio), chunk_frames):
                            chunk = play_audio[offset : offset + chunk_frames]
                            if self._muted or self._abort.is_set():
                                break
                            stream.write(chunk)
                            rms = float(np.sqrt(np.mean(chunk**2))) if len(chunk) else 0.0
                            self.level = min(1.0, rms * 4.5)
                    self.last_device = device
                    self.error = ""
                    return
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                    continue
            self.error = f"Çıkış cihazı açılamadı ({last_err[:80]})"
        except Exception as exc:
            self.error = f"Ses oynatma hatası: {exc}"

        # Son çare: Windows varsayılan oynatıcısı
        try:
            safe_path = path.replace("'", "''")
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-c", f"(New-Object Media.SoundPlayer '{safe_path}').PlaySync()"],
                creationflags=0x08000000,
            )
            self._current_proc = proc
            self.level = 0.5
            proc.wait(timeout=120)
            self.last_device = "windows-default"
        except Exception as exc:
            self.error = f"Ses çalınamadı: {exc}"
        finally:
            self._current_proc = None


def _resample_audio(audio, src_rate: int, dst_rate: int):
    """Cihaz hızı farklıysa doğrusal yeniden örnekleme (titreşim/yanlış hız önlenir)."""
    try:
        import numpy as np

        if src_rate == dst_rate or audio is None or len(audio) == 0:
            return audio
        data = audio if audio.ndim > 1 else audio.reshape(-1, 1)
        ratio = dst_rate / float(src_rate)
        out_len = max(1, int(len(data) * ratio))
        idx = np.linspace(0, len(data) - 1, out_len)
        lo = np.floor(idx).astype("int64")
        hi = np.minimum(lo + 1, len(data) - 1)
        frac = (idx - lo).reshape(-1, 1)
        out = data[lo] * (1 - frac) + data[hi] * frac
        return out.astype("float32")
    except Exception:
        return audio


def clean_for_speech(text: str) -> str:
    """Konuşmaya uygun olmayan işaretleri sadeleştirir."""
    text = str(text or "")
    for token in ("*", "#", "`", "_", "|", "~"):
        text = text.replace(token, "")
    text = text.replace("⚙", "").replace("✦", "").replace("🎤", "").replace("■", "")
    text = text.replace("…", "...")
    text = text.replace("\n", ". ")
    while "  " in text:
        text = text.replace("  ", " ")
    return text.strip()
