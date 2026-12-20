# <img src="assets/logo.svg" alt="Antigravity Live Monitor" width="32" height="32" align="absmiddle" /> Antigravity Live Monitor

A zero-token, zero-dependency local web telemetry dashboard for monitoring **Google Antigravity** conversations, Swarm workers, subagents, token usage, context growth, and **multi-profile / multi-tier (Pro 1×, Ultra 5×, Ultra 20×)** quota windows in real time — featuring **20 radically distinct built-in UI architectures** (including Apple Liquid Glass Light & Dark and Apple Pro Studio), live **Turkish / English (`TR | EN`)** language switching, zero-lag **`ⓘ` parameter tooltips**, and 60fps drag-and-drop profile card reordering (`Görünüm` / `View` menu & `Alt+1`..`Alt+9`).

![Antigravity Live Monitor — 20 Live UI Themes Demo](docs/demo.gif)

> **Bilingual UI (`TR | EN`):** The dashboard defaults to **Turkish (`tr`)** and switches instantaneously to **English (`en`)** without reloading via the top-bar **`TR | EN`** toggle (persisted in `accounts.json` as `uiLang`, `ag_lang` cookie, and `localStorage`). All backend logic, APIs, theme switching, and cross-platform launchers work out of the box on **Windows, macOS, and Linux**.

---

## Features

- **Zero Token Consumption:** Never calls any LLM API. Reads only local `~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript.jsonl` files via incremental byte-offset tailing (and optionally the local Antigravity `ConversationService` when `ANTIGRAVITY_LS_ADDRESS` & `ANTIGRAVITY_CSRF_TOKEN` are set).
- **Zero External Dependencies:** Backend (`server.py`) uses only the **Python 3 standard library** (`pip install` is not required). All 20 frontend themes (`themes/01-*.html` .. `20-apple-pro-studio.html`) and shared frontend engines (`themes/theme-switcher.js`, `themes/i18n.js`, `themes/param-tooltips.js`, `themes/account-dnd.js`) are 100% offline-ready without external CDNs or build steps.
- **20 Built-in Live UI Themes & Instant Architecture Switcher:**
  - Ships with **20 purpose-built UI architectures** — not mere CSS color swaps, each with its own spatial layout (archival Swiss editorial ledger, matte-graphite split engineering rail, `0px` monospace Bloomberg telemetry desk, tactile Dieter Rams / Teenage Engineering hardware bays, Nordic daylight tabbed SaaS, high-contrast brutalist blueprint, `100vh` 3-pane desktop OS Activity Monitor, warm obsidian & copper night cockpit, Classic Dark, Japanese Washi & Hanko ledger, 1969 Apollo FIDO CRT console, Edward Tufte academic monograph, 1926 Dessau Bauhaus poster grid, 1-bit E-Ink Carta display, industrial SCADA busbar HMI, Paris atelier two-tone folio, 1991 NeXTSTEP multi-window workstation, **macOS Tahoe Apple Liquid Glass (Light & Dark)**, and **Xcode Instruments Apple Pro Studio**).
  - Switch live at any moment via the chameleon top-bar **`Görünüm` / `View`** menu, **`Alt+1`..`Alt+9`** keyboard hotkeys, or `/?theme=<id>`. Your choice persists automatically across restarts via `POST /api/ui/theme` (`accounts.json` + cookie + `localStorage`).
- **Instant Bilingual UI (`TR | EN`, `themes/i18n.js`):**
  - Click the chameleon **`TR | EN`** toggle right beside the theme switcher to translate all static and live SSE-updated labels, status pills, relative times, calibration/OLS messages, and theme names instantaneously with zero page reload.
  - Persists via `GET/POST /api/ui/lang` (`uiLang` in `accounts.json`), `ag_lang` cookie, and `localStorage` (works on both `http://` and offline `file://`).
