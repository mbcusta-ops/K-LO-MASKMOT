from __future__ import annotations

from dataclasses import dataclass

import pc
import pc_ext


@dataclass
class ToolContext:
    agent: object
    manager: object
    llm: object
    cfg: dict


def _fn(name: str, description: str, props: dict | None = None, required: list | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": props or {},
                "required": required or [],
            },
        },
    }


def _s(desc: str) -> dict:
    return {"type": "string", "description": desc}


def _i(desc: str) -> dict:
    return {"type": "integer", "description": desc}


def _n(desc: str) -> dict:
    return {"type": "number", "description": desc}


PC_TOOLS = [
    _fn("screen_info", "Ekran boyutu, sanal ekran, imleç konumu ve aktif pencere bilgisini verir."),
    _fn("screenshot", "Ekran görüntüsünü dosyaya kaydeder ve yolunu döndürür (model göremez).", {"region": _s("Boş = tüm ekran; ya da 'x,y,genişlik,yükseklik'")}),
    _fn("look_screen", "Ekranın güncel görüntüsünü alır ve görüntüyü doğrudan görürsün (vision). Neye tıklayacağını görmek için kullan.", {"region": _s("Boş = tüm ekran; ya da 'x,y,genişlik,yükseklik'")}),
    _fn("ocr_screen", "Ekrandaki yazıları OCR modeliyle okur ve düz metin döndürür.", {"region": _s("Boş = tüm ekran; ya da 'x,y,genişlik,yükseklik'")}),
    _fn("mouse_move", "Fareyi verilen ekran koordinatına yumuşakça götürür.", {"x": _i("X koordinatı"), "y": _i("Y koordinatı"), "duration": _n("Saniye cinsinden süre (varsayılan 0.25)")}, ["x", "y"]),
    _fn("mouse_click", "Fareyle tıklar (gerekirse önce imleci taşır).", {"x": _i("X (boş bırakılırsa mevcut konum)"), "y": _i("Y (boş bırakılırsa mevcut konum)"), "button": _s("left / right / middle"), "count": _i("Tık sayısı 1-3")}),
    _fn("mouse_drag", "Bir noktadan diğerine sürükle-bırak yapar.", {"x1": _i("Başlangıç X"), "y1": _i("Başlangıç Y"), "x2": _i("Bitiş X"), "y2": _i("Bitiş Y"), "duration": _n("Süre (saniye)"), "button": _s("left / right / middle")}, ["x1", "y1", "x2", "y2"]),
    _fn("scroll", "Fare tekerleğiyle kaydırır. Pozitif = yukarı, negatif = aşağı.", {"amount": _i("Kaydırma miktarı (örn. 3 veya -5)"), "x": _i("X (isteğe bağlı)"), "y": _i("Y (isteğe bağlı)")}, ["amount"]),
    _fn("type_text", "Metni etkin pencereye yazar (Türkçe karakterler desteklenir).", {"text": _s("Yazılacak metin")}, ["text"]),
    _fn("press_keys", "Tuş kombinasyonu basar. Örnek: 'ctrl+s', 'alt+f4', 'enter', 'win'", {"keys": _s("Kombinasyon")}, ["keys"]),
    _fn("clipboard_get", "Panodaki metni okur."),
    _fn("clipboard_set", "Panoya metin yazar.", {"text": _s("Metin")}, ["text"]),
    _fn("windows_list", "Görünür pencereleri başlık, konum ve pid ile listeler."),
    _fn("window_focus", "Başlığı eşleşen pencereyi öne getirir.", {"title": _s("Pencere başlığının bir kısmı")}, ["title"]),
    _fn("window_close", "Başlığı eşleşen pencereyi kapatır.", {"title": _s("Pencere başlığının bir kısmı")}, ["title"]),
    _fn("open_url", "Varsayılan tarayıcıda URL açar.", {"url": _s("Açılacak adres")}, ["url"]),
    _fn(
        "run_command",
        "Windows komut satırı komutu çalıştırır. Yıkıcı komutlar (format, diskpart, del /s, "
        "shutdown, reg delete) için önce kullanıcıdan onay al, sonra confirm=true ile çağır.",
        {"command": _s("Komut"), "timeout": _i("Saniye (varsayılan 60)"), "confirm": {"type": "boolean", "description": "Yıkıcı komut için kullanıcı onayı verildiyse true"}},
        ["command"],
    ),
    _fn("run_admin", "Komutu yönetici (UAC) yetkisiyle çalıştırır. Yıkıcı komutlarda confirm gerekir.", {"command": _s("Komut"), "timeout": _i("Saniye"), "reason": _s("Neden yönetici gerekiyor?"), "confirm": {"type": "boolean", "description": "Kullanıcı onayı varsa true"}}, ["command"]),
    _fn("admin_status", "Uygulamanın yönetici yetkisiyle çalışıp çalışmadığını söyler."),
    _fn("power_status", "Pil/şarj durumunu döndürür (yüzde, prizde mi, kalan dakika)."),
    _fn("ask_user", "Kullanıcıya kısa bir soru sorar ve arayüzde balon olarak gösterir.", {"question": _s("Sorulacak kısa soru")}, ["question"]),
    _fn("perform_show", "Masaüstünde kostümlü gösteri yapar (süpermen uçuşu+lazer, ninja, dj, hayalet…).", {"show": _s("Gösteri adı: superman, ninja, space, dj, cat, robot, ghost, racer, scientist, cowboy (boş = rastgele)")}),
    _fn("list_shows", "Yapılabilen gösterileri listeler."),
    _fn("perform_meme", "Rastgele (veya seçilen) bir internet meme'ini canlandırır: replik + kostüm + hareket.", {"meme": _s("Meme adı: fine, stonks, doge, nyan, drake, troll, rage, coffin, chad, cheems (boş = rastgele)")}),
    _fn("list_memes", "Mevcut meme'leri listeler."),
    _fn("remember", "Kalıcı not kaydeder (sonraki oturumlarda hatırlanır).", {"text": _s("Not metni"), "tag": _s("İsteğe bağlı etiket")}, ["text"]),
    _fn("recall", "Kayıtlı notları arar/listeler.", {"query": _s("Arama kelimesi (boş = son notlar)")}),
    _fn("set_reminder", "Belirtilen dakika sonra hatırlatma kurar.", {"minutes": _n("Kaç dakika sonra"), "text": _s("Hatırlatılacak şey")}, ["minutes", "text"]),
    _fn("usage_stats", "Kullanım istatistiklerini ve odak durumunu döndürür."),
    _fn("schedule_mission", "Görevi ileri bir zamanda otomatik çalıştırılmak üzere planlar.", {"minutes": _n("Kaç dakika sonra"), "task": _s("Çalıştırılacak görev"), "repeat": {"type": "boolean", "description": "Aynı aralıkla tekrarlansın mı"}}, ["minutes", "task"]),
    _fn("list_missions", "Zamanlanmış görevleri listeler."),
    _fn("restart_as_admin", "KILO'yu UAC istemiyle yönetici olarak yeniden başlatır.", {"reason": _s("Kullanıcıya gösterilecek neden")}),
    _fn("speak", "Kullanıcıya sesli yanıt verir (metni okur). Ekrana bakmayan kullanıcı için önemli sonuçları sesle söyle.", {"text": _s("Söylenecek metin (kısa tut)")}, ["text"]),
    _fn("wait", "Belirtilen saniye kadar bekler.", {"seconds": _n("Saniye (en fazla 30)")}, ["seconds"]),
    _fn("listen_mic", "Mikrofonu açar, kullanıcı konuşmasını dinler ve metne çevirir. Kullanıcı sesli komut verecekse kullan.", {"seconds": _n("En fazla kaç saniye dinlenecek (varsayılan 15)")}),
]

