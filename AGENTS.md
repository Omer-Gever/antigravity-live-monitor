# Token Monitor — Proje Kuralları ve Mimari Rehberi

Bu klasör, **Token Monitor (`v3.1.0`)** (Google Antigravity + OpenAI Codex CLI + Claude Code çoklu sağlayıcı yerel izleme aracı) uygulamasının ana proje dizinidir. Tüm kodlar, yerleşik arayüz temaları, kalıcı hesap/gözlem verileri ve dokümantasyon bu klasörden yönetilir.

---

## 1. Temel Proje Kuralları (Değişmez İlkeler)

1. **Sıfır Token Tüketimi (Zero-Token):**
   - İzleme sunucusu ve arayüzü **asla** herhangi bir LLM/model API çağrısı yapmaz.
   - Tüm veriler yalnızca yerel, belgelenmiş kaynaklardan okunur:
     - Antigravity yerel `ConversationService` HTTP+JSON API'si (`ANTIGRAVITY_LS_ADDRESS` + `ANTIGRAVITY_CSRF_TOKEN`)
     - Antigravity yerel disk logları: `%USERPROFILE%\.gemini\antigravity\brain\<id>\.system_generated\logs\transcript.jsonl`
     - Codex CLI yerel oturum logları: `%USERPROFILE%\.codex\sessions\**\*.jsonl` (artımlı byte-offset + `size` + `mtime_ns`)
     - Claude Code yerel oturum logları: `%USERPROFILE%\.claude\projects\**\*.jsonl` (artımlı byte-offset + `size` + `mtime_ns`, yan-zincir/alt-ajan `Σ` gruplama ve `.claude.json` PII-dışı abonelik katmanı)
   - Belgelenmemiş dahili servisler veya erişim kontrolleri zorlanmaz / kurcalanmaz.
2. **Sıfır Harici Bağımlılık:**
   - Backend (`server.py`) yalnızca **Python 3 standart kütüphanesi** kullanır (`http.server`, `threading`, `urllib.request`, `json`, `pathlib`). `pip install` gerektirmez.
   - Frontend (`index.html`, `themes/*.html`, `themes/provider-bridge.js`, `themes/provider-tabs.js`, `themes/provider-skins/*`, `themes/theme-switcher.js`, `themes/i18n.js`, `themes/param-tooltips.js`, `themes/account-dnd.js`, `drafts/*.html`) bağımlılıksızdır; build adımı ve harici CDN bağımlılığı yoktur (çevrimdışı ve `file://` üzerinden de çalışır).
3. **Performans & Artımlı Okuma (Incremental Tail):**
   - `transcript.jsonl` dosyaları byte-offset (`offset`, `size`, `mtime_ns`) ile artımlı okunur; değişmemiş dosyalar tekrar okunmaz.
   - Büyük `GENERIC` araç çıktılarında ağır `json.loads` çağrısı hızlı ön-filtre ile atlanır.
   - 7 günlük kota taraması ve klasör taraması önbelleklenir (`_window_cache`, `_recent_disk_ids`).
   - Sık çalışan taramalarda (`_scan_ephemeral_tasks_locked`) her yol için `_inspect_local` çağrılmaz: kök bir kez tam denetlenir, alt düzeyler `_lstat_child` ile yalnız kendi bileşeni için denetlenir. Dosya açma her zaman `_open_local_file` üzerinden kalır.
   - Aynı aralık için anlık görüntü aynı anda tek kez üretilir (`_snapshot_build_locks`); bu kilit her zaman `self._lock`'tan önce alınır.
   - Arayüz canlı veride tüm listeyi yeniden yazmaz: tablo satırları `TM_DOM.patchRows`, hesap kartları `TM_DOM.unchanged` ile güncellenir. Sekme geçişi son bilinen veriyi aynı anda çizer, tazesi arkadan gelir (`lastSeen`).
   - `backdrop-filter` yalnız kayan içeriğin üstünde yüzen yüzeylerde kullanılır; `background-attachment: fixed` kullanılmaz (yerine `body::before` sabit katmanı).
4. **Kalıcı Veri Güvenliği (`accounts.json`):**
   - Kullanıcının hesap profilleri (varsayılan 4, 1–16 arası dinamik), hesap isimleri, seçili arayüz teması (`uiTheme`), arayüz dili (`uiLang`: `"tr"` varsayılan | `"en"`), otomatik başlatma tercihi (`autoStart`), geçiş zaman damgaları (`switches`) ve girdiği kota gözlemleri (`observations`) `accounts.json` içinde saklanır.
   - Kod güncellemelerinde, tema veya dil değişimlerinde ya da yeniden başlatmalarda `accounts.json` içindeki hesap ve gözlem verileri **asla sıfırlanmaz veya ezilmez**.