- **Zero-Lag 60fps `ⓘ` Parameter Tooltips (`themes/param-tooltips.js`):**
  - Refined `ⓘ` info badges appear beside KPIs, table headers, 5h/7d quota windows, plan multipliers, calibration/OLS controls, `Σ` subagent rollups, and turn inspector metrics across all 20 themes.
  - Powered by a single GPU-positioned (`translate3d`) viewport-clamped popover portal with zero `backdrop-filter` overhead, instant hide on scroll/drag, and live bilingual updates on `ag:langchange`.
- **Zero-Lag 60fps Drag-and-Drop Profile Card Reordering (`themes/account-dnd.js` v2.0):**
  - Grab anywhere on a profile card (`3px` threshold, immediate `translate3d` lift with `transition: none`, cached slot geometry with 0 layout reads per drag frame, top-layer `popover="manual"` overlay, and full SSE refresh immunity) or use `Alt+Arrow` keys; order persists atomically via `POST /api/accounts/reorder`.
- **Live Conversation, Swarm & Subagent Tree:**
  - Detects active states (`Düşünüyor…`, `Araç çalışıyor…`, `ALT AJAN (N)`).
  - Groups Swarm workers (`@role`) and subagents under their parent conversation with cumulative token stats (`Σ`) and expandable per-agent breakdown rows.
  - Turn-by-turn token inspection drawer / docked split inspector with context growth sparklines.
- **Multi-Profile / Multi-Tier (Pro 1×, Ultra 5×, Ultra 20×) Local Telemetry & Swarm Monitor:**
  - Track 5-hour and 7-day rolling usage windows across **1 to 16 local workspace/subscription profiles** (4 cards by default; add/remove anytime).
  - Assign each profile its own subscription tier (**Google AI Pro 1×**, **Google AI Ultra 5×**, **Google AI Ultra 20×**, or **Custom**).
  - One-click active profile switching (`Aktif Yap`), inline renaming, inline tier switching, and quick window resets.
  - All local profile settings, theme preference, and observations are stored locally in `accounts.json` (git-ignored, auto-created on first run).
- **Plan-Normalized Adaptive Quota Learning Engine:**
  - Record remaining `%` observations whenever you check your quota in Antigravity — from any profile on any tier.
  - Normalizes token deltas by each profile's plan multiplier to learn a shared **Google AI Pro (`1×`)** baseline, fits input/cache/output weights, and scales discovered 5h / 7d limits automatically for **Ultra `5×`** and **Ultra `20×`** profiles (leaving `Custom` profiles untouched).
- **Desktop App Mode & Login Autostart (Default On):**
  - Run `install-desktop-app.bat` (Windows) to add **Antigravity Live Monitor** as a standalone desktop app shortcut (`launch_app.pyw` opens a clean chromeless Edge/Chrome `--app=` window with the custom vector/ICO logo).
  - System login autostart is **enabled by default** (`autoStart: true` in `accounts.json`) for Windows Startup, macOS LaunchAgents, and Linux XDG Autostart, and can be toggled on/off anytime from the top-bar **`Görünüm`** menu (`Otomatik Başlat`), via `POST /api/settings/autostart`, or via `python server.py --autostart on|off`.
- **Localhost Only:** Binds to `127.0.0.1` by default — nothing leaves your machine.

---

## 20 Built-in Live UI Themes & Architecture Switcher

