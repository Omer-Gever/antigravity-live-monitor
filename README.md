# <img src="assets/logo.svg" alt="Token Monitor" width="32" height="32" align="absmiddle" /> Token Monitor (`v3.2.2`)

A zero-token, zero-dependency local web telemetry dashboard for monitoring **Google Antigravity**, **OpenAI Codex CLI**, and **Claude Code** side by side — tracking live sessions, Swarm workers, subagents, token usage, context growth, cross-provider call trees, and 5-hour / 7-day quota windows in real time.

All three providers render inside the **exact same 20 built-in native UI architectures** (including macOS Tahoe Apple Liquid Glass Light & Dark and Apple Pro Studio), with live **Turkish / English (`TR | EN`)** language switching, zero-lag **`ⓘ` parameter tooltips**, 60fps drag-and-drop profile card reordering, and an equal 1:1:1 **Overview** tab (`Görünüm` / `View` menu & `Alt+1`..`Alt+9`).

![Token Monitor — overview, provider tabs, turn inspector and themes](docs/demo.gif)

| Overview | Codex | Claude Code |
| :---: | :---: | :---: |
| ![Overview tab](docs/screenshots/tab-overview.png) | ![Codex tab](docs/screenshots/tab-codex.png) | ![Claude tab](docs/screenshots/tab-claude.png) |

<sub>All screenshots and the demo show the real app running on made-up sample sessions.</sub>

> **Bilingual UI (`TR | EN`):** The dashboard defaults to **Turkish (`tr`)** and switches instantaneously to **English (`en`)** without reloading via the top-bar **`TR | EN`** toggle (persisted in `accounts.json` as `uiLang`, `ag_lang` cookie, and `localStorage`). Backend, APIs, theme switching, and launchers run natively on **Windows, macOS, and Linux**.

---

## What It Monitors (Multi-Provider, Zero Token Consumption)

Token Monitor never calls any LLM API. Every provider is tailed locally from disk with zero external Python packages (Python 3 standard library only):

- **Google Antigravity (`~/.gemini/antigravity/brain`):**
  - Incremental byte-offset tailing of local `transcript.jsonl` files (plus optional local `ConversationService` when `ANTIGRAVITY_LS_ADDRESS` & `ANTIGRAVITY_CSRF_TOKEN` are present).
  - Live Swarm worker (`@role`) and subagent hierarchy with cumulative token rollups (`Σ`), context growth sparklines, and Turn Inspector Drawer.
  - Multi-profile tracking (**1–16 profiles**, **Pro `1×`**, **Ultra `5×`**, **Ultra `20×`**, **Custom**) with Plan-Normalized OLS quota learning (`weighted-v2`).
- **OpenAI Codex CLI (`~/.codex/sessions`):**
  - Incrementally parses rollout `.jsonl` (and `.zst` when `zstd` is available) session logs and `thread_spawn` subagent trees.
  - Displays **exact server-reported 5h and 7d remaining `%`** and live reset countdowns directly from OpenAI `rate_limits` telemetry (with `limit_id` separation, freshness guards, and tab-switch hardening; no manual calibration required, so Codex tabs hide Calibration/OLS cleanly).
  - Supports multi-account profiles, per-turn token & cache breakdown, tool calls, and native Turn Inspector Drawer.
- **Claude Code (`~/.claude/projects`):**
  - Incrementally parses append-only Claude Code project transcripts, subagent/sidechain sessions, 5-minute & 1-hour prompt cache writes, cache reads, thinking tokens, and tool calls.
  - Reads local `~/.claude.json` (`additionalModelCostsCache` and safe scalar account metadata) to price turns accurately across Opus, Sonnet, and Haiku families without sending anything over the network.
  - Parses local `quotaLimits` HTTP 429 rejection records as exact `0%` remaining quota + `resetsAt` telemetry when present, and includes a dedicated **Claude Plan-Normalized OLS Engine** supporting **Pro (`1×`)**, **Team (`3×`)**, **Max `5×`**, **Enterprise (`10×`)**, **Max `20×`**, and **Custom** plans, normalizing calibration observations to a shared `Pro 1×` base and learning token component weights + model-family multipliers.

---

## Core Architecture Highlights (`v3.2.2`)

- **Unified Native 20-Theme Architecture (`themes/provider-bridge.js`):**
  - Antigravity, Codex, and Claude do not use separate fallback pages. Every provider renders inside the **exact same native HTML/CSS DOM** of whichever of the 20 themes you choose — matching card sizing, typography, KPI strips, session tables, and Turn Inspector Drawers pixel for pixel.
  - The only intentional difference is that Codex omits the manual Calibration/OLS strip because OpenAI provides exact remaining quota percentages directly in local telemetry.