# --- Genişletilmiş Araçlar ---

EXT_TOOLS = [
    # Dosya sistemi
    _fn("file_read", "Dosya içeriğini okur.",
        {"path": _s("Dosya yolu"), "encoding": _s("Kodlama (varsayılan utf-8)"), "max_chars": _i("Maksimum karakter sayısı")}, ["path"]),
    _fn(
        "file_write",
        "Dosyaya metin yazar (append=true → sona ekler). Sistem klasörlerine yazmak için confirm gerekir.",
        {
            "path": _s("Dosya yolu"),
            "content": _s("Yazılacak içerik"),
            "encoding": _s("Kodlama"),
            "append": {"type": "boolean", "description": "Sona ekle"},
            "confirm": {"type": "boolean", "description": "Sistem klasörüne yazımda kullanıcı onayı"},
        },
        ["path", "content"],
    ),
    _fn(
        "file_delete",
        "Dosya veya dizini siler. Yıkıcı: önce kullanıcıdan onay al, sonra confirm=true ile çağır.",
        {"path": _s("Dosya/dizin yolu"), "confirm": {"type": "boolean", "description": "Kullanıcı onayı verildiyse true"}},
        ["path"],
    ),
    _fn("file_copy", "Dosya veya dizini kopyalar.",
        {"src": _s("Kaynak"), "dst": _s("Hedef")}, ["src", "dst"]),
    _fn("file_move", "Dosya veya dizini taşır / yeniden adlandırır.",
        {"src": _s("Kaynak"), "dst": _s("Hedef")}, ["src", "dst"]),
    _fn("dir_list", "Dizin içeriğini listeler.",
        {"path": _s("Dizin yolu (varsayılan: .)"), "pattern": _s("Glob deseni örn. *.py"), "recursive": {"type": "boolean", "description": "Alt dizinler dahil"}}),
    _fn("file_search", "Dizin içindeki dosyalarda anahtar kelime arar.",
        {"directory": _s("Aranacak dizin"), "keyword": _s("Aranacak kelime"), "extension": _s("Sadece bu uzantı, örn. .py"), "max_results": _i("Maks sonuç")}, ["directory", "keyword"]),
    # Sistem izleme
    _fn("system_stats", "CPU, RAM, disk ve ağ kullanım istatistiklerini döndürür."),
    _fn("process_list", "Çalışan süreçleri listeler.",
        {"filter_name": _s("İsme göre filtrele")}),
    _fn(
        "process_kill",
        "Süreci PID veya isimle sonlandırır. Yıkıcı: confirm gerekir; kritik sistem süreçleri korumalıdır.",
        {
            "pid": _i("Süreç ID"),
            "name": _s("Süreç adı (kısmi eşleşme)"),
            "confirm": {"type": "boolean", "description": "Kullanıcı onayı verildiyse true"},
        },
    ),
    _fn("network_info", "Ağ arayüzleri ve TCP bağlantı bilgisini döndürür."),
    # Bildirimler
    _fn("toast_notify", "Windows 10/11 toast bildirimi gönderir.",
        {"title": _s("Başlık"), "message": _s("Mesaj"), "duration": _i("Saniye (varsayılan 5)")}, ["title", "message"]),
    _fn("taskbar_flash", "Görev çubuğunda pencereyi yanıp söndürür (dikkat çekmek için)."),
    # Uygulama kontrolü
    _fn("app_launch", "Uygulama başlatır.",
        {"path": _s("Çalıştırılacak dosya yolu"), "args": _s("Komut satırı argümanları"), "admin": {"type": "boolean", "description": "Yönetici yetkisiyle başlat"}}, ["path"]),
    _fn(
        "service_control",
        "Windows servisini yönetir: query / start / stop / restart. Kritik servisler korumalıdır; "
        "stop/restart için önce kullanıcıdan onay al, sonra confirm=true ile çağır.",
        {
            "name": _s("Servis adı"),
            "action": _s("query / start / stop / restart"),
            "confirm": {"type": "boolean", "description": "stop/restart için kullanıcı onayı verildiyse true"},
        },
        ["name"],
    ),
    _fn("installed_apps", "Yüklü programları listeler.",
        {"search": _s("İsme göre filtrele")}),
    # İnternet
    _fn("http_get", "HTTP GET isteği gönderir.",
        {"url": _s("URL"), "headers": {"type": "object", "description": "İsteğe bağlı HTTP başlıkları"}, "timeout": _i("Zaman aşımı saniye")}, ["url"]),
    _fn("http_post", "HTTP POST isteği gönderir.",
        {"url": _s("URL"), "json_body": {"type": "object", "description": "JSON gövdesi"}, "form_body": {"type": "object", "description": "Form verisi"}, "headers": {"type": "object", "description": "HTTP başlıkları"}, "timeout": _i("Zaman aşımı")}, ["url"]),
    _fn("file_download", "URL'den dosya indirir.",
        {"url": _s("İndirme URL'si"), "save_path": _s("Kaydedilecek dosya yolu"), "timeout": _i("Zaman aşımı saniye")}, ["url", "save_path"]),
    _fn("web_scrape", "Web sayfasını metin olarak çeker.",
        {"url": _s("URL"), "timeout": _i("Zaman aşımı")}, ["url"]),
    # Registry
    _fn("registry_read", "Windows Registry anahtarını veya değerini okur. Örn: 'HKCU\\\\Software\\\\MyApp'",
        {"path": _s("Registry yolu (HKCU\\\\...)"), "value_name": _s("Değer adı (boş = tüm değerleri listele)")}, ["path"]),
    _fn(
        "registry_write",
        "Registry değeri yazar. reg_type: REG_SZ, REG_DWORD, REG_QWORD... Onay alıp confirm=true ile çağır.",
        {
            "path": _s("Registry yolu"),
            "value_name": _s("Değer adı"),
            "data": _s("Yazılacak veri"),
            "reg_type": _s("REG_SZ / REG_DWORD / REG_QWORD / REG_EXPAND_SZ"),
            "confirm": {"type": "boolean", "description": "Kullanıcı onayı verildiyse true"},
        },
        ["path", "value_name", "data"],
    ),
    _fn(
        "registry_delete",
        "Registry değeri veya anahtarı siler. Yıkıcı: önce kullanıcıdan onay al, sonra confirm=true ile çağır.",
        {
            "path": _s("Registry yolu"),
            "value_name": _s("Değer adı (boş = anahtar sil)"),
            "delete_key": {"type": "boolean", "description": "Anahtarın kendisini sil"},
            "confirm": {"type": "boolean", "description": "Kullanıcı onayı verildiyse true"},
        },
        ["path"],
    ),
    # Medya, ses, parlaklık & pano geçmişi
    _fn("media_control", "Medya oynatıcı ve sistem sesini kontrol eder: play_pause, next, prev, stop, vol_up, vol_down, mute.",
        {"action": _s("play_pause / next / prev / stop / vol_up / vol_down / mute"), "steps": _i("Tekrar sayısı (ses artır/azalt için örn. 3)")}, ["action"]),
    _fn("brightness_set", "Ekran parlaklığını 0-100 arasında ayarlar.",
        {"level": _i("Parlaklık yüzdesi (0-100)")}, ["level"]),
    _fn("clipboard_history", "Son kopyalanan pano geçmişini döndürür."),
]