Every theme connects to the exact same live `/api/snapshot` + `/api/events` SSE stream, expandable `ANA` / `SWARM` / `ALT AJAN` process tree, multi-profile calibration engine, and turn inspector — while offering a completely different spatial workflow and typographic craft:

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
| **09** | `09-classic` | **Klasik Koyu (Orijinal)** | Dark | `Alt+9` | Classic dark single-page KPI & multi-profile card dashboard |
| **10** | `10-japanese-washi` | **Japon Washi & Hanko** | Light | Menu | Unbleached Washi hemp `#F3EFE6`, `64px` vertical spine index, single vermilion `[AKTİF]` Hanko stamp & dotted ledger rules |
| **11** | `11-nasa-apollo-fido` | **1969 Apollo FIDO Konsolu** | Dark | Menu | CRT olive-slate `#0A100D` reticle grid, `+` crosshair double frames, live `MET` timer & dual-scale SVG reticle gauges |
| **12** | `12-tufte-sparkline` | **Edward Tufte Monografi** | Light | Menu | Book paper `#FCFBF8`, zero KPI boxes, inline word-sized sparklines, right academic margin sidenotes & LaTeX `booktabs` table |
| **13** | `13-bauhaus-atelier` | **1926 Dessau Bauhaus** | Light | Menu | Museum gypsum `#EFECE4`, `3px` black structural bars, `90°` rotated vertical section bands & geometric SVG state glyphs |
| **14** | `14-eink-carta` | **E-Ink Carta 1300** | Monochrome | Menu | Zero color hues (`#ECEAE2`..`#191918`), zero CSS transitions, 1-bit pixel-dithered checkerboard meters & 2×2 e-paper grid |
| **15** | `15-scada-isometric` | **Endüstriyel SCADA HMI** | Dark | Menu | ISA-101 control-room grey `#2B2E33`, live clickable SVG power-busbar mimic diagram (`Q01..QN` breakers) & docked faceplates |
| **16** | `16-french-atelier-zine` | **Paris Mimarlık Atölyesi** | Two-Tone | Menu | Split horizon: botanical pine `#111C18` conservatory with apothecary `LOT` burettes over warm linen `#F4F0E8` brass-ruled ledger |
| **17** | `17-amiga-workstation` | **1991 NeXTSTEP İş İstasyonu** | Platinum | Menu | `2px` X11 stipple desktop, `1px` chiseled 3D Motif/NeXT bevel tiled windows & recessed black phosphor-green LED gauges |
| **18** | `18-apple-liquid-glass` | **Apple Liquid Glass (Tahoe)** | Light | Menu | macOS Tahoe optical Liquid Glass (`blur(24px) saturate(180%)`), `1px` specular inner rim, concentric `22→14→9px` radii & Control Center Bento deck |
| **19** | `19-apple-liquid-glass-dark` | **Apple Liquid Glass Dark (Tahoe)** | Dark | Menu | Space-black dark counterpart of Theme 18 (`#0C0D10`→`#16181E`), dark optical Liquid Glass (`blur(24px) saturate(180%)`), concentric `22→14→9px` radii & Apple HIG Dark semantic tokens |
| **20** | `20-apple-pro-studio` | **Apple Pro Studio (Instruments)** | Dark | Menu | `100vh` space-black anodized Instruments console (`#0E0F12`/`#16181D`), recessed LCD timecode bar, 16-segment LED account rack & docked waveform inspector |

### Visual Theme Showcase

| 01 · Swiss Editorial (`01-swiss-editorial`) | 02 · Linear Graphite (`02-linear-graphite`) | 03 · Bloomberg Terminal (`03-bloomberg-terminal`) |
| :---: | :---: | :---: |
| ![01 Swiss Editorial](docs/screenshots/01-swiss-editorial.png) | ![02 Linear Graphite](docs/screenshots/02-linear-graphite.png) | ![03 Bloomberg Terminal](docs/screenshots/03-bloomberg-terminal.png) |
| **04 · Teenage Engineering (`04-teenage-engineering`)** | **05 · Nordic Daylight (`05-nordic-daylight`)** | **06 · Brutalist Blueprint (`06-brutalist-mono`)** |
| ![04 Teenage Engineering](docs/screenshots/04-teenage-engineering.png) | ![05 Nordic Daylight](docs/screenshots/05-nordic-daylight.png) | ![06 Brutalist Mono](docs/screenshots/06-brutalist-mono.png) |
| **07 · Desktop System Monitor (`07-macos-native`)** | **08 · Obsidian & Copper Cockpit (`08-solarized-cockpit`)** | **09 · Classic Dark (`09-classic`)** |
| ![07 Desktop System Monitor](docs/screenshots/07-macos-native.png) | ![08 Solarized Cockpit](docs/screenshots/08-solarized-cockpit.png) | ![09 Classic Dark](docs/screenshots/09-classic.png) |
| **10 · Japanese Washi (`10-japanese-washi`)** | **11 · Apollo 1969 FIDO (`11-nasa-apollo-fido`)** | **12 · Edward Tufte (`12-tufte-sparkline`)** |
| ![10 Japanese Washi](docs/screenshots/10-japanese-washi.png) | ![11 Apollo FIDO](docs/screenshots/11-nasa-apollo-fido.png) | ![12 Edward Tufte](docs/screenshots/12-tufte-sparkline.png) |
| **13 · Dessau Bauhaus (`13-bauhaus-atelier`)** | **14 · E-Ink Carta (`14-eink-carta`)** | **15 · Industrial SCADA (`15-scada-isometric`)** |
| ![13 Dessau Bauhaus](docs/screenshots/13-bauhaus-atelier.png) | ![14 E-Ink Carta](docs/screenshots/14-eink-carta.png) | ![15 Industrial SCADA](docs/screenshots/15-scada-isometric.png) |
| **16 · Paris Atelier (`16-french-atelier-zine`)** | **17 · NeXTSTEP Workstation (`17-amiga-workstation`)** | **Side-by-Side Comparison (`/drafts`)** |
| ![16 Paris Atelier](docs/screenshots/16-french-atelier-zine.png) | ![17 NeXTSTEP Workstation](docs/screenshots/17-amiga-workstation.png) | ![Comparison Gallery](docs/screenshots/gallery-comparison.png) |

