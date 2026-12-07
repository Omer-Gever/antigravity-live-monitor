# Antigravity Live Monitor

A zero-token, zero-dependency local web telemetry dashboard for monitoring **Google Antigravity** conversations, Swarm workers, subagents, token usage, context growth, and multi-account quota windows in real time — featuring **9 radically distinct built-in UI architectures** with instant `Alt+1`..`Alt+9` live switching.

![Antigravity Live Monitor — 02 Linear Graphite (Default Theme)](docs/screenshots/02-linear-graphite.png)

> **UI Language Note:** The dashboard interface is in **Turkish**. All backend logic, APIs, theme switching, and cross-platform launchers work out of the box on **Windows, macOS, and Linux**.

---

## Features

- **Zero Token Consumption:** Never calls any LLM API. Reads only local `~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript.jsonl` files via incremental byte-offset tailing (and optionally the local Antigravity `ConversationService` when `ANTIGRAVITY_LS_ADDRESS` & `ANTIGRAVITY_CSRF_TOKEN` are set).
- **Zero External Dependencies:** Backend (`server.py`) uses only the **Python 3 standard library** (`pip install` is not required). All 9 frontend themes (`themes/01-*.html` .. `09-classic.html`) and the shared switcher (`themes/theme-switcher.js`) are 100% offline-ready without external CDNs or build steps.
- **9 Built-in Live UI Themes & Instant Architecture Switcher:**
  - Ships with **9 purpose-built UI architectures** — not mere CSS color swaps, each with its own spatial layout (archival Swiss editorial ledger, matte-graphite split engineering rail, `0px` monospace Bloomberg telemetry desk, tactile Dieter Rams / Teenage Engineering hardware bays, Nordic daylight tabbed SaaS, high-contrast brutalist blueprint, `100vh` 3-pane desktop OS Activity Monitor, warm obsidian & copper night cockpit, and Classic Dark).
  - Switch live at any moment via the chameleon top-bar **`Görünüm`** menu, **`Alt+1`..`Alt+9`** keyboard hotkeys, or `/?theme=<id>`. Your choice persists automatically across restarts via `POST /api/ui/theme` (`accounts.json` + cookie + `localStorage`).
  - Compare any two live themes side-by-side (`2-up`) in the built-in **`/drafts` Comparison Gallery**.
- **Live Conversation, Swarm & Subagent Tree:**
  - Detects active states (`Düşünüyor…`, `Araç çalışıyor…`, `ALT AJAN (N)`).
  - Groups Swarm workers (`@role`) and subagents under their parent conversation with cumulative token stats (`Σ`) and expandable per-agent breakdown rows.
  - Turn-by-turn token inspection drawer / docked split inspector with context growth sparklines.
- **Dynamic Multi-Account (1–16 Accounts) & Multi-Tier Quota Management:**
  - Track 5-hour and 7-day rolling windows across **1 to 16 independent Google accounts** (4 cards by default; add/remove anytime).
  - Assign each account its own subscription plan (**Google AI Pro 1×**, **Google AI Ultra 5×**, **Google AI Ultra 20×**, or **Custom**).
  - One-click account switching (`Aktif Yap`), inline renaming, inline plan switching, and quick window resets.
  - All personal account settings, theme preference, and observations are stored locally in `accounts.json` (git-ignored, auto-created on first run).
- **Plan-Normalized Adaptive Quota Learning Engine:**
  - Record remaining `%` observations whenever you check your quota in Antigravity — from any account on any tier.
  - Normalizes token deltas by each account's plan multiplier to learn a shared **Google AI Pro (`1×`)** baseline, fits input/cache/output weights, and scales discovered 5h / 7d limits automatically for **Ultra `5×`** and **Ultra `20×`** accounts (leaving `Custom` accounts untouched).
- **Localhost Only:** Binds to `127.0.0.1` by default — nothing leaves your machine.

---

## 9 Built-in Live UI Themes & Architecture Switcher

Every theme connects to the exact same live `/api/snapshot` + `/api/events` SSE stream, expandable `ANA` / `SWARM` / `ALT AJAN` process tree, multi-account calibration engine, and turn inspector — while offering a completely different spatial workflow and typographic craft:

