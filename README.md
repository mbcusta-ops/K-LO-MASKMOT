# KILO — kara kare pixel maskot ajan

Masaüstünde yaşayan, **kara kare pixel** bir maskot. Tıklarsın, görev verirsin; gerçek fareyi,
klavyeyi, pencereyi ve ekranı kullanarak işi yapar. Kendi mouse'u (hayalet imleç) vardır ve
aynı anda birden fazla alt ajanı yönetebilir.

![maskot](mascot.png)

## Hızlı başlangıç

```powershell
cd kilo-mascot
pip install -r requirements.txt
copy config.example.json config.json
python app.py
```

veya çift tık: **`KILO Baslat.bat`** (pythonw ile sessiz başlar).

Masaüstü kısayolu (**KILO Asistan.lnk**) için:

```powershell
python install_shortcut.py              # kısayol
python install_shortcut.py --autostart  # + açılışta otomatik başlat
python install_shortcut.py --remove     # kaldır
```

Kısayol ikinci kez çalıştırılırsa yeni maskot açılmaz; çalışan örneğe yerel IPC ile
"sohbeti göster" komutu gider (adlandırılmış mutex + `127.0.0.1:51789`).

## Kullanım

| Ne | Nasıl |
|---|---|
| Aç | Masaüstündeki **KILO Asistan** kısayolu (ikinci kez açmak sohbeti öne getirir) |
| Sohbet | Maskota **tıkla** → sohbet balonu açılır → yaz → Enter (tekrar tıkla kapatır) |
| Gezinme | Kendiliğinden **iki ekranda da** dolaşır; sağ tık → **Gezinme: açık/kapalı** |
| Menü | Maskota **sağ tık** → koyu pixel menü (sohbet, kontrol merkezi, OCR, gezinme, durdur, çıkış) |
| Takım | Panel → **+ Takım kur**, ya da sohbette "3 ajanlı bir takım kur" |
| Sesle yaz | Sohbette **Mic** ya da **Ctrl+Alt+M** → konuş, susunca kendiliğinden biter |
| Gösteri | `/gosteri superman` ya da sağ tık → **Gösteri yap** |
| Meme | `/meme` (rastgele) veya `/meme nyan` — sağ tık → **Meme yap** |
| Okşama | Maskota **Ctrl + tık** → kalpler çıkar, enerjisi artar, kızgınlığı geçer |
| Komutlar | Sohbette **/yardim** → not, hatırlatıcı, odak, istatistik, model komutları |
| Model | Sohbet başlığındaki model etiketi ya da paneldeki açılır liste; `/model <ad>` |
| Sohbet modu | **Ctrl+Alt+Space** ya da panel → **🗣 Sohbet modu**; eller serbest, o da sesli cevap verir |
| Ses | Sohbette **🔊/🔇** düğmesi; cevaplarını sesli okur, ağzı konuşurken senkron oynar |
| Yönetici | Masaüstündeki **KILO Asistan (Yonetici)** kısayolu ya da panel → **🛡 Yönetici ol** |
| Kontrol merkezi | Sohbette **▣** ya da sağ tık → Kontrol merkezi |
| Maskotu taşı | Sürükle |
| Acil stop | **Ctrl + Alt + Shift + K** (veya paneldeki ■ DURDUR) |
| Ajan seç | Panelde ajana tıkla veya üstteki açılır listeden seç |
| Alt ajan | Panelde **+ Yeni ajan** ya da Kilo'ya "iki ajan başlat" de |

### Animasyonlar ve serbest gezinme
Maskot gerçek bir karakter gibi davranır; tüm hareketler `sprites.py` içindeki pixel ızgarasından
(satır/sütun bazlı bacak, kol, göz, ağız ve anten katmanları) üretilir.

| Durum | Animasyon |
|---|---|
| Boşta | Nefes gibi hafif zıplama, gözler fareyi izler, ara ara göz kırpar |
| Yürüyor | İki kareli bacak/kol salınımı, gövde sekmesi, adım tozu, bakış yönü gidilen taraf |
| Düşünüyor | Amber anten, gözler yukarıda, yanında yanıp sönen üç nokta, hedefe doğru hızlı gezinme |
| Çalışıyor | Yeşil anten, iki kareli "klavye yazma" kolları, aşağı bakan gözler |
| El sallıyor | Durakladığında rastgele: iki kareli el sallama (kol inip kalkar) |
| Geriniyor | Kollar yukarı, bacaklar toplanmış, havada asılı |
| Sevinç | Görev bitince zıplama + ✦ parıltı |
| Kızgın | Sürüklenince kaşlar çatılır, gözler kısılır, gövde titrer, başından `~` buharları çıkar |
| Yorgun | Enerji bitince yere **uzanır** (yatay gövde), nefes alır, ter damlası düşer |
| Oyuncu | Ekrandaki bir uygulamanın yanına gidip **oyun kumandası/telefon** ile oynar, ✦ saçar |
| Işınlanma | Ara sıra mavi parıltıyla çözülür, başka bir pencerenin yanında yeniden belirir |
| Meraklı | "Ne yapıyorsun?" diye sorar; açık pencerenin adını söyleyerek sorar |
| Gözlemci | Yeni pencere açılınca fark eder ve yorum yapar |
| Tünek | Bazen aktif pencerenin başlık çubuğuna tüner |
| Göz teması | Canı sıkılınca imlece doğru birkaç adım atıp bakar |
| Uyuyor | 55 sn hareketsizlikte gözler kapanır, "z z z" baloncukları yükselir (10-22 sn) |
| Durduruldu | Kırmızı anten, X gözler |