- **Equal 1:1:1 Overview Tab & N-Directional Cross-Provider Runs (`themes/provider-tabs.js`):**
  - The **Overview (`Genel Bakış`)** tab displays Antigravity, Codex, and Claude on strictly equal 1:1:1 provider cards alongside live running processes, recent activity, and **Cross-Provider Runs**.
  - Powered by a registry-driven, N-directional Cross-Run engine (`ProviderCrossSpec` / `PROVIDER_REGISTRY`) with `transcript_full.jsonl` fallback, extensible 4th/Nth provider contract, **Net / Weighted / Raw** token share metrics, and symmetric `→` / `←` call-direction badges across all 20 themes.
  - Clicking any session in Overview switches cleanly to that provider and opens the active theme's native Turn Inspector Drawer.
- **100% Offline Per-Account Sharing Controls & Shared-Account OLS Isolation:**
  - Each account in the `⚙` **AI Sources** modal supports a 3-state **Account Sharing** mode (`Auto | Shared | Single`, stored as `sharedMode`) with evidence-gated external usage detection — zero cloud calls.
  - Shared accounts are isolated from Antigravity and Claude Plan-Normalized OLS regression pools so external usage never skews learned baselines, and display conservative `≤ XX%` upper-bound remaining estimates alongside exact `0% + resetsAt` readings from Claude `quotaLimits` 429 records and hardened Codex `limit_id`/freshness tracking.
- **Late Account Switch Correction (Antigravity):**
  - **`Düzelt` / `Correct`** on the active account card moves a switch you clicked late or forgot to the time you really changed accounts. A preview shows what will change before anything is saved.
  - Turns, remaining percentages, quota resets, and learned limits are recalculated together, and the last correction can be undone. Not available for Codex and Claude yet.
- **Zero External Dependencies & Fully Local:**
  - Backend (`server.py`) uses only the **Python 3 standard library** (`pip install` is not required).
  - All 20 frontend themes, provider skins, i18n dictionary, tooltips, and drag-and-drop modules run 100% offline with zero external CDNs or build steps.
  - Binds to `127.0.0.1` by default with localhost Origin/Host CSRF protection on state-mutating `POST` routes — nothing leaves your machine.
- **Instant Bilingual UI (`TR | EN`), 60fps `ⓘ` Tooltips & Drag-and-Drop:**
  - Live `TR | EN` switching (`themes/i18n.js`) without page reload.
  - Single-portal GPU-positioned `ⓘ` parameter tooltips (`themes/param-tooltips.js`) across KPIs, quota windows, OLS readouts, and turn inspectors.
  - Zero-lag 60fps drag-and-drop profile card reordering (`themes/account-dnd.js` v2.0) and `Alt+Arrow` keyboard reordering, persisted atomically per provider.
- **Self-Healing Background Supervisor (`launch_app.pyw`) & Login Autostart:**
  - `install-desktop-app.bat` (Windows) creates a standalone Desktop app shortcut (chromeless Edge/Chrome `--app=` window with custom icon) and enables login autostart (`autoStart: true` by default on Windows Startup, macOS LaunchAgents, and Linux XDG Autostart; toggleable anytime in **`Görünüm` → `Otomatik Başlat`** or `python server.py --autostart on|off`).
  - `launch_app.pyw --supervise` keeps a lightweight watchdog running that restarts `server.py` automatically if it crashes or stops responding and hot-restarts on valid backend edits (checking syntax before swapping). Open windows reconnect automatically.

---

## Auto-Detection & Manual Fallback (What If a Provider Isn't Detected?)

Token Monitor automatically discovers installed providers across Windows, macOS, Linux, and Windows WSL. If a provider is installed in a non-standard directory, on another drive, or inside a WSL distribution, **4 resolution layers** are supported (evaluated in priority order):

1. **In-UI `⚙` Sources Modal (`AI Sources & Folders` / `AI Kaynakları ve Klasörler`):**
   - Click the **`⚙`** icon next to **`TR | EN`** in the top bar.
   - Paste any local folder path for Antigravity, Codex, or Claude Code — including Windows WSL paths such as `\\wsl.localhost\<distro>\home\<user>\.codex\sessions` or `\\wsl.localhost\<distro>\home\<user>\.claude\projects`.
   - Set each provider's visibility to **`Auto`**, **`Show`**, or **`Hide`**, and configure per-account **Account Sharing** (`Auto | Shared | Single`) for shared-seat environments. Changes persist in `accounts.json` and take effect immediately without restarting.
   - For security, remote SMB/UNC network shares (including symlinks/junctions resolving to network shares) are blocked; only local drives and local WSL (`\\wsl.localhost\...` / `\\wsl$\...`) are accepted.
   - If only one provider is visible, the top provider tab bar hides automatically to keep the interface clean.
