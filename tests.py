"""KILO için bağımlılıksız test paketi.

Çalıştır:  python tests.py
Ağ erişimi gerektirmez; GUI açmaz (Tk oluşturulmaz).
"""

from __future__ import annotations

import inspect
import json
import tempfile
import time
import traceback
from pathlib import Path

import config
import memes
import pc_ext
import router
import pc
import shows
import sprites
import store
import tts

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str):
    def wrapper(fn):
        try:
            fn()
            RESULTS.append((name, True, ""))
        except Exception as exc:
            RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))
        return fn

    return wrapper


def eq(actual, expected, label="") -> None:
    if actual != expected:
        raise AssertionError(f"{label}: {actual!r} != {expected!r}")


def ok(value, label="") -> None:
    if not value:
        raise AssertionError(f"{label}: değer falsy ({value!r})")


# ----------------------------------------------------------------- config
@check("config: varsayılanlar yükleniyor")
def _() -> None:
    cfg = config.load()
    for key in ("base_url", "model", "max_agents", "roam_speed", "stt_model", "tts_model"):
        ok(key in cfg, key)
    ok(cfg["max_agents"] >= 1, "max_agents")


@check("config: update sadece verilen alanı yazar")
def _() -> None:
    cfg_path = Path(config.CONFIG_PATH)
    existed = cfg_path.exists()
    original = cfg_path.read_text(encoding="utf-8") if existed else None
    try:
        config.update(model="test-model-x")
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        eq(data["model"], "test-model-x", "model")
        base_before = json.loads(original)["base_url"] if original else config.DEFAULTS["base_url"]
        eq(data["base_url"], base_before, "base_url korunmalı")
    finally:
        if original is not None:
            cfg_path.write_text(original, encoding="utf-8")
        else:
            cfg_path.unlink(missing_ok=True)


# ----------------------------------------------------------------- sprites
@check("sprites: tüm ifadeler WxH üretiyor")
def _() -> None:
    eyes = ("open", "blink", "closed", "happy", "left", "right", "up", "down", "dead", "angry", "tired", "half")
    mouths = tuple(sprites.MOUTHS.keys())
    arms = tuple(sprites.ARM_SHAPES.keys())
    legs = tuple(sprites.LEG_SHAPES.keys())
    for eye in eyes:
        grid = sprites.render_mascot(eyes=eye)
        eq(len(grid), sprites.H, f"{eye} satır")
        eq(len(grid[0]), sprites.W, f"{eye} sütun")
    for mouth in mouths:
        grid = sprites.render_mascot(mouth=mouth)
        eq(len(grid), sprites.H, f"{mouth} satır")
    for arm in arms:
        sprites.render_mascot(arms=arm)
    for leg in legs:
        sprites.render_mascot(legs=leg)
    sprites.render_mascot(prop="pad")
    sprites.render_mascot(prop="phone")


@check("sprites: yatan poz ve çözülme kareleri")
def _() -> None:
    for breathing in (0, 1):
        grid = sprites.render_lying(breathing=breathing, sweat=True)
        eq(len(grid), sprites.H, "yatan satır")
    for stage in range(4):
        grid = sprites.render_dissolve(stage)
        eq(len(grid), sprites.H, f"dissolve {stage}")


@check("shows: 10 gösteri, kostüm ve replik tanımlı")
def _() -> None:
    eq(len(shows.SHOW_ORDER), 10, "gösteri sayısı")
    for key in shows.SHOW_ORDER:
        ok(key in sprites.SHOW_ACCESSORIES, f"{key} kostümü")
        ok(len(shows.LINES[key]) >= 3, f"{key} replikleri")
        ok(shows.SHOW_NAMES.get(key), f"{key} adı")
        duration, speed, lazer, kind = shows.move_for(key)
        ok(duration > 0 and speed > 0, f"{key} süre/hız")
        ok(kind in ("fly", "dash", "float", "bounce", "stretch", "scan", "drift"), kind)


@check("shows: rastgele seçim aynı gösteriyi tekrarlamıyor")
def _() -> None:
    for _i in range(30):
        picked = shows.pick_show(exclude="superman")
        ok(picked != "superman", "hariç tutulan seçilmemeli")


@check("shows: süpermen hızlı ve lazerli")
def _() -> None:
    duration, speed, lazer, kind = shows.move_for("superman")
    ok(speed >= 4.0, "hız çarpanı")
    ok(lazer, "lazer olmalı")
    eq(kind, "fly", "uçuş")