Gezinme mantığı: rastgele hedeflere yumuşak yürüyüş; ara sıra ışınlanma, imlece bakma,
pencerelere tüneme; görev sürerken hayalet imlecin yakınına
gidip "izler"; sürüklediğinde 7 sn ara verir; sohbete yazarken durur.

### Ruh hâli ve enerji
- **Enerji** 0-100: yürüdükçe ve sürüklendikçe düşer, dururken dolar. 18'in altına inince
  yere uzanıp 18-34 sn dinlenir (bu sırada kıpırdamaz), sonra kalkar.
- **Sürükleme öfkesi:** maskotu sürüklemek onu kızdırır — kırmızı anten, çatık kaş,
  titreme, buhar; ilk sürüklemede "Beni öyle sürükleme!", sonrakilerde "Bırak beni!" der.
- **Oyun:** 2-4 dakikada bir (veya menüden **Oyun oyna**) ekrandaki bir pencereye gidip
  kumanda/telefonla oynar; panelde **Dinlen** ile hemen uzanmasını sağlayabilirsin.
- **Işınlanma:** 3-7 dakikada bir, mavi parıltıyla çözülüp ekrandaki başka bir pencereye ışınlanır.
- **Merak:** 5-15 dakikada bir gelip "Ne yapıyorsun?" diye sorar; açık pencerenin başlığını
  kullanır ("'Chrome' ile ne yapıyorsun?"). Cevabı sohbet balonuna da yazar.
- **Pil:** pil %20'nin altına düşünce haber verir, şarja takılınca rahatlar (masaüstünde sessiz).
- **Mola:** 15 dakikadan uzun kesintisiz işte su içmeyi önerir.
- Ayarlar: `tantrums`, `gets_tired`, `plays_games`, `teleports`, `asks_about_you`,
  `watches_windows`, `watches_battery`, `peeks_at_cursor`, `perches`, `suggests_breaks`.

**İki ekran:** hedefler `EnumDisplayMonitors` ile bulunan gerçek monitörlerden seçilir; %45
olasılıkla diğer ekrana geçer. Yürürken X ekseni tüm sanal masaüstünü kapsar, Y ekseni üzerinde
durduğu monitörün çalışma alanına (görev çubuğu hariç) kilitlenir. Negatif koordinatlar
(`+-1920`) doğru biçimde uygulanır; maske/taskbar arkasında kalmaz.

Maskot durumları: boşta (yeşil anten, gözleri fareyi takip eder) · düşünüyor (amber) ·
çalışıyor (yeşil, zıplar) · durduruldu (kırmızı).

### Sohbet balonu
- Maskotun üstünde açılan koyu, pixel kenarlı sohbet penceresi; başlık çubuğundan sürüklenir.
- Konuşma geçmişi oturum boyunca tutulur (son 240 mesaj), araç çağrıları `⚙` olarak düşer.
- Anten rengi ve durum yazısı ajan durumunu canlı gösterir; `Esc` kapatır.
- Sohbet açıkken ayrı konuşma balonu çıkmaz, mesajlar doğrudan buraya akar.

## Yetenekler

**Ekran**
- `screen_info` — çözünürlük, sanal ekran (çoklu monitör), imleç, aktif pencere
- `look_screen` — ekran görüntüsünü **doğrudan görür** (vision), tıklanacak yeri görselden seçer
- `ocr_screen` — `POST /v1/ocr` + layout; metin **ve kutuların mutlak ekran koordinatları**
- `screenshot` — görüntüyü dosyaya kaydeder (`shots/`)

**Fare (senin kontrolünde)**
- `mouse_move` (yumuşak ease-in-out), `mouse_click` (sol/sağ/orta, çift tık),
  `mouse_drag` (sürükle-bırak), `scroll`

**Klavye**
- `type_text` — Unicode ile yazar, Türkçe karakterler (ğ ü ş ı İ) sorunsuz
- `press_keys` — `ctrl+s`, `alt+f4`, `win`, `enter`, `f1..f12` …

