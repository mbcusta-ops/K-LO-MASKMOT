from __future__ import annotations

import base64
import io
import os
import threading
import time

import router

import requests
from PIL import Image


class LLMError(RuntimeError):
    pass


class _GeminiRotator:
    """Gemini API'yi OpenAI-uyumlu chat formatına köprüler.
    Birden fazla Gemini modeli arasında otomatik döner:
    bir modelin kotası bitince sıradakine geçer.
    Yalnızca LLMClient tarafından içeride kullanılır.
    """

    _QUOTA_KEYWORDS = ("quota", "rate limit", "resource exhausted", "RESOURCE_EXHAUSTED",
                       "429", "503", "unavailable", "overloaded")

    # Model adı geçersiz/eskiyse bu model atlanır (404, "no longer available" vb.)
    _SKIP_MODEL_KEYWORDS = ("not found", "no longer available", "is not supported",
                            "unsupported model", "404", "invalid model", "does not exist")

    # Varsayılan model rotasyon sırası (hızlıdan yavaşa, ucuzdan pahalıya)
    DEFAULT_MODELS = [
        # ölçülen en hızlı/çalışan modeller önce
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-flash-lite-latest",
        "gemini-3-flash-preview",
        "gemini-3.6-flash",
        "gemini-3.7-flash",
        "gemini-3.8-flash",
        "gemini-flash-latest",
        "gemini-3.1-flash-lite-preview",
        "gemini-3.1-pro-preview",
        "gemini-pro-latest",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.5-pro",
        "gemini-4-neon",
        "gemini-4-argon",
        "gemini-4-carbon",
        "gemini-4-hydrogen",
    ]

    def __init__(self, api_key: str | list[str], models: list[str] | None = None):
        if isinstance(api_key, str):
            keys = [k.strip() for k in api_key.split(",") if k.strip()]
        else:
            keys = [str(k).strip() for k in api_key if str(k).strip()]
        self.api_keys: list[str] = list(dict.fromkeys(keys))
        self.api_key: str = self.api_keys[0] if self.api_keys else ""
        self.models: list[str] = models if models else list(self.DEFAULT_MODELS)
        self._exhausted: set[str] = set()               # tüm anahtarları biten modeller (UI rozeti için)
        self._exhausted_pairs: set[tuple[str, str]] = set()  # (api_key, model)
        self._lock = threading.Lock()

    def _is_quota_error(self, err_str: str) -> bool:
        low = err_str.lower()
        return any(k.lower() in low for k in self._QUOTA_KEYWORDS)

    def _is_skip_model_error(self, err_str: str) -> bool:
        """Model yok/eski hatası: bu modeli tüm anahtarlar için kalıcı olarak atla."""
        low = err_str.lower()
        return any(k.lower() in low for k in self._SKIP_MODEL_KEYWORDS)

    def _next_pair(self, preferred_model: str | None = None, single_model_only: bool = False) -> tuple[str, str] | None:
        """Kotası bitmemiş ilk (api_key, model) çiftini döner; yoksa None."""
        candidates = []
        if preferred_model:
            candidates.append(preferred_model)
        if not single_model_only:
            for m in self.models:
                if m not in candidates:
                    candidates.append(m)
        for m in candidates:
            for k in self.api_keys:
                if (k, m) not in self._exhausted_pairs:
                    return (k, m)
        return None

    def reset(self) -> None:
        """Kotası bitmiş modelleri ve anahtar çiftlerini sıfırlar."""
        with self._lock:
            self._exhausted.clear()
            self._exhausted_pairs.clear()

    def _convert_tools(self, tools: list | None) -> list[dict] | None:
        """OpenAI tool tanımlarını Gemini REST functionDeclarations formatına çevirir."""
        if not tools:
            return None
        decls = []
        for t in tools:
            fn = (t or {}).get("function") or {}
            name = fn.get("name")
            if not name:
                continue
            params = fn.get("parameters") or {"type": "object", "properties": {}}
            decls.append({
                "name": name,
                "description": str(fn.get("description") or ""),
                "parameters": params,
            })
        return [{"functionDeclarations": decls}] if decls else None

    def _convert_messages(self, messages: list) -> tuple[str, list[dict]]:
        """OpenAI mesaj listesini (tool_calls ve tool sonuçları dahil) Gemini REST formatına çevirir."""
        import json as _json

        contents: list[dict] = []
        system_parts: list[str] = []
        id_to_name: dict[str, str] = {}

        for m in messages:
            role = m.get("role", "user")
            content = m.get("content") or ""

            if role == "system":
                if isinstance(content, str) and content.strip():
                    system_parts.append(content)
                continue

            if role == "assistant":
                parts: list[dict] = []
                if content:
                    parts.append({"text": str(content)})
                for tc in (m.get("tool_calls") or []):
                    fn = tc.get("function") or {}
                    fn_name = fn.get("name") or ""
                    if tc.get("id") and fn_name:
                        id_to_name[tc["id"]] = fn_name
                    raw_args = fn.get("arguments") or "{}"
                    try:
                        args_dict = _json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except Exception:
                        args_dict = {}
                    if fn_name:
                        parts.append({"functionCall": {"name": fn_name, "args": args_dict}})
                if parts:
                    contents.append({"role": "model", "parts": parts})
                continue

            if role == "tool":
                tc_id = m.get("tool_call_id") or ""
                fn_name = m.get("name") or id_to_name.get(tc_id) or "tool"
                try:
                    resp_obj = _json.loads(content) if isinstance(content, str) and content.strip().startswith("{") else {"result": str(content)}
                except Exception:
                    resp_obj = {"result": str(content)}
                part = {"functionResponse": {"name": fn_name, "response": resp_obj}}
                if contents and contents[-1]["role"] == "user" and any("functionResponse" in p for p in contents[-1]["parts"]):
                    contents[-1]["parts"].append(part)
                else:
                    contents.append({"role": "user", "parts": [part]})
                continue

            if isinstance(content, list):
                parts = []
                for part in content:
                    if isinstance(part, dict):
                        if part.get("type") == "text":
                            parts.append({"text": part.get("text", "")})
                        elif part.get("type") == "image_url":
                            url = (part.get("image_url") or {}).get("url", "")
                            if url.startswith("data:image") and "," in url:
                                header, b64data = url.split(",", 1)
                                mime = header.split(";")[0].replace("data:", "")
                                parts.append({"inlineData": {"mimeType": mime, "data": b64data}})
                content_parts = parts
            else:
                content_parts = [{"text": str(content)}]

            if content_parts:
                contents.append({"role": "user", "parts": content_parts})
        return "\n\n".join(system_parts), contents

    def chat(
        self,
        messages: list,
        tools: list | None = None,
        temperature: float = 0.35,
        max_tokens: int = 8192,
        timeout: float = 120,
        preferred_model: str | None = None,
        single_model_only: bool = False,
    ) -> dict | None:
        """Mevcut Gemini anahtarları ve modelleri arasında döner; tool calling destekler."""
        import json as _json

        system_text, contents = self._convert_messages(messages)
        if not contents:
            return None
        gemini_tools = self._convert_tools(tools)

        while True:
            with self._lock:
                pair = self._next_pair(preferred_model=preferred_model, single_model_only=single_model_only)
            if pair is None:
                if single_model_only and preferred_model:
                    raise LLMError(f"Gemini '{preferred_model}' kotası doldu (Oto Kota Geçişi kapalı).")
                print("[LLM] Tüm Gemini anahtarları/modelleri kotasını tüketti.")
                return None

            key, model = pair
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload: dict = {
                "contents": contents,
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                },
            }
            if system_text:
                payload["systemInstruction"] = {"parts": [{"text": system_text}]}
            if gemini_tools:
                payload["tools"] = gemini_tools

            try:
                resp = requests.post(
                    url,
                    headers={"Content-Type": "application/json", "x-goog-api-key": key},
                    json=payload,
                    timeout=timeout,
                )
            except requests.RequestException as exc:
                raise LLMError(f"Gemini bağlantı hatası ({model}): {exc}") from exc

            if resp.status_code != 200:
                err_str = f"HTTP {resp.status_code}: {resp.text[:400]}"
                if self._is_quota_error(err_str):
                    if single_model_only:
                        raise LLMError(f"Gemini '{model}' kotası doldu (Oto Kota Geçişi kapalı).")
                    with self._lock:
                        self._exhausted_pairs.add((key, model))
                        if all((k, model) in self._exhausted_pairs for k in self.api_keys):
                            self._exhausted.add(model)
                    print(f"[LLM] Gemini '{model}' (anahtar …{key[-4:]}) kotası doldu, sıradaki deneniyor…")
                    continue
                if self._is_skip_model_error(err_str):
                    # Model yok/eski: tüm anahtarlar için atla, sıradakine geç.
                    with self._lock:
                        self._exhausted.add(model)
                        for k in self.api_keys:
                            self._exhausted_pairs.add((k, model))
                    print(f"[LLM] Gemini '{model}' kullanılamıyor, atlanıyor…")
                    continue
                raise LLMError(f"Gemini API hatası ({model}): {err_str}")

            try:
                data = resp.json()
            except ValueError as exc:
                raise LLMError(f"Gemini geçersiz JSON yanıtı ({model}): {exc}") from exc
            candidates = data.get("candidates") or []
            parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
            text_chunks: list[str] = []
            tool_calls: list[dict] = []
            for idx, p in enumerate(parts):
                if "text" in p and p["text"]:
                    text_chunks.append(p["text"])
                elif "functionCall" in p:
                    fc = p["functionCall"]
                    tool_calls.append({
                        "id": f"call_gem_{int(time.time()*1000)}_{idx}",
                        "type": "function",
                        "function": {
                            "name": fc.get("name", ""),
                            "arguments": _json.dumps(fc.get("args") or {}, ensure_ascii=False),
                        },
                    })

            msg: dict = {
                "role": "assistant",
                "content": "".join(text_chunks),
                "_usage": data.get("usageMetadata") or {},
                "_provider": f"gemini/{model}",
            }
            if tool_calls:
                msg["tool_calls"] = tool_calls
            return msg