2. **CLI Flags (`server.py`):**
   ```bash
   python3 server.py \
     --brain-dir "/path/to/.gemini/antigravity/brain" \
     --codex-dir "/path/to/.codex/sessions" \
     --claude-dir "/path/to/.claude/projects"
   ```
3. **Environment Variables:**
   - **Antigravity:** `ANTIGRAVITY_BRAIN_DIR`, `ANTIGRAVITY_DATA_DIR`, or `GEMINI_CONFIG_DIR`
   - **Codex CLI:** `CODEX_HOME`
   - **Claude Code:** `CLAUDE_CONFIG_DIR` or `XDG_CONFIG_HOME`
4. **Automatic Standard & WSL Discovery:**
   - Automatically checks default user home paths (`~/.gemini/antigravity/brain`, `~/.codex/sessions`, `~/.claude/projects`) across Windows, macOS, and Linux, plus local WSL home directories (`\\wsl.localhost\<distro>\home\*`) on Windows when standard Windows folders are empty.

---

## 20 Built-in Live UI Themes & Architecture Switcher

Every theme connects to the same provider-projected `/api/snapshot` + `/api/events` SSE stream, expandable process tree, multi-profile quota deck, and native Turn Inspector — while offering a completely distinct spatial architecture and typographic system:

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
| **16 · Paris Atelier (`16-french-atelier-zine`)** | **17 · NeXTSTEP Workstation (`17-amiga-workstation`)** | **18 · Apple Liquid Glass (`18-apple-liquid-glass`)** |
| ![16 Paris Atelier](docs/screenshots/16-french-atelier-zine.png) | ![17 NeXTSTEP Workstation](docs/screenshots/17-amiga-workstation.png) | ![18 Apple Liquid Glass](docs/screenshots/18-apple-liquid-glass.png) |
| **19 · Apple Liquid Glass Dark (`19-apple-liquid-glass-dark`)** | **20 · Apple Pro Studio (`20-apple-pro-studio`)** | **Side-by-Side Comparison (`/drafts`)** |
| ![19 Apple Liquid Glass Dark](docs/screenshots/19-apple-liquid-glass-dark.png) | ![20 Apple Pro Studio](docs/screenshots/20-apple-pro-studio.png) | ![Comparison Gallery](docs/screenshots/gallery-comparison.png) |

### Switching & Persisting Themes & Language
- **In-App Top Bar:** Click **`Görünüm: <Theme> ▾`** (or **`View: <Theme> ▾`**) to pick from all 20 themes directly, click **`TR | EN`** to switch language live without reloading, and click **`⚙`** to configure provider folders and visibility.
- **Keyboard Shortcuts:** Press **`Alt+1`** through **`Alt+9`** for quick switching across themes `01`..`09`.
- **Direct URL / Query Override:** Open `http://127.0.0.1:8765/?theme=19-apple-liquid-glass-dark` (or `?theme=1` .. `?theme=20`, plus optional `&lang=en|tr`).
- **REST API:** `POST /api/ui/theme` with `{"theme": "20-apple-pro-studio"}` and `POST /api/ui/lang` with `{"lang": "en"}` (persists `"uiTheme"` and `"uiLang"` in `accounts.json` without touching accounts or observations).

---

## Subscription Plan Tiers & Plan-Normalized OLS Learning

Both **Google Antigravity** and **Claude Code** include Plan-Normalized OLS quota learning engines (`weighted-v2`), while **OpenAI Codex CLI** reads exact remaining 5h / 7d percentages directly from local `rate_limits` events.

### Antigravity Plans

| Plan | Plan ID | Multiplier | Description |
| --- | --- | --- | --- |
| **Google AI Pro** | `pro` | `1×` | Default baseline tier (`1×`) |
| **Google AI Ultra 5×** | `ultra-5x` | `5×` | Google AI Ultra — 20 TB tier (`5×` Pro limit) |
| **Google AI Ultra 20×** | `ultra-20x` | `20×` | Google AI Ultra — 30 TB tier (`20×` Pro limit) |
| **Custom** | `custom` | Manual | Custom manual 5-hour and 7-day token limits |