**Ses (konuşma → metin)**
- Sohbette **🎤** düğmesi veya **Ctrl+Alt+M**: kayıt başlar, konuşma bitince sessizlikten
  otomatik durur (`stt.Recorder.record_auto`)
- Ses `/v1/audio/transcriptions` + `qwen3-asr-1.7b` ile Türkçe metne çevrilir
- **Uyarlanabilir eşik:** kayıt başında ~0.45 sn ortam gürültüsü ölçülür, eşik
  `max(stt_rms, gürültü×1.8, gürültü+450)` olur. Fan/klavye sesi "konuşma" sayılmaz.
- Konuşma sayılmak için **art arda 2 parça + toplam `stt_min_speech`** gerekir; kısa tık sesleri
  yok sayılır, hiç konuşma yoksa `stt_no_speech_timeout` (3 sn) sonunda boş döner
- Akış **bir kez** açılır ve veri üretimi doğrulanır; sessiz kalan sürücüde sıradaki cihaz denenir
- Metin sohbet kutusuna düşer (Enter ile gönder) ya da `stt_auto_send` ile doğrudan gönderilir
- Ajanlar da `listen_mic` aracıyla mikrofonu kullanabilir
- Kayıt sırasında maskotun gözleri yukarı bakar, anten nefes gibi atar, ayak altında
  yeşil ses dalgası oynar
- Panel → **Ses ayarları**: mikrofon seçimi, dil, model, "duyduğumu hemen gönder" ve **Test et**

### Genişletilmiş PC yetkileri (`pc_ext.py`)
Fare/klavye/ekranın ötesinde 25+ araç:

| Grup | Araçlar |
|---|---|
| Dosya | `file_read`, `file_write`, `file_delete`, `file_copy`, `file_move`, `dir_list`, `file_search` |
| Sistem | `system_stats`, `process_list`, `process_kill`, `network_info`, `installed_apps`, `service_control` |
| Bildirim | `toast_notify`, `taskbar_flash` |
| Uygulama | `app_launch` (yönetici seçeneğiyle), `media_control`, `brightness_set` |
| İnternet | `http_get`, `http_post`, `file_download`, `web_scrape` |
| Registry | `registry_read`, `registry_write`, `registry_delete` |
| Pano | `clipboard_history` + sohbet balonundan **son yanıtı kopyala** |

### Göreve göre otomatik model seçimi (`router.py`)
Kullanıcı model seçmek zorunda değil. Yönlendirici her isteğin türünü anlar ve o iş için
en uygun model zincirini dener; biri düşerse sıradakine geçer.

| Profil | Ne zaman | Zincir |
|---|---|---|
| `auto` (varsayılan) | Görev otomatik algılanır | aşağıdaki dördünden biri |
| `hizli` | Kısa sohbet, en düşük gecikme | `gemma-4-31b` → `qwen3-vl-30b` → `auto` |
| `ekran` | Mesajda görsel varsa | `gemma-4-31b` → `qwen3-vl-30b` → `deepseek-v4.1-flash` → `auto` |
| `ajan` | 12+ araç tanımlıysa (agentic) | `gemma-4-31b` → `deepseek-v4.1-flash` → `glm-5.3` → `auto` |
| `derin` | 6000+ karakter bağlam | `glm-5.3` → `deepseek-v4.1-flash` → `gemma-4-31b` → `auto` |

**Otomatik yedekleme (kota/hata)**
- `429 / 503 / quota / rate limit` → model **180 saniye** devre dışı, sıradakine geçilir
- `404 / not found / karar modeli` → model **1 saat** devre dışı
- Diğer hatalar → 45 saniye
- Devre dışı modeller atlanır; hepsi düşerse Gemini zinciri, sonra elle seçim
- Karar/OCR/TTS/embedding modelleri (`clef`, `laya`, `dots-ocr`, `voxcpm2` …) hiç denenmez
- Model değişince sohbete tek satır yazılır: *"Model otomatik değişti: gemma-4-31b → qwen3-vl-30b (ekran)"*

**Kullanım**
- Model menüsünde üstte **GÖREVE GÖRE OTOMATİK** bölümü (Otomatik algıla / Hızlı / Ekran / Ajan / Derin)
- Panelde ayrı **profil** açılır listesi
- `/profil` listeler, `/profil ekran` seçer · `/model-durum` aktif modeli ve devre dışıları gösterir
- Sohbet başlığındaki etiket `otomatik · ekran` gibi görünür

### Model yedekleme (Gemini rotasyonu)
- Gateway (DeepSeek vb.) kota/rate-limit hatası verirse `gemini_fallback_models` sırayla denenir
- **Kota hatası** (429/503/"quota") → o anahtar+model çifti atlanır, sıradaki denenir
- **Model yok hatası** (404/"no longer available") → model tüm anahtarlar için kalıcı atlanır
- Tüm Gemini modelleri tükenirse gateway'e geri döner; **anahtar hiç yoksa** doğrudan gateway
  modeline düşer (eskiden 404 ile kilitleniyordu)