### Switching & Persisting Themes & Language
- **In-App Top Bar:** Click **`Görünüm: <Theme> ▾`** (or **`View: <Theme> ▾`**) in the header of any theme to pick from all **20** themes directly, and click **`TR | EN`** beside it to switch language live without reloading.
- **Keyboard Shortcuts:** Press **`Alt+1`** through **`Alt+9`** for quick switching across themes `01`..`09`.
- **Direct URL / Query Override:** Open `http://127.0.0.1:8765/?theme=19-apple-liquid-glass-dark` (or `?theme=1` .. `?theme=20`, plus optional `&lang=en|tr`).
- **REST API:** `POST /api/ui/theme` with `{"theme": "20-apple-pro-studio"}` and `POST /api/ui/lang` with `{"lang": "en"}` (persists `"uiTheme"` and `"uiLang"` in `accounts.json` without touching accounts or observations).

---

## Subscription Plan Tiers (v1.1)

Each telemetry profile (1–16 profiles, 4 by default) can independently be assigned a different Google AI subscription tier — for example, **Profile 1 on Ultra `5×`**, **Profile 2 on Ultra `20×`**, **Profile 3 on Pro `1×`**, and **Profile 4 on Custom** — all tracked side by side.

| Plan | Plan ID | Multiplier | Description |
| --- | --- | --- | --- |
| **Google AI Pro** | `pro` | `1×` | Default baseline tier (`1×`) |
| **Google AI Ultra 5×** | `ultra-5x` | `5×` | Google AI Ultra — 20 TB tier (`5×` Pro limit) |
| **Google AI Ultra 20×** | `ultra-20x` | `20×` | Google AI Ultra — 30 TB tier (`20×` Pro limit) |
| **Custom** | `custom` | Manual | Custom manual 5-hour and 7-day token limits |

### How Plan-Normalized Quota Learning Works (`weighted-v2`)
1. Whenever you record a remaining `%` observation on any profile, the learning engine divides the observed token usage delta by that profile's plan multiplier (`1`, `5`, or `20`).
2. All observations across your profiles contribute to a shared **Google AI Pro (`1×`) baseline** estimate (5h & 7d limits + fitted `Input / Cache / Output` token weights).
3. **Zero-Hardcode Dynamic Model-Family Multipliers:** The optimizer automatically strips effort suffixes (`-low`, `-medium`, `-high`, `-xhigh`, `-tiered`, etc.) to group turns by model family while preserving distinct model variants (`-lite`, `-mini`, `-nano`), learning per-family quota multipliers with log-L2 regularization from direct `(t_a, t_b]` intervals. Unseen or newly released models automatically start at a neutral `1.0×` prior and self-calibrate once enough observations accumulate (`≥ 2` pairs and `≥ 0.5%` share).
4. **Cross-Account Anchor Preservation:** Whenever learned weights, limits, or model multipliers update, active sync offsets on every other profile are automatically re-anchored in the new weighted units so idle profiles never drift.
5. When learned limits are applied, each non-custom profile's 5h and 7d limits are automatically scaled to `Pro baseline × plan multiplier`, while **Custom** profiles keep their manual limits untouched. Switching a profile's plan immediately rescales its 5h / 7d limits proportionally to the new tier.

