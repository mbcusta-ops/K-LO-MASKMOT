"""Mikrofon kaydı ve konuşma→metin (STT).

Akış: sounddevice ile 16 kHz mono kayıt → sessizlik algılama → WAV → `/v1/audio/transcriptions`.
"""

from __future__ import annotations

import io
import queue
import threading
import time
import wave
from pathlib import Path

import requests

from config import BASE_DIR

AUDIO_DIR = BASE_DIR / "audio"
SAMPLE_RATE = 16000

try:
    import numpy as np
    import sounddevice as sd

    HAS_AUDIO = True
except Exception:  # ses donanımı/sürücüsü yoksa uygulama yine çalışsın
    np = None
    sd = None
    HAS_AUDIO = False


class STTError(RuntimeError):
    pass


# Ses eşleştirici / birincil sürücü gibi gerçek donanım olmayan takma adlar
_MAPPER_HINTS = ("ses eşleştirici", "sound mapper", "birincil ses", "primary sound",
                 "primary capture", "microsoft ses")


def _is_real_device(name: str) -> bool:
    low = (name or "").lower()
    return bool(low) and not any(h in low for h in _MAPPER_HINTS)


def input_devices() -> list[dict]:
    """Mikrofon girişlerini listeler; gerçek donanımlar önce."""
    if not HAS_AUDIO:
        return []
    out: list[dict] = []
    try:
        for idx, dev in enumerate(sd.query_devices()):
            if dev.get("max_input_channels", 0) > 0:
                out.append({
                    "index": idx,
                    "name": dev.get("name", f"Giriş {idx}"),
                    "hostapi": sd.query_hostapis(dev["hostapi"])["name"],
                })
    except Exception:
        return out
    out.sort(key=lambda d: (
        0 if "wasapi" in d["hostapi"].lower() else 1 if "directsound" in d["hostapi"].lower() else 2 if "mme" in d["hostapi"].lower() else 3,
        not _is_real_device(d["name"]),
    ))
    return out


def output_devices() -> list[dict]:
    """Hoparlör/kulaklık çıkışlarını listeler; gerçek hoparlörler önce."""
    if not HAS_AUDIO:
        return []
    out: list[dict] = []
    try:
        for idx, dev in enumerate(sd.query_devices()):
            if dev.get("max_output_channels", 0) > 0:
                out.append({
                    "index": idx,
                    "name": dev.get("name", f"Çıkış {idx}"),
                    "hostapi": sd.query_hostapis(dev["hostapi"])["name"],
                })
    except Exception:
        return out

    def score(d: dict) -> tuple:
        low = d["name"].lower()
        api = d["hostapi"].lower()
        # WDM-KS bloklamalı API'yi desteklemez; WASAPI/DirectSound tercih edilir.
        blocking_ok = 0 if ("wdm-ks" not in api) else 1
        shared_ok = 0 if ("wasapi" in api or "directsound" in api) else 1
        # Monitör/HDMI/DP çıkışları genelde hoparlörsüzdür -> sona at
        monitor = any(h in low for h in ("fhd", "hdmi", "display", "dp out", "monitör", "1440", "1080"))
        real = _is_real_device(d["name"])
        speaker = any(h in low for h in ("speaker", "hoparlör", "headphone", "kulaklık", "usb"))
        return (monitor, blocking_ok, shared_ok, not speaker, not real)

    out.sort(key=score)
    return out


_WORKING_OUTPUT_CACHE: dict = {}


def probe_output(index: int | None, seconds: float = 0.05) -> bool:
    """Çıkış cihazı bloklamalı yazmayı kabul ediyor mu? (sonuç önbelleklenir)"""
    if not HAS_AUDIO:
        return False
    key = ("probe", index)
    if key in _WORKING_OUTPUT_CACHE:
        return bool(_WORKING_OUTPUT_CACHE[key])
    ok = False
    try:
        info = sd.query_devices(index) if index is not None else sd.query_devices(kind="output")
        rate = 48000
        ch = min(2, info["max_output_channels"]) or 1
        with sd.OutputStream(samplerate=rate, channels=ch, dtype="float32", device=index, blocksize=512) as st:
            st.write(np.zeros((max(200, int(rate * seconds)), ch), dtype="float32"))
        ok = True
    except Exception:
        ok = False
    _WORKING_OUTPUT_CACHE[key] = ok
    return ok