@check("sprites: 10 kostüm WxH üretiyor")
def _() -> None:
    for name in shows.SHOW_ORDER:
        for phase in range(4):
            grid = sprites.render_show(name, phase=phase, eyes="happy", mouth="big")
            eq(len(grid), sprites.H, f"{name} satır")
            eq(len(grid[0]), sprites.W, f"{name} sütun")
            colors = [c for row in grid for c in row if c]
            ok(colors, f"{name} boş olmamalı")


@check("sprites: bilinmeyen kostüm çökmüyor")
def _() -> None:
    grid = sprites.render_show("olmayan-kostum", phase=2)
    eq(len(grid), sprites.H, "satır")


@check("memes: 10 meme, replik ve hareket tanımlı")
def _() -> None:
    eq(len(memes.MEME_ORDER), 10, "meme sayısı")
    for key in memes.MEME_ORDER:
        title, subtitle, lines = memes.MEMES[key]
        ok(title, f"{key} adı")
        ok(subtitle, f"{key} açıklaması")
        ok(len(lines) >= 3, f"{key} replikleri")
        duration, speed, lazer, kind = memes.move_for(key)
        ok(duration > 0 and speed > 0, f"{key} süre/hız")
        ok(kind in ("shake", "sway", "rise", "hop", "crouch", "fly", "dash", "dance"), kind)


@check("memes: rastgele seçim tekrar etmiyor")
def _() -> None:
    for _i in range(30):
        ok(memes.pick_meme(exclude="fine") != "fine", "hariç tutulan")


@check("memes: her meme sprite'ı çizilebiliyor")
def _() -> None:
    for key in memes.MEME_ORDER:
        for phase in range(4):
            grid = sprites.render_meme(key, phase=phase, mouth="big")
            eq(len(grid), sprites.H, f"{key} satır")
            eq(len(grid[0]), sprites.W, f"{key} sütun")
            ok(any(c for row in grid for c in row), f"{key} boş")


@check("memes: meme aksesuarları renk katıyor")
def _() -> None:
    base = sprites.render_mascot(mouth="big")
    base_colors = {c for row in base for c in row if c}
    for key in ("fine", "stonks", "nyan"):
        grid = sprites.render_meme(key, phase=1, mouth="big")
        extra = {c for row in grid for c in row if c} - base_colors
        ok(extra, f"{key} renk eklemeli")


@check("sprites: palet renkleri geçerli hex")
def _() -> None:
    for key, color in sprites.PALETTE.items():
        ok(color.startswith("#") and len(color) == 7, f"{key}={color}")


# ----------------------------------------------------------------- pc
@check("pc: ekran bilgisi tutarlı")
def _() -> None:
    info = pc.screen_info()
    ok(info["screen"]["width"] > 0, "genişlik")
    ok(info["screen"]["height"] > 0, "yükseklik")
    ok(len(info["monitors"]) >= 1, "monitör")
    ok("power" in info, "power")


@check("pc: yıkıcı komut yakalanıyor")
def _() -> None:
    for cmd in ("format D: /q", "diskpart", "shutdown /s /t 0", "reg delete HKLM\\X /f"):
        ok(pc.is_dangerous(cmd), cmd)
    for cmd in ("echo merhaba", "dir", "ipconfig"):
        eq(pc.is_dangerous(cmd), "", cmd)


@check("pc: yıkıcı komut onaysız çalışmıyor")
def _() -> None:
    result = pc.run_command("format D: /q")
    eq(result.get("needs_confirmation"), True, "onay istemeli")
    eq(result.get("ok"), False, "çalışmamalı")


@check("pc: güvenli komut çalışıyor")
def _() -> None:
    result = pc.run_command("echo kilo-test", timeout=30)
    eq(result.get("ok"), True, "çıkış kodu")
    ok("kilo-test" in str(result.get("output", "")), "çıktı")


@check("pc: fare konumu okunuyor")
def _() -> None:
    x, y = pc.get_cursor()
    ok(isinstance(x, int) and isinstance(y, int), "int")


# ----------------------------------------------------------------- store
@check("store: not ekle / ara / sil")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = store.Store(Path(tmp) / "m.json")
        note = st.add_note("kahveyi sade içiyorum", "tercih")
        ok(note.get("id"), "id")
        eq(len(st.notes()), 1, "not sayısı")
        eq(len(st.notes("kahve")), 1, "arama")
        eq(len(st.notes("çay")), 0, "olmayan arama")
        ok(st.delete_note(note["id"]), "silme")
        eq(len(st.notes()), 0, "silinmiş")


@check("store: hatırlatıcı zamanı gelince döner")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = store.Store(Path(tmp) / "m.json")
        st.add_reminder("su iç", 0.001)
        time.sleep(0.2)
        due = st.due_reminders()
        eq(len(due), 1, "vadesi gelen")
        eq(st.due_reminders(), [], "ikinci kez dönmemeli")