PC_TOOLS = PC_TOOLS + EXT_TOOLS

ORCH_TOOLS = PC_TOOLS + [
    _fn("spawn_agent", "Paralel çalışacak yeni bir alt ajan başlatır. Görev bölmek için kullan.", {"name": _s("Kısa ajan adı"), "role": _s("Rol, örn. 'araştırmacı', 'tıklayıcı'"), "task": _s("Ajanın yapacağı tam görev"), "model": _s("İsteğe bağlı model adı"), "team": _s("İsteğe bağlı takım adı")}, ["name", "role", "task"]),
    _fn("spawn_team", "Aynı hedef için bir takım kurar: N ajan, farklı roller, ortak görev. Tümü paralel başlar.", {"team": _s("Takım adı, örn. 'Hava'"), "mission": _s("Takımın ortak görevi"), "count": _i("Ajan sayısı (1-8)"), "roles": {"type": "array", "items": {"type": "string"}, "description": "Roller; boşsa akıllı varsayılanlar"}, "model": _s("İsteğe bağlı model")}, ["team", "mission"]),
    _fn("list_teams", "Kurulmuş takımları, üyelerini ve durumlarını listeler."),
    _fn("list_agents", "Tüm ajanların kimlik, rol, durum ve son işlem bilgisini listeler."),
    _fn("tell_agent", "Bir ajana ya da tüm takıma mesaj/ek talimat gönderir. Takım için 'team:AD' kullan.", {"agent_id": _s("Ajan kimliği (A2) veya 'team:AD'"), "message": _s("Mesaj")}, ["agent_id", "message"]),
    _fn("stop_agent", "Bir ajanı veya tüm takımı durdurur.", {"agent_id": _s("Ajan kimliği (A2) veya 'team:AD'")}, ["agent_id"]),
    _fn("wait_agents", "Ajanların/takımların bitmesini bekler ve durumlarını döndürür.", {"agent_ids": {"type": "array", "items": {"type": "string"}, "description": "Ajan kimlikleri veya 'team:AD' (boş = tüm çalışanlar)"}, "timeout": _n("En fazla kaç saniye")}),
]