def first_working_output(exclude_display: bool = True) -> int | None:
    """Gerçekten çalabilen ve (mümkünse) monitör olmayan ilk çıkış."""
    if not HAS_AUDIO:
        return None
    for dev in output_devices():
        low = dev["name"].lower()
        if exclude_display and any(h in low for h in ("fhd", "hdmi", "display", "dp out", "monitör", "ips")):
            continue
        if probe_output(dev["index"]):
            return dev["index"]
    return None


def _match_by_name(devices: list[dict], name: str) -> int | None:
    """Cihaz adına göre eşleştir (indeksler oturumlar arası değişir)."""
    want = str(name or "").strip().lower()
    if not want:
        return None
    if "|" in want:  # eski kayıt biçimi: "3|Speaker Name"
        want = want.split("|", 1)[1].strip()
    exact = [d for d in devices if d["name"].strip().lower() == want]
    if exact:
        # Aynı isim birden fazla API'de olabilir; WASAPI/DirectSound tercih edilir.
        exact.sort(key=lambda d: (0 if "wasapi" in d["hostapi"].lower() else 1 if "directsound" in d["hostapi"].lower() else 2))
        return exact[0]["index"]
    partial = [d for d in devices if want in d["name"].strip().lower() or d["name"].strip().lower() in want]
    if partial:
        partial.sort(key=lambda d: (0 if "wasapi" in d["hostapi"].lower() else 1))
        return partial[0]["index"]
    return None


def resolve_input(pref) -> int | None:
    """Kayıtlı tercihi güncel cihaz indeksine çevirir.

    Tercih: None/"auto" → en iyi mikrofon; sayı → o indeks doğrulanır;
    metin → ada göre eşleştirilir (indeksler oturumlar arası kayabilir).
    """
    if not HAS_AUDIO:
        return None
    devices = input_devices()
    if pref in (None, "", "auto"):
        return default_device()
    if isinstance(pref, bool):
        return default_device()
    try:
        idx = int(pref)
        if any(d["index"] == idx for d in devices):
            return idx
    except (TypeError, ValueError):
        pass
    matched = _match_by_name(devices, str(pref))
    return matched if matched is not None else default_device()


def resolve_output(pref) -> int | None:
    """Kayıtlı çıkış tercihini güncel indekse çevirir."""
    if not HAS_AUDIO:
        return None
    devices = output_devices()
    if pref in (None, "", "auto"):
        return default_output_device()
    if isinstance(pref, bool):
        return default_output_device()
    try:
        idx = int(pref)
        if any(d["index"] == idx for d in devices):
            return idx
    except (TypeError, ValueError):
        pass
    matched = _match_by_name(devices, str(pref))
    return matched if matched is not None else default_output_device()


def default_device() -> int | None:
    """En makul mikrofon: yapılandırılmış cihaz > gerçek donanım > sistem varsayılanı."""
    if not HAS_AUDIO:
        return None
    devices = input_devices()
    for dev in devices:
        if _is_real_device(dev["name"]):
            return dev["index"]
    if devices:
        return devices[0]["index"]
    return None


def windows_default_output() -> int | None:
    """Windows'un varsayılan çıkış ucu (WASAPI > DirectSound > MME)."""
    if not HAS_AUDIO:
        return None
    try:
        apis = sd.query_hostapis()
    except Exception:
        return None
    order = ("Windows WASAPI", "Windows DirectSound", "MME")
    for wanted in order:
        for api in apis:
            if api["name"] == wanted:
                dev = api.get("default_output_device")
                if dev is not None and int(dev) >= 0:
                    return int(dev)
    return None