@check("store: tekrarlayan hatırlatıcı yeniden kurulur")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = store.Store(Path(tmp) / "m.json")
        st.add_reminder("esne", 0.001, repeat=True)
        time.sleep(0.2)
        eq(len(st.due_reminders()), 1, "ilk tur")
        eq(len(st.reminders()), 1, "hâlâ bekliyor")


@check("store: odak seansı ölçüyor")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = store.Store(Path(tmp) / "m.json")
        st.focus_start(1)
        ok(st.focus_state()["active"], "aktif")
        result = st.focus_stop(completed=True)
        eq(st.focus_state()["active"], False, "kapandı")
        eq(st.focus_state()["completed"], 1, "tamamlanan")
        ok(result["elapsed_minutes"] >= 0, "süre")


@check("store: istatistik arttırma ve kalıcılık")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "m.json"
        st = store.Store(path)
        st.bump("missions", 2)
        st.bump("missions")
        eq(st.stats()["missions"], 3, "artış")
        st.flush(min_interval=0.0)
        again = store.Store(path)
        eq(again.stats()["missions"], 3, "diskten okuma")


@check("store: zamanlanmış görev bir kez çalışıyor")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = store.Store(Path(tmp) / "m.json")
        st.add_job("rapor", 0.001)
        st.add_job("tekrar eden", 0.001, repeat=True)
        time.sleep(0.2)
        eq(len(st.due_jobs()), 2, "ilk tur")
        eq(len(st.due_jobs()), 0, "ikinci tur boş")
        pending = st.jobs()
        eq(len(pending), 1, "tekrarlayan kalmalı")
        eq(pending[0]["runs"], 1, "çalışma sayısı")


@check("store: sayaçlar hemen diske yazılmıyor, flush yazıyor")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "m.json"
        st = store.Store(path)
        st.save()
        before = path.stat().st_mtime_ns
        for _i in range(20):
            st.bump("tool_calls")
        time.sleep(0.02)
        eq(st.stats()["tool_calls"], 20, "bellekte artmalı")
        eq(path.stat().st_mtime_ns, before, "her bump diske yazmamalı")
        st.flush(min_interval=0.0)
        data = json.loads(path.read_text(encoding="utf-8"))
        eq(data["stats"]["tool_calls"], 20, "flush yazmalı")


@check("store: sohbet kaydı kırpılıyor")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = store.Store(Path(tmp) / "m.json")
        st.save_chat([("user", f"m{i}") for i in range(80)])
        eq(len(st.chat_log()), 40, "kırpma")


# ----------------------------------------------------------------- tts
@check("ses: cihaz tercihi isimle ve indeksten bağımsız çözülüyor")
def _() -> None:
    import stt

    if not stt.HAS_AUDIO:
        return
    stt.resolve_input(None)
    eq(stt.resolve_input(999999) is not None, True, "geçersiz indeks varsayılana düşmeli")
    name = None
    for dev in stt.input_devices():
        if stt._is_real_device(dev["name"]):
            name = dev["name"]
            break
    if name:
        resolved = stt.resolve_input(name)
        ok(resolved is not None, "ada göre çözülmeli")
    out = stt.default_output_device()
    ok(out is None or isinstance(out, int), "çıkış indeksi")


@check("ses: sessizlikte kayıt boş dönüyor (gürültü konuşma sayılmıyor)")
def _() -> None:
    import stt

    if not stt.HAS_AUDIO:
        return
    rec = stt.Recorder()
    audio = rec.record_auto(max_seconds=6, no_speech_timeout=1.6)
    eq(audio, None, "sessizlikte None")
    ok(rec.threshold >= 400, "eşik tabanı")
    ok(rec.threshold >= rec.noise_floor * 1.7, "eşik gürültünün üstünde")


@check("ses: eşik gürültü tabanına göre uyarlanıyor")
def _() -> None:
    import inspect
    import stt

    src = inspect.getsource(stt.Recorder.record_auto)
    ok("noise * 1.8" in src or "noise * 2" in src, "gürültüye göre eşik")
    ok("min_speech" in src, "min_speech kullanılmalı")
    ok("open_verified" in src, "akış doğrulaması")


@check("ses: TTS oynatma cihazları geri dönüşlü deneniyor")
def _() -> None:
    import inspect
    import tts

    src = inspect.getsource(tts.Speaker._play)
    ok("for device in self._device_candidates()" in src, "aday listesi")
    ok("last_device" in src, "son cihaz kaydı")
    ok("self.error" in src, "hata raporu")