- Model sırası ölçülerek dizildi: hızlı/çalışan modeller önce (`gemini-3.1-flash-lite`,
  `gemini-3.5-flash-lite`, `gemini-3.5-flash` …), ölü modeller sonda
- Model menüsünde **Oto kota geçişi** anahtarı ve **kota sayaçlarını sıfırla**

### HD sprite (40×40)
Maskot artık 20×20 yerine **40×40** ızgarada: gövde çerçevesi, cam yansıması, kulaklık
modülleri, göğüs LED'i, 5×5 gözler (iris + parlama), yumuşatılmış köşeler ve 6 kademeli
kol animasyonu. Ekranda 4× ölçekle çizilir.

### Gösteri kostümleri (10)
Her gösterinin kendi kostümü, repliği ve hareketi var. `/gosteri <ad>`, sağ tık → **Gösteri yap**,
panel → **Diğer ▾** → **Gösteri yap**, ya da ajana "gösteri yap" dedirt (`perform_show` aracı).

| # | Gösteri | Kostüm | Hareket / efekt |
|---|---|---|---|
| 1 | `superman` Süper Kilo | mavi tayt, kırmızı pelerin, sarı amblem | **782 px/s uçuş** (normalin ~6 katı), gözlerden **çift lazer** |
| 2 | `ninja` Gölge Ninja | koyu maske bandı + kuyruk | ışık hızında atılım, dönen **shuriken** |
| 3 | `space` Uzay Kaskı | cam kubbeli kask | yerçekimsiz süzülme |
| 4 | `dj` DJ Kilo | kulaklık + yanıp sönen ışık | ritimle zıplama |
| 5 | `cat` Kedi Kilo | kulaklar + pembe iç | gerinme ve kıvrılma |
| 6 | `robot` Robot Kilo | metal plakalar, sensör | mekanik tarama (göz sağ-sol) + kısa lazer |
| 7 | `ghost` Hayalet Kilo | beyaz çarşaf, dalgalı etek | saydam süzülme |
| 8 | `racer` Yarışçı Kilo | yarış kaskı + siper | 570 px/s drift |
| 9 | `scientist` Profesör Kilo | kalın gözlük | deney zıplaması |
| 10 | `cowboy` Kovboy Kilo | fötr şapka + kement | atılma ve kement sallama |

- `/gosteriler` tüm listeyi verir; adı kısaltarak da çağırabilirsin (`/gosteri ninja`).
- Boş bırakılırsa rastgele seçer ve bir öncekini tekrarlamaz.
- Kendiliğinden de olur: otomatik eğlence akışının parçası (aşağıdaki bölüm).
- Her gösteri kısa bir replik söyler (balon + ses + sohbet): *"Lazerler hazır. Kırpma sakin."*

### İnternet meme'leri (10)
Rastgele birini canlandırır: `/meme` boş bırakılırsa seçer, üst üste aynısını getirmez.

| Meme | Görsel | Hareket | Örnek replik |
|---|---|---|---|
| `fine` This is Fine | iki yanda alevler | titreme | *"Her şey yolunda. Kesinlikle yolunda."* |
| `stonks` | yükselen yeşil ok | yukarı süzülme | *"Stonks! Grafik yukarı, moral yukarı."* |
| `doge` | altın parıltılar | sevinç zıplaması | *"Such wow. Very masaüstü."* |
| `nyan` Nyan Cat | 5 renkli gökkuşağı izi | 3.2× hızda uçuş | *"Nyan nyan! Gökkuşağı benden."* |
| `drake` | el yukarı/aşağı | sallanma | *"Şunu yapmak: hayır. Bunu yapmak: evet."* |
| `troll` Trollface | kıvırcık saç + sırıtış | atılım | *"Bunu bilerek yapmadım. Belki yaptım."* |
| `rage` | kırmızı damarlar | öfkeyle titreme | *"Yine mi güncelleme? YİNE Mİ?"* |
| `coffin` Coffin Dance | silindir şapka + dans bacakları | 2.4× hızda dans | *"Hata kodu geldi, dans zamanı."* |
| `chad` Gigachad | keskin çene, takım elbise | dik duruş | *"Görev zordu. Ben de kolaylaştırdım."* |
| `cheems` | sarkık kulaklar | çömelme | *"Belki de… biraz uyusam iyi olur."* |

- `/memeler` listeyi verir; `/meme stonks` gibi adla çağrılır.
- Her meme balon + sesli replik + sohbet kaydı bırakır, maskot o sırada meme kostümüyle hareket eder.
- **Kendiliğinden:** artık varsayılan olarak açık. Boştayken **70-150 saniyede bir**
  sırayla bir meme ve bir gösteri yapar (meme → gösteri → meme…).