> [!NOTE]
> **Empirical Starting Estimates — Step-by-Step Sync Required:**
> The built-in starting weights (`In 1.0×`, `Cache 0.027×`, `Out 1.0×`) and default Pro (`1×`) limits (`5h ≈ 10.1M`, `7d ≈ 29.5M`) are **empirical test estimates** derived from our own telemetry (37 observations / 16 delta pairs), **not official or guaranteed Google quota numbers**. Actual limits can vary by model mix, cache ratio, and Google's dynamic quota policies.
>
> For accurate tracking on your own machine, **sync step by step**: enter the actual remaining `5h` / `7d` `%` you see in Antigravity into the dashboard's **Sync / Calibration** panel over a few sessions (and mark `100%` resets when a window refreshes). After several delta pairs, the OLS learner automatically calibrates the weights and limits to your real usage.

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
- **Desktop App (Recommended):** Double-click `install-desktop-app.bat` once to create the **Antigravity Live Monitor** Desktop shortcut (with custom icon, launches as a standalone app window via `launch_app.pyw`) and enable login autostart.
- **Browser Tab:** Double-click `start.bat` (starts the server in the background and opens `http://127.0.0.1:8765`).
- To stop the server, double-click `stop.bat`.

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

## Offline / Reboot Catch-Up & Profile-Switch Caveat

- **Automatic Startup After Reboot (Default On):** Login autostart (`autoStart: true`) is enabled by default so `server.py` starts silently in the background when you sign in to Windows, macOS, or Linux. You can turn it off or back on anytime from the top-bar **`Görünüm`** menu (`Otomatik Başlat`) or via `python server.py --autostart off|on`. If you disable autostart and reboot, simply launch the Desktop app shortcut, `start.bat`, or `./start.sh` to reconnect.
- **Closing the tab:** `start.bat` / `start.sh` runs `server.py` silently in the background, so closing the browser tab does not stop monitoring until your machine shuts down or you run `stop.bat` / `stop.sh`.
- **Reboots & closed server (retroactive catch-up):** No token data is lost even if the monitor server is not running. Antigravity writes every turn's timestamp and token counts to local `transcript.jsonl` files. The next time you launch the dashboard, `server.py` automatically scans historical transcripts and reconstructs all conversation totals, 5-hour sessions, and 7-day quota windows retroactively (while preserving your profiles, plans, active `uiTheme`, switches, and observations from `accounts.json`).
- **Important Exception — Switching Profiles While Closed:** Antigravity's local `transcript.jsonl` logs do **not** record which workspace/subscription profile was active. The monitor attributes each turn to whichever profile was marked active (`Aktif Yap`) at that turn's timestamp:
  - If you stay on the **same profile** while the monitor is closed, everything catches up accurately when you reopen it.
  - If you **switch to a different profile** without clicking **`Aktif Yap`** in the dashboard at the time of the switch, usage during that gap will be attributed to the previously active profile. Click **`Aktif Yap`** when switching profiles (or use remaining `%` calibration afterward to adjust).

---

## Project Structure