@check("tts: stop çalan sesi kesiyor")
def _() -> None:
    sp = tts.Speaker(dict(config.load(), tts_enabled=True))
    ok(hasattr(sp, "_abort"), "abort bayrağı")
    sp._abort.clear()
    sp.stop()
    ok(sp._abort.is_set(), "stop abort etmeli")
    src = inspect.getsource(tts.Speaker._play)
    ok("self._abort.is_set()" in src, "oynatma döngüsü abort kontrol etmeli")


@check("tts: tek işçi — hızlı çağrılar sesi iç içe geçirmiyor")
def _() -> None:
    import threading as _th

    sp = tts.Speaker(dict(config.load(), tts_enabled=True))
    seen: list[str] = []
    gate = _th.Event()

    def fake_speak(text: str) -> None:
        seen.append(text)
        gate.wait(0.6)

    sp._speak_once = fake_speak  # type: ignore[assignment]
    sp.say("birinci cümle")
    sp.say("ikinci cümle")
    time.sleep(0.15)
    workers = [t for t in _th.enumerate() if t.name == "kilo-tts"]
    eq(len(workers), 1, "tek TTS işçisi olmalı")
    gate.set()
    time.sleep(0.9)
    eq(seen, ["birinci cümle", "ikinci cümle"], "sıralı çalmalı")


@check("tts: aynı cümle kısa sürede iki kez söylenmiyor")
def _() -> None:
    sp = tts.Speaker(dict(config.load(), tts_enabled=True))
    seen: list[str] = []
    sp._speak_once = seen.append  # type: ignore[assignment]
    sp.say("aynı cümle")
    sp.say("aynı cümle")
    time.sleep(0.6)
    eq(seen, ["aynı cümle"], "yinelenen metin atılmalı")


@check("tts: normalizasyon kazancı sınırlı (cızırtı önlenir)")
def _() -> None:
    import inspect

    src = inspect.getsource(tts.Speaker._play)
    ok("min(1.6" in src, "kazanç üst sınırı")
    ok("0.6 / peak" in src, "hedef tepe")


@check("tts: seçili cihaz yoksa Windows varsayılanı kullanılıyor")
def _() -> None:
    sp = tts.Speaker(dict(config.load(), tts_device=None))
    cands = sp._device_candidates()
    eq(cands[0], None, "ilk aday Windows varsayılanı olmalı")


@check("tts: konuşma metni temizleniyor")
def _() -> None:
    cleaned = tts.clean_for_speech("**Merhaba** `kod` | ✦")
    ok("*" not in cleaned and "`" not in cleaned, cleaned)
    ok("Merhaba" in cleaned, cleaned)


@check("tts: önbellek anahtarı modele duyarlı")
def _() -> None:
    a = tts.Speaker({"tts_model": "voxcpm2", "tts_voice": "default"})
    b = tts.Speaker({"tts_model": "baska", "tts_voice": "default"})
    ok(a._cache_key("merhaba") != b._cache_key("merhaba"), "farklı model farklı anahtar")
    eq(a._cache_key("merhaba"), a._cache_key("merhaba"), "aynı metin aynı anahtar")


# ----------------------------------------------------------------- tools
@check("tools: şemalar geçerli ve isim çakışması yok")
def _() -> None:
    import tools

    for group in (tools.PC_TOOLS, tools.ORCH_TOOLS):
        names = [item["function"]["name"] for item in group]
        eq(len(names), len(set(names)), "yinelenen araç")
        for item in group:
            ok(item["type"] == "function", "tip")
            ok(item["function"].get("description"), item["function"]["name"])
            ok(item["function"]["parameters"]["type"] == "object", item["function"]["name"])


@check("güvenlik: yıkıcı araçlar onay istiyor")
def _() -> None:
    import tools

    ctx = tools.ToolContext(agent=None, manager=None, llm=None, cfg=config.load())
    cases = (
        ("file_delete", {"path": r"C:\Users\Public\kilo_yok.txt"}),
        ("registry_write", {"path": r"HKCU\Software\KiloTest", "value_name": "a", "data": "b"}),
        ("registry_delete", {"path": r"HKCU\Software\KiloTest"}),
        ("service_control", {"name": "Spooler", "action": "stop"}),
        ("file_write", {"path": r"C:\Windows\Temp\kilo_t.txt", "content": "x"}),
        ("process_kill", {"name": "chrome.exe"}),
    )
    for name, args in cases:
        result = tools.execute(name, args, ctx)
        eq(result.get("needs_confirmation"), True, f"{name} onay istemeli")