def default_output_device() -> int | None:
    """Önce Windows varsayılanı (kullanıcı ayarı), yoksa en iyi hoparlör."""
    win = windows_default_output()
    if win is not None:
        return win
    devices = output_devices()
    if devices:
        return devices[0]["index"]
    try:
        dev = sd.default.device
        if isinstance(dev, (list, tuple)) and len(dev) > 1:
            return int(dev[1])
    except Exception:
        pass
    return None


class Recorder:
    """Push-to-talk / otomatik biten kayıt.

    start() kaydı başlatır; stop() kadar ya da `silence_stop` kadar sessizlikten sonra biter.
    Konuşma hiç başlamazsa `min_speech_rms` altında kalındığında boş döner.
    """

    def __init__(self, device=None, samplerate: int = SAMPLE_RATE):
        self.device = resolve_input(device)
        self.samplerate = samplerate
        self._stream = None
        self._frames: queue.Queue = queue.Queue()
        self._chunks: list = []
        self._recording = False
        self._cancelled = False
        self._thread: threading.Thread | None = None
        self.started_at = 0.0
        self.capture_rate = samplerate
        self.capture_channels = 1
        self.peak_rms = 0.0

    # ---------------------------------------------------------------- control
    def start(self) -> None:
        if not HAS_AUDIO:
            raise STTError("Ses kaydı için 'sounddevice' gerekli: pip install sounddevice")
        self._chunks = []
        self._frames = queue.Queue()
        self._cancelled = False
        self._recording = True
        self.started_at = time.time()

        attempts: list[tuple[int, int]] = []
        for rate in (self.samplerate, 48000, 44100):
            for chans in (1, 2):
                attempts.append((rate, chans))
        last_exc: Exception | None = None
        for rate, chans in attempts:
            try:
                stream = sd.InputStream(
                    samplerate=rate,
                    channels=chans,
                    dtype="int16",
                    device=self.device,
                    blocksize=max(256, int(rate * 0.1)),
                    callback=self._callback,
                )
                stream.start()
                self._stream = stream
                self.capture_rate = rate
                self.capture_channels = chans
                return
            except Exception as exc:
                last_exc = exc
                self._stream = None
                continue
        self._recording = False
        raise STTError(f"Mikrofon açılamadı: {last_exc}") from last_exc

    def _callback(self, indata, _frames, _time_info, status) -> None:
        if self._recording:
            self._frames.put(indata.copy())

    def stop(self, max_wait: float = 2.0) -> "np.ndarray | None":
        self._recording = False
        deadline = time.time() + max_wait
        while time.time() < deadline:
            try:
                self._chunks.append(self._frames.get(timeout=0.15))
            except queue.Empty:
                break
        while True:
            try:
                self._chunks.append(self._frames.get_nowait())
            except queue.Empty:
                break
        try:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
        except Exception:
            pass
        self._stream = None
        if not self._chunks:
            return None
        audio = np.concatenate(self._chunks, axis=0)
        if audio.ndim > 1 and audio.shape[1] > 1:
            audio = audio.mean(axis=1, keepdims=True)
        audio = audio.astype("int16")
        if self.capture_rate and self.capture_rate != self.samplerate:
            audio = resample(audio, self.capture_rate, self.samplerate)
        return audio

    @property
    def recording(self) -> bool:
        return self._recording

    def cancel(self) -> None:
        """Kullanıcı vazgeçti: kaydı at, metne çevirme."""
        self._cancelled = True
        self._recording = False

    def _candidate_devices(self) -> list[int | None]:
        """Denenecek giriş cihazları: seçili > en iyi varsayılan > diğerleri."""
        cands: list[int | None] = []
        if self.device is not None:
            cands.append(self.device)
        try:
            best = default_device()
        except Exception:
            best = None
        if best is not None:
            cands.append(best)
        cands.append(None)
        try:
            for dev in input_devices():
                if "wdm-ks" in dev["hostapi"].lower():
                    continue  # bloklamalı API'de güvenilmez
                cands.append(dev["index"])
                if len(cands) > 6:
                    break
        except Exception:
            pass
        seen: set = set()
        out: list[int | None] = []
        for c in cands:
            if c in seen:
                continue
            seen.add(c)
            out.append(c)
        return out

    def open_verified(self, wait: float = 0.8) -> bool:
        """Akışın gerçekten veri ürettiğini doğrular; üretmiyorsa sıradaki cihazı dener.

        WDM-KS gibi sürücüler "açıldı" der ama hiç kare göndermez; bu durumda
        kayıt sessizce boş kalıyordu.
        """
        for dev in self._candidate_devices():
            self.device = dev
            try:
                self.start()
            except Exception:
                continue
            got = 0
            deadline = time.time() + wait
            while time.time() < deadline:
                try:
                    chunk = self._frames.get(timeout=0.1)
                except queue.Empty:
                    continue
                got += 1
                self._chunks.append(chunk)
                if got >= 2:
                    return True
            try:
                self.stop()
            except Exception:
                pass
        return False

    # ---------------------------------------------------------------- auto mode
    def calibrate(self, seconds: float = 0.5) -> float:
        """Ortam gürültü tabanını ölçer (RMS).

        Kayıtla **aynı** akış yolunu kullanır; böylece eşik ile ölçülen gürültü
        aynı ölçekte olur (farklı cihaz/hız karışıklığı olmaz).
        """
        if not HAS_AUDIO:
            return 0.0
        try:
            if not self.open_verified(0.6):
                return 0.0
        except Exception:
            return 0.0
        chunks: list = []
        t0 = time.time()
        try:
            while time.time() - t0 < seconds:
                try:
                    chunks.append(self._frames.get(timeout=0.15))
                except queue.Empty:
                    continue
        finally:
            self.stop()
        if not chunks:
            return 0.0
        try:
            data = np.concatenate(chunks, axis=0)
            return float(np.sqrt(np.mean(data.astype("float32") ** 2)))
        except Exception:
            return 0.0

    def record_auto(
        self,
        max_seconds: float = 20.0,
        silence_stop: float = 1.15,
        min_speech: float = 0.9,
        rms_threshold: float = 320.0,
        calibrate: bool = True,
        no_speech_timeout: float = 3.0,
        calibrate_seconds: float = 0.45,
    ) -> "np.ndarray | None":
        """Kaydeder, konuşma bitince kendiliğinden durur.

        Akış **bir kez** açılır: ilk yarım saniye ortam gürültüsü için ölçülür,
        eşik gürültünün üstüne çekilir, sonra konuşma beklenir. Böylece hem
        gürültü "konuşma" sayılmaz hem de WDM-KS gibi yeniden açılamayan
        sürücülerde kayıt kaybolmaz.
        """
        if not self.open_verified(0.8):
            self.stop()
            return None

        noise = 0.0
        calib_chunks: list = []
        calib_start = time.time()
        if calibrate:
            while time.time() - calib_start < calibrate_seconds:
                if self._cancelled:
                    break
                try:
                    chunk = self._frames.get(timeout=0.12)
                except queue.Empty:
                    continue
                calib_chunks.append(chunk)
                self._chunks.append(chunk)
            if calib_chunks:
                try:
                    flat = np.concatenate(calib_chunks, axis=0)
                    noise = float(np.sqrt(np.mean(flat.astype("float32") ** 2)))
                except Exception:
                    noise = 0.0
        self.noise_floor = noise
        self.peak_rms = 0.0
        threshold = max(float(rms_threshold), noise * 1.8, noise + 450.0, 400.0)
        self.threshold = threshold

        speech_started = False
        last_voice = time.time()
        speech_chunks = 0
        speech_time = 0.0
        started_at = time.time()
        deadline = started_at + max(0.5, max_seconds - (time.time() - calib_start))
        try:
            while time.time() < deadline:
                if self._cancelled:
                    break
                if not speech_started and (time.time() - started_at) > no_speech_timeout:
                    break
                try:
                    chunk = self._frames.get(timeout=0.2)
                except queue.Empty:
                    continue
                self._chunks.append(chunk)
                rms = float(np.sqrt(np.mean(chunk.astype("float32") ** 2)))
                if rms > getattr(self, "peak_rms", 0.0):
                    self.peak_rms = rms
                seconds = len(chunk) / float(self.capture_rate or self.samplerate)
                if rms >= threshold:
                    speech_chunks += 1
                    # Tek tık/klavye sesi konuşma sayılmasın: art arda 2 parça
                    if speech_chunks >= 2:
                        speech_time += seconds
                        last_voice = time.time()
                        # Toplam konuşma min_speech'i geçmeden "başladı" denmez
                        if speech_time >= min_speech:
                            speech_started = True
                else:
                    speech_chunks = 0
                    if speech_started and (time.time() - last_voice) > silence_stop:
                        break
        finally:
            audio = self.stop()

        if self._cancelled or not speech_started:
            return None
        if audio is None or len(audio) < (self.samplerate * 0.25):
            return None
        return audio