| File / Folder | Description |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) server, incremental `transcript.jsonl` reader, persistent 20-theme & `uiLang` router, multi-profile telemetry tracker & quota learning engine |
| `index.html` | Root offline-capable entry UI (`02-linear-graphite` + `./themes/theme-switcher.js` for direct `file://` usage) |
| `themes/` | All 20 built-in production UI architectures (`01-swiss-editorial.html` .. `20-apple-pro-studio.html`), chameleon theme/language switcher (`themes/theme-switcher.js`), bilingual `TR | EN` engine (`themes/i18n.js`), 60fps `ⓘ` parameter tooltips (`themes/param-tooltips.js`), and v2.0 zero-lag drag-and-drop (`themes/account-dnd.js`) |
| `drafts/` | Live 1-up / 2-up side-by-side comparison gallery (`drafts/index.html`) |
| `docs/screenshots/` | Anonymized `1440×900` screenshots of built-in themes and the comparison gallery |
| `assets/` | Custom vector/raster brand icons (`logo.svg`, `logo-mark-mono.svg`, `logo-192.png`, `logo-512.png`, `logo.ico`) |
| `launch_app.pyw` | Standalone desktop app launcher (starts `server.py` silently and opens a chromeless Edge/Chrome `--app=` window) |
| `install-desktop-app.bat` | One-click Windows installer that creates the Desktop app shortcut with `assets/logo.ico` and enables login autostart |
| `start.bat` / `stop.bat` | Windows background launcher and stopper |
| `start.sh` / `stop.sh` | macOS / Linux background launcher and stopper |
| `accounts.json` | Auto-generated locally on first run (git-ignored) to store workspace/subscription profiles, active `uiTheme` & `uiLang`, `autoStart`, switch history, and quota observations |
| `AGENTS.md` | Architecture notes, API reference, and project guidelines (Turkish) |

---

## Türkçe Özet

**Antigravity Live Monitor**, Antigravity üzerinde çalışan tüm sohbetleri, Swarm işçilerini, alt ajanları ve **1–16 yerel profil/katmanın (Pro 1×, Ultra 5×, Ultra 20×, Özel) 5 saatlik / 7 günlük kota durumunu** sıfır token tüketimiyle canlı izleyen yerel telemetri ve Swarm monitörüdür.