### Claude Code Plans

| Plan | Plan ID | Multiplier | Description |
| --- | --- | --- | --- |
| **Claude Pro** | `pro` | `1×` | Shared OLS reference baseline (`1×`) |
| **Claude Team** | `team` | `3×` | Team workspace tier (`3×` Pro base) |
| **Claude Max 5×** | `max-5x` | `5×` | Max `5×` tier (`5×` Pro base) |
| **Claude Enterprise** | `enterprise` | `10×` | Enterprise tier (`10×` Pro base) |
| **Claude Max 20×** | `max-20x` | `20×` | Max `20×` tier (`20×` Pro base) |
| **Custom** | `custom` | Manual | Custom manual 5-hour and 7-day limits (never overwritten by Apply Learned) |

### How Plan-Normalized Quota Learning Works
1. Whenever you record a remaining `%` observation on any Antigravity or Claude profile, the learner divides the observed token delta by that profile's plan multiplier.
2. Observations across all profiles pool into a shared **`Pro 1×` reference baseline** (`5h` & `7d` limits) while fitting regularized token component weights (`Input`, `Cache Write`, `Cache Read`, `Output`) and model-family multipliers (anchored to `~/.claude.json` cost ratios on Claude so scarce observations never produce wild or negative coefficients).
3. Reset markers (`isReset`) and expired reset windows cleanly partition observation cycles so pre-reset delta pairs keep contributing to learning without corrupting post-reset deltas.
4. Clicking **`Apply Learned Limits`** scales the learned `Pro 1×` base automatically across every non-custom account by its plan multiplier while keeping `Custom` profiles untouched.

> [!NOTE]
> **Empirical Starting Estimates — Step-by-Step Sync Recommended:**
> Built-in starting weights and default `Pro 1×` limits are empirical starting estimates, **not official or guaranteed provider quota caps**. For accurate tracking on Antigravity or Claude Code, enter the real remaining `5h` / `7d` `%` you observe in the provider's UI into the dashboard's **Calibration / Sync** bar over a few sessions (and record `100%` resets when a window refreshes). Once delta pairs accumulate, the OLS estimator calibrates to your actual usage.

---

## Requirements

- **Python 3.10+**
- At least one supported local AI tool installed (**Google Antigravity**, **OpenAI Codex CLI**, and/or **Claude Code**)

---

## Quick Start

```bash
git clone https://github.com/Omer-Gever/token-monitor.git
cd token-monitor
```

### Windows
- **Desktop App (Recommended):** Double-click `install-desktop-app.bat` once to create the Desktop shortcut (with custom icon, launched as a standalone app window via `launch_app.pyw`) and enable login autostart.
- **Browser Tab:** Double-click `start.bat` (starts the supervised server in the background and opens `http://127.0.0.1:8765`).
- To stop the server, double-click `stop.bat`.
- **Self-healing supervisor:** The shortcut, `start.bat`, and the login Startup entry all run `launch_app.pyw`, which keeps a lightweight watchdog (`launch_app.pyw --supervise`) alive. It restarts `server.py` automatically if it crashes or stops responding, and hot-restarts on valid backend `*.py` changes (keeping the previous process alive if new code fails compilation). Check state with `python launch_app.pyw --status`, force a restart with `--restart`, or stop everything with `--stop`. Logs: `logs/supervisor.log`, `logs/server.log`.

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

- **Automatic Startup After Reboot (Default On):** Login autostart (`autoStart: true`) starts the monitor silently when you sign in to Windows, macOS, or Linux. Toggle it anytime via **`Görünüm` → `Otomatik Başlat`** or `python3 server.py --autostart off|on`.
- **Closing the Browser Tab:** `start.bat` / `start.sh` keeps `server.py` running in the background until shutdown or `stop.bat` / `stop.sh`.
- **Retroactive Catch-Up:** Antigravity, Codex CLI, and Claude Code write timestamps and token telemetry directly to local log files. Even if Token Monitor was closed or the machine rebooted, reopening it reconstructs conversation histories and rolling 5h / 7d windows automatically while preserving `accounts.json`.
- **Profile Switching While Closed:** Antigravity and Codex local logs do not always record which user profile was active (Claude Code logs carry `accountUuid` when present). If you switch profiles on Antigravity or Codex while the dashboard is closed without clicking **`Aktif Yap`**, usage during that gap is attributed to the previously active profile. Click **`Aktif Yap`** when switching profiles. If you clicked late or forgot on Antigravity, use **`Düzelt` / `Correct`** on the active account card: pick the account and when you started, and the turns, learned limits, and percentages are recalculated as if you had switched on time (with undo). On Codex, re-sync remaining `%` afterward.