| # | Theme ID | UI Label | Mode | Hotkey | Spatial Architecture & Aesthetic |
| :-: | --- | --- | :-: | :-: | --- |
| **01** | `01-swiss-editorial` | **İsviçre Editoryal (Kağıt)** | Light | `Alt+1` | Archival paper `#F6F4EF`, 2px ink-ruled serif masthead, cardless 4-cell KPI ledger, 20-tick physical quota rulers |
| **02** | `02-linear-graphite` | **Grafit Mühendislik** *(Default)* | Dark | `Alt+2` | Matte neutral `#0D0D0E`, 40px command bar (`/`, `B`, `P`, `R`), collapsible 316px left Quota Rail beside full-height grid |
| **03** | `03-bloomberg-terminal` | **Borsa & Telemetri Terminali** | Dark | `Alt+3` | Pitch `#050505`, strict `0px` corners, 100% tabular monospace, live ticker strip, `[████░░]` ASCII meters & right split inspector |
| **04** | `04-teenage-engineering` | **Endüstriyel Donanım (TE)** | Light | `Alt+4` | Anodized aluminum `#E4E2DD` chassis, recessed `MOD-01..04` bays, `#FF4F00` mechanical bevel keys & 20-segment LCD bars |
| **05** | `05-nordic-daylight` | **İskandinav Gün Işığı** | Light | `Alt+5` | Breathable `#FAFAFA` canvas, segmented view switcher (`Genel Bakış` vs `Hesap Kotaları`), 1-line active account ribbon |
| **06** | `06-brutalist-mono` | **Brutalist Teknik Katalog** | Light | `Alt+6` | Warm ivory `#F2EFE9` + `2px` `#0A0A0A` exposed blueprint grid, solid `#FFE600` active blocks & 45° striped quota meters |
| **07** | `07-macos-native` | **Masaüstü Sistem Monitörü** | Dark / Light | `Alt+7` | Locked `100vh` 3-pane desktop utility: left source/account sidebar, zebra process tree, bottom-docked 3-column inspector |
| **08** | `08-solarized-cockpit` | **Sıcak Obsidyen & Bakır** | Dark | `Alt+8` | Volcanic stone `#161412` & burnished copper `#D97742`, unified top instrument ribbon & horizontal accordion account bay |
| **09** | `09-classic` | **Klasik Koyu (Orijinal)** | Dark | `Alt+9` | Classic dark single-page KPI & multi-account card dashboard |

### Visual Theme Showcase

| 01 · Swiss Editorial (`01-swiss-editorial`) | 02 · Linear Graphite (`02-linear-graphite`) | 03 · Bloomberg Terminal (`03-bloomberg-terminal`) |
| :---: | :---: | :---: |
| ![01 Swiss Editorial](docs/screenshots/01-swiss-editorial.png) | ![02 Linear Graphite](docs/screenshots/02-linear-graphite.png) | ![03 Bloomberg Terminal](docs/screenshots/03-bloomberg-terminal.png) |
| **04 · Teenage Engineering (`04-teenage-engineering`)** | **05 · Nordic Daylight (`05-nordic-daylight`)** | **06 · Brutalist Blueprint (`06-brutalist-mono`)** |
| ![04 Teenage Engineering](docs/screenshots/04-teenage-engineering.png) | ![05 Nordic Daylight](docs/screenshots/05-nordic-daylight.png) | ![06 Brutalist Mono](docs/screenshots/06-brutalist-mono.png) |
| **07 · Desktop System Monitor (`07-macos-native`)** | **08 · Obsidian & Copper Cockpit (`08-solarized-cockpit`)** | **09 · Classic Dark (`09-classic`)** |
| ![07 Desktop System Monitor](docs/screenshots/07-macos-native.png) | ![08 Solarized Cockpit](docs/screenshots/08-solarized-cockpit.png) | ![09 Classic Dark](docs/screenshots/09-classic.png) |