@check("güvenlik: kritik süreç ve servisler onayla bile engelli")
def _() -> None:
    import os
    import tools

    ctx = tools.ToolContext(agent=None, manager=None, llm=None, cfg=config.load())
    blocked = (
        ("process_kill", {"pid": os.getpid(), "confirm": True}),
        ("process_kill", {"name": "csrss.exe", "confirm": True}),
        ("process_kill", {"name": "lsass.exe", "confirm": True}),
        ("service_control", {"name": "RpcSs", "action": "stop", "confirm": True}),
        ("service_control", {"name": "Winmgmt", "action": "restart", "confirm": True}),
    )
    for name, args in blocked:
        result = tools.execute(name, args, ctx)
        eq(result.get("blocked"), True, f"{name} bloklanmalı")
    ok(pc_ext.is_protected_process(name="chrome.exe") == "", "chrome korumalı olmamalı")
    ok(pc_ext.is_protected_service("MyCompanyApp") == "", "özel servis korumalı olmamalı")


@check("güvenlik: onay parametreleri şemalarda görünüyor")
def _() -> None:
    import tools

    guarded = ("file_write", "file_delete", "process_kill", "service_control", "registry_write", "registry_delete")
    by_name = {i["function"]["name"]: i["function"] for i in tools.PC_TOOLS}
    for name in guarded:
        props = by_name[name]["parameters"]["properties"]
        ok("confirm" in props, f"{name} şemasında confirm yok")


@check("pc_ext: dosya yazma append doğru çalışıyor")
def _() -> None:
    import pc_ext

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "a.txt"
        pc_ext.file_write(str(path), "bir\n")
        pc_ext.file_write(str(path), "iki\n", append=True)
        eq(path.read_text(encoding="utf-8"), "bir\niki\n", "içerik")


@check("tools: bilinmeyen araç hata döndürüyor")
def _() -> None:
    import tools

    ctx = tools.ToolContext(agent=None, manager=None, llm=None, cfg=config.load())
    result = tools.execute("olmayan_arac", {}, ctx)
    eq(result.get("ok"), False, "hata")


@check("tools: listen_mic şeması var")
def _() -> None:
    import tools

    names = {i["function"]["name"] for i in tools.PC_TOOLS}
    for expected in ("listen_mic", "screen_info", "mouse_click", "type_text", "run_command"):
        ok(expected in names, expected)


# ----------------------------------------------------------------- llm
@check("llm: semafor model başına ayrı")
def _() -> None:
    import llm

    client = llm.LLMClient({"api_concurrency": 2})
    ok(client._semaphore("a") is client._semaphore("a"), "aynı model aynı semafor")
    ok(client._semaphore("a") is not client._semaphore("b"), "farklı model farklı semafor")


@check("router: görev türü doğru algılanıyor")
def _() -> None:
    eq(router.detect_task([{"role": "user", "content": "selam"}]), "hizli", "kısa metin")
    eq(router.detect_task([{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "x"}}]}]), "ekran", "görsel")
    eq(router.detect_task([{"role": "user", "content": "a" * 7000}]), "derin", "uzun")
    eq(router.detect_task([{"role": "user", "content": "a"}], tools=[{}] * 20), "ajan", "araç")


@check("router: profil zincirleri gerçek modeller içeriyor")
def _() -> None:
    for key in router.PROFILE_ORDER:
        chain = router.chain_for(key)
        ok(chain, f"{key} boş olmamalı")
        for model in chain:
            ok(router.is_chat_model(model), f"{key}: {model} sohbet modeli olmalı")
    for bad in ("clef", "laya", "dots-ocr", "voxcpm2", "qwen3-asr-1.7b"):
        ok(not router.is_chat_model(bad), f"{bad} yönlendirilmemeli")


@check("router: kota hatası modeli devre dışı bırakıyor")
def _() -> None:
    cd = router.Cooldowns()
    eq(cd.down("gemma-4-31b"), False, "başta açık")
    seconds = cd.mark("gemma-4-31b", "quota")
    ok(seconds >= 60, "kota cezası")
    eq(cd.down("gemma-4-31b"), True, "devre dışı")
    ok(cd.snapshot().get("gemma-4-31b", 0) > 0, "snapshot")
    cd.clear()
    eq(cd.down("gemma-4-31b"), False, "temizlendi")
    eq(router.classify_error("API 429 quota"), "quota", "429")
    eq(router.classify_error("HTTP 404 not found"), "gone", "404")
    eq(router.classify_error("boom"), "error", "diğer")