5. **Çift Dilli (`TR | EN`) & Sade Arayüz Kuralları:**
   - Varsayılan arayüz dili Türkçe (`tr`) olup üst çubuktaki **`TR | EN`** seçicisiyle sayfa yenilemeden anında İngilizceye (`en`) geçilebilir (`themes/i18n.js` — `window.AG_I18N`, `POST /api/ui/lang` + `Cookie: ag_lang` + `localStorage.ag_lang` + `accounts.json` `uiLang`).
   - Arayüzde gereksiz "0 Token Tüketimi" rozeti bulunmaz.
   - Tüm KPI başlıkları, tablo sütunları, 5s/7g kota pencereleri, plan çarpanları, kalibrasyon/OLS kontrolleri ve `Σ` kümülatif göstergeleri yanında sıfır gecikmeli tekil portal `ⓘ` bilgi ipuçları bulunur (`themes/param-tooltips.js` — `window.AG_TOOLTIPS`).
   - Tablo yatay taşma yapmadan tek ekrana sığmalıdır (`min-width: 0`, `tabular-nums`, kompakt sütunlar ve eğilim grafiği).
6. **Sohbete Bağlı Arka Plan Sunucusu Bırakmama:**
   - Ajanlar `server.py`'yi **asla** sohbete bağlı kalıcı arka plan görevi (`IsDaemon: true`) olarak açık bırakmaz; aksi hâlde Antigravity her yeniden başladığında sohbet kendi kendine uyanır ve gereksiz token harcar.
   - Doğrulama/test veya izole ekran görüntüsü alımı için geçici olarak başlatıldıysa aynı komutun `finally` bloğunda mutlaka sonlandırılır; normal kullanım için kullanıcı her zaman bağımsız çalışan `start.bat` / `start.sh` dosyalarını kullanır.
7. **Canlı Sunucu Yaşam Döngüsü (Self-Healing Supervisor — 2026-12-21 kalıcı çözüm):**
   - **Kök neden:** Ajan/IDE terminalinden başlatılan her süreç (DETACHED olsa bile) Windows'ta `KILL_ON_JOB_CLOSE` Job nesnesinin içinde kalır ve o terminal oturumu kapanınca ölür. Ayrıca eski launcher yalnız "port açık mı?" baktığı için eski kodla çalışan bayat sunucuyu da kabul ediyordu. Sonuç: her geliştirmeden sonra uygulama açılmıyor ya da eski sürüm görünüyordu.
   - **Çözüm:** Canlı `8765` sunucusunun sahibi yalnızca kullanıcı oturumunda (masaüstü kısayolu / giriş Startup kaydı) başlayan `launch_app.pyw --supervise` gözcüsüdür. Gözcü: sunucu çökerse/öldürülürse/yanıt vermezse yeniden başlatır; herhangi bir `*.py` değişince (kod derleniyorsa) sıcak yeniden başlatır; derlenmeyen yarım kodda eski sunucuyu korur; `launch_app.pyw` değişince kendini yeniler. Sayfaya enjekte edilen `/__live.js` sunucu/asset parmak izi değişince açık pencereyi otomatik yeniler, bağlantı kopunca uyarı şeridi gösterir. Kayıtlar: `logs/supervisor.log`, `logs/server.log`.
   - **Ajan kuralları:** (a) Kod değişikliğinden sonra canlı sunucuyu **elle yeniden başlatma** (`stop.bat`, `taskkill`, `start.bat`, `python server.py --port 8765` YASAK) — gözcü ~2–6 sn içinde yeni kodu kendisi yükler. Durumu yalnız `python launch_app.pyw --status` ile oku (`upToDate: true` beklenir). (b) Test/QA sunucuları **asla 8765'te** açılmaz; ayrı port + `--accounts-file`/`--turns-file` geçici kopyaları + `--no-autostart-sync` ile açılır ve aynı komutta kapatılır (gerçek `accounts.json`'a eşzamanlı yazım olmasın). (c) `--status` `supervisor: false` dönerse gözcüyü ajan terminalinden başlatmaya çalışma (Job ile birlikte ölür); kullanıcıdan masaüstü **Token Monitor** kısayoluna bir kez tıklamasını iste. (d) Windows'ta sunucu `SO_EXCLUSIVEADDRUSE` ile bağlanır; aynı portta ikinci (bayat) örnek oluşamaz.

---

## 2. Kritik Davranış Kuralları