- **20 Yerleşik Canlı Arayüz Teması ve Tek Liste Seçici:** Yalnızca renkleri değil **yerleşim mimarileri de tamamen farklı** 20 yerleşik arayüzle gelir: `01` İsviçre Editoryal (Kağıt), `02` Grafit Mühendislik *(Varsayılan)*, `03` Borsa & Telemetri Terminali, `04` Endüstriyel Donanım (TE), `05` İskandinav Gün Işığı, `06` Brutalist Teknik Katalog, `07` Masaüstü Sistem Monitörü, `08` Sıcak Obsidyen & Bakır, `09` Klasik Koyu, `10` Japon Washi & Hanko, `11` 1969 Apollo FIDO Konsolu, `12` Edward Tufte Monografi, `13` 1926 Dessau Bauhaus, `14` E-Ink Carta 1300, `15` Endüstriyel SCADA HMI, `16` Paris Mimarlık Atölyesi, `17` 1991 NeXTSTEP İş İstasyonu, `18` **Apple Liquid Glass (Tahoe)**, `19` **Apple Liquid Glass Dark (Tahoe)** ve `20` **Apple Pro Studio (Instruments)**. Üst çubuktaki **`Görünüm`** menüsünden (veya `Alt+1`..`Alt+9` kısayollarıyla) anında geçiş yapabilirsiniz; seçiminiz `accounts.json` içinde kalıcı olarak saklanır.
- **Anlık Çift Dil (`TR | EN`), 60fps `ⓘ` Bilgi İpuçları ve Sıfır Gecikmeli Sürükle-Bırak:** Üst çubuktaki **`TR | EN`** düğmesiyle sayfa yenilemeden Türkçe/İngilizce geçişi (`themes/i18n.js`, `GET/POST /api/ui/lang`, `uiLang`), her metrik ve kalibrasyon parametresi yanında 60fps tekil portal `ⓘ` açıklamaları (`themes/param-tooltips.js`) ve `3px` eşikli sıfır gecikmeli profil kartı sürükle-bırak sıralaması (`themes/account-dnd.js` v2.0) tüm 20 temada yerleşiktir.
- **Çok Katmanlı Abonelik Planları & Model-Bazlı Kota Motoru (`weighted-v2`):** Her profil kartı bağımsız olarak **Google AI Pro (`1×`)**, **Google AI Ultra `5×` (20 TB)**, **Google AI Ultra `20×` (30 TB)** veya **Özel Limit** seçebilir; öğrenen motor tüm gözlemleri Pro (`1×`) temeline normalize ederken sabit model listesi olmadan her model ailesinin kota çarpanını otomatik öğrenir (yeni çıkan modeller `1.0×` nötr öncülle başlar). Başka bir hesapta kota güncellendiğinde yeni iş yapılmamış diğer hesapların çıpaları otomatik uyarlanarak `%0.0` kayma ile korunur.
- **Başlangıç Değerleri & Adım Adım Senkronizasyon Notu:** Varsayılan başlangıç ağırlıkları (`In 1.0×`, `Cache 0.027×`, `Out 1.0×`) ve Pro (`1×`) başlangıç limitleri (`5s ≈ 10.1M`, `7g ≈ 29.5M`) kesin/resmî Google kota değerleri değil, kendi test telemetrilerimizden (37 gözlem / 16 çift) çıkarılan **tahmini başlangıç değerleridir**. Model dağılımı ve Google'ın dinamik kotaları değişebileceği için, en doğru takip adına Antigravity'de gördüğünüz gerçek kalan `5s`/`7g` yüzdelerini paneldeki **Kalibrasyon / Senkronize Et** alanından **adım adım** girmeniz gerekir; birkaç senkronizasyon sonrası motor kendi kullanımınıza özel katsayı ve limitleri otomatik öğrenir.
- **Masaüstü Uygulaması & Otomatik Başlatma (Varsayılan Açık):** Windows'ta `install-desktop-app.bat` dosyasını bir kez çalıştırarak masaüstüne özel logolu **Antigravity Live Monitor** uygulama kısayolunu ekleyebilirsiniz (`launch_app.pyw` üzerinden tarayıcı sekme çubuğu olmadan bağımsız pencere olarak açılır). Sistem açılışında otomatik başlatma **varsayılan olarak açıktır** ve üst çubuktaki **`Görünüm`** menüsündeki **`Otomatik Başlat`** anahtarından (veya `python server.py --autostart on|off` komutuyla) dilediğiniz zaman açılıp kapatılabilir.
- **Kurulum:** `pip install` gerekmez; yalnızca Python 3 yeterlidir.
- **Çalıştırma (Windows):** `start.bat` dosyasına çift tıklayın (durdurmak için `stop.bat`).
- **Çalıştırma (macOS/Linux):** `./start.sh` veya `python3 server.py --port 8765`.
- **Tarayıcı Adresi:** [http://127.0.0.1:8765](http://127.0.0.1:8765) (Karşılaştırma Galerisi: [http://127.0.0.1:8765/drafts](http://127.0.0.1:8765/drafts))
- **Bilgisayar Açılınca "Unable to connect (127.0.0.1:8765)" Hatası:** Bilgisayarı kapatıp açtığınızda tarayıcınız eski sekmeleri geri yüklüyorsa `127.0.0.1:8765` sekmesinde bağlantı hatası görmeniz normaldir; yerel sunucu bilgisayar kapanınca durur. **Çözüm:** `start.bat` (macOS/Linux için `./start.sh`) dosyasını yeniden çalıştırmanız yeterlidir.
- **Kapalıyken Takip & Profil Geçişi İstisnası:** Panel kapalıyken hiçbir token verisi kaybolmaz; Antigravity logları diske yazmaya devam ettiği için paneli tekrar açtığınızda geçmiş konuşmalar ve kota pencereleri otomatik toparlanır. **Tek istisna:** Antigravity yerel loglarında hangi çalışma profilinin aktif olduğu tutulmadığından, kapalıyken başka bir profile geçip panelden **`Aktif Yap`** demezseniz aradaki kullanımlar önceki aktif profile yazılır. Profil değiştirirken **`Aktif Yap`** demeniz (veya sonradan kalan `%` kalibrasyonu yapmanız) yeterlidir.
- **Gizlilik:** Tüm veriler yalnızca kendi bilgisayarınızda okunur; `accounts.json` ve `turns_history.jsonl` `.gitignore` ile korunur ve dışarıya hiçbir kişisel veri gönderilmez.

---

## License

MIT License — see [LICENSE](LICENSE).