- Ajanlar da yapabilir: `perform_meme(meme)`, `list_memes()`.

### Otomatik eğlence
Meme ve gösteriler artık kendi kendine, sırayla çalışır:

- Boştayken **70-150 saniyede bir** tetiklenir (`entertain_min_seconds` / `entertain_max_seconds`)
- Sıra takip edilir: meme → gösteri → meme → gösteri… aynı tür üst üste gelmez
- Sen sohbete yazarken (son 8 sn) veya ajan çalışırken durur; yorgunken/uyurken de beklemez
- Kapatmak: **Diğer ▾ → Otomatik eğlence** ya da `/eğlence`
- Ayrı ayrı kapatma: `memes_enabled` / `costume_shows`; ana anahtar: `auto_entertain`

**Süreklilik ve dayanıklılık**
- Sohbet geçmişi `memory.json`'a yazılır; yeniden açılışta son mesajlar geri gelir (`/temizle` siler)
- Orkestratör her görevde **son 8 konuşma turunu** ve **kayıtlı notları** bağlam olarak alır;
  "adım neydi?" gibi sorular önceki oturumdan yanıtlanır (`chat_context`, `memory_context`)
- Uzun görevlerde bağlam otomatik sıkıştırılır (`history_limit`, varsayılan 34 mesaj):
  eski araç sonuçları tek özete indirilir, görev kopmaz
- Boş yanıt gelirse ajan bir kez dürtülüp yeniden denenir
- Token kullanımı ve istek sayısı kaydedilir (`/istatistik`)

**Görev planlama**
- `/zamanla <dk> <görev>` ve `/planlar`; panelde **Planla**
- Panel/menüden veya araçlarla: `schedule_mission(minutes, task, repeat)`, `list_missions()`
- Zamanı gelince orkestratöre görev olarak verilir, tekrarlı planlar kendini yeniler

**Güvenlik**
- `run_command` / `run_admin` yıkıcı komutları (format, diskpart, del /s, shutdown, reg delete …)
  onay olmadan çalıştırmaz: `needs_confirmation` döner, ajan kullanıcıdan onay ister
- API anahtarı artık kısmi yazımla korunur (`config.update`), ayar değişikliği anahtarı ezmez

**Model seçimi**
- Sohbet başlığında **model etiketi**; tıklayınca gateway'in canlı model listesi açılır
  (OCR/ASR/embedding gibi metin üretmeyenler listelenmez)
- Panelde aynı liste açılır kutu olarak; seçim anında orkestratöre ve `config.json`'a yazılır
- `/model` listeler, `/model <parça>` eşleşen modeli seçer, `/ajan-model A2 <model>` tek ajana uygular
- Liste `/v1/models`'tan 5 dk önbellekle gelir; popup'taki **listeyi yenile** zorlar

**Notlar, hatırlatıcılar, odak**
- `/not <metin>`, `/notlar [kelime]`, `/sil <id>` — kalıcı notlar (`memory.json`)
- `/hatirlat <dakika> <metin>`, `/hatirlaticilar` — süre dolunca balon + sesli uyarı
- `/odak [dakika]` (varsayılan 25), `/odakbitir` — süre bitince kutlama, panelde canlı sayaç
- `/istatistik` — görev, araç çağrısı, sesli komut, ışınlanma, oyun, okşama, odak dakikaları
- `/model` listeler, `/model <ad>` değiştirir, `/ajan-model <id> <model>` tek ajanı ayarlar
- Panel → **Notlar** (düzenleme penceresi), **İstatistik** (sayılar), **Odak**
- Ajanlar da kullanabilir: `remember`, `recall`, `set_reminder`, `usage_stats`

**Okşama**
- **Ctrl + tık**: kalpler yükselir, gözler mutlu, enerji +6; her 5 okşamada bir konuşur
  ("Mırıl mırıl…", "Bunu sevdim!"). Sürükleme öfkesini de sıfırlar.

### Ses: titreşim / çift ses düzeltmeleri
- **Tek TTS işçisi:** iki hızlı `say()` çağrısı iki tüketici iş parçacığı açıp sesi iç içe
  geçiriyordu ("titreşimli" ses). İşçi artık kilit altında tek, kuyruk sıralı çalıyor.
- **Yinelenen cümle atlanır:** aynı metin 4 saniye içinde ikinci kez okunmaz.
- **Ajan + arayüz çift konuşması** engellendi: ajan `speak` aracını kullandıysa arayüz aynı
  cevabı 20 saniye içinde tekrar okumaz.
- **Sınırlı normalizasyon:** tepe 0.6'nın altındaysa en fazla **1.6×** yükseltme (aşırı kazanç
  cızırtı yapıyordu).
- **Varsayılan oynatma yolu Windows varsayılanı** (bilinen sorunsuz). Cihaz elle seçilirse
  kanal/hız uyarlanır (mono→stereo, 44.1↔48 kHz yeniden örnekleme) ve `latency="high"` kullanılır.