def execute(name: str, args: dict, ctx: ToolContext) -> dict:
    """Runs a tool call and always returns a JSON-serializable dict."""
    try:
        return _dispatch(name, args or {}, ctx)
    except pc.Interrupted:
        return {"ok": False, "error": "Acil durdurma etkin. İşlem iptal edildi."}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def _ui_call(ui_ref, fn) -> None:
    """Tkinter widget çağrılarını arka plan thread'inden ana döngüye taşır."""
    root = getattr(ui_ref, "root", None)
    if root is not None and hasattr(root, "after"):
        try:
            root.after(0, fn)
            return
        except Exception:
            pass
    fn()


def _dispatch(name: str, a: dict, ctx: ToolContext) -> dict:
    pc.check()
    if name == "screen_info":
        return {"ok": True, **pc.screen_info()}
    if name == "screenshot":
        return pc.capture(a.get("region"))
    if name == "look_screen":
        shot = pc.capture(a.get("region"))
        return {
            "ok": True,
            "width": shot["width"],
            "height": shot["height"],
            "note": "Ekran görüntüsü bir sonraki kullanıcı mesajında görüntü olarak eklendi.",
            "__image__": shot["path"],
        }
    if name == "ocr_screen":
        shot = pc.capture(a.get("region"))
        ox, oy = shot["region"][0], shot["region"][1]
        data = ctx.llm.ocr(shot["path"], region=(ox, oy))
        return {
            "ok": True,
            "text": data["text"][:12000],
            "elements": data["elements"],
            "note": "elements içindeki x,y mutlak ekran koordinatıdır (sol-üst köşe).",
        }
    if name == "mouse_move":
        return pc.mouse_move(a["x"], a["y"], float(a.get("duration", 0.25)))
    if name == "mouse_click":
        return pc.mouse_click(a.get("x"), a.get("y"), a.get("button", "left"), a.get("count", 1))
    if name == "mouse_drag":
        return pc.mouse_drag(a["x1"], a["y1"], a["x2"], a["y2"], float(a.get("duration", 0.6)), a.get("button", "left"))
    if name == "scroll":
        return pc.scroll(int(a["amount"]), a.get("x"), a.get("y"))
    if name == "type_text":
        return pc.type_text(a["text"], float(a.get("interval", 0.005)))
    if name == "press_keys":
        return pc.press_keys(a["keys"])
    if name == "clipboard_get":
        return pc.clipboard_get()
    if name == "clipboard_set":
        return pc.clipboard_set(a["text"])
    if name == "windows_list":
        return {"ok": True, **pc.list_windows()}
    if name == "window_focus":
        return pc.window_focus(a["title"])
    if name == "window_close":
        return pc.window_close(a["title"])
    if name == "open_url":
        return pc.open_url(a["url"])
    if name == "run_command":
        return pc.run_command(a["command"], a.get("timeout", 60), confirm=bool(a.get("confirm")))
    if name == "wait":
        return pc.sleep(a.get("seconds", 1))
    if name == "run_admin":
        import admin

        danger = pc.is_dangerous(a.get("command", ""))
        if danger and not a.get("confirm"):
            return {
                "ok": False,
                "needs_confirmation": True,
                "reason": f"Yönetici + yıkıcı komut ({danger}). Kullanıcıdan açık onay al, sonra confirm=true ile çağır.",
            }
        return admin.run_admin_command(a["command"], a.get("timeout", 90))
    if name == "admin_status":
        import admin

        return {"ok": True, **admin.whoami()}
    if name == "perform_show":
        import shows

        ui_ref = getattr(ctx.manager, "ui", None)
        if not ui_ref:
            return {"ok": False, "error": "Arayüz yok"}
        wanted = str(a.get("show") or "").strip().lower()
        if wanted and wanted not in shows.LINES:
            match = next((s for s in shows.SHOW_ORDER if wanted in s), "")
            wanted = match
        chosen = wanted or shows.pick_show(getattr(ui_ref, "_last_show", ""))
        _ui_call(ui_ref, lambda s=chosen: ui_ref.start_show(s))
        return {"ok": True, "show": chosen}
    if name == "perform_meme":
        import memes

        ui_ref = getattr(ctx.manager, "ui", None)
        if not ui_ref:
            return {"ok": False, "error": "Arayüz yok"}
        raw_meme = str(a.get("meme") or "").strip().lower()
        if raw_meme in memes.MEMES:
            chosen = raw_meme
        else:
            match = next((m for m in memes.MEME_ORDER if raw_meme and raw_meme in m), "")
            chosen = match or memes.pick_meme(getattr(ui_ref, "_last_meme", ""))
        _ui_call(ui_ref, lambda m=chosen: ui_ref.do_meme(m))
        return {"ok": True, "meme": chosen, "title": memes.title(chosen)}
    if name == "list_memes":
        import memes

        return {
            "ok": True,
            "memes": [
                {"id": k, "title": memes.title(k), "about": memes.subtitle(k)}
                for k in memes.MEME_ORDER
            ],
        }
    if name == "list_shows":
        import shows

        return {"ok": True, "shows": [{"id": k, "name": shows.SHOW_NAMES[k]} for k in shows.SHOW_ORDER]}
    if name == "power_status":
        return {"ok": True, **pc.power_status()}
    if name == "remember":
        store = getattr(ctx.manager, "store", None)
        if store is None:
            return {"ok": False, "error": "Hafıza hazır değil"}
        note = store.add_note(str(a.get("text") or ""), str(a.get("tag") or ""))
        return {"ok": bool(note), "note": note}
    if name == "recall":
        store = getattr(ctx.manager, "store", None)
        if store is None:
            return {"ok": False, "error": "Hafıza hazır değil"}
        return {"ok": True, "notes": store.notes(str(a.get("query") or ""))}
    if name == "set_reminder":
        store = getattr(ctx.manager, "store", None)
        if store is None:
            return {"ok": False, "error": "Hafıza hazır değil"}
        item = store.add_reminder(str(a.get("text") or ""), float(a.get("minutes") or 5))
        return {"ok": bool(item), "reminder": item}
    if name == "schedule_mission":
        store = getattr(ctx.manager, "store", None)
        if store is None:
            return {"ok": False, "error": "Hafıza hazır değil"}
        job = store.add_job(str(a.get("task") or ""), float(a.get("minutes") or 5), bool(a.get("repeat")))
        return {"ok": bool(job), "job": job}
    if name == "list_missions":
        store = getattr(ctx.manager, "store", None)
        if store is None:
            return {"ok": False, "error": "Hafıza hazır değil"}
        return {"ok": True, "jobs": store.jobs()}
    if name == "usage_stats":
        store = getattr(ctx.manager, "store", None)
        if store is None:
            return {"ok": False, "error": "Hafıza hazır değil"}
        return {"ok": True, **store.summary()}
    if name == "ask_user":
        ui_ref = getattr(ctx.manager, "ui", None)
        question = str(a.get("question") or "").strip()
        if not ui_ref:
            return {"ok": False, "error": "Soracak arayüz yok"}
        if not question:
            return {"ok": False, "error": "Soru metni boş"}
        _ui_call(ui_ref, lambda q=question: (ui_ref.show_bubble(q, 9000), ui_ref.speak(q)))
        return {"ok": True, "asked": question}
    if name == "restart_as_admin":
        import admin

        if admin.is_admin():
            return {"ok": True, "note": "Zaten yönetici modunda çalışıyorum."}
        ok = admin.relaunch_as_admin("--replace")
        return {"ok": ok, "note": "Yönetici olarak yeniden başlatılıyor (UAC onayı gerekir)." if ok else "UAC reddedildi veya açılamadı."}
    if name == "speak":
        speaker = getattr(ctx.manager, "speaker", None)
        if speaker is None:
            return {"ok": False, "error": "Ses motoru hazır değil"}
        speaker.say(str(a.get("text") or ""))
        return {"ok": True, "spoken": True}
    if name == "listen_mic":
        import stt

        if not stt.HAS_AUDIO:
            return {"ok": False, "error": "Mikrofon için sounddevice gerekli"}
        device = ctx.cfg.get("stt_device")
        recorder = stt.Recorder(device=int(device) if device not in (None, "", "auto") else None)
        audio = recorder.record_auto(max_seconds=float(a.get("seconds", 15) or 15))
        if audio is None:
            return {"ok": False, "error": "Ses algılanmadı"}
        result = stt.transcribe(ctx.cfg, audio=audio, language=str(ctx.cfg.get("stt_language", "tr") or "tr"))
        return {"ok": True, "text": result.get("text", ""), "path": result.get("path")}

    if name == "spawn_agent":
        agent = ctx.manager.spawn(
            name=a.get("name") or "Ajan",
            role=a.get("role") or "genel",
            task=a["task"],
            model=a.get("model") or ctx.cfg.get("worker_model"),
            parent=ctx.agent,
            team=str(a.get("team") or "").strip(),
        )
        return {"ok": True, "agent": agent.describe()}
    if name == "spawn_team":
        roles = a.get("roles") or []
        if isinstance(roles, str):
            roles = [r.strip() for r in roles.split(",") if r.strip()]
        return ctx.manager.spawn_team(
            team=str(a.get("team") or ""),
            mission=str(a.get("mission") or a.get("task") or ""),
            count=int(a.get("count") or 3),
            roles=roles,
            model=a.get("model") or ctx.cfg.get("worker_model"),
            parent=ctx.agent,
        )
    if name == "list_teams":
        return {"ok": True, "teams": ctx.manager.teams()}
    if name == "list_agents":
        return {"ok": True, "agents": ctx.manager.describe_all()}
    if name == "tell_agent":
        return ctx.manager.tell(a["agent_id"], a["message"])
    if name == "stop_agent":
        return ctx.manager.stop_agent(a["agent_id"])
    if name == "wait_agents":
        ids = a.get("agent_ids") or []
        if isinstance(ids, str):
            ids = [v.strip() for v in ids.split(",") if v.strip()]
        return ctx.manager.wait_agents(ids, float(a.get("timeout", 120)))

    # --- Genişletilmiş Araçlar (pc_ext) ---
    # Dosya sistemi
    if name == "file_read":
        return pc_ext.file_read(a["path"], a.get("encoding", "utf-8"), int(a.get("max_chars", 50000)))
    if name == "file_write":
        root = pc_ext.is_system_path(a.get("path", ""))
        if root and not a.get("confirm"):
            return {
                "ok": False,
                "needs_confirmation": True,
                "reason": f"'{root}' sistem klasöründe yazma işlemi. Kullanıcıdan onay al, sonra confirm=true ile çağır.",
            }
        return pc_ext.file_write(a["path"], a["content"], a.get("encoding", "utf-8"), bool(a.get("append", False)))
    if name == "file_delete":
        if not a.get("confirm"):
            return {"ok": False, "needs_confirmation": True, "reason": "Dosya/dizin silme işlemi geri alınamaz. Kullanıcıdan onay al, sonra confirm=true ile çağır."}
        return pc_ext.file_delete(a["path"])
    if name == "file_copy":
        return pc_ext.file_copy(a["src"], a["dst"])
    if name == "file_move":
        return pc_ext.file_move(a["src"], a["dst"])
    if name == "dir_list":
        return pc_ext.dir_list(a.get("path", "."), a.get("pattern", "*"), bool(a.get("recursive", False)))
    if name == "file_search":
        return pc_ext.file_search(a["directory"], a["keyword"], a.get("extension", ""), int(a.get("max_results", 50)))
    # Sistem izleme
    if name == "system_stats":
        return pc_ext.system_stats()
    if name == "process_list":
        return pc_ext.process_list(a.get("filter_name", ""))
    if name == "process_kill":
        protected = pc_ext.is_protected_process(a.get("pid"), a.get("name", ""))
        if protected:
            return {
                "ok": False,
                "blocked": True,
                "error": f"'{protected}' kritik bir sistem süreci; sonlandırılamaz (sistem çöker).",
            }
        if not a.get("confirm"):
            return {"ok": False, "needs_confirmation": True, "reason": "Süreç sonlandırma geri alınamaz. Kullanıcıdan onay al, sonra confirm=true ile çağır."}
        return pc_ext.process_kill(a.get("pid"), a.get("name", ""))
    if name == "network_info":
        return pc_ext.network_info()
    # Bildirimler
    if name == "toast_notify":
        return pc_ext.toast_notify(a["title"], a["message"], int(a.get("duration", 5)))
    if name == "taskbar_flash":
        return pc_ext.taskbar_flash(a.get("hwnd"))
    # Uygulama kontrolü
    if name == "app_launch":
        return pc_ext.app_launch(a["path"], a.get("args", ""), bool(a.get("admin", False)))
    if name == "service_control":
        action = str(a.get("action", "query") or "query").lower()
        target = str(a.get("name") or "")
        if action in ("stop", "restart"):
            protected = pc_ext.is_protected_service(target)
            if protected:
                return {
                    "ok": False,
                    "blocked": True,
                    "error": f"'{protected}' kritik bir Windows servisi; durdurulamaz.",
                }
            if not a.get("confirm"):
                return {
                    "ok": False,
                    "needs_confirmation": True,
                    "reason": f"'{target}' servisini {action} işlemi sistemi etkiler. Kullanıcıdan onay al, sonra confirm=true ile çağır.",
                }
        return pc_ext.service_control(target, action)
    if name == "installed_apps":
        return pc_ext.installed_apps(a.get("search", ""))
    # İnternet
    if name == "http_get":
        return pc_ext.http_get(a["url"], a.get("headers"), int(a.get("timeout", 20)))
    if name == "http_post":
        return pc_ext.http_post(a["url"], a.get("json_body"), a.get("form_body"), a.get("headers"), int(a.get("timeout", 30)))
    if name == "file_download":
        return pc_ext.file_download(a["url"], a["save_path"], int(a.get("timeout", 60)))
    if name == "web_scrape":
        return pc_ext.web_scrape(a["url"], a.get("selector", ""), int(a.get("timeout", 20)))
    # Registry
    if name == "registry_read":
        return pc_ext.registry_read(a["path"], a.get("value_name", ""))
    if name == "registry_write":
        if not a.get("confirm"):
            return {
                "ok": False,
                "needs_confirmation": True,
                "reason": "Registry yazma sistemi etkileyebilir. Kullanıcıdan onay al, sonra confirm=true ile çağır.",
            }
        return pc_ext.registry_write(a["path"], a["value_name"], a["data"], a.get("reg_type", "REG_SZ"))
    if name == "registry_delete":
        if not a.get("confirm"):
            return {"ok": False, "needs_confirmation": True, "reason": "Registry silme geri alınamaz. Kullanıcıdan onay al, sonra confirm=true ile çağır."}
        return pc_ext.registry_delete(a["path"], a.get("value_name", ""), bool(a.get("delete_key", False)))
    if name == "media_control":
        return pc_ext.media_control(a["action"], int(a.get("steps", 1)))
    if name == "brightness_set":
        return pc_ext.brightness_set(int(a["level"]))
    if name == "clipboard_history":
        ui_ref = getattr(ctx.manager, "ui", None)
        hist = list(getattr(ui_ref, "_clipboard_history", []) or []) if ui_ref else []
        return {"ok": True, "count": len(hist), "items": hist}

    return {"ok": False, "error": f"Bilinmeyen araç: {name}"}