### A. Aktif Sohbet / Düşünme Durumu Tespiti
- `API + Disk` modunda `ListConversations` geçici zaman aşımına düşerse son başarılı liste 30 sn korunur; tekil `GetConversation` hataları `api_ok` durumunu düşürmez.
- `Disk` modunda bir sohbetin son adımı `USER_INPUT`, `GENERIC`, `SYSTEM_MESSAGE` veya `tool_calls` içeren `PLANNER_RESPONSE` ise (ve 10 dk'dan yeniyse) modelin hâlâ **Düşünüyor…** veya **Araç çalışıyor…** olduğu kabul edilir (`RUN_STATE_RUNNING`).
- Ana sohbet boşta olsa bile bağlı aktif alt ajanı/swarm'ı varsa satırda **`ALT AJAN (N)`** olarak canlı gösterilir.

### B. Swarm ve Alt Ajan → Ana Sohbet Gruplaması ve Kümülatif Görünüm
- Ana tabloda en başta yalnızca **ana sohbetler** listelenir; bir ana sohbete bağlı swarm veya alt ajan varsa satırda alt öğe göstergeleri (`▸` / `+` oku, sol kenar vurgusu, `Alt Ajanlar` sütununda `Swarm` / `Alt Ajan` sayaçları) ve yanındaki statlarda (`Bağlam`, `Kümülatif Token`, `Cache %`, `Eğilim`) **ana sohbet + tüm bağlı swarm/subagentların kümülatif toplamı** (`Σ`) gösterilir.
- Alt ajanı olan bir ana sohbete tıklandığında satır açılarak hemen altında önce ana sohbetin kendi bireysel statları (`ANA · Ana Sohbet (Kendi)`), ardından bağlı her swarm işçisi (`@role` etiketiyle `SWARM`) ve alt ajanın (`ALT AJAN`) ayrı ayrı bireysel statları görüntülenir; alt satırlara tıklandığında ilgili sohbet/ajan için detay çekmecesi/paneli açılır.
- Üç katmanlı eşleştirme koruması uygulanır:
  1. `GetConversation` (`rootConversationId` / `parentConversationId`)
  2. Kalıcı bellek önbelleği (`_known_parents` + `_conv_cache`) — geçici API gecikmelerinde silinmez
  3. Disk tabanlı çift yönlü eşleştirme (`SYSTEM_MESSAGE` içindeki `sender=<uuid>` + rol/görev etiketi + ana sohbet loglarındaki UUID'ler)

### C. Dinamik Çoklu Hesaplı Kota Takibi (1–16 Hesap), Abonelik Planları ve Öğrenen Limit Motoru
- Hesap kartları yan yana veya kenar panelinde gösterilir (varsayılan 4 hesap; `+ Hesap Ekle` ve kart üzeri kaldırma ile 1–16 arası dinamik olarak artırılıp azaltılabilir); her kartın adı kart üzerinden tek tıkla (`✎` veya isme tıklayarak) düzenlenebilir.
- **Çok Katmanlı Abonelik Planı Desteği (v1.1 — `PLAN_TIERS`):** Her bir hesap bağımsız olarak farklı bir Google AI abonelik planına atanabilir (ör. Hesap 1 `Pro 1×`, Hesap 2 `Ultra 5×`, Hesap 3 `Ultra 20×`, Hesap 4 `Özel Limit`):
  - **`pro` (`AI Pro (1×)`, `1×` — varsayılan):** Google AI Pro temel planı (`accounts.json` içinde `plan` alanı bulunmayan eski kayıtlar bellek içinde veri kaybı olmadan `pro` olarak yüklenir)
  - **`ultra-5x` (`AI Ultra (5×)`, `5×`):** Google AI Ultra — 20 TB katmanı (`5×` Pro sınırı)
  - **`ultra-20x` (`AI Ultra (20×)`, `20×`):** Google AI Ultra — 30 TB katmanı (`20×` Pro sınırı)
  - **`custom` (`Özel Limit`, manuel):** Kullanıcının belirlediği manuel 5 saatlik / 7 günlük limitler korunur
- Özel olmayan bir plana (`pro`, `ultra-5x`, `ultra-20x`) geçildiğinde hesabın `limit5h` ve `limit7d` değerleri Pro (`1×`) temel limitine göre orantılı biçimde otomatik ölçeklenir; `custom` seçildiğinde mevcut limitler korunur.
- **Aktif Yap** tıklandığında zaman damgalı geçiş (`switches`) kaydedilir; her model turu oluştuğu andaki aktif hesaba yazılır.
- **Geçiş düzeltme:** Geç basılan veya unutulan Antigravity geçişi, aktif karttaki **Düzelt** satırından açılan pencereyle (`#tmSwitchFix`) sonradan düzeltilir. Yalnız kullanıcının seçtiği aralık değişir. Düzeltme, o aralıktan etkilenen gözlemlerin `snap` token toplamlarını eski ve yeni geçiş çizelgesinin farkı kadar kaydırır, seçilen sıfırlamaları geçiş saatine taşır, hesap da geç eklendiyse sayacını aynı saatten başlatır ve öğrenmeyi yeniden çalıştırır. Girilen yüzdeler ve `custom` limitler değişmez.
  - Önceki hâl `accounts.json` → `lastSwitchFix` içinde tek adımlık olarak saklanır; yeni bir geçiş yapılana veya ilgili hesap silinene kadar geri alınabilir.
  - `switches` listesi her zaman saate göre sıralı kalır ve son öğesi `activeAccountId` ile aynı hesaptır. Yazan istekler gördükleri listenin `rev` imzasını gönderir; liste değiştiyse sunucu `stale` döner ve hiçbir şey yazmaz.
  - **Bilinçli istisna (sağlayıcı eşitliği):** Codex ve Claude için bu düzeltme henüz yoktur; uçlar `code: "provider"` döner ve satır o sekmelerde gösterilmez.
- **Plan-Normalize Öğrenen Kota Tahmin Motoru:** Kullanıcının ara ara girdiği kalan `%` gözlemlerindeki (`observations`) aynı hesap içi `Δ%` / `Δtoken` fark çiftleri ve tekil örnekler, gözlemin yapıldığı hesabın plan çarpanına bölünerek **ortak AI Pro (`1×`) temeline** normalize edilir. OLS / ağırlıklı regresyon ile token ağırlıkları ve **keşfedilen AI Pro (`1×`) %100 temel limiti** hesaplanır. Öğrenilen limitler uygulandığında her `custom` dışı hesabın limitleri `round(pro_base_limit * plan_multiplier)` ile kendi planına göre otomatik ölçeklenir; `custom` hesaplara dokunulmaz.
- **%100 Çevrimdışı Ortak Hesap Yönetimi (`sharedMode`), OLS İzolasyonu ve Sağlamlaştırma (v3.1.0):**
  - Her hesap (Antigravity, Codex, Claude) için `⚙` AI Kaynakları modalından 3 konumlu **Hesap Paylaşımı** (`auto` | `shared` | `single`) seçilebilir ve kanıt eşikli harici kullanım tespiti (`externalUsageDetected`, `externalJumpCount`) tamamen yerel verilerle çalışır.
  - Ortak olarak işaretlenen veya kanıtla tespit edilen hesaplar Antigravity ve Claude OLS regresyon havuzundan izole edilir; kalan kota tahminleri muhafazakâr `≤ XX%` üst sınır olarak gösterilir.
  - Claude yerel loglarındaki HTTP 429 `quotaLimits` kayıtları kesin `0% + resetsAt` telemetrisi olarak ayrıştırılır; Codex tarafında `limit_id` ayrımı, tazelik (freshness) koruması ve sekme geçiş sağlamlaştırması uygulanır.

### D. 20 Yerleşik Canlı Arayüz Teması ve Mimari Geçiş Motoru (`UI_THEMES`)
Uygulama, yalnızca renk paleti değil **mekânsal yerleşim mimarisi de birbirinden farklı** 20 yerleşik üretim arayüzü içerir (varsayılan: `02-linear-graphite`):
1. **`01-swiss-editorial` (`01 · İsviçre Editoryal (Kağıt)`, açık):** Arşiv kağıdı `#F6F4EF`, serif başlık, kartsız yatay cetvelli KPI şeridi ve 20 bölmeli fiziksel kota cetvelleri.
2. **`02-linear-graphite` (`02 · Grafit Mühendislik`, koyu — varsayılan):** Mat nötr grafit `#0D0D0E`, 40px üst komut çubuğu ve açılır/kapanır sol kota rayı + tam boy telemetri tablosu.
3. **`03-bloomberg-terminal` (`03 · Borsa & Telemetri Terminali`, koyu):** `#050505` zemin, `0px` keskin köşeler, %100 tabular monospace, ASCII blok barlar ve sağa kenetli denetçi paneli.
4. **`04-teenage-engineering` (`04 · Endüstriyel Donanım (TE)`, açık):** Eloksallı sıcak alüminyum `#E4E2DD` şasi, `MOD-01..04` donanım yuvaları, `#FF4F00` mekanik tuşlar ve 20 segmentli LCD barlar.
5. **`05-nordic-daylight` (`05 · İskandinav Gün Işığı`, açık):** `#FAFAFA` ferah tuval, sekmeli üst görünüm seçici (`Genel Bakış & Sohbetler` / `Hesap Kotaları & Kalibrasyon`) ve tek satır aktif hesap şeridi.
6. **`06-brutalist-mono` (`06 · Brutalist Teknik Katalog`, açık):** Fildişi `#F2EFE9` üzerinde `2px` siyah `#0A0A0A` mimari pafta ızgarası, `#FFE600` vurgu blokları ve 45° çizgili barlar.
7. **`07-macos-native` (`07 · Masaüstü Sistem Monitörü`, koyu/açık):** `100vh` kilitli 3 bölmeli masaüstü uygulaması (sol kaynak/hesap kenar çubuğu, orta süreç ağacı, alta kenetli 3 sütunlu tur denetçisi).
8. **`08-solarized-cockpit` (`08 · Sıcak Obsidyen & Bakır`, koyu):** Volkanik taş `#161412` ve yanık bakır `#D97742` gece kokpiti, yatay akordeon hesap şeridi ve geniş defter tablosu.
9. **`09-classic` (`09 · Klasik Koyu (Orijinal)`, koyu):** Orijinal koyu panel düzeni.
10. **`10-japanese-washi` (`10 · Japon Washi & Hanko`, açık):** Kenevir Washi `#F3EFE6`, `64px` dikey sol sırt indeksi, yalnızca aktif hesapta kırmızı kare `[AKTİF]` Hanko mührü ve noktalı cetveller.
11. **`11-nasa-apollo-fido` (`11 · 1969 Apollo FIDO Konsolu`, koyu):** Vektör CRT `#0A100D`, `+` nişangâhlı çift çerçeveler, canlı `MET` sayacı ve çift ölçekli SVG retikül kadranları.
12. **`12-tufte-sparkline` (`12 · Edward Tufte Monografi`, açık):** Kitap kağıdı `#FCFBF8`, kutusuz metin içi sparkline'lar, sağ kenar notları (OLS regresyon) ve dikey çizgisiz `booktabs` tablo.
13. **`13-bauhaus-atelier` (`13 · 1926 Dessau Bauhaus`, açık):** Müze alçısı `#EFECE4`, `3px` siyah taşıyıcı kirişler, `90°` dikey bölüm bantları ve geometrik SVG durum glifleri.
14. **`14-eink-carta` (`14 · E-Ink Carta 1300`, monokrom):** Sıfır renk tonu (`#ECEAE2`..`#191918`), sıfır CSS animasyonu ve 1-bit dama/halftone piksel dither göstergeler.
15. **`15-scada-isometric` (`15 · Endüstriyel SCADA HMI`, koyu):** ISA-101 gri `#2B2E33`, üstte tıklanabilir kesici şalterli canlı SVG enerji barası mimik diyagramı ve kenetli kontrol yüzleri.
16. **`16-french-atelier-zine` (`16 · Paris Mimarlık Atölyesi`, çift ton):** Koyu çam `#111C18` konservatuvar + eczacı `LOT` büretleri ve keten krem `#F4F0E8` pirinç çizgili sicil tablosu.
17. **`17-amiga-workstation` (`17 · 1991 NeXTSTEP İş İstasyonu`, platin):** `2px` X11 stipple masaüstü, yontulmuş `1px` 3B bevel döşeli pencereler ve fosfor-yeşil gömülü LED göstergeler.
18. **`18-apple-liquid-glass` (`18 · Apple Liquid Glass (Tahoe)`, açık):** macOS Tahoe optik Liquid Glass katmanları (`blur(24px) saturate(180%)`), `1px` speküler kenar parıltısı, eşmerkezli köşe yarıçapları (`22→14→9px`), yüzen cam üst kapsül ve Control Center Bento KPI/kalibrasyon düzeni.
19. **`19-apple-liquid-glass-dark` (`19 · Apple Liquid Glass Dark (Tahoe)`, koyu):** Tema 18'in aynı macOS Tahoe Liquid Glass mimarisi, eşmerkezli köşe yarıçapları (`22→14→9px`) ve Apple HIG Dark semantik renkleri (`#0A84FF`/`#32D74B`/`#FF9F0A`/`#FF453A`) ile nötr uzay-siyah (`#0C0D10`→`#16181E`) koyu optik cam sürümü.
20. **`20-apple-pro-studio` (`20 · Apple Pro Studio (Instruments)`, koyu):** `100vh` kilitli Xcode Instruments / Final Cut Pro koyu eloksallı stüdyo konsolu (`#0E0F12`/`#16181D`/`#1E2027`), gömülü LCD zaman kodu çubuğu, 16-segmentli LED kota rafları ve sağa kenetli canlı dalga formu denetçisi.

- **Bukalemun Çoklu Sağlayıcı & Akıllı Otomatik Algılama Motoru (`themes/provider-tabs.js` — `window.TM_PROVIDER_TABS`):** `theme-switcher.js` tarafından 20 temanın tamamına otomatik yüklenir.
  - **Tema-Özgü Tasarım Dili Kuralı:** `Genel Bakış`, `Codex` ve gelecekte eklenecek tüm yeni sekmeler/görünümler yalnızca renk örnekleyen tek bir ortak yerleşim ("recolor-only") olarak çizilemez; `provider-tabs.js` yalnızca veri/mantık ve semantik kancaları sağlar, her tema kendi özgün yerleşim, tipografi, bileşen geometrisi ve imza öğelerini kendi skin katmanından (`themes/provider-skins/NN-*.css|js`) uygular. `snapshot.providers` çıktısına göre 3 katmanlı otomatik algılamayı (özel klasör yolu → CLI bayrağı → resmi ortam değişkenleri `ANTIGRAVITY_BRAIN_DIR`/`CODEX_HOME`/`CLAUDE_CONFIG_DIR` → standart OS/alternatif disk/güvenli WSL/PATH ikilisi) uygular:
  - **Sıfır Kalabalık Tek Sağlayıcı Kipi (`singleProviderMode: true`):** Makinede yalnızca 1 AI sağlayıcısı görünürse sekme çubuğu (`#tmProviderTabBar`) tamamen gizlenir ve doğrudan o sağlayıcının saf arayüzü gösterilir (`antigravity` için %100 dokunulmamış yerel Antigravity arayüzü, `codex` için doğrudan Codex görünümü).
  - **Çoklu Sağlayıcı Kipi (`singleProviderMode: false`):** Sürüklenebilir sekme çubuğu yalnızca görünür sekmeleri (`visibleTabs`, ör. `Genel Bakış | Antigravity | Codex | Claude`; kurulu olmayan sağlayıcılar gizli kalır) gösterir. **Birleşik Yerel Tema Mimarisi (`themes/provider-bridge.js`):** Antigravity, Codex ve Claude sekmelerinin tamamı aktif temanın (`01`..`20`) birebir aynı yerel HTML/CSS DOM'u içinde `?provider=antigravity|codex|claude` projeksiyonuyla açılır (Codex kesin sunucu yüzdeleri kullandığından yalnızca kalibrasyon/OLS bloğunu gizler; Claude kendi Plan-Normalize OLS motorunu kullanır). `Genel Bakış` (`Overview`) sekmesi üç sağlayıcıyı eşit 1:1:1 kartlarla, canlı süreçlerle, son etkinlikle ve kayıt defteri tabanlı (`ProviderCrossSpec` / `PROVIDER_REGISTRY`) **N-yönlü Cross Çalışmalar** motoruyla (`transcript_full.jsonl` yedek okuyucu, 4./N. sağlayıcı genişletilebilirlik sözleşmesi, `Net / Ağırlıklı / Ham` payları ve 20 temanın tamamında simetrik `→` / `←` rozetleri) gösterir.
  - **AI Kaynakları Modalı (`#tmSourcesModal`):** Üst çubuktaki `⚙` (`#tmSourcesBtn`) düğmesiyle her kipte (tek sağlayıcı kipi dâhil) açılır; algılama kaynağını, oturum sayısını, aktif dizini gösterir; her sağlayıcı için **Özel Klasör Yolu (`customPath`)** ve 3 konumlu görünürlük (`Otomatik` | `Göster` | `Gizle`) ile her hesap için 3 konumlu **Hesap Paylaşımı (`sharedMode`: `auto` | `shared` | `single`)** ayarlarını anında kalıcılaştırır.
- **Bukalemun Tema, Dil & Kaynak Seçici (`themes/theme-switcher.js`):** 20 temanın tamamının üst çubuğuna sıfır bağımlılıkla yerleşir; her temanın kendi tipografisine ve renk yüzeyine uyum sağlar (`Görünüm: 02 Grafit ▾` / `View: 02 Graphite ▾`, bukalemun **`TR | EN`** dil hapı ve kompakt **`⚙`** `AI Kaynakları & Klasörler` düğmesi `#tmSourcesBtn`). Dar kapsayıcılarda (`ResizeObserver`) otomatik kompakt/dar kipe geçerek taşmayı önler; `themes/i18n.js`, `themes/param-tooltips.js` ve `themes/provider-tabs.js` betiklerini otomatik yükler, seçimleri `POST /api/ui/theme`, `POST /api/ui/lang`, çerez ve `localStorage` üzerinden kalıcılaştırır ve doğrudan `file://` kipinde de çalışır.
- **Çift Dilli (`TR | EN`) Çeviri Motoru (`themes/i18n.js` — `window.AG_I18N`):** Açık `data-i18n*` niteliklerini ve `WeakMap` destekli kayıpsız otomatik DOM metin/nitelik/regex çevirisini destekler; `TR ↔ EN` geçişini sayfa yenilemeden anında uygular, `ag:langchange` olayını yayınlar ve sürükle-bırak sırasında (`window.__agDndDragging === true`) `MutationObserver` döngüsünü duraklatır.
- **Sıfır Gecikmeli 60fps `ⓘ` Parametre İpuçları (`themes/param-tooltips.js` — `window.AG_TOOLTIPS`):** 36 kanonik `data-param` anahtarı ve otomatik TR/EN etiket eşleştirmesiyle her metrik/KPI/tablo sütunu/kalibrasyon kontrolüne tekil `ⓘ` rozeti ekler; `backdrop-filter` kullanmayan tek sabit GPU `translate3d` portalı ile ekran kenarlarından taşmadan anında açılır ve `scroll`/`pointerdown`/`ag:dndstart` anında gizlenir.
- **60fps Sıfır Gecikmeli Hesap Sürükle-Bırak Motoru (`themes/account-dnd.js` v2.0):** `3px` eşikle anında kavrama, sürükleme süresince `transition: none`, önbellekli slot geometrisiyle sürükleme karelerinde `0` layout okuma, `popover="manual"` üst katman taşıyıcı, SSE yenilemelerine ve geciken `POST /api/accounts/reorder` yanıtlarına karşı kilit koruması (`window.__agDndDragging`, `ag:dndstart`/`ag:dndend`) ve `Alt+Ok` klavye sıralaması sunar.

---

## 3. Dosya Yapısı

| Dosya / Klasör | Görev |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) sunucusu, artımlı `transcript.jsonl` okuyucu, `ConversationService` istemcisi, kalıcı 20-tema & `uiLang` yönlendiricisi, dinamik hesap yöneticisi ve öğrenen kota motoru |
| `index.html` | Kök canlı web arayüzü girişi (`02-linear-graphite` + `./themes/theme-switcher.js`; doğrudan `file://` açılışında da 20 tema arası geçiş ve `TR | EN` desteği sağlar) |
| `themes/` | 20 yerleşik üretim teması (`01-swiss-editorial.html` .. `20-apple-pro-studio.html`), senkron yerel tema sağlayıcı köprüsü (`themes/provider-bridge.js`), çoklu sağlayıcı / Genel Bakış kontrolcüsü (`themes/provider-tabs.js`), 20 tema skin paketi (`themes/provider-skins/`), bukalemun tema & dil seçici (`themes/theme-switcher.js`), çift dilli `TR | EN` motoru (`themes/i18n.js`), 60fps `ⓘ` parametre ipuçları (`themes/param-tooltips.js`) ve v2.0 sıfır gecikmeli sürükle-bırak sıralayıcı (`themes/account-dnd.js`) |
| `drafts/` | Yan yana canlı tasarım karşılaştırma galerisi (`drafts/index.html` ve referans şablonlar) |
| `docs/screenshots/` | İzole/anonimleştirilmiş örnek verilerle üretilmiş `1440×900` tema ve galeri ekran görüntüleri |
| `tests/` | 5 izole test modülünde toplam 173 otomatik Python birim ve HTTP entegrasyon testi (`test_claude_ols_and_parity.py`, `test_cross_runs.py`, `test_codex_quota.py`, `test_shared_accounts.py`, `test_ui_regressions.py`) ve görsel doğrulama araçları (`tests/visual/`) |
| `accounts.json` | Hesapların isimleri, abonelik planları, limitleri, aktif `uiTheme` ve `uiLang` tercihleri, `autoStart`, geçiş zaman damgaları ve kullanıcı gözlemleri (kalıcı kişisel veri — `.gitignore` ile korunur) |
| `turns_history.jsonl` | Tur bazlı sayısal token defteri (kalıcı yerel veri — `.gitignore` ile korunur) |
| `assets/` | Anti-AI-slop vektör/raster uygulama ikonları (`logo.svg`, `logo-mark-mono.svg`, `logo-192.png`, `logo-512.png`, `logo.ico`) |
| `launch_app.pyw` | Masaüstü başlatıcı + self-healing gözcü (`--supervise` / `--status` / `--restart` / `--stop`): sunucu sağlıklı ve güncel koddayken Edge/Chrome `--app=` penceresini açar |
| `install-desktop-app.bat` | Windows masaüstüne özel logolu uygulama kısayolu ekleyen ve otomatik başlatmayı etkinleştiren tek tık kurulum betiği |
| `start.bat` / `stop.bat` | Gözcüyü başlatıp pencereyi açan / önce gözcüyü sonra sunucuyu durduran Windows betikleri (`launch_app.pyw` sarmalayıcıları) |
| `start.sh` / `stop.sh` | macOS ve Linux arka plan başlatıcı / durdurucu betikleri |
| `AGENTS.md` | Proje kuralları ve mimari rehberi (bu dosya) |
| `README.md` | İngilizce & Türkçe kullanım, tema vitrini ve kurulum kılavuzu |

---

## 4. Yerel API Uç Noktaları ve CLI Seçenekleri (`http://127.0.0.1:8765`)

### HTTP / SSE Uç Noktaları
- `GET /` (veya `GET /?theme=<01..20|id>`) — Aktif veya sorguda belirtilen yerleşik temayı (`themes/<id>.html`, `X-UI-Theme` başlığıyla) sunar
- `GET /themes/<id>.html`, `GET /themes/provider-bridge.js`, `GET /themes/theme-switcher.js`, `GET /themes/provider-tabs.js`, `GET /themes/provider-skins/<dosya>`, `GET /themes/i18n.js`, `GET /themes/param-tooltips.js` ve `GET /themes/account-dnd.js` (ve kök eşdeğerleri) — Tema dosyalarını ve paylaşımlı ön yüz motorlarını güvenli `pathlib` doğrulamasıyla sunar (`provider-bridge.js` tüm HTML temalarının `</head>` öncesine senkron enjekte edilir)
- `POST /api/ui/tabs` — Çoklu sağlayıcı sekme sırasını (`tabOrder`) ve aktif sekmeyi (`activeTab`) `accounts.json` içine kalıcılaştırır
- `GET /api/codex/conversation/<id>` — Seçili Codex oturumunun tur bazlı (`input / cached / output / reasoning`) token dökümünü ve bağlam geçmişini döndürür
- `POST /api/codex/accounts/switch`, `/add`, `/update`, `/delete`, `/reorder` — Antigravity'den tamamen izole Codex çoklu hesap (1–16) yönetimi (`codexAccounts`, `codexActiveAccountId`, `codexSwitches`)
- `GET /drafts` — Tekli / 2'li yan yana canlı arayüz karşılaştırma galerisi (`drafts/index.html`)
- `GET /api/settings/providers` & `POST /api/settings/providers` — 3 katmanlı sağlayıcı algılama durumunu (`visibleProviders`, `visibleTabs`, `singleProviderMode`, `primaryProvider`, `effectiveActiveTab`, `items`) okur veya her sağlayıcı (`antigravity`, `codex`, `claude`) için `customPath` (özel klasör yolu; NTLM/SSRF koruması için yerel WSL `\\wsl.localhost\...` dışındaki uzak SMB UNC yolları reddedilir ve dizin varlığı doğrulanır) ile `visibility` (`"auto"` | `"show"` | `"hide"`) tercihlerini `accounts.json` içindeki `providerSources` alanına atomik olarak kaydeder
- `GET /api/settings/autostart` & `POST /api/settings/autostart` — Sistem açılışında otomatik başlatma durumunu okur/değiştirir (`{"enabled": true|false}`, varsayılan `true`, `accounts.json` içinde `autoStart` olarak saklanır ve Windows Startup / macOS LaunchAgent / Linux XDG autostart kaydını senkronlar)
- `GET /manifest.json`, `GET /favicon.ico`, `GET /favicon.svg`, `GET /assets/<dosya>` — Web App Manifest ve uygulama logolarını sunar
- `GET /api/ui/themes` — Mevcut aktif `uiTheme`, `uiLang`, `autoStart` değerlerini ve 20 yerleşik temanın meta verisini döndürür
- `POST /api/ui/theme` — Aktif arayüz temasını değiştirir (`{"theme": "18-apple-liquid-glass"}`), `accounts.json` içine diğer alanlara dokunmadan kaydeder ve `Set-Cookie: ag_theme=<id>` ayarlar
- `GET /api/ui/lang` & `POST /api/ui/lang` — Kalıcı arayüz dilini (`"tr"` | `"en"`) okur veya değiştirir (`{"lang": "en"}`), `accounts.json` içinde `uiLang` alanını diğer verileri bozmadan günceller ve `Set-Cookie: ag_lang=<lang>; Path=/; Max-Age=31536000; SameSite=Lax` ayarlar
- `GET /api/snapshot?limit=60&range=7d` — Anlık sohbetler, KPI özeti, `uiTheme`, `uiLang`, `themes`, desteklenen abonelik planları (`plans`), tüm hesapların kotası, Pro (`1×`) temelli öğrenme motoru sonuçları, 3 katmanlı sağlayıcı algılama/görünürlük bloğu (`providers`), `codex` / `claude` blokları ve sağlayıcılar arası **`crossRuns`** / **`crossSummary`** ortak görev telemetrisi (Codex `codex.conversations[].crossLink` çapraz rozetleriyle)
- `GET /api/events?limit=60&range=7d` — Gerçek zamanlı SSE akışı (yalnızca fark imzası değiştiğinde veri gönderir)
- `GET /api/conversation/<id>` — Seçili sohbetin tur bazlı token dökümü ve bağlam geçmişi
- `POST /api/accounts/switch` — Aktif hesabı değiştirir (`{"accountId": "acc-2"}`)
- `GET /api/accounts/switch/context` — Düzeltme penceresinin verisi: çalışmanın 10 dakikayı aşan bir aradan sonra yeniden başladığı anlar (`?short=1` ile 1 dakikayı aşan aralar, `?before=<epoch>` ile daha eskiler), son geçişler, `rev` (gösterilen geçiş listesinin kısa imzası), `canUndo`
- `GET /api/accounts/switch/preview` — Düzeltmenin etkisini hiçbir şeyi değiştirmeden döner (`accountId`, `from`, `to?`, `rev`)
- `POST /api/accounts/switch/correct` — Geçişi düzeltir (`{"accountId", "from", "to"?, "rev", "confirmDrops"?, "moveResets"?}`); hatalar sabit `code` taşır (`stale`, `crosses`, `future`, `before-first`, `order`, `unchanged`, `account`, `time`, `resets`, `limit`, `save`)
- `POST /api/accounts/switch/undo` — Son düzeltmeyi geri alır (`{"rev"}`; `stale`: liste bu arada değişmiş, `no-undo`: geri alınacak düzeltme yok)
- `POST /api/accounts/add` — Yeni hesap profili ekler (`{"name": "İş", "plan": "ultra-5x"}`, en fazla 16 hesap)
- `POST /api/accounts/delete` — Hesap profilini kaldırır (`{"accountId": "acc-4"}`, en az 1 hesap kalmalıdır)
- `POST /api/accounts/update` — Hesap adı, abonelik planı (`pro` | `ultra-5x` | `ultra-20x` | `custom`), hesap paylaşım kipi (`sharedMode`: `auto` | `shared` | `single`) veya manuel limitleri günceller (aynı `sharedMode` desteği `/api/codex/accounts/update` ve `/api/claude/accounts/update` uçlarında da geçerlidir)
- `POST /api/accounts/reorder` — Hesap kartlarının sırasını atomik olarak yeniden düzenler (`{"accountIds": ["acc-2", "acc-1", ...]}`) ve mevcut gözlem/geçiş/plan verilerini koruyarak `accounts.json` içine kalıcılaştırır
- `POST /api/quota/sync` & `POST /api/accounts/calibrate` — Kalan `%` gözlemi / kalibrasyon kaydı ekler ve öğrenme motorunu günceller
- `POST /api/quota/reset` — Seçili hesap için 5 saatlik / 7 günlük pencere sıfırlama işaretçisi kaydeder
- `POST /api/accounts/apply-learned` — Keşfedilen AI Pro (`1×`) temel limitlerini `custom` dışı tüm hesaplara plan çarpanıyla uygular
- `POST /api/observations/add` & `POST /api/observations/delete` — Gözlem ekler veya hatalı gözlem kaydını siler

### CLI Seçenekleri (`python server.py`)
- `--host 127.0.0.1` / `--port 8765` — Dinlenecek adres ve port
- `--brain-dir <yol>` — Antigravity `brain` dizini (test ve izole ekran görüntüsü alımında geçici dizin verilebilir)
- `--codex-dir <yol>` — Codex oturumları dizini (varsayılan: `~/.codex/sessions`)
- `--claude-dir <yol>` — Claude Code projeleri dizini (varsayılan: `~/.claude/projects`)
- `--accounts-file <yol>` ve `--turns-file <yol>` — Kalıcı `accounts.json` ve `turns_history.jsonl` dosya yolları
- `--backfill-turns` — Tüm geçmiş sayısal tur kayıtlarını `turns_history.jsonl` içine tarayıp çıkar
- `--autostart on|off` — Sistem açılışında otomatik başlatma kaydını etkinleştirir veya kaldırır
- `--no-autostart-sync` — Sunucu açılışında OS başlangıç kaydı senkronizasyonunu atlar (izole testler için)