### Ses: tanılama ve düzeltmeler
- **`/ses`** — mikrofon, gürültü tabanı, eşik ve hoparlör zincirini arka planda test eder (UI donmaz)
- **Ses ayarları** — ayrı **Mikrofon** ve **Hoparlör** listeleri; **Sesi dene** seçili çıkışı çalar,
  **Teşhis** ölçüm yapar
- Cihazlar **ada göre** saklanır: Windows cihaz indeksleri oturumlar arası kayar, eski indeks
  yanlış cihaza gidiyordu
- Windows varsayılan çıkışı monitör görünüyorsa açılışta tek satır uyarı düşer

**Konuşma (sesli asistan)**
- **Sohbet modu** (Ctrl+Alt+Space): mikrofon sürekli dinler, konuşma bitince yazıya çevirir,
  ajana gönderir ve cevabı **sesli** okur. Kendi sesini duymaz (konuşurken dinlemeyi duraklatır).
- İsteğe bağlı uyandırma kelimesi (`wake_word`, varsayılan `kilo`): cümle "Kilo ..." ile başlarsa
  kelime atılır, açık sohbette normal konuşma da kabul edilir.
- **TTS**: `voxcpm2` (`/v1/audio/speech`), API akmazsa Windows SAPI'ye düşer; yanıtlar diskte
  önbelleklenir (`audio/tts`), tekrar eden cümleler anında çalar.
- **Lip-sync**: oynatılan sesin RMS seviyesi ağzı sürer (o → mid → wide → big), anten maviye döner.
- Ses donanımı yoksa maskot çalışmaya devam eder, sadece sesli yanıt susar.

**Yönetici modu**
- `admin.py`: `IsUserAnAdmin`, UAC ile yeniden başlatma (`ShellExecuteW runas`),
  yükseltilmiş tek seferlik komut (`run_admin`)
- Kısayol: **KILO Asistan (Yonetici).lnk** doğrudan yönetici olarak açar (lnk runAs bayrağı)
- Panel başlığında **yönetici / kullanıcı** modu yazar; panelde **🛡 Yönetici ol** düğmesi
- Ajan araçları: `admin_status`, `run_admin`, `restart_as_admin`
- Yardımcı araçlar: `power_status` (pil/şarj), `ask_user` (balonla soru), `speak` (sesli yanıt)
- UAC onayı olmadan hiçbir yükseltme yapılmaz; onay penceresi her zaman kullanıcıya görünür

**Sistem**
- `clipboard_get` / `clipboard_set`, `windows_list`, `window_focus`, `window_close`,
  `open_url`, `run_command`, `wait`

**Çoklu ajan ve takımlar**
- `spawn_agent` (tek ajan), `spawn_team` (N ajanlı takım), `list_agents`, `list_teams`
- `tell_agent` / `wait_agents` / `stop_agent` hem tek ajan (`A2`) hem takım (`team:AD`) kabul eder
- Her ajan kendi LLM döngüsüne, kendi araç setine ve durum satırına sahip
- Takım üyeleri aynı görevle paralel başlar, farklı roller alır; bitince rapor otomatik
  olarak orkestratöre (Kilo) iletilir
- Panelde takım sütunu, sağ tık menüsü (**bu ajanı / takımı durdur**, görev ver) ve
  hedef listesinde `team:AD` girdisi

| Araç | İş |
|---|---|
| `spawn_team(team, mission, count, roles)` | Aynı hedef için N ajanlı takım kurar |
| `list_teams()` | Takımları, üyeleri ve durumları listeler |
| `tell_agent("team:AD", msg)` | Tüm takıma aynı anda talimat |
| `wait_agents(["team:AD"])` | Takım bitene kadar bekler |
| `stop_agent("team:AD")` | Takımı topluca durdurur |

