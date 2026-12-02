# Antigravity Live Monitor — Proje Kuralları ve Mimari Rehberi

Bu klasör, **Antigravity Live Monitor** uygulamasının ana proje dizinidir. Tüm kodlar, kalıcı hesap/gözlem verileri ve dokümantasyon bu klasörden yönetilir.

---

## 1. Temel Proje Kuralları (Değişmez İlkeler)

1. **Sıfır Token Tüketimi (Zero-Token):**
   - İzleme sunucusu ve arayüzü **asla** herhangi bir LLM/model API çağrısı yapmaz.
   - Tüm veriler yalnızca iki yerel, belgelenmiş kaynaktan okunur:
     - Antigravity yerel `ConversationService` HTTP+JSON API'si (`ANTIGRAVITY_LS_ADDRESS` + `ANTIGRAVITY_CSRF_TOKEN`)
     - Yerel disk logları: `%USERPROFILE%\.gemini\antigravity\brain\<id>\.system_generated\logs\transcript.jsonl`
   - Belgelenmemiş dahili servisler veya erişim kontrolleri zorlanmaz / kurcalanmaz.
2. **Sıfır Harici Bağımlılık:**
   - Backend (`server.py`) yalnızca **Python 3 standart kütüphanesi** kullanır (`http.server`, `threading`, `urllib.request`, `json`, `pathlib`). `pip install` gerektirmez.
   - Frontend (`index.html`) tek dosyadır; build adımı ve harici CDN bağımlılığı yoktur (çevrimdışı da çalışır).
3. **Performans & Artımlı Okuma (Incremental Tail):**
   - `transcript.jsonl` dosyaları byte-offset (`offset`, `size`, `mtime_ns`) ile artımlı okunur; değişmemiş dosyalar tekrar okunmaz.
   - Büyük `GENERIC` araç çıktılarında ağır `json.loads` çağrısı hızlı ön-filtre ile atlanır.
   - 7 günlük kota taraması ve klasör taraması önbelleklenir (`_window_cache`, `_recent_disk_ids`).
4. **Kalıcı Veri Güvenliği (`accounts.json`):**
   - Kullanıcının hesap profilleri (varsayılan 4, 1–16 arası dinamik), hesap isimleri, geçiş zaman damgaları (`switches`) ve girdiği kota gözlemleri (`observations`) `accounts.json` içinde saklanır.
   - Kod güncellemelerinde veya yeniden başlatmalarda `accounts.json` **asla sıfırlanmaz veya ezilmez**.
5. **Türkçe & Sade Arayüz Kuralları:**
   - Tüm arayüz metinleri, durum etiketleri ve açıklamalar Türkçe ve anlaşılır olmalıdır.
   - Arayüzde gereksiz "0 Token Tüketimi" rozeti bulunmaz.
   - Tablo yatay taşma yapmadan tek ekrana sığmalıdır (`min-width: 0`, kompakt sütunlar ve `68px` eğilim grafiği).

---

## 2. Kritik Davranış Kuralları

