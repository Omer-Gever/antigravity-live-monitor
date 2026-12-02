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
   - Kullanıcının 4 hesap profili, hesap isimleri, geçiş zaman damgaları (`switches`) ve girdiği kota gözlemleri (`observations`) `accounts.json` içinde saklanır.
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

### C. 4 Hesaplı Kota Takibi ve Öğrenen Limit Motoru
- 4 ayrı hesap kartı yan yana gösterilir; her kartın adı kart üzerinden tek tıkla (`✎` veya isme tıklayarak) düzenlenebilir.
- **Aktif Yap** tıklandığında zaman damgalı geçiş (`switches`) kaydedilir; her model turu oluştuğu andaki aktif hesaba yazılır.
- **Öğrenen Kota Tahmin Motoru:** Kullanıcının ara ara girdiği kalan `%` gözlemlerinden (`observations`) aynı hesap içi `Δ%` / `Δtoken` fark çiftleri üzerinden OLS regresyonu ile:
  - `Toplam Token (In+Cache+Out)`
  - `Cache Dışı Token (In+Out)`
  - `Sadece Output Token`
  metriklerinin her biri için **%1 başına token**, **keşfedilen %100 limit** ve **uyum %** hesaplanır; en yüksek uyumlu metrik `★ En İyi Uyum` olarak işaretlenir ve tek tıkla tüm hesaplara uygulanabilir.

---

## 3. Dosya Yapısı

| Dosya | Görev |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) sunucusu, artımlı `transcript.jsonl` okuyucu, `ConversationService` istemcisi, 4 hesap yöneticisi ve öğrenen kota motoru |
| `index.html` | Karanlık temalı, bağımlılıksız canlı web arayüzü (KPI kartları, 4 hesap paneli, öğrenme motoru, sohbet tablosu, detay çekmecesi) |
| `accounts.json` | 4 hesabın isimleri, limitleri, geçiş zaman damgaları ve kullanıcı gözlemleri (kalıcı veri) |
| `start.bat` | Port `8765` açıksa doğrudan tarayıcıyı açan, kapalıysa sunucuyu başlatıp tarayıcıyı açan Windows başlatıcısı |
| `AGENTS.md` | Proje kuralları ve mimari rehberi (bu dosya) |
| `README.md` | Kullanım ve kurulum özeti |

---

## 4. Yerel API Uç Noktaları (`http://127.0.0.1:8765`)

- `GET /` — Canlı dashboard (`index.html`)
- `GET /api/snapshot?limit=80` — Anlık sohbetler, KPI özeti, 4 hesap kotası ve öğrenme motoru sonuçları
- `GET /api/events?limit=80` — Gerçek zamanlı SSE akışı (yalnızca değişiklik olduğunda veri gönderir)
- `GET /api/conversation/<id>` — Seçili sohbetin tur bazlı token dökümü ve bağlam geçmişi
- `POST /api/accounts/switch` — Aktif hesabı değiştirir (`{"accountId": "acc-2"}`)
- `POST /api/accounts/update` — Hesap adı, limit veya kota bazını günceller
- `POST /api/accounts/calibrate` — Manuel 5s/7g sıfırlama veya yüzde kalibrasyonu
- `POST /api/accounts/apply-learned` — Keşfedilen metrik ve limiti tüm hesaplara uygular
- `POST /api/observations/add` — Yeni kalan `%` gözlemi ekler ve öğrenme motorunu çalıştırır
- `POST /api/observations/delete` — Hatalı gözlem kaydını siler