### Denetim düzeltmeleri (son tur)
| Sorun | Etkisi | Çözüm |
|---|---|---|
| `except ... as exc` sonrası lambda'da `exc` kullanımı | "Test et" hata verdiğinde `NameError`, sessiz başarısızlık | hata metni lambda'ya parametre olarak bağlanır |
| `Speaker.stop()` yalnızca kuyruğu boşaltıyordu | ■ DURDUR sırasında ses çalmaya devam ediyordu | `_abort` bayrağı; oynatma döngüsü anında kesilir |
| Sayaçlar her araç çağrısında diske yazılıyordu | gereksiz disk trafiği / mikro donma | `bump()` yalnızca işaretler, `flush()` 2 sn'de bir yazar |
| Sürükleme gösteri/meme/oyunu durdurmuyordu | maskot kullanıcıya rağmen hedefe geri yürüyordu | sürükleme başlarken gösteri/meme/oyun/ışınlanma iptal |
| Arka plan davranışları gösteri sırasında tetiklenebiliyordu | oyun/tünek/soru gösteriyi bölüyordu | 5 davranışa `_show/_meme` koruması |
| `wait_agents` yanlış kimlikte "bitti" diyordu | ajan sonuçları sessizce kayboluyordu | eşleşme yoksa `ok:false` + hata |
| Kısayol kaydı başarısızsa sessiz kalıyordu | Ctrl+Alt+M/Space çalışmıyor, kullanıcı bilmiyor | çakışan kısayollar sohbette uyarı olarak yazılır |
| `roam` tercihi kaydedilmiyordu | yeniden açılışta gezinme ayarı sıfırlanıyordu | `config.update(roam=...)` |
| Sohbet geçmişi çıkışta yazılmıyordu | son ~3 saniyelik konuşma kayboluyordu | çıkışta `_persist_chat()` + `store.flush()` |
| Kapalı pencere "oyun" durumunu bitirmiyordu | maskot kapalı pencerenin yanında kalıyordu | pencere kapanınca oyun iptal |
| IPC portu TIME_WAIT'te kilitlenebiliyordu | kısayol çalışan örneği bulamıyordu | bind 12 kez denenir, sonunda paylaşımlı bind |
| Uzaktan kapatma yoktu | yönetici örnek UAC istemeden kapanamıyordu | `app.py --quit` / `--restart` + IPC `quit/restart` |

## Mimari

```mermaid
flowchart TD
    U[Kullanıcı] -->|görev| K[Kilo · orkestratör]
    K -->|spawn_agent| A1[Ajan A1]
    K -->|spawn_agent| A2[Ajan A2]
    K -->|spawn_agent| A3[Ajan A3]
    K --> T[Araç katmanı]
    A1 --> T
    A2 --> T
    A3 --> T
    T --> PC[pc.py · Win32 SendInput / mss]
    T --> V[llm.ocr · /v1/ocr]
    K <-->|tool_calls| API[EVREN LLM API<br/>OpenAI uyumlu]
    A1 <--> API
    A2 <--> API
    PC --> D[Gerçek masaüstü]
    PC --> G[Hayalet imleç]
```