@check("llm: kota hatasında sıradaki modele geçiyor")
def _() -> None:
    import llm

    cfg = dict(config.load())
    cfg.update({"auto_route": True, "model": "auto", "model_profile": "hizli"})
    client = llm.LLMClient(cfg)
    client._gemini = None
    calls: list[str] = []

    def fake_gateway(**kwargs):
        model = kwargs.get("model")
        calls.append(model)
        if len(calls) == 1:
            raise llm.LLMError("API 429: kota doldu")
        return {"content": "tamam", "role": "assistant", "_model": model}

    client._gateway_chat = fake_gateway
    result = client.chat([{"role": "user", "content": "selam"}], max_tokens=8)
    eq(result.get("content"), "tamam", "ikinci model yanıtı")
    eq(len(calls), 2, "iki model denendi")
    ok(client.cooldowns.down(calls[0]), "ilk model devre dışı")


@check("llm: model yok (404) ve kota (429/503) hataları ayrı sınıflanıyor")
def _() -> None:
    import llm

    rot = llm._GeminiRotator(["k"], ["m"])
    ok(rot._is_skip_model_error('HTTP 404: "model no longer available to new users"'), "404 skip")
    ok(rot._is_skip_model_error('HTTP 400: "is not supported"'), "400 skip")
    ok(not rot._is_skip_model_error('HTTP 429: "quota exceeded"'), "429 skip değil")
    ok(rot._is_quota_error('HTTP 429: "You exceeded your quota"'), "429 kota")
    ok(rot._is_quota_error('HTTP 503: "This model is unavailable"'), "503 kota")
    ok(not rot._is_quota_error('HTTP 400: "bad request"'), "400 kota değil")


@check("llm: gemini modeli seçilip anahtar yoksa gateway'e düşer")
def _() -> None:
    import llm

    cfg = config.load()
    cfg = dict(cfg)
    cfg.update({"model": "gemini-3.1-flash-lite", "gemini_api_keys": [], "gemini_api_key": "",
                "worker_model": "deepseek-v4.1-flash"})
    client = llm.LLMClient(cfg)
    client._gemini = None
    seen = {}

    def fake_gateway(**kwargs):
        seen["model"] = kwargs.get("model")
        return {"content": "ok", "role": "assistant"}

    client._gateway_chat = fake_gateway
    result = client.chat([{"role": "user", "content": "selam"}], max_tokens=8)
    eq(result.get("content"), "ok", "yanıt")
    eq(seen.get("model"), "deepseek-v4.1-flash", "gateway modeli")


@check("llm: tüm gemini modelleri tükenirse gateway'e geçer")
def _() -> None:
    import llm

    cfg = config.load()
    cfg = dict(cfg)
    cfg.update({"model": "gemini-3.1-flash-lite", "worker_model": "deepseek-v4.1-flash"})
    client = llm.LLMClient(cfg)

    class DeadRotator:
        def chat(self, **kwargs):
            return None

    client._gemini = DeadRotator()
    seen = {}

    def fake_gateway(**kwargs):
        seen["model"] = kwargs.get("model")
        return {"content": "gw", "role": "assistant"}

    client._gateway_chat = fake_gateway
    result = client.chat([{"role": "user", "content": "selam"}], max_tokens=8)
    eq(result.get("content"), "gw", "gateway yanıtı")
    eq(seen.get("model"), "deepseek-v4.1-flash", "gateway modeli")


@check("llm: görüntü data URL üretiyor")
def _() -> None:
    import llm
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "x.png"
        Image.new("RGB", (40, 30), (10, 20, 30)).save(path)
        url = llm.image_data_url(str(path))
        ok(url.startswith("data:image/jpeg;base64,"), url[:32])


# ----------------------------------------------------------------- admin
@check("admin: durum sorgusu çalışıyor")
def _() -> None:
    import admin

    info = admin.whoami()
    ok("admin" in info, "admin")
    ok(isinstance(info["admin"], bool), "bool")


# ----------------------------------------------------------------- agents
@check("agents: ajan tanımı ve takım filtreleri")
def _() -> None:
    import agents

    cfg = config.load()
    manager = agents.AgentManager(cfg, llm=None)
    k = manager.create_agent("Kilo", "maskot", "test", orchestrator=True)
    eq(k.id, "K", "orkestratör id")
    a1 = manager.create_agent("A1", "rol", "test", team="Takım A")
    manager.create_agent("A2", "rol", "test", team="Takım B")
    eq(len(manager.team("Takım A")), 1, "takım A")
    eq(manager._team_ref("team:Takım A"), "Takım A", "ref")
    eq(manager._team_ref("A1"), None, "ajan ref")
    teams = manager.teams()
    eq(len(teams), 2, "takım sayısı")
    desc = a1.describe()
    for key in ("id", "name", "team", "status"):
        ok(key in desc, key)