---

## Project Structure

| File / Folder | Description |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) server, incremental Antigravity / Codex / Claude readers, provider-projected snapshot & conversation APIs, multiplexed POST routes, 4-layer provider discovery, and Antigravity + Claude Plan-Normalized OLS engines |
| `index.html` | Root offline-capable entry UI (`02-linear-graphite` + `./themes/theme-switcher.js` for direct `file://` usage) |
| `themes/` | All 20 built-in native UI architectures (`01-swiss-editorial.html` .. `20-apple-pro-studio.html`), synchronous native-theme provider bridge (`themes/provider-bridge.js`), Overview & tab/sources controller (`themes/provider-tabs.js`), chameleon switcher (`themes/theme-switcher.js`), bilingual `TR | EN` engine (`themes/i18n.js`), 60fps `ⓘ` tooltips (`themes/param-tooltips.js`), and zero-lag drag-and-drop (`themes/account-dnd.js`) |
| `themes/provider-skins/` | Theme-native CSS & JS skins (`01`..`20`) styling the Overview tab, provider tabs, and Codex-only calibration layout rules across all 20 architectures |
| `docs/provider-skins-spec.md` | Design and architectural specification for the 20 theme skins and multi-provider parity rules |
| `docs/screenshots/` | Anonymized `1440×900` screenshots of built-in themes and the comparison gallery |
| `drafts/` | Live 1-up / 2-up side-by-side comparison gallery (`drafts/index.html`) |
| `tests/` | Automated Python unit & HTTP integration suite (177 tests across 5 modules: `test_claude_ols_and_parity.py`, `test_cross_runs.py`, `test_codex_quota.py`, `test_shared_accounts.py`, `test_ui_regressions.py`) and visual verification tooling (`tests/visual/`) using isolated temporary directories |
| `assets/` | Custom vector/raster brand icons (`logo.svg`, `logo-mark-mono.svg`, `logo-192.png`, `logo-512.png`, `logo.ico`) |
| `launch_app.pyw` | Standalone desktop app launcher and self-healing background supervisor (`--supervise`, `--status`, `--restart`, `--stop`) |
| `install-desktop-app.bat` | One-click Windows installer creating the Desktop app shortcut with `assets/logo.ico` and enabling login autostart |
| `start.bat` / `stop.bat` | Windows background launcher and stopper |
| `start.sh` / `stop.sh` | macOS / Linux background launcher and stopper |
| `accounts.json` | Auto-generated locally on first run (git-ignored) storing profiles, plans, provider custom paths/visibility, active `uiTheme` & `uiLang`, `autoStart`, switch history, and observations |
| `AGENTS.md` | Architecture notes, API reference, and project guidelines (Turkish) |

---

## Türkçe Özet

**Token Monitor (`v3.2.2`)**, **Google Antigravity**, **OpenAI Codex CLI** ve **Claude Code** oturumlarını, Swarm işçilerini, alt ajanları, çok yönlü çapraz sağlayıcı (cross-run) ağaçlarını ve 5 saatlik / 7 günlük kota durumlarını sıfır token tüketimiyle tek yerel panelde izleyen açık kaynak telemetri aracıdır.

- **Üç Sağlayıcı, Tek Yerel Motor (0 Token, 0 Bağımlılık):**
  - **Google Antigravity (`~/.gemini/antigravity/brain`):** `transcript.jsonl` takibi (`transcript_full.jsonl` yedek okuyucu dahil), Swarm/alt ajan ağacı (`Σ`), 1–16 profil (**Pro `1×`**, **Ultra `5×`**, **Ultra `20×`**, **Özel**) ve Plan-Normalize OLS kota öğrenme motoru (`weighted-v2`).
  - **OpenAI Codex CLI (`~/.codex/sessions`):** Rollout `.jsonl` (ve `.zst`) oturumları, `thread_spawn` alt ajanları ve OpenAI sunucusundan gelen **kesin 5s / 7g kalan `%` + sıfırlama geri sayımı** (`limit_id` ayrımı, tazelik/freshness koruması ve sekme geçiş sağlamlaştırması; kesin telemetri olduğu için Codex sekmesinde manuel kalibrasyon gizlenir).
  - **Claude Code (`~/.claude/projects`):** Oturumlar, alt ajan/sidechain kayıtları, 5dk/1s önbellek yazma, okuma ve düşünme token'ları, yerel `~/.claude.json` fiyat önbelleği, HTTP 429 `quotaLimits` kayıtlarından kesin `0% + resetsAt` çıkarımı ve **Pro (`1×`), Team (`3×`), Max `5×`, Enterprise (`10×`), Max `20×`, Özel** planları destekleyen **Claude Plan-Normalize OLS Tahmin Motoru**.