| Dosya | İş |
|---|---|
| `app.py` | giriş noktası (`--console "görev"` başsız mod, `--smoke` test) |
| `ui.py` | pixel maskot, konuşma balonu, hayalet imleç, kontrol merkezi, hotkey |
| `agents.py` | ajan döngüsü, araç çağrıları, orkestratör/alt ajan yönetimi |
| `tools.py` | araç şemaları + yürütücü |
| `pc.py` | Win32 fare/klavye/pencere/pano, `mss` ekran görüntüsü |
| `stt.py` | mikrofon kaydı (sounddevice), sessizlik algılama, `/v1/audio/transcriptions` |
| `tts.py` | metin→konuşma (`/v1/audio/speech` + SAPI yedeği), önbellek, RMS seviyesi |
| `pc_ext.py` | genişletilmiş yetkiler: dosya, süreç, servis, registry, ağ, bildirim |
| `store.py` | kalıcı hafıza: notlar, hatırlatıcılar, planlar, istatistikler, odak, sohbet |
| `router.py` | görev algılama, model profilleri, kota/hata devre dışı bırakma |
| `shows.py` | 10 gösteri: kostüm eşlemesi, replikler, süre/hız/efekt tanımları |
| `memes.py` | 10 internet meme'i: replikler, hareket türleri, başlık/açıklama |
| `tests.py` | bağımlılıksız test paketi (70 kontrol) |
| `admin.py` | yönetici modu, UAC yükseltme, yükseltilmiş komut çalıştırma |
| `llm.py` | OpenAI uyumlu istemci + `/v1/ocr` |
| `sprites.py` | pixel sprite'lar (gözler, ağız, anten, bacak, kol) |
| `single_instance.py` | tek örnek mutex'i + kısayol IPC köprüsü |
| `config.py` / `config.json` | ayarlar (anahtar `config.json` içinde, `.gitignore`'da) |

## Ayarlar

`config.json` (panel → **Ayarlar** ile de düzenlenir):

| Alan | Anlam |
|---|---|
| `base_url` | `https://evren-llmapi.ssyz.org.tr/v1` |
| `api_key` | API anahtarı (veya `EVREN_API_KEY` ortam değişkeni) |
| `model` | ana model, varsayılan `deepseek-v4.1-flash` (görü + araç); panelden veya komutla değişir |
| `worker_model` | alt ajan modeli |
| `ocr_model` | `dots-ocr` (`/v1/ocr`) |
| `reasoning_effort` | `low` hızlı, `high` derin (model destekliyorsa) |
| `max_steps` | ajan başına en fazla araç adımı |
| `show_ghost_cursor` | hayalet imleç açık/kapalı |
| `open_chat_on_start` | açılışta sohbet balonu otomatik açılsın mı |
| `stt_model` | konuşma→metin modeli (`qwen3-asr-1.7b`) |
| `stt_language` | dil ipucu (varsayılan `tr`) |
| `stt_device` | mikrofon cihaz indeksi (`null` = varsayılan) |
| `stt_auto_send` | duyulan metni hemen gönder |
| `stt_max_seconds` | tek kayıtta en fazla süre (varsayılan 20) |
| `stt_min_speech` | konuşma sayılması için en az süre (sn) |
| `stt_rms` | sessizlik eşiği (taban, gürültüye göre otomatik yükselir; yüksek = daha az gürültü kabul) |
| `stt_silence_stop` | susunca kaç saniye sonra kesilsin (1.05) |
| `stt_no_speech_timeout` | konuşma başlamazsa vazgeçme süresi (3.0) |
| `tts_enabled` | sesli yanıt açık/kapalı |
| `tts_model` / `tts_voice` / `tts_speed` / `tts_volume` | ses motoru ayarları |
| `conversation_mode` | açılışta eller serbest mod |
| `wake_word` | uyandırma kelimesi (`kilo`) |
| `roam` | serbest gezinme açık/kapalı |
| `roam_speed` | gezinme hızı (varsayılan 135 px/s) |
| `tantrums` | sürüklenince kızma |
| `gets_tired` | yorulup yere uzanma |
| `plays_games` | kendiliğinden oyun oynama |
| `teleports` | ara sıra ışınlanma |
| `asks_about_you` | "ne yapıyorsun?" sorusu |
| `watches_windows` | yeni pencereyi fark etme |
| `watches_battery` | pil uyarısı |
| `peeks_at_cursor` | imlece doğru bakma |
| `perches` | pencere başlığına tüneme |
| `suggests_breaks` | mola önerisi |
| `restore_chat` | açılışta sohbet geçmişini geri yükle |
| `history_limit` | ajan bağlamındaki en fazla mesaj (34) |
| `chat_context` | orkestratöre son konuşmaları taşı |
| `memory_context` | orkestratöre kayıtlı notları taşı |
| `max_agents` | eşzamanlı ajan sınırı (varsayılan 8) |
| `api_concurrency` | model başına eşzamanlı API isteği (varsayılan 2; aşan ajanlar kuyruğa girer) |
| `gemini_api_key` / `gemini_api_keys` | yedek Gemini anahtarları (env: `GEMINI_API_KEY`) |
| `gemini_fallback_models` | Gemini yedek model sırası |
| `auto_quota_switch` | kota bitince Gemini zincirine geç |
| `auto_route` | göreve göre otomatik model seçimi |
| `model_profile` | `auto` / `hizli` / `ekran` / `ajan` / `derin` |

## Güvenlik

- API anahtarı diskte `config.json` içinde; repoya eklemeyin (`.gitignore` hazır).
- Yıkıcı işlemler (silme, ödeme, hesap/şifre değişikliği) sistem promptunda **onay şartına** bağlı.

**Onay kapısı (kod düzeyinde)** — `confirm=true` gelmeden çalışmaz, `needs_confirmation` döner:

| Araç | Kural |
|---|---|
| `run_command` / `run_admin` | `format`, `diskpart`, `del /s`, `shutdown`, `reg delete` … |
| `file_delete` | her zaman onay |
| `file_write` | `C:\Windows`, `Program Files`, Başlangıç klasörü |
| `registry_write` / `registry_delete` | her zaman onay |
| `service_control` | `stop` / `restart` |
| `process_kill` | her zaman onay |

**Onayla bile engellenenler** — sistem çöker:

| Tür | Korunanlar |
|---|---|
| Süreç | `csrss`, `lsass`, `winlogon`, `wininit`, `services`, `smss`, `dwm`, `System` + KILO'nun kendi süreci |
| Servis | `RpcSs`, `DcomLaunch`, `PlugPlay`, `Power`, `gpsvc`, `SamSs`, `Winmgmt`, `EventLog`, `WinDefend`, `TrustedInstaller` |
- API modeli aynı anda 2 istek kabul ediyor; fazlası 429 vermesin diye `llm.py` model başına
  semaforla kuyruklar (4 ajanlı takım testte 25 sn'de hatasız tamamlandı).
- Her an **Ctrl+Alt+Shift+K** ile tüm ajanlar ve bekleyen araç çağrıları kesilir
  (`pc.Guard.stop` her fare/klavye adımında kontrol edilir).
- `run_command` çıktısı 8 KB ile, ekran görüntüleri 2400 px ile sınırlı.

## Test

```powershell
python tests.py              # 70 kontrol, ağ gerektirmez
python app.py --console "Ekran bilgisini al ve tek cümleyle bildir."
python app.py --smoke        # 2 sn açılıp kapanır
```