### A. Aktif Sohbet / Düşünme Durumu Tespiti
- `API + Disk` modunda `ListConversations` geçici zaman aşımına düşerse son başarılı liste 30 sn korunur; tekil `GetConversation` hataları `api_ok` durumunu düşürmez.
- `Disk` modunda bir sohbetin son adımı `USER_INPUT`, `GENERIC`, `SYSTEM_MESSAGE` veya `tool_calls` içeren `PLANNER_RESPONSE` ise (ve 10 dk'dan yeniyse) modelin hâlâ **Düşünüyor…** veya **Araç çalışıyor…** olduğu kabul edilir (`RUN_STATE_RUNNING`).
- Ana sohbet boşta olsa bile bağlı aktif alt ajanı/swarm'ı varsa satırda **`ALT AJAN (N)`** olarak canlı gösterilir.

### B. Swarm ve Alt Ajan → Ana Sohbet Gruplaması ve Kümülatif Görünüm
- Ana tabloda en başta yalnızca **ana sohbetler** listelenir; bir ana sohbete bağlı swarm veya alt ajan varsa satırda alt öğe göstergeleri (`▸` oku, sol kenar vurgusu, `Alt Ajanlar` sütununda `⬡ N Swarm` / `↳ N Alt Ajan` rozetleri) ve yanındaki statlarda (`Bağlam`, `Kümülatif Token`, `Cache %`, `Eğilim`) **ana sohbet + tüm bağlı swarm/subagentların kümülatif toplamı** (`Σ`) gösterilir.
- Alt ajanı olan bir ana sohbete tıklandığında satır açılarak hemen altında önce ana sohbetin kendi bireysel statları (`ANA · Ana Sohbet (Kendi)`), ardından bağlı her swarm işçisi (`@role` etiketiyle `SWARM`) ve alt ajanın (`ALT AJAN`) ayrı ayrı bireysel statları görüntülenir; alt satırlara tıklandığında ilgili sohbet/ajan için detay çekmecesi açılır.
- Üç katmanlı eşleştirme koruması uygulanır:
  1. `GetConversation` (`rootConversationId` / `parentConversationId`)
  2. Kalıcı bellek önbelleği (`_known_parents` + `_conv_cache`) — geçici API gecikmelerinde silinmez
  3. Disk tabanlı çift yönlü eşleştirme (`SYSTEM_MESSAGE` içindeki `sender=<uuid>` + rol/görev etiketi + ana sohbet loglarındaki UUID'ler)

### C. Dinamik Çoklu Hesaplı Kota Takibi (1–16 Hesap), Abonelik Planları ve Öğrenen Limit Motoru
- Hesap kartları yan yana gösterilir (varsayılan 4 hesap; `+ Hesap Ekle` ve kart üzeri kaldırma ile 1–16 arası dinamik olarak artırılıp azaltılabilir); her kartın adı kart üzerinden tek tıkla (`✎` veya isme tıklayarak) düzenlenebilir.
- **Çok Katmanlı Abonelik Planı Desteği (v1.1 — `PLAN_TIERS`):** Her bir hesap bağımsız olarak farklı bir Google AI abonelik planına atanabilir (ör. Hesap 1 `Pro 1×`, Hesap 2 `Ultra 5×`, Hesap 3 `Ultra 20×`, Hesap 4 `Özel Limit`):
  - **`pro` (`AI Pro (1×)`, `1×` — varsayılan):** Google AI Pro temel planı (`accounts.json` içinde `plan` alanı bulunmayan eski kayıtlar bellek içinde veri kaybı olmadan `pro` olarak yüklenir)
  - **`ultra-5x` (`AI Ultra (5×)`, `5×`):** Google AI Ultra — 20 TB katmanı (`5×` Pro sınırı)
  - **`ultra-20x` (`AI Ultra (20×)`, `20×`):** Google AI Ultra — 30 TB katmanı (`20×` Pro sınırı)
  - **`custom` (`Özel Limit`, manuel):** Kullanıcının belirlediği manuel 5 saatlik / 7 günlük limitler korunur
- Özel olmayan bir plana (`pro`, `ultra-5x`, `ultra-20x`) geçildiğinde hesabın `limit5h` ve `limit7d` değerleri Pro (`1×`) temel limitine göre orantılı biçimde otomatik ölçeklenir; `custom` seçildiğinde mevcut limitler korunur.
- **Aktif Yap** tıklandığında zaman damgalı geçiş (`switches`) kaydedilir; her model turu oluştuğu andaki aktif hesaba yazılır.
- **Plan-Normalize Öğrenen Kota Tahmin Motoru:** Kullanıcının ara ara girdiği kalan `%` gözlemlerindeki (`observations`) aynı hesap içi `Δ%` / `Δtoken` fark çiftleri ve tekil örnekler, gözlemin yapıldığı hesabın plan çarpanına bölünerek **ortak AI Pro (`1×`) temeline** normalize edilir. OLS regresyonu ile:
  - `Toplam Token (In+Cache+Out)`
  - `Cache Dışı Token (In+Out)`
  - `Sadece Output Token`
  metriklerinin her biri için **%1 başına token**, **keşfedilen AI Pro (`1×`) %100 temel limiti** ve **uyum %** hesaplanır; en yüksek uyumlu metrik `★ En İyi Uyum` olarak işaretlenir. Öğrenilen limitler uygulandığında (`auto-apply` veya tek tıkla uygulama) her `custom` dışı hesabın limitleri `round(pro_base_limit * plan_multiplier)` ile kendi planına göre otomatik ölçeklenir; `custom` hesaplara dokunulmaz.

---

## 3. Dosya Yapısı

| Dosya | Görev |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) sunucusu, artımlı `transcript.jsonl` okuyucu, `ConversationService` istemcisi, dinamik hesap yöneticisi ve öğrenen kota motoru |
| `index.html` | Karanlık temalı, bağımlılıksız canlı web arayüzü (KPI kartları, dinamik hesap paneli, öğrenme motoru, sohbet tablosu, detay çekmecesi) |
| `accounts.json` | Hesapların isimleri, limitleri, geçiş zaman damgaları ve kullanıcı gözlemleri (kalıcı veri) |
| `start.bat` | Port `8765` açıksa doğrudan tarayıcıyı açan, kapalıysa sunucuyu başlatıp tarayıcıyı açan Windows başlatıcısı |
| `AGENTS.md` | Proje kuralları ve mimari rehberi (bu dosya) |
| `README.md` | Kullanım ve kurulum özeti |

---

## 4. Yerel API Uç Noktaları (`http://127.0.0.1:8765`)

- `GET /` — Canlı dashboard (`index.html`)
- `GET /api/snapshot?limit=80` — Anlık sohbetler, KPI özeti, desteklenen abonelik planları (`plans`), tüm hesapların kotası (her hesapta `plan`, `planLabel`, `planShortLabel`, `planMultiplier`) ve Pro (`1×`) temelli öğrenme motoru sonuçları
- `GET /api/events?limit=80` — Gerçek zamanlı SSE akışı (yalnızca değişiklik olduğunda veri gönderir)
- `GET /api/conversation/<id>` — Seçili sohbetin tur bazlı token dökümü ve bağlam geçmişi
- `POST /api/accounts/switch` — Aktif hesabı değiştirir (`{"accountId": "acc-2"}`)
- `POST /api/accounts/add` — Yeni hesap profili ekler (`{"name": "İş", "plan": "ultra-5x"}`, en fazla 16 hesap; limitler seçili plana ve öğrenilen Pro `1×` bazına göre otomatik ölçeklenir)
- `POST /api/accounts/delete` — Hesap profilini kaldırır (`{"accountId": "acc-4"}`, en az 1 hesap kalmalıdır; aktif hesap silinirse kalan ilk hesaba otomatik geçilir, geçmiş öğrenme gözlemleri korunur)
- `POST /api/accounts/update` — Hesap adı, abonelik planı (`plan`: `pro` | `ultra-5x` | `ultra-20x` | `custom`), limit veya kota bazını günceller; `custom` dışı bir plana geçildiğinde `limit5h`/`limit7d` değerlerini Pro (`1×`) temeline göre otomatik ölçekler (aynı istekte açıkça limit verilmişse verilen değerler kullanılır)
- `POST /api/accounts/calibrate` — Manuel 5s/7g sıfırlama veya yüzde kalibrasyonu
- `POST /api/accounts/apply-learned` — Keşfedilen AI Pro (`1×`) temel metrik ve limitlerini her `custom` dışı hesabın plan çarpanıyla ölçekleyerek uygular (`custom` hesaplara dokunmaz)
- `POST /api/observations/add` — Yeni kalan `%` gözlemi ekler ve plan-normalize öğrenme motorunu çalıştırır
- `POST /api/observations/delete` — Hatalı gözlem kaydını siler