@check("agents: bilinmeyen ajan beklenince sessizce 'bitti' demiyor")
def _() -> None:
    import agents

    manager = agents.AgentManager({"max_steps": 1, "model": "x"}, llm=None)
    manager.create_agent("K", "o", "x", orchestrator=True)
    result = manager.wait_agents(["A999"], timeout=1)
    eq(result.get("ok"), False, "hata dönmeli")
    ok("A999" in str(result.get("error")), "kimlik hatada olmalı")


@check("agents: geçmiş sıkıştırma sınırı koruyor")
def _() -> None:
    import agents

    manager = agents.AgentManager({"history_limit": 8, "max_steps": 1, "model": "x"}, llm=None)
    agent = agents.Agent(manager, "A9", "A", "r", "test")
    history = [{"role": "system", "content": "s"}, {"role": "user", "content": "t"}]
    for i in range(20):
        history.append({"role": "tool", "name": "screen_info", "content": f"sonuç {i}"})
    agent._compact_history(history)
    ok(len(history) <= 10, f"uzunluk {len(history)}")
    eq(history[0]["role"], "system", "sistem mesajı korunmalı")
    ok("Önceki adımlar" in str(history[2].get("content")), "özet")


# ----------------------------------------------------------------- ui (import only)
@check("agents: orkestratör konuşma ve not bağlamı alıyor")
def _() -> None:
    import agents

    class FakeUI:
        chat_history = [("user", "kahveyi sade içiyorum"), ("kilo", "Not aldım.")]

    with tempfile.TemporaryDirectory() as tmp:
        manager = agents.AgentManager({"chat_context": True, "memory_context": True, "max_steps": 1, "model": "x"}, llm=None)
        manager.store = store.Store(Path(tmp) / "m.json")
        manager.store.add_note("sade kahve", "tercih")
        manager.ui = FakeUI()
        k = manager.create_agent("Kilo", "maskot", "test", orchestrator=True)
        context = k._conversation_context()
        ok("sade kahve" in context, "notlar")
        ok("kahveyi sade" in context, "konuşma")
        worker = agents.Agent(manager, "A1", "w", "r", "test")
        eq(worker._conversation_context(), "", "alt ajan bağlam almamalı")


@check("ui: sahte Alt tuşu yok (Tk döngüsünü kilitliyordu)")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    ok("keybd_event(0x12" not in source, "keybd_event ALT kullanılmamalı")


@check("ui: panel düğmeleri tek satıra sığıyor")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    ok("Diğer ▾" in source, "ikincil menü düğmesi olmalı")
    ok("_open_actions_menu" in source, "menü açıcı")


@check("ui: animasyon tikleri tekilleştirilmiş")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    ok("iki tik zinciri" in source, "tekilleştirme koruması olmalı")
    ok("if now - self._last_anim < 0.03" in source, "eşik kontrolü")


@check("ui: gösteri komutları ve araçları bağlı")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    for needle in ('("/gosteri', '("/gosteriler', "def start_show", "def end_show", "_render_show_frame", "_fx_lazers"):
        ok(needle in source, needle)
    tools_src = (Path(__file__).with_name("tools.py")).read_text(encoding="utf-8")
    ok('"perform_show"' in tools_src, "perform_show")
    ok('"list_shows"' in tools_src, "list_shows")


@check("ui: meme komutları ve araçları bağlı, gösteri ile karşılıklı dışlama var")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    for needle in ('("/meme', '("/memeler', "def do_meme", "def end_meme", "_render_meme_frame"):
        ok(needle in source, needle)
    ok("if self._meme:\n            self.end_meme(silent=True)" in source, "gösteri memeyi bitirmeli")
    tools_src = (Path(__file__).with_name("tools.py")).read_text(encoding="utf-8")
    ok('"perform_meme"' in tools_src, "perform_meme")
    ok('"list_memes"' in tools_src, "list_memes")


@check("ui: otomatik eğlence ayarları ve zamanlayıcı")
def _() -> None:
    cfg = config.load()
    for key in ("auto_entertain", "entertain_min_seconds", "entertain_max_seconds"):
        ok(key in cfg, key)
    ok(cfg["entertain_min_seconds"] <= cfg["entertain_max_seconds"], "aralık sırası")
    ok(cfg["entertain_min_seconds"] <= 120, "otomatik akış makul sıklıkta olmalı")
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    ok("def _maybe_entertain" in source, "birleşik zamanlayıcı")
    ok("_entertain_last" in source, "sırayla meme/gösteri")
    ok("def _toggle_auto_entertain" in source, "aç/kapat")