- **20 Yerleşik Tema ile Piksel Birebir Birleşik Mimari & N-Yönlü Cross-Run Motoru:** Antigravity, Codex ve Claude ayrı taslaklarda değil, seçtiğiniz temanın (`01`..`20`, Apple Liquid Glass Açık/Koyu ve Apple Pro Studio dahil) **aynı yerel HTML/CSS arayüzünde** piksel birebir açılır. **Genel Bakış (`Overview`)** sekmesinde üç sağlayıcı eşit 1:1:1 kartlarla, çalışan süreçlerle ve kayıt defteri tabanlı (`ProviderCrossSpec` / `PROVIDER_REGISTRY`) **N-yönlü Cross-Run** motoruyla (`Net / Ağırlıklı / Ham`, 4./N. sağlayıcı genişletilebilirlik sözleşmesi, 20 temanın tamamında simetrik `→` / `←` rozetleri) listelenir.
- **%100 Çevrimdışı Ortak Hesap (`Account Sharing`) Kontrolü & OLS İzolasyonu:** `⚙` AI Kaynakları penceresinde her hesap için 3 konumlu **Hesap Paylaşımı** ayarı (`Otomatik | Ortak | Tek Kişilik`), kanıt eşikli harici kullanım tespiti, ortak hesapların Antigravity ve Claude OLS öğrenme havuzundan izolasyonu ve muhafazakâr `≤ XX%` üst sınır gösterimi sunulur.
- **Otomatik Doğrulama Paketi:** 5 izole test modülünde (`tests/test_*.py`) toplam **173 otomatik birim ve entegrasyon testi**.
- **Otomatik Algılama ve Manuel Klasör Desteği (Sağlayıcı Görünmezse Ne Yapmalı?):**
  1. **Arayüzden `⚙` Kaynaklar Penceresi:** Üst çubukta `TR | EN` yanındaki **`⚙`** simgesine tıklayın; yerel klasör veya Windows WSL yolu (`\\wsl.localhost\<distro>\home\...`) yapıştırın ve görünürlüğü **`Otomatik` / `Göster` / `Gizle`** olarak ayarlayın (`accounts.json` içine kaydedilir; ağ SMB/UNC yolları güvenlik için engellenir). Tek sağlayıcı görünürse sekme çubuğu otomatik gizlenir.
  2. **Komut Satırı Bayrakları:** `--brain-dir`, `--codex-dir`, `--claude-dir`.
  3. **Ortam Değişkenleri:** `ANTIGRAVITY_BRAIN_DIR` / `ANTIGRAVITY_DATA_DIR` / `GEMINI_CONFIG_DIR`, `CODEX_HOME`, `CLAUDE_CONFIG_DIR` / `XDG_CONFIG_HOME`.
  4. **Otomatik Standart ve WSL Taraması:** Windows, macOS, Linux ve Windows WSL dizinleri açılışta otomatik taranır.
- **Kendi Kendini Onaran Gözetmen (`launch_app.pyw`) ve Masaüstü Uygulaması:** Windows'ta `install-desktop-app.bat` ile bağımsız masaüstü uygulaması kurulur; `launch_app.pyw --supervise` sunucuyu canlı tutar ve geçerli kod değişikliklerinde otomatik yeniden başlatır. Otomatik başlatma varsayılan açıktır ve **`Görünüm` → `Otomatik Başlat`** menüsünden kapatılıp açılabilir.
- **Kurulum ve Çalıştırma:** `pip install` gerekmez (yalnız Python 3.10+). Windows'ta `start.bat` (`stop.bat`), macOS/Linux'ta `./start.sh` (`./stop.sh`) veya `python3 server.py --port 8765` ile çalıştırıp [http://127.0.0.1:8765](http://127.0.0.1:8765) adresini açın.
- **Gizlilik:** Tüm okumalar yalnızca yerel diskinizde yapılır; `accounts.json` ve `turns_history.jsonl` `.gitignore` ile korunur.

---

## License

MIT License — see [LICENSE](LICENSE).