#### Side-by-Side Live Comparison Gallery (`/drafts`)
Open [`http://127.0.0.1:8765/drafts`](http://127.0.0.1:8765/drafts) to preview themes in full-viewport mode, compare any **two live themes side-by-side (`Yan Yana (2'li)`)**, browse the architectural spec catalog, or press `[H]` to collapse the switcher bar:

![Side-by-Side Theme Comparison Gallery](docs/screenshots/gallery-comparison.png)

### Switching & Persisting Themes
- **In-App Top Bar:** Click **`Görünüm: <Theme> ▾`** in the header of any theme.
- **Keyboard Shortcuts:** Press **`Alt+1`** through **`Alt+9`** from anywhere in the dashboard.
- **Direct URL / Query Override:** Open `http://127.0.0.1:8765/?theme=01-swiss-editorial` (or `?theme=1` .. `?theme=9`).
- **REST API:** `POST /api/ui/theme` with `{"theme": "03-bloomberg-terminal"}` (persists `"uiTheme"` in `accounts.json` without touching accounts or observations).

---

## Subscription Plan Tiers (v1.1)

Each account profile (1–16 accounts, 4 by default) can independently be assigned a different Google AI subscription plan — for example, **Account 1 on Ultra `5×`**, **Account 2 on Ultra `20×`**, **Account 3 on Pro `1×`**, and **Account 4 on Custom** — all tracked side by side.

| Plan | Plan ID | Multiplier | Description |
| --- | --- | --- | --- |
| **Google AI Pro** | `pro` | `1×` | Default baseline tier (`1×`) |
| **Google AI Ultra 5×** | `ultra-5x` | `5×` | Google AI Ultra — 20 TB tier (`5×` Pro limit) |
| **Google AI Ultra 20×** | `ultra-20x` | `20×` | Google AI Ultra — 30 TB tier (`20×` Pro limit) |
| **Custom** | `custom` | Manual | Custom manual 5-hour and 7-day token limits |

### How Plan-Normalized Quota Learning Works
1. Whenever you record a remaining `%` observation on any account, the learning engine divides the observed token usage delta by that account's plan multiplier (`1`, `5`, or `20`).
2. All observations across your accounts contribute to a single, shared **Google AI Pro (`1×`) baseline** estimate (5h & 7d limits + fitted token weights).
3. When learned limits are applied, each non-custom account's 5h and 7d limits are automatically scaled to `Pro baseline × plan multiplier`, while **Custom** accounts keep their manual limits untouched.
4. Switching an account's plan immediately rescales its 5h / 7d limits proportionally to the new tier.

---

## Requirements

- **Python 3.10+**
- **Google Antigravity** installed locally (so `~/.gemini/antigravity/brain/` exists)

---

## Quick Start

```bash
git clone https://github.com/Omer-Gever/antigravity-live-monitor.git
cd antigravity-live-monitor
```

### Windows
Double-click `start.bat` (starts the server in the background and opens `http://127.0.0.1:8765`).
To stop the server, double-click `stop.bat`.

### macOS / Linux
```bash
chmod +x start.sh stop.sh
./start.sh
```
To stop the server:
```bash
./stop.sh
```

### Manual Run (Any OS)
```bash
python3 server.py --port 8765
```
Then open [http://127.0.0.1:8765](http://127.0.0.1:8765) (or [http://127.0.0.1:8765/drafts](http://127.0.0.1:8765/drafts) for the side-by-side theme gallery) in your browser.

---

## Offline / Reboot Catch-Up & Account-Switch Caveat

- **"Unable to connect (`127.0.0.1:8765`)" after a reboot:** If your browser restores previous tabs when you restart your computer, the `http://127.0.0.1:8765` tab will show an **"Unable to connect"** error. This is normal — the local Python server stops when your PC shuts down and does not auto-start by default. **Fix:** launch `start.bat` (Windows) or `./start.sh` (macOS / Linux) once again and the dashboard will immediately reconnect.
- **Closing the tab:** `start.bat` / `start.sh` runs `server.py` silently in the background, so closing the browser tab does not stop monitoring until your machine shuts down or you run `stop.bat` / `stop.sh`.
- **Reboots & closed server (retroactive catch-up):** No token data is lost even if the monitor server is not running. Antigravity writes every turn's timestamp and token counts to local `transcript.jsonl` files. The next time you launch the dashboard, `server.py` automatically scans historical transcripts and reconstructs all conversation totals, 5-hour sessions, and 7-day quota windows retroactively (while preserving your accounts, plans, active `uiTheme`, switches, and observations from `accounts.json`).
- **Important Exception — Switching Google Accounts While Closed:** Antigravity's local `transcript.jsonl` logs do **not** record which Google account was signed in. The monitor attributes each turn to whichever account was marked active (`Aktif Yap`) at that turn's timestamp:
  - If you stay on the **same account** while the monitor is closed, everything catches up accurately when you reopen it.
  - If you **switch to a different Google account** without clicking **`Aktif Yap`** in the dashboard at the time of the switch, usage during that gap will be attributed to the previously active account. Click **`Aktif Yap`** when switching accounts (or use remaining `%` calibration afterward to adjust).

---

## Project Structure

| File / Folder | Description |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) server, incremental `transcript.jsonl` reader, persistent 9-theme router, multi-account tracker & quota learning engine |
| `index.html` | Root offline-capable entry UI (`02-linear-graphite` + `./themes/theme-switcher.js` for direct `file://` usage) |
| `themes/` | All 9 built-in production UI architectures (`01-swiss-editorial.html` .. `09-classic.html`) and zero-dependency chameleon switcher (`themes/theme-switcher.js`) |
| `drafts/` | Live 1-up / 2-up side-by-side comparison gallery (`drafts/index.html`) |
| `docs/screenshots/` | Anonymized `1440×900` screenshots of all 9 built-in themes and the comparison gallery |
| `start.bat` / `stop.bat` | Windows background launcher and stopper |
| `start.sh` / `stop.sh` | macOS / Linux background launcher and stopper |
| `accounts.json` | Auto-generated locally on first run (git-ignored) to store account profiles, active `uiTheme`, switch history, and quota observations |
| `AGENTS.md` | Architecture notes, API reference, and project guidelines (Turkish) |

---

## Türkçe Özet

**Antigravity Live Monitor**, Antigravity üzerinde çalışan tüm sohbetleri, Swarm işçilerini, alt ajanları ve **1–16 farklı Google hesabının 5 saatlik / 7 günlük kota durumunu** sıfır token tüketimiyle canlı izleyen yerel web panelidir.

- **9 Yerleşik Canlı Arayüz Teması ve Anında Geçiş (`Alt+1`..`Alt+9`):** Yalnızca renkleri değil **yerleşim mimarileri de tamamen farklı** 9 yerleşik arayüzle gelir: `01` İsviçre Editoryal (Kağıt), `02` Grafit Mühendislik *(Varsayılan)*, `03` Borsa & Telemetri Terminali, `04` Endüstriyel Donanım (TE), `05` İskandinav Gün Işığı, `06` Brutalist Teknik Katalog, `07` Masaüstü Sistem Monitörü, `08` Sıcak Obsidyen & Bakır ve `09` Klasik Koyu. Üst çubuktaki **`Görünüm`** menüsünden veya **`Alt+1`..`Alt+9`** kısayollarıyla anında geçiş yapabilir; [`/drafts`](http://127.0.0.1:8765/drafts) galerisinde iki temayı canlı verilerle **yan yana (`2'li`)** karşılaştırabilirsiniz. Seçiminiz `accounts.json` içinde kalıcı olarak saklanır.
- **Çok Katmanlı Abonelik Planları (v1.1):** Her hesap kartı bağımsız olarak **Google AI Pro (`1×`)**, **Google AI Ultra `5×` (20 TB)**, **Google AI Ultra `20×` (30 TB)** veya **Özel Limit** seçebilir; öğrenen kota motoru tüm gözlemleri Pro (`1×`) temeline normalize ederek diğer planların limitlerini otomatik ölçekler.
- **Kurulum:** `pip install` gerekmez; yalnızca Python 3 yeterlidir.
- **Çalıştırma (Windows):** `start.bat` dosyasına çift tıklayın (durdurmak için `stop.bat`).
- **Çalıştırma (macOS/Linux):** `./start.sh` veya `python3 server.py --port 8765`.
- **Tarayıcı Adresi:** [http://127.0.0.1:8765](http://127.0.0.1:8765) (Karşılaştırma Galerisi: [http://127.0.0.1:8765/drafts](http://127.0.0.1:8765/drafts))
- **Bilgisayar Açılınca "Unable to connect (127.0.0.1:8765)" Hatası:** Bilgisayarı kapatıp açtığınızda tarayıcınız eski sekmeleri geri yüklüyorsa `127.0.0.1:8765` sekmesinde bağlantı hatası görmeniz normaldir; yerel sunucu bilgisayar kapanınca durur. **Çözüm:** `start.bat` (macOS/Linux için `./start.sh`) dosyasını yeniden çalıştırmanız yeterlidir.
- **Kapalıyken Takip & Hesap Geçişi İstisnası:** Panel kapalıyken hiçbir token verisi kaybolmaz; Antigravity logları diske yazmaya devam ettiği için paneli tekrar açtığınızda geçmiş konuşmalar ve kota pencereleri otomatik toparlanır. **Tek istisna:** Antigravity yerel loglarında hangi Google hesabının aktif olduğu tutulmadığından, kapalıyken başka bir Google hesabına geçip panelden **`Aktif Yap`** demezseniz aradaki kullanımlar önceki aktif hesaba yazılır. Hesap değiştirirken **`Aktif Yap`** demeniz (veya sonradan kalan `%` kalibrasyonu yapmanız) yeterlidir.
- **Gizlilik:** Tüm veriler yalnızca kendi bilgisayarınızda okunur; `accounts.json` ve `turns_history.jsonl` `.gitignore` ile korunur ve dışarıya hiçbir kişisel veri gönderilmez.

---

## License

MIT License — see [LICENSE](LICENSE).