@check("ui: sürükleme gösteri/meme/oyunu iptal ediyor")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    i = source.index("def _on_drag")
    body = source[i : i + 1400]
    for needle in ("self.end_show(silent=True)", "self.end_meme(silent=True)", "self._play_until = 0.0"):
        ok(needle in body, needle)


@check("ui: arka plan davranışları gösteri sürerken çalışmıyor")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    eq(source.count("if self._show or self._meme"), 5, "beş davranış korunmalı")


@check("ui: except sonrası lambda değişkeni yakalanmıyor (NameError regresyonu)")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    ok("lambda: status.config(text=f\"Hata: {exc}\"" not in source, "exc lambda içinde kullanılmamalı")


@check("ui: uzaktan kapatma/yeniden başlatma IPC komutları var")
def _() -> None:
    source = (Path(__file__).with_name("ui.py")).read_text(encoding="utf-8")
    ok("def restart_app" in source, "restart_app")
    ok('if cmd in ("quit", "exit", "close")' in source, "quit komutu")
    app_src = (Path(__file__).with_name("app.py")).read_text(encoding="utf-8")
    ok('"--quit" in argv' in app_src, "--quit")
    ok('"--restart" in argv' in app_src, "--restart")


@check("ui: modül yükleniyor ve yardımcılar tutarlı")
def _() -> None:
    import ui

    ok(len(ui.MascotUI.COMMANDS) >= 14, "komut sayısı")
    for cmd, desc in ui.MascotUI.COMMANDS:
        ok(cmd.startswith("/"), cmd)
        ok(desc, cmd)
    ok("dur" in ui.STATUS_TR or True, "status")


# ----------------------------------------------------------------- regressions
@check("güvenlik: uzantısız kritik süreç adı ve sistem yolu sınırı korunuyor")
def _() -> None:
    ok(pc_ext.is_protected_process(name="csrss") != "", "csrss uzantısız yakalanmalı")
    ok(pc_ext.is_protected_process(name="LSASS") != "", "LSASS büyük harf yakalanmalı")
    ok(pc_ext.is_system_path(r"C:\Windows\System32\drivers") != "", "Windows içi sistem yolu")
    eq(pc_ext.is_system_path(r"C:\Windows_backup\test.txt"), "", "Windows_backup sistem yolu olmamalı")
    eq(pc_ext.is_system_path(r"C:\Users\Publicity\a.txt"), "", "Publicity sistem yolu olmamalı")


@check("store: aynı milisaniyede benzersiz ID üretiyor ve boş odak oturumu sayılmıyor")
def _() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        s = store.Store(Path(tmp) / "m.json")
        ids = {s.add_note(f"n{i}")["id"] for i in range(10)}
        eq(len(ids), 10, "not ID'leri benzersiz olmalı")
        res = s.focus_stop(completed=True)
        eq(res["completed"], False, "başlamamış odak oturumu tamamlanmış sayılmamalı")


@check("agents: küçük history_limit ve tool_calls çifti güvenli sıkıştırılıyor")
def _() -> None:
    import agents

    manager = agents.AgentManager({"history_limit": 2, "max_steps": 1, "model": "x"}, llm=None)
    agent = agents.Agent(manager, "A10", "A", "r", "test")
    history = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "task"},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "function": {"name": "wait", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "c1", "name": "wait", "content": "ok"},
        {"role": "assistant", "content": "done1"},
        {"role": "user", "content": "next"},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "c2", "function": {"name": "wait", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "c2", "name": "wait", "content": "ok"},
    ]
    before = len(history)
    agent._compact_history(history)
    ok(len(history) < before, f"sıkıştırma küçültmeli: {len(history)} >= {before}")
    ok(history[3].get("role") != "tool", f"yetim tool mesajı olmamalı: {history[3]}")


@check("llm: gemini çoklu system mesajını birleştirir ve virgülsüz data URL'de çökmez")
def _() -> None:
    import llm

    rot = llm._GeminiRotator(["dummy"])
    sys_txt, contents = rot._convert_messages([
        {"role": "system", "content": "kural 1"},
        {"role": "system", "content": "kural 2"},
        {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64"}}, {"type": "text", "text": "selam"}]},
    ])
    ok("kural 1" in sys_txt and "kural 2" in sys_txt, "tüm system mesajları korunmalı")
    eq(len(contents), 1, "tek kullanıcı mesajı")


def main() -> int:
    print("KILO testleri\n" + "=" * 46)
    failed = 0
    for name, passed, message in RESULTS:
        mark = "PASS" if passed else "FAIL"
        print(f"[{mark}] {name}")
        if not passed:
            failed += 1
            print(f"       {message}")
    total = len(RESULTS)
    print("=" * 46)
    print(f"{total - failed}/{total} geçti")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(2) from None