def resample(audio, src_rate: int, dst_rate: int):
    """Basit ve bağımlılıksız yeniden örnekleme (16 kHz'e indirmek için yeterli)."""
    if not HAS_AUDIO or src_rate == dst_rate or audio is None or len(audio) == 0:
        return audio
    data = audio.reshape(-1).astype("float32")
    ratio = dst_rate / float(src_rate)
    out_len = max(1, int(len(data) * ratio))
    idx = np.linspace(0, len(data) - 1, out_len)
    lo = np.floor(idx).astype("int64")
    hi = np.minimum(lo + 1, len(data) - 1)
    frac = idx - lo
    out = data[lo] * (1 - frac) + data[hi] * frac
    return out.astype("int16").reshape(-1, 1)


def save_wav(audio, path: Path | None = None, samplerate: int = SAMPLE_RATE) -> Path:
    AUDIO_DIR.mkdir(exist_ok=True)
    if path is None:
        path = AUDIO_DIR / f"mic_{time.strftime('%Y%m%d_%H%M%S')}.wav"
    data = audio.tobytes() if hasattr(audio, "tobytes") else bytes(audio)
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(samplerate)
        fh.writeframes(data)
    return path


def transcribe(
    cfg: dict,
    audio=None,
    path: Path | None = None,
    language: str = "tr",
    prompt: str = "",
    timeout: float = 120.0,
) -> dict:
    """Ses dosyasını (veya numpy dizisini) metne çevirir."""
    if path is None:
        if audio is None:
            raise STTError("Ses verisi yok")
        path = save_wav(audio)

    url = str(cfg.get("base_url", "")).rstrip("/") + "/audio/transcriptions"
    headers = {"Authorization": "Bearer " + str(cfg.get("api_key", ""))}
    model = str(cfg.get("stt_model", "qwen3-asr-1.7b") or "qwen3-asr-1.7b")

    with open(path, "rb") as fh:
        buf = io.BytesIO(fh.read())

    files = {"file": (Path(path).name, buf, "audio/wav")}
    data: dict = {
        "model": model,
        "language": language or "tr",
        "response_format": "json",
        "temperature": "0",
    }
    if prompt:
        data["prompt"] = prompt

    try:
        resp = requests.post(url, headers=headers, files=files, data=data, timeout=timeout)
    except requests.RequestException as exc:
        raise STTError(f"API'ye ulaşılamadı: {exc}") from exc

    if resp.status_code != 200:
        raise STTError(f"STT {resp.status_code}: {resp.text[:300]}")

    try:
        payload = resp.json()
    except Exception:
        return {"text": resp.text.strip(), "path": str(path), "model": model}

    text = payload.get("text") or payload.get("transcript") or ""
    if not text and isinstance(payload.get("segments"), list):
        text = " ".join(str(s.get("text", "")) for s in payload["segments"])
    return {
        "text": str(text).strip(),
        "path": str(path),
        "model": model,
        "language": payload.get("language") or language,
        "duration": payload.get("duration"),
    }