def image_data_url(path: str, max_width: int = 1600, quality: int = 80) -> str:
    img = Image.open(path).convert("RGB")
    if img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, max(1, int(img.height * ratio))), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return "data:image/jpeg;base64," + b64


class LLMClient:
    """Minimal OpenAI-compatible chat client (tools + vision).

    Önce ``base_url`` üzerindeki gateway modeline (DeepSeek vb.) istek gönderir.
    Gateway 429/kota hatası verirse ``gemini_fallback_models`` listesindeki
    Gemini modellerini sırayla dener. Hepsi tükenirse LLMError fırlatır.
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._slots: dict[str, threading.Semaphore] = {}
        self._slots_lock = threading.Lock()
        self.cooldowns = router.Cooldowns()
        self.last_model = ""
        self.last_task = ""
        self.on_model_event = None

        # Gemini rotator kurulumu (tekil anahtar + çoklu anahtar listesi)
        keys: list[str] = []
        for k in (cfg.get("gemini_api_keys") or []):
            if str(k).strip():
                keys.append(str(k).strip())
        if cfg.get("gemini_api_key"):
            keys.append(str(cfg["gemini_api_key"]).strip())
        for env_name in ("GEMINI_API_KEYS", "GEMINI_API_KEY"):
            ev = os.environ.get(env_name, "")
            if ev:
                keys.extend([x.strip() for x in ev.split(",") if x.strip()])
        keys = list(dict.fromkeys(keys))
        gemini_models: list[str] | None = cfg.get("gemini_fallback_models") or None
        self._gemini: _GeminiRotator | None = (
            _GeminiRotator(keys, gemini_models) if keys else None
        )

    def _emit(self, kind: str, model: str, detail: str = "") -> None:
        cb = self.on_model_event
        if cb is None:
            return
        try:
            cb(kind, model, detail)
        except Exception:
            pass

    def reset_cooldowns(self) -> None:
        self.cooldowns.clear()
        self._emit("reset", "", "model devre dışı listesi temizlendi")

    def _semaphore(self, model: str) -> threading.Semaphore:
        """The gateway allows only a few concurrent requests per model; extra agents queue
        here instead of failing with 429."""
        limit = max(1, int(self.cfg.get("api_concurrency", 2) or 2))
        with self._slots_lock:
            sem = self._slots.get(model)
            if sem is None:
                sem = threading.Semaphore(limit)
                self._slots[model] = sem
            return sem

    def list_models(self) -> list[dict]:
        """Gateway'deki modelleri listeler; başarısız olursa boş döner."""
        base = str(self.cfg.get("base_url", "")).rstrip("/")
        url = base + "/models"
        cached = getattr(self, "_models_cache", None)
        if cached and cached[0] == base and time.time() - cached[1] < 300:
            return cached[2]
        try:
            resp = requests.get(url, headers=self._headers(), timeout=20)
            if resp.status_code != 200:
                return []
            data = resp.json().get("data") or []
        except Exception:
            return []
        models = []
        for item in data:
            mid = str(item.get("id") or "").strip()
            if not mid:
                continue
            models.append({"id": mid, "owned_by": item.get("owned_by", "")})
        self._models_cache = (base, time.time(), models)
        return models

    def _headers(self) -> dict:
        return {
            "Authorization": "Bearer " + str(self.cfg.get("api_key", "")),
            "Content-Type": "application/json",
        }

    def chat(
        self,
        messages: list,
        tools: list | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int = 8192,
        timeout: float | None = None,
    ) -> dict:
        temp = self.cfg.get("temperature", 0.35) if temperature is None else temperature
        to = timeout or float(self.cfg.get("timeout") or 300)
        active_model = str(model or self.cfg.get("model", "auto"))
        auto_switch = bool(self.cfg.get("auto_quota_switch", True))

        # Kullanıcı doğrudan bir Gemini modeli seçtiyse önce onu dene (tool calling destekli)
        if active_model.lower().startswith("gemini-") and self._gemini is None:
            # Gemini anahtarı yok: gateway'e düş, aksi hâlde model adı 400/404 verir.
            gw_fallback = str(self.cfg.get("worker_model") or "deepseek-v4.1-flash")
            print(f"[LLM] Gemini anahtarı yok; '{gw_fallback}' modeline geçiliyor.")
            active_model = gw_fallback
            model = gw_fallback
        if active_model.lower().startswith("gemini-") and self._gemini is not None:
            result = self._gemini.chat(
                messages=messages,
                tools=tools,
                temperature=temp,
                max_tokens=max_tokens,
                timeout=to,
                preferred_model=active_model,
                single_model_only=not auto_switch,
            )
            if result is not None:
                return result
            if not auto_switch:
                raise LLMError(f"'{active_model}' kotası doldu ve Oto Kota Geçişi kapalı.")
            print("[LLM] Gemini modelleri tükendi, gateway modeline geçiliyor…")
            gw_fallback = str(self.cfg.get("worker_model") or "deepseek-v4.1-flash")
            return self._gateway_chat(
                messages=messages,
                tools=tools,
                model=gw_fallback,
                temperature=temp,
                max_tokens=max_tokens,
                timeout=to,
            )

        # --- 0. Göreve uygun otomatik yönlendirme ---
        requested = str(model or self.cfg.get("model", "") or "").strip()
        auto_route = bool(self.cfg.get("auto_route", True))
        profile = str(self.cfg.get("model_profile", "auto") or "auto").lower()
        last_route_err: LLMError | None = None
        if auto_route and requested.lower() in ("", "auto", "otomatik"):
            task = profile if profile in router.PROFILES else router.detect_task(messages, tools)
            chain = router.chain_for(task, [self.cfg.get("worker_model")])
            self.last_task = task
            tried = []
            for candidate in chain:
                if not router.is_chat_model(candidate):
                    continue
                if self.cooldowns.down(candidate):
                    continue
                try:
                    result = self._gateway_chat(
                        messages=messages,
                        tools=tools,
                        model=candidate,
                        temperature=temp,
                        max_tokens=max_tokens,
                        timeout=to,
                    )
                    result["_model"] = candidate
                    if candidate != self.last_model and self.last_model:
                        self._emit("switched", candidate, f"{self.last_model} → {candidate} ({task})")
                    self.last_model = candidate
                    self._emit("used", candidate, task)
                    return result
                except LLMError as exc:
                    err_text = str(exc)
                    if "401" in err_text:
                        raise
                    last_route_err = exc
                    kind = router.classify_error(err_text)
                    seconds = self.cooldowns.mark(candidate, kind, err_text)
                    tried.append(candidate)
                    self._emit("failed", candidate, f"{kind} · {int(seconds)}s devre dışı")
                    continue
            if tried:
                self._emit("exhausted", "", f"denenen: {', '.join(tried)}")

        # --- 1. Ana model: Gateway (DeepSeek vb.) ---
        try:
            target_model = model or self.cfg.get("model", "auto")
            if last_route_err is not None and str(target_model).strip().lower() in ("", "auto", "otomatik"):
                raise last_route_err
            result = self._gateway_chat(
                messages=messages,
                tools=tools,
                model=model,
                temperature=temp,
                max_tokens=max_tokens,
                timeout=to,
            )
            used = str((result or {}).get("_model") or model or self.cfg.get("model", ""))
            if used:
                self.last_model = used
            return result
        except LLMError as gw_err:
            err_low = str(gw_err).lower()
            # Sadece kota/rate-limit hatalarında ve auto_switch açıksa Gemini'ya geç
            is_quota = any(k in err_low for k in ("429", "503", "quota", "rate", "exhausted"))
            if not is_quota or not auto_switch or self._gemini is None:
                raise

        # --- 2. Fallback: Gemini model zinciri ---
        print("[LLM] Gateway kotası doldu, Gemini modelleri deneniyor…")
        result = self._gemini.chat(
            messages=messages,
            tools=tools,
            temperature=temp,
            max_tokens=max_tokens,
            timeout=to,
        )
        if result is not None:
            return result

        raise LLMError("Gateway ve tüm Gemini modelleri kotasını tüketti. Lütfen bekleyin.")

    def _gateway_chat(
        self,
        messages: list,
        tools: list | None = None,
        model: str | None = None,
        temperature: float = 0.35,
        max_tokens: int = 8192,
        timeout: float = 300,
    ) -> dict:
        url = str(self.cfg.get("base_url", "")).rstrip("/") + "/chat/completions"
        model_name = model or self.cfg.get("model", "auto")
        body = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
            effort = str(self.cfg.get("reasoning_effort", "") or "").strip()
            if effort:
                body["reasoning_effort"] = effort

        last_err: Exception | None = None
        sem = self._semaphore(model_name)
        for attempt in range(6):
            sem.acquire()
            try:
                resp = requests.post(
                    url,
                    headers=self._headers(),
                    json=body,
                    timeout=timeout or float(self.cfg.get("timeout", 300)),
                )
            except requests.RequestException as exc:
                last_err = exc
                time.sleep(1.5 * (attempt + 1))
                continue
            finally:
                sem.release()

            if resp.status_code == 400 and "reasoning_effort" in body:
                body.pop("reasoning_effort", None)
                sem.acquire()
                try:
                    resp = requests.post(
                        url,
                        headers=self._headers(),
                        json=body,
                        timeout=timeout or float(self.cfg.get("timeout", 300)),
                    )
                except requests.RequestException as exc:
                    last_err = exc
                    continue
                finally:
                    sem.release()

            if resp.status_code == 401:
                raise LLMError("API anahtarı reddedildi (401). Ayarlardan anahtarı kontrol et.")
            if resp.status_code == 429 or resp.status_code >= 500:
                last_err = LLMError(f"429:{resp.status_code}: {resp.text[:300]}")
                wait = min(20.0, 2.0 * (attempt + 1))
                if "eşzamanlı" in resp.text or "concurren" in resp.text.lower():
                    wait = min(30.0, 4.0 * (attempt + 1))
                time.sleep(wait)
                continue
            if resp.status_code != 200:
                raise LLMError(f"API {resp.status_code}: {resp.text[:500]}")

            try:
                data = resp.json()
                message = data["choices"][0]["message"]
                if isinstance(message, dict):
                    message["_usage"] = data.get("usage") or {}
                return message
            except Exception as exc:
                raise LLMError(f"Beklenmeyen API yanıtı: {exc}") from exc

        raise LLMError(f"API'ye ulaşılamadı: {last_err}")

    def ocr(self, path: str, region: tuple[int, int] | None = None, layout: bool = True) -> dict:
        """Calls /v1/ocr and returns text plus optional text boxes in screen coordinates."""
        img = Image.open(path).convert("RGB")
        scale = 1.0
        if img.width > 2400:
            scale = 2400 / img.width
            img = img.resize((2400, max(1, int(img.height * scale))), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

        url = str(self.cfg.get("base_url", "")).rstrip("/") + "/ocr"
        ocr_model = self.cfg.get("ocr_model", "dots-ocr")
        body = {"image": data_url, "model": ocr_model, "layout": bool(layout)}
        sem = self._semaphore(ocr_model)
        sem.acquire()
        try:
            resp = requests.post(url, headers=self._headers(), json=body, timeout=180)
        finally:
            sem.release()
        if resp.status_code != 200:
            raise LLMError(f"OCR {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
        text = str(data.get("text") or "").strip()

        ox, oy = region or (0, 0)
        elements: list[dict] = []
        pages = data.get("pages") or []
        if pages and isinstance(pages[0], dict):
            for block in pages[0].get("blocks") or []:
                if not isinstance(block, dict):
                    continue
                bbox = block.get("bbox") or []
                if len(bbox) != 4:
                    continue
                x1, y1, x2, y2 = bbox
                elements.append(
                    {
                        "text": str(block.get("text") or "").strip()[:200],
                        "type": block.get("category") or "Text",
                        "x": int(ox + x1 / scale),
                        "y": int(oy + y1 / scale),
                        "w": int((x2 - x1) / scale),
                        "h": int((y2 - y1) / scale),
                    }
                )
        return {"text": text, "elements": [e for e in elements if e["text"] or e["type"] == "Picture"][:120]}

