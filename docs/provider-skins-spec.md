# Token Monitor v3 — Per-Theme Provider Skins Specification

This document defines the **Provider Skin Architecture** for `themes/provider-tabs.js` and the **concrete visual + structural design specification** for all 20 themes (`01-swiss-editorial` through `20-apple-pro-studio`).

> **Core Principle (WebTasarım Law #2):** Recoloring a shared layout is a **FAIL**. Each theme's `Genel Bakış` (Overview) and `Codex` tabs — plus the provider tab bar, turn detail drawer, and sources modal — MUST follow **that theme's own spatial architecture, grid topology, typography, component geometry, meter craft, table grammar, density, and signature elements**, matching its original Antigravity tab.

---

## Part 1 — Architecture & Skin Contract

### 1.1 File Naming & Zero-404 Rule
For every theme `NN` (`01`..`20`), `themes/provider-tabs.js` automatically loads BOTH:
1. `themes/provider-skins/NN-<slug>.css` (via `<link id="tmProviderSkinCss" rel="stylesheet">`, appended to `<head>` AFTER `<style id="tmProviderBaseCss">`)
2. `themes/provider-skins/NN-<slug>.js` (via `<script id="tmProviderSkinJs" async>`)

**Mandatory Zero-404 Rule:** Every theme `01`..`20` MUST ship BOTH its `.css` and `.js` file (even if the `.js` only registers a meter/chrome/tabBar helper) so the browser console produces **0 network 404 errors**. `server.py` serves `/themes/provider-skins/*.css` (`text/css; charset=utf-8`) and `/themes/provider-skins/*.js` (`application/javascript; charset=utf-8`).

| ID | Slug | CSS File | JS File |
|---|---|---|---|
| `01` | `01-swiss-editorial` | `themes/provider-skins/01-swiss-editorial.css` | `themes/provider-skins/01-swiss-editorial.js` |
| `02` | `02-linear-graphite` | `themes/provider-skins/02-linear-graphite.css` | `themes/provider-skins/02-linear-graphite.js` |
| `03` | `03-bloomberg-terminal` | `themes/provider-skins/03-bloomberg-terminal.css` | `themes/provider-skins/03-bloomberg-terminal.js` |
| `04` | `04-teenage-engineering` | `themes/provider-skins/04-teenage-engineering.css` | `themes/provider-skins/04-teenage-engineering.js` |
| `05` | `05-nordic-daylight` | `themes/provider-skins/05-nordic-daylight.css` | `themes/provider-skins/05-nordic-daylight.js` |
| `06` | `06-brutalist-mono` | `themes/provider-skins/06-brutalist-mono.css` | `themes/provider-skins/06-brutalist-mono.js` |
| `07` | `07-macos-native` | `themes/provider-skins/07-macos-native.css` | `themes/provider-skins/07-macos-native.js` |
| `08` | `08-solarized-cockpit` | `themes/provider-skins/08-solarized-cockpit.css` | `themes/provider-skins/08-solarized-cockpit.js` |
| `09` | `09-classic` | `themes/provider-skins/09-classic.css` | `themes/provider-skins/09-classic.js` |
| `10` | `10-japanese-washi` | `themes/provider-skins/10-japanese-washi.css` | `themes/provider-skins/10-japanese-washi.js` |
| `11` | `11-nasa-apollo-fido` | `themes/provider-skins/11-nasa-apollo-fido.css` | `themes/provider-skins/11-nasa-apollo-fido.js` |
| `12` | `12-tufte-sparkline` | `themes/provider-skins/12-tufte-sparkline.css` | `themes/provider-skins/12-tufte-sparkline.js` |
| `13` | `13-bauhaus-atelier` | `themes/provider-skins/13-bauhaus-atelier.css` | `themes/provider-skins/13-bauhaus-atelier.js` |
| `14` | `14-eink-carta` | `themes/provider-skins/14-eink-carta.css` | `themes/provider-skins/14-eink-carta.js` |
| `15` | `15-scada-isometric` | `themes/provider-skins/15-scada-isometric.css` | `themes/provider-skins/15-scada-isometric.js` |
| `16` | `16-french-atelier-zine` | `themes/provider-skins/16-french-atelier-zine.css` | `themes/provider-skins/16-french-atelier-zine.js` |
| `17` | `17-amiga-workstation` | `themes/provider-skins/17-amiga-workstation.css` | `themes/provider-skins/17-amiga-workstation.js` |
| `18` | `18-apple-liquid-glass` | `themes/provider-skins/18-apple-liquid-glass.css` | `themes/provider-skins/18-apple-liquid-glass.js` |
| `19` | `19-apple-liquid-glass-dark` | `themes/provider-skins/19-apple-liquid-glass-dark.css` | `themes/provider-skins/19-apple-liquid-glass-dark.js` |
| `20` | `20-apple-pro-studio` | `themes/provider-skins/20-apple-pro-studio.css` | `themes/provider-skins/20-apple-pro-studio.js` |

### 1.2 Root Host Elements & Semantic Attributes
`provider-tabs.js` mounts 5 root hosts and tags BOTH `document.documentElement` AND every host with:
- `data-tm-theme="NN"` (`"01"`..`"20"`)
- `data-tm-slug="NN-<slug>"`
- `data-tm-active-tab="overview|antigravity|codex|claude"`

Each of the 5 hosts also receives:
- `data-tm-root="1"`
- `data-tm-host="bar|workspace|drawer|modal"`
- `data-tm-mode="dark|light"` (auto-updated if Theme 07 toggles `html[data-theme]`)
- `data-skin="ink|glass|plain"`

The 5 host IDs & placements:
1. `#tmProviderTabBar` (`<nav data-tm-host="bar" data-tm-region="tabbar">`) — inserted immediately after the theme's `<header>`.
2. `#tmProviderWorkspace` (`<div data-tm-host="workspace">`) — inserted immediately after `#tmProviderTabBar`. Contains optional `<div data-tm-region="notice">` + `<div class="tm-page" data-tm-region="page" data-tm-view="overview|codex|claude" data-has-cross="1|0" data-cols="N">`.
3. `#tmCodexDrawerHost` (`<div data-tm-host="drawer" data-mode="codex|antigravity|claude">`) — fixed overlay in `document.body`. `[data-tm-host="drawer"][data-mode="claude"]` shows Claude turns in an 11-column table (cache write, thinking, model and tools included), so keep its cell padding compact.
4. `#tmSourcesModal` (`<div data-tm-host="modal">`) — fixed overlay in `document.body`.
5. `#tmSwitchFix` (`<div data-tm-host="modal">`) — account switch correction dialog, same kind of overlay.

### 1.3 Complete `data-tm-region` & `data-tm-part` Inventory
Every block has stable `data-tm-region` hooks so skin CSS can rearrange regions freely with `grid-template-columns` and `grid-template-areas`:

**Overview Tab (`[data-tm-view="overview"]`):**
- `[data-tm-region="overview-providers"]` — Provider cards wrapper (`[data-tm-part="provider-grid"]`, `button[data-tm-part="provider-card"][data-tm-provider="antigravity|codex|claude"]`)
- `[data-tm-region="overview-active"]` — Currently running sessions (`[data-tm-part="active-list"]`, `button.tm-row[data-tm-part="active-row"]`)
- `[data-tm-region="overview-cross"]` — Cross-Provider Runs (`[data-tm-part="cross-list"]`, `.tm-cross-item[data-cross-run]`, `.tm-cross-track`, `.tm-chain`, `.tm-node[data-tm-depth]`) — present when `[data-has-cross="1"]`
  - The track holds up to three segments: `.tm-ag-segment`, `.tm-cdx-segment` and `.tm-cld-segment`. The same classes color the `.tm-breakdown i` legend, so each needs a distinct color or pattern.
  - Claude chain nodes are `.tm-node[data-open-claude]`
- `[data-tm-region="overview-recent"]` — Recent activity per provider (`[data-tm-part="recent-grid"]`, `[data-tm-part="recent-provider"][data-tm-provider]`, `button.tm-recent[data-tm-part="recent-item"]`)

**Codex Tab (`[data-tm-view="codex"]`):**
- `[data-tm-region="codex-accounts"]` — Codex accounts header + add form + grid (`[data-tm-part="accounts-grid"]`, `[data-tm-part="account-card"][data-account][data-tm-selected="true|false"][data-tm-index]`)
- `[data-tm-region="codex-sessions"]` — Codex sessions wrapper containing:
  - `[data-tm-region="codex-controls"]` — Section title, `[data-tm-part="filter-group"]` (`[data-filter="all"]`, `[data-filter="running"]`), `input.tm-search`
  - `[data-tm-region="codex-table"][data-sessions]` — `<table class="tm-list tm-sessions">` (`tr[data-open]`, `tr.tm-child`, `tr.tm-row-running`)

**Claude Tab (`[data-tm-view="claude"]`):**
- `[data-tm-region="claude-accounts"]` — Claude accounts header (with an aggregate `.tm-quota-warn` when needed) + add form + grid (`[data-tm-part="accounts-grid"]`, `[data-tm-part="account-card"][data-account][data-tm-provider="claude"][data-tm-below-threshold="true|false"][data-tm-selected][data-tm-index]`)
  - `.tm-claude-tools[data-tm-part="claude-tools"]` — warning badge, `[data-action="limits"]` and `[data-action="observe"]` buttons (`aria-expanded`), plus the open form
  - `form[data-edit="limits"][data-tm-part="limits-form"]` — `.tm-field` labels around `select[name="plan"]` and the `limit5h`, `limit7d`, `warnThresholdPct` number inputs
  - `form[data-edit="observe"][data-tm-part="observe-form"]` — `select[name="window"]`, `remainingPct`, `note`, and `.tm-obs-list` > `.tm-obs` with `[data-action="delete-obs"][data-obs-id]`
- `[data-tm-region="claude-sessions"]` — Claude sessions wrapper containing:
  - `[data-tm-region="claude-controls"]` — Section title, filter group and `input.tm-search`, with state separate from Codex
  - `[data-tm-region="claude-table"][data-sessions]` — `<table class="tm-list tm-sessions">` (`tr[data-open="<id>"][data-open-provider="claude"]`, `tr.tm-child`, `tr.tm-row-running`)
- `[data-tm-region="claude-status"]` — `.tm-claude` setup panel. This is the fallback shown alone while `h.claudeReady()` is false, so split layouts must let it span every track.

**Drawer (`[data-tm-host="drawer"]`):**
- `[data-tm-region="drawer"]` → `[data-tm-region="drawer-head"]`, `[data-tm-region="drawer-body"]` (`drawer-summary`, `drawer-context`, `drawer-stats`, `drawer-turns`)

**Sources Modal (`[data-tm-host="modal"]`):**
- `[data-tm-region="modal"]` → `[data-tm-region="modal-head"]`, `[data-tm-region="modal-body"]` (`.tm-source[data-tm-provider]`), `[data-tm-region="modal-foot"]`

**Account Switch Correction (`#tmSwitchFix`):**
- `form.tm-switch-fix[data-tm-region="switch-fix"][data-sf-state="empty|form|done"]` → `modal-head`, `.tm-sf-body[data-tm-region="modal-body"]`, `modal-foot`. Scope skin rules with `.tm-switch-fix` so the sources modal keeps its look.
- Body: optional `.tm-modal-error`, `.tm-sf-now`, `[data-sf-step="account|from|until"]`, `.tm-sf-effect`. Every theme arranges these in its own structure.
- `.tm-sf-account[aria-pressed]`, `.tm-sf-starts` > `.tm-sf-cols` + `.tm-sf-start[aria-pressed]` (`.tm-sf-time`, `.tm-sf-gap`, `.tm-sf-owner`, `.tm-sf-count`), `.tm-sf-total`, `.tm-sf-move`, `.tm-sf-note[data-tm-part="sf-active|sf-resets|sf-readings|sf-dropped"]`
- Native Antigravity cards show `.tm-native-switch` (time + button) on the active account.

**Meters & Quotas:**
- `.tm-quota[data-tm-part="quota"][data-tm-span="5h|7d"][data-tm-level="ok|warn|crit|none"]` (Claude quotas add `data-tm-below-threshold="true|false"`)
- `.tm-quota-warn[data-tm-part="quota-warn"]` — alert badge shown when remaining Claude quota is at or below the account's `warnThresholdPct` (default 15%)
- `.tm-quota-source[data-tm-part="quota-source"][data-tm-source="budget|calibrated|exact"]` — subtle origin label for a Claude percentage
- `.tm-meter[data-tm-part="meter"][data-tm-kind="quota|context"][data-tm-level="ok|warn|crit|none"][data-tm-pct="0..100"]` with CSS variable `--tm-pct: N%`

### 1.4 CSS Specificity & Cascade Rules
- Base structural CSS (`#tmProviderBaseCss`) uses ONLY `[data-tm-root]` and `[data-tm-host=...]` selectors (`(0,1,0)` / `(0,2,0)` — ZERO `#id` selectors!).
- Skin CSS files are loaded AFTER `#tmProviderBaseCss`, so scoping every rule under `[data-tm-theme="NN"]` (e.g., `[data-tm-theme="03"] .tm-panel`, `[data-tm-theme="03"][data-tm-host="bar"] .tm-tab`) cleanly overrides base rules with identical or higher specificity and minimal/no `!important`.
- **Use each theme's real CSS custom properties directly** (e.g., `var(--paper)`, `var(--ink)`, `var(--vermilion)`, `var(--crt-bg)`, `var(--glass-shell)`) — they are already defined on `:root` of the active theme HTML!
- **Mandatory Quality Gates for ALL 20 Skins:**
  - Zero external CDN fonts/icons/libraries (`file://` and offline compatible).
  - Zero Unicode emoji in headings/buttons/badges (use crisp geometric inline SVG or typographic labels).
  - `font-variant-numeric: tabular-nums` on all numeric figures, percentages, countdowns, and tables.
  - Zero horizontal overflow (`scrollWidth <= clientWidth`) at `1440x900`, `1280x800`, and `900x700` across both Overview and Codex tabs.
  - WCAG AA contrast (`>= 4.5:1` normal text, `>= 3:1` large text/UI controls).
  - Respect `@media (prefers-reduced-motion: reduce)` (and Theme 14 E-Ink ALWAYS has zero animation/transition).
  - Responsive collapse: multi-column desktop splits MUST collapse cleanly at `@container (max-width: 960px)` or `@container (max-width: 859px)` so `900x700` never squeezes tables or clips text!

### 1.5 JavaScript Skin Registry (`window.TMProviderSkins`)
Each `themes/provider-skins/NN-<slug>.js` registers its skin definition via:
```js
(() => {
  "use strict";
  if (!window.TMProviderSkins) return;
  window.TMProviderSkins.register("NN", {
    // All hooks are optional; omitted hooks fall back to provider-tabs.js defaults.
    tabBar(data, h) { /* return HTML string for #tmProviderTabBar */ },
    overviewLayout(data, h) { /* return HTML string for .tm-page[data-tm-view="overview"] */ },
    codexLayout(data, h) { /* return HTML string for .tm-page[data-tm-view="codex"] */ },
    claudeLayout(data, h) { /* return HTML string for .tm-page[data-tm-view="claude"] */ },
    renderMeter(value, opts, h) { /* opts: { kind, span, level, pct } -> HTML string */ },
    renderStatus(session, isRunning, h) { /* -> HTML string */ },
    renderProviderCard(key, count, account, h) { /* -> HTML string */ },
    renderAccountCard(account, index, count, meta, h) { /* meta: { selected, editing, saving, editorAction, provider: "codex" | "claude" } -> HTML string */ },
    renderCrossSection(runs, summary, h) { /* -> HTML string */ },
    onRender(ctx) { /* post-render DOM hook: { active, workspace, bar, themeId, slug, snapshot } */ }
  });
})();
```

**Helper Bag (`h`) Available in Every Hook:**
- Formatting & data: `esc`, `t(tr, en)`, `fmt`, `fmtCompact`, `pct`, `clamp`, `num`, `list`, `relative`, `updated`, `epoch`, `label`, `model`, `title`, `total`, `running`, `activeAccount`, `sessions`, `codexAccounts`, `countdown`, `sharePct`, `splitText`, `icon`, `dot`, `live`, `meterLevel`, `quotaInfo`, `accountLastSync`, `providerState`, `themeId`, `slug`, `lang`
- Default components: `meter`, `defaultMeter`, `status`, `defaultStatus`, `plan`, `context`, `quota`, `claudeInfo`, `empty`, `providerCard`, `defaultProviderCard`, `sessionButton`, `crossBadge`, `crossChain`, `crossItem`, `crossSection`, `defaultCrossSection`, `accountForm`, `accountCard`, `defaultAccountCard`, `accountSection`, `headers`, `tokenCell`, `sessionRow`, `sessionTable`
- Composable full sections: `overviewProvidersSection(counts)`, `overviewActiveSection(activeRows)`, `overviewCrossSection()`, `overviewRecentSection()`, `codexAccountsSection()`, `codexSessionsSection()`, `defaultOverview`, `defaultCodexView`, `defaultClaudeView`
- Claude sections: `claudeAccountsSection()`, `claudeSessionsSection()`, `claudeSessionTable()` (same as `sessionTable("claude")`)
- Claude components: `claudeReady()`, `claudeAccounts()`, `claudeCardBody(account)`, `claudeQuotaWarnBadge(accountOrClaude)`, `claudeAccountControls(account, meta)`, `claudeAccountCard(account, index, count)`, `defaultClaudeAccountCard(account, index, count)`, `limitsForm()`, `observeForm()`, `openClaudeDrawer(id)`
- Provider-aware signatures: `quota(account, "5h"|"7d", provider, showTokens)`, `quotaInfo(account, "5h"|"7d", provider)` and `defaultAccountCard(account, index, count, provider)` accept `"codex"` or `"claude"`. `quota` and `quotaInfo` also accept `"antigravity"`.
- Cross-runs: `crossLabel(runs)` returns `AG ↔ Codex`, `AG ↔ Claude` or `AG ↔ Codex ↔ Claude`. `splitText(ag, cdx, cld, sep)` formats a three-way share, while `splitText(ag, cdx, sep)` still works.

**`claudeLayout` Contract:** `data` is `{ snapshot, claude, accounts, activeAccount, sessions, visibleProviders, runningOnly, query, editor, saving, editError, lang, themeId, slug }`. Start with `if (!h.claudeReady()) return h.defaultClaudeView();`, then arrange the two Claude sections in the theme's own Codex-grade layout. A custom `renderAccountCard` must pass `meta.provider` to `h.quota`, include `h.claudeAccountControls(account, meta)` for Claude, and set `data-tm-provider="claude"` and `data-tm-below-threshold`.

**Mandatory Interaction Preservation Checklist (Never Break!):**
Whenever a skin writes custom markup in `tabBar`, `overviewLayout`, `codexLayout`, `claudeLayout`, `renderProviderCard`, `renderAccountCard`, or `renderCrossSection`, it MUST preserve these exact attributes so `provider-tabs.js` event delegation, DnD, search, countdowns, and tooltips continue working 100%:
- Tabs: `button.tm-tab[data-tab="<key>"][draggable="true"][data-drag="tab"]` + `aria-current="page"` on active tab.
- Provider card click: `[data-tab="<key>"]`.
- Codex account card: wrapper `[data-account="<id>"]`, drag handle `[draggable="true"][data-drag="account"]`, rename `[data-action="update"]`, switch `[data-action="switch"]`, delete `[data-action="delete"]`, confirm `[data-action="confirm"]`, cancel `[data-action="cancel"]`, add button `[data-action="add"]`, inline form `form[data-edit]` with `input[name="name"]`.
- Claude account card: the same hooks, plus `[data-action="limits"]`, `[data-action="observe"]`, `[data-action="delete-obs"][data-obs-id]`, `form[data-edit="limits"]` and `form[data-edit="observe"]` (all supplied by `h.claudeAccountControls`).
- Codex and Claude sessions search & filter: `input.tm-search[type="search"]`, `[data-filter="all"]`, `[data-filter="running"]`, table container `[data-sessions]` (required for live search refresh without losing input focus!).
- Session rows & drawers: `tr[data-open="<id>"]` (Codex), `tr[data-open="<id>"][data-open-provider="claude"]` or `[data-open-claude="<id>"]` (Claude), `[data-open-ag="<id>"]` (AG), `[data-expand="<id>"]` (subagents), `[data-jump-cross="<crossId>"]` (jump to cross run).
- Cross-runs: wrapper `[data-cross-run="<id>"]`, expand toggle `[data-expand-cross="<id>"]`, call-chain nodes `[data-open-ag]` / `[data-open]` / `[data-open-claude]`.
- Live 1s countdowns: `.tm-quota` wrapper containing `[data-tm-pct]` and `[data-tm-countdown="<epochSeconds>"]`.
- Tooltips: preserve `data-param="..."` attributes (or reuse `h.*` helpers which include them).

---

## Part 2 — Concrete Specifications for Themes 01–20

---

### Theme 01 — Swiss Editorial (`01-swiss-editorial`)
- **Reference HTML:** `themes/01-swiss-editorial.html` (header inside `.page`, `<header class="masthead">`)
- **Palette & Theme Vars:** `--paper: #F6F4EF`, `--paper-warm: #EFECE4`, `--sheet: #FFFFFF`, `--sheet-tint: #FAF9F5`, `--ink: #141413`, `--stone: #6B6860`, `--stone-muted: #928E84`, `--rule: #D8D4CA`, `--rule-soft: #E7E3DA`, `--vermilion: #C83E2B`, `--vermilion-tint: #F9ECEA`, `--forest: #1E6B4B`, `--forest-tint: #EAF3EE`, `--ochre: #9A5B13`.
- **Typography:**
  - Section & card headings: `var(--serif)` (`Georgia, "Iowan Old Style", "Times New Roman", serif`), `weight: 400`, `18px–22px`, `letter-spacing: -0.02em`.
  - Body / UI labels: `var(--sans)` (`"Helvetica Neue", Inter, ...`), `13.5px / 1.45`; micro kickers `10.5px`, `weight: 700`, `UPPERCASE`, `letter-spacing: 0.08em`, color `var(--stone)`.
  - Numbers & codes: `var(--mono)`, `tabular-nums`, oversized ledger figures `26px–28px`, `weight: 600`, `letter-spacing: -0.035em`.
- **Component Geometry:** Strict `border-radius: 0`, **zero box-shadows**, zero floating card chrome. Heavy `2px solid var(--ink)` top/bottom section rules and `1px solid var(--rule)` internal vertical dividers (accounting ledger grammar).
- **Tab Bar Style:** Flush editorial folio strip inside `.page` (`background: var(--paper)`, `border-bottom: 2px solid var(--ink)`), tabs separated by `1px solid var(--rule)`, uppercase mono index prefix (`01`..`04` in vermilion `var(--vermilion)`), active tab gets `background: var(--sheet)`, `border-bottom: 3px solid var(--ink)`, serif or crisp bold ink label.
- **Meter Style (`JS renderMeter`):** **20-segment physical tick ruler** (`.tm-swiss-ticks`, `grid-template-columns: repeat(20, 1fr)`, `gap: 2px`, `height: 8px`, lit segments `var(--forest)` ok / `var(--ochre)` warn / `var(--vermilion)` crit, unlit `var(--rule-soft)`).
- **Table Style:** Borderless white `.data-sheet` framed by `1px solid var(--rule)` with `2px solid var(--ink)` header rule, `10px` uppercase stone headers, `1px solid var(--rule-soft)` row rules, warm-paper `#EFECE4` indented child rows.
- **Spacing Density:** Editorial archival rhythm — `max-width: 1380px`, `padding: 18px 0 36px`, `gap: 26px`.
- **Signature Elements:** Roman numeral section prefixes (`I.`, `II.`, `III.` in serif vermilion), zero shadows, frameless ruled horizontal ledger strips, crisp `1px solid var(--forest)` `[AKTİF]` stamp badge.
- **Overview Tab Layout:**
  - Single-column archival editorial folio (`grid-template-columns: minmax(0, 1fr)`, `gap: 26px`).
  - Top `[data-tm-region="overview-providers"]`: **Zero-gap ruled horizontal ledger bar** (`display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0; background: var(--sheet); border-top: 2px solid var(--ink); border-bottom: 1px solid var(--ink); border-left: 1px solid var(--rule); border-right: 1px solid var(--rule)`), with `1px solid var(--rule)` vertical column dividers between providers and Roman index (`I.`, `II.`, `III.`) in vermilion.
  - Below: numbered editorial sections (`01 // Şu An Çalışanlar`, `02 // Cross Çalışmalar`, `03 // Son Etkinlik`) each topped by a `2px solid var(--ink)` rule and serif `18px` section heading. `overview-recent` renders as a flush 3-column ruled white sheet with internal `1px` dividers (`gap: 0`).
- **Codex Tab Layout:**
  - Two-section editorial monograph:
    1. `01 // Codex Hesapları`: Flush horizontal **ledger ticket strip** (`gap: 0`, `border: 1px solid var(--rule)`, tickets separated by `1px` box-shadow rules, active ticket gets `background: var(--sheet-tint)` + `inset 0 3px 0 var(--forest)` top ink bar, mono `H-01`..`H-N` ticket code, 20-tick rulers).
    2. `02 // Oturum Sicili`: Underline filter bar + full-width white `.data-sheet` ruled table (`border-top: 2px solid var(--ink)`).
- **JS Hooks (`01-swiss-editorial.js`):** `renderMeter` (20-tick physical ruler), `tabBar` (folio indexed tabs `01`..`04`), `renderAccountCard` (`H-01` ticket index + forest stamp), `overviewLayout` (Roman-numbered masthead section wrappers).
- **Drawer & Modal:** Crisp white `#FFFFFF` sheet with `2px solid var(--ink)` left edge / border, zero radius, zero shadow, serif headings.

---

### Theme 02 — Linear Graphite (`02-linear-graphite`)
- **Reference HTML:** `themes/02-linear-graphite.html` (header `<header class="cmd-bar">` inside `.app-shell`)
- **Palette & Theme Vars:** `--bg: #0D0D0E`, `--surface: #141416`, `--subtle: #1C1C1F`, `--subtle-hover: #222226`, `--border: #26262A`, `--border-soft: #1D1D21`, `--text: #EDEDEF`, `--text-sec: #8A8A93`, `--text-dim: #5D5D66`, `--accent: #E2E2E5`, `--green: #2EA043`, `--green-bg: #122117`, `--green-border: #214B2B`, `--amber: #C69026`, `--red: #E5534B`. **ZERO blue/navy tint, ZERO shadows, ZERO gradients.**
- **Typography:** `var(--sans)` (`Inter, -apple-system, ...`) at dense `12.5px / 1.4`, mono `var(--mono)` `10.5px–11px` for numbers, uppercase mono `10px` (`letter-spacing: 0.06em`) for rail headers & table headers.
- **Component Geometry:** Crisp `4px` outer radius (`3px` inner badges/buttons/keycaps), `1px solid #26262A` hairlines, zero `box-shadow`.
- **Tab Bar Style:** Slim `36px` engineering command sub-bar (`background: var(--surface)`, `border-bottom: 1px solid var(--border)`), compact tabs with `<kbd class="tm-kbd">1</kbd>`..`<kbd class="tm-kbd">4</kbd>` keycap hints, active tab uses `#EDEDEF` text + `1px` crisp bottom underline & subtle `#1C1C1F` surface.
- **Meter Style:** Razor-thin `4px` flat track (`border-radius: 2px`, `background: var(--border)`), semantic fill (`var(--green)` ok, `var(--amber)` warn, `var(--red)` crit).
- **Table Style:** Full-height dense telemetry grid (`padding: 7px 10px`), `1px solid var(--border-soft)` horizontal rows, sticky `#141416` header, subtle `#1C1C1F` row hover, zero outer card padding waste.
- **Spacing Density:** Ultra-tight engineering density (`padding: 0` on split workspace, `10px–12px` internal rail padding).
- **Signature Elements:** Pure neutral graphite `#0D0D0E`, visible `<kbd>` shortcut keycaps (`[1]`–`[4]`, `[/]`), 2-column fixed left rail (`316px`) + right full-height workspace.
- **Overview Tab Layout:**
  - **2-Column Split Workspace** (`padding: 0; max-width: none; gap: 0; grid-template-columns: 316px minmax(0, 1fr); min-height: calc(100vh - 76px)`):
    - **Left Rail (`316px`, `background: var(--surface)`, `border-right: 1px solid var(--border)`):** `[data-tm-region="overview-providers"]` stacked vertically (`grid-template-columns: 1fr`) as compact `.acc-mod` provider telemetry modules!
    - **Right Main Pane (`background: var(--bg)`):** Stacked `[data-tm-region="overview-active"]` (top full-bleed dense list) → `[data-tm-region="overview-cross"]` (middle) → `[data-tm-region="overview-recent"]` (bottom 3-column compact strip separated by `1px solid var(--border)`).
    - Collapses to 1 column at `@container (max-width: 900px)`.
- **Codex Tab Layout:**
  - **Exact Linear 2-Column Split** matching its Antigravity tab (`padding: 0; max-width: none; gap: 0; grid-template-columns: 316px minmax(0, 1fr); grid-template-areas: "accounts sessions"`):
    - **Left Rail (`316px`):** `[data-tm-region="codex-accounts"]` with `1px` bottom-bordered `rail-header` + single-column vertical stack of compact `.acc-mod` account cards (`background: var(--bg); border: 1px solid var(--border); border-radius: 4px; padding: 9px 10px`).
    - **Right Main Pane:** `[data-tm-region="codex-sessions"]` — top segmented filter bar + `[/]` keycap search input + edge-to-edge dense telemetry table.
- **JS Hooks (`02-linear-graphite.js`):** `tabBar` (with `<kbd>` shortcut badges `1`–`4`), `renderMeter` (crisp 4px semantic bar with inline mono telemetry style), `onRender` (syncs `[/]` keycap indicator on `.tm-search`).
- **Drawer & Modal:** Flat `#141416` inspector panel (`border-left: 1px solid #26262A`), zero drop-shadow blur soup, crisp `4px` inner wells.

---

### Theme 03 — Bloomberg Telemetry Terminal (`03-bloomberg-terminal`)
- **Reference HTML:** `themes/03-bloomberg-terminal.html` (header `<header class="sys-ticker-bar">` inside `.terminal-shell`)
- **Palette & Theme Vars:** `--bg-void: #050505`, `--bg-panel: #0C0D0C`, `--bg-head: #111311`, `--bg-row-alt: #090A09`, `--bg-hover: #161916`, `--border: #222522`, `--border-strong: #373C37`, `--amber: #FF9F1C`, `--green: #33D17A`, `--data: #D8DEE9`, `--cyan-data: #9EC5D6`, `--muted: #7D867D`, `--red: #F04A4A`.
- **Typography:** **100% Monospace (`var(--mono)`)** across EVERY element! `12px / 1.35`, `tabular-nums`, UPPERCASE headers/buttons/labels (`letter-spacing: 0.04em–0.06em`), amber `#FF9F1C` labels, crisp `#D8DEE9` data, `#33D17A` green live indicators.
- **Component Geometry:** **Strict `0px` radius everywhere**, `1px solid #222522` matrix cell dividers (`gap: 1px; background: var(--border)`), zero shadows.
- **Tab Bar Style (`JS tabBar`):** **Bloomberg Function-Key Bar** (`background: #0C0D0C; border-bottom: 1px solid #373C37; gap: 1px`): each tab styled as `[F1] OVERVIEW`, `[F2] ANTIGRAVITY`, `[F3] CODEX`, `[F4] CLAUDE` with square LED indicator; active key has solid inverted amber (`background: #FF9F1C; color: #050505; font-weight: 700`).
- **Meter Style (`JS renderMeter`):** **ASCII Block Segment Meter** (`[████████░░░░]` rendered in crisp mono spans — filled `█` in `#33D17A` / `#FF9F1C` / `#F04A4A`, unfilled `░` in `#4C534C`).
- **Table Style:** Ultra-dense `5px 7px` padded terminal grid (`table.tm-sessions`), alternating `#050505` / `#090A09` rows, amber `#FF9F1C` uppercase `#111311` header with `1px` vertical column dividers, green highlight on running rows.
- **Spacing Density:** Maximum terminal density (`padding: 0; max-width: none; gap: 1px; background: var(--border)`).
- **Signature Elements:** `F1`–`F4` amber function-key tabs, ASCII `[████░░░░]` meters, `CMD >` search prompt prefix, `1px` zero-gap cell matrix, square `6×6px` LEDs (never circular dots!).
- **Overview Tab Layout:**
  - Full-bleed `1px` cell matrix (`padding: 0; max-width: none; gap: 1px; background: var(--border)`):
    - Top row (full width): `[data-tm-region="overview-providers"]` — 3-pane zero-gap ticker matrix (`gap: 1px`, `#050505` cells, amber kickers, ASCII meters).
    - Lower 2-column split (`grid-template-columns: minmax(0, 1.5fr) minmax(300px, 0.85fr)`):
      - Left column: `[data-tm-region="overview-active"]` stacked directly above `[data-tm-region="overview-cross"]`.
      - Right column: `[data-tm-region="overview-recent"]` as a vertical live wire-feed ticker (`grid-template-columns: 1fr`, compact 1-line timestamps + models).
- **Codex Tab Layout:**
  - Full-bleed `1px` matrix:
    - Top `[data-tm-region="codex-accounts"]`: Section command strip (`#111311`) + horizontal `gap: 1px` slot matrix (`acc-slot` cells, active slot has `#10130E` bg + `inset 3px 0 0 #FF9F1C` left amber bar, ASCII quota lines).
    - Bottom `[data-tm-region="codex-sessions"]`: Terminal filter bar with `SEARCH >` amber prefix box + dense `5px`-padded zebra terminal grid.
- **JS Hooks (`03-bloomberg-terminal.js`):** `tabBar` (`[F1]`–`[F4]` function keys), `renderMeter` (ASCII `[████████░░░░]` block string), `renderStatus` (square `6×6px` phosphor green `■ RUN` / dim `□ IDLE`), `overviewLayout` (2-column matrix split).
- **Drawer & Modal:** Docked-feel sharp `#0C0D0C` terminal inspector (`border-left: 2px solid #FF9F1C`, `0px` corners, amber section headers).

---

### Theme 04 — Industrial Hardware / Dieter Rams & Teenage Engineering (`04-teenage-engineering`)
- **Reference HTML:** `themes/04-teenage-engineering.html` (header `<header class="unit-header">` inside `<main class="chassis">` with machined corner screws)
- **Palette & Theme Vars:** `--bench: #D4D1C9`, `--chassis: #E4E2DD`, `--bay: #D8D5CE`, `--module: #F7F6F2`, `--lcd: #EAE8E0`, `--lcd-off: #D3D0C7`, `--ink: #181818`, `--ink-sec: #57544E`, `--ink-muted: #7C7870`, `--rule: #B8B4AA`, `--orange: #FF4F00`, `--forest: #2D6A4F`, `--ochre: #B56A00`, `--crimson: #C62828`.
- **Typography:** `var(--sans)` (`Helvetica Neue, Segoe UI`), `13px`, paired with `var(--mono)` `10px–11px` uppercase hardware module codes (`MOD-01 // ...`, `CH-01`, `letter-spacing: 0.06em–0.08em`), bold `22px–24px` mono readouts.
- **Component Geometry:** `border-radius: 2px`, `1px solid #181818` technical outlines, **tactile mechanical drop shadow `box-shadow: 0 2px 0 #181818`** on buttons/cartridges/cards (presses down `translateY(1px); box-shadow: 0 1px 0 #181818` on `:active`). Recessed module bays (`background: #D8D5CE; border: 1px solid #181818; padding: 10px`).
- **Tab Bar Style:** Hardware deck selector bar (`background: var(--bay); border: 1px solid var(--ink); border-radius: 2px; padding: 6px; gap: 6px; margin-top: 2px`), each tab is a tactile mechanical keycap (`box-shadow: 0 2px 0 #181818`), active keycap switches to International Signal Orange (`background: #FF4F00; color: #FFFFFF`).
- **Meter Style (`JS renderMeter`):** **20-segment recessed LCD bar** (`.tm-te-lcd`, `grid-template-columns: repeat(20, 1fr)`, `gap: 2px`, `height: 11px`, `padding: 2px`, `background: var(--lcd)`, `border: 1px solid var(--ink)`, lit blocks `#181818` / `#2D6A4F` / `#FF4F00` / `#C62828`, unlit `#D3D0C7`).
- **Table Style:** Physical ledger cassette (`background: var(--module); border: 1px solid var(--ink); box-shadow: 0 2px 0 var(--ink)`), `#EAE8E0` LCD header with `1.5px solid #181818` bottom rule & vertical cell dividers, `#EDF3EE` tint on running rows.
- **Spacing Density:** Modular hardware bay rhythm (`padding: 12px 0 6px`, `gap: 14px`, zero outer margin since it sits inside `.chassis`).
- **Signature Elements:** Machined corner screw circles with diagonal slots, `MOD-01`..`MOD-04` stamped mono bay labels, International Orange `#FF4F00` keycaps, physical `0 2px 0 #181818` pressable keys, circular `7px` bordered LEDs, 20-seg recessed LCD meters.
- **Overview Tab Layout:**
  - Recessed hardware bays stacked inside `.chassis`:
    - `MOD-01 // PROVIDERS`: Recessed `#D8D5CE` bay housing 3 `#F7F6F2` readout cartridges (`0 2px 0 #181818`), 20-seg LCD meters, corner screw marks.
    - `MOD-02 // LIVE BUS`: Recessed bay with full-width LCD session readout sheet.
    - Lower 2-column hardware bay deck (`grid-template-columns: minmax(0, 1.3fr) minmax(0, 0.9fr); gap: 14px`): left `MOD-03 // CROSS LINK` bay, right `MOD-04 // TAPE LOG` (recent activity stacked vertically).
- **Codex Tab Layout:**
  - Two recessed hardware bays:
    - `MOD-01 // CARTRIDGE BANK`: Recessed `#D8D5CE` bay containing 4-up `#F7F6F2` plug-in account cartridges (`box-shadow: 0 2px 0 #181818`, dark `#181818` `[AKTİF]` metal plate on selected cartridge, 20-seg LCD meters, orange `+ ADD` keycap).
    - `MOD-02 // TELEMETRY TAPE`: Mechanical keycap filter cluster + LCD recessed search box + `.hw-table` ledger cassette.
- **JS Hooks (`04-teenage-engineering.js`):** `renderMeter` (20-segment recessed LCD), `overviewLayout` & `codexLayout` (wrap each region in `.tm-te-bay` with machined `MOD-0X` stamped header + corner screw indicators), `renderStatus` (bordered `7px` green/off hardware LED + mono tag).
- **Drawer & Modal:** Physical cassette slide-over (`background: var(--chassis); border-left: 2px solid var(--ink)`), recessed `#D8D5CE` inner wells, tactile `key-btn` close/save keys.

---

### Theme 05 — Nordic Daylight (`05-nordic-daylight`)
- **Reference HTML:** `themes/05-nordic-daylight.html` (header `<header class="topbar">` direct child of `body`)
- **Palette & Theme Vars:** `--canvas: #FAFAFA`, `--surface: #FFFFFF`, `--subtle: #F3F4F6`, `--subtle-2: #F9FAFB`, `--hover: #F5F7FA`, `--border: #E5E7EB`, `--border-strong: #D1D5DB`, `--ink: #111827`, `--ink-2: #374151`, `--ink-3: #4B5563`, `--ink-4: #6B7280`, `--accent: #1D4ED8`, `--accent-soft: #EFF6FF`, `--accent-border: #BFDBFE`, `--ok: #059669`, `--ok-soft: #ECFDF5`, `--warn: #B45309`, `--crit: #B91C1C`.
- **Typography:** Clean humanist system Sans (`13.5px / 1.45`), semi-bold `600` headings (`15px–20px`, `letter-spacing: -0.02em`), mono `tabular-nums` strictly for numeric counts/percentages/tokens. Sentence case everywhere (minimal uppercase).
- **Component Geometry:** Refined `8px` sheet containers, `6px` inputs/buttons, `5px` segmented items, `1px solid #E5E7EB` crisp light borders, very soft ambient shadow `0 1px 2px rgba(0,0,0,0.03)` only on active controls. **No pill soup!**
- **Tab Bar Style:** Centered `max-width: 1440px` clean white sub-header (`background: #FFFFFF; border-bottom: 1px solid #E5E7EB`) hosting **underline tabs** (`border-bottom: 2px solid transparent`, active `color: #1D4ED8; border-bottom-color: #1D4ED8`) with compact `4px`-radius count tags (`background: #EFF6FF; color: #1D4ED8`).
- **Meter Style:** Smooth `5px` rounded track (`background: #F3F4F6; border-radius: 3px`) with calm cobalt `#1D4ED8` / emerald `#059669` / amber `#B45309` / crimson `#B91C1C` fill.
- **Table Style:** Crisp white `.sheet` (`border: 1px solid #E5E7EB; border-radius: 8px`), `#F9FAFB` header (`11.5px`, `weight: 600`, `#4B5563`), breathing `11px 12px` cell padding, `#F5F7FA` gentle hover.
- **Spacing Density:** Airy Scandinavian breathing room (`max-width: 1380px`, `padding: 24px`, `gap: 22px`).
- **Signature Elements:** Unified 1-piece horizontal white KPI/provider ledger bar (internal `1px` dividers instead of floating card clutter), underline filter tabs, calm active-account summary ribbon on Codex, crisp cobalt `#1D4ED8` + emerald `#059669` live dot.
- **Overview Tab Layout:**
  - Centered airy canvas (`max-width: 1380px`, `gap: 22px`):
    - Top `[data-tm-region="overview-providers"]`: **Unified single white ledger bar** (`background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 8px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0` with `1px solid #E5E7EB` vertical cell separators — zero separate floating boxes!).
    - Middle `[data-tm-region="overview-active"]`: Full-width clean white `.sheet`.
    - Bottom 2-column asymmetric split (`grid-template-columns: minmax(0, 1.38fr) minmax(0, 1fr); gap: 20px`): `[data-tm-region="overview-cross"]` left + `[data-tm-region="overview-recent"]` right (vertical stack of compact white provider sheets).
- **Codex Tab Layout:**
  - Centered airy layout (`max-width: 1380px`):
    - **Active Codex Summary Ribbon (`JS codexLayout`)**: Slim 1-row white bar (`border: 1px solid #E5E7EB; border-radius: 8px; padding: 10px 16px`) showing active account name, plan, and inline 5h/7d mini meters (matching Nordic Antigravity's `.active-account-ribbon`)!
    - `[data-tm-region="codex-accounts"]`: Clean 3-column airy white account cards (`border-radius: 8px`, soft `#EFF6FF` accent border on selected).
    - `[data-tm-region="codex-sessions"]`: **Underline filter tabs** (`Tümü` / `Çalışanlar` with `border-bottom: 2px solid #1D4ED8`, NOT pills!) + clean search box + white `.sheet` table.
- **JS Hooks (`05-nordic-daylight.js`):** `codexLayout` (adds the signature Nordic single-row `.tm-nordic-ribbon` active-account summary strip above accounts & sessions), `overviewLayout` (asymmetric lower cross+recent split).
- **Drawer & Modal:** Pure white `#FFFFFF` with `1px solid #E5E7EB`, soft `0 16px 40px rgba(17,24,39,0.12)` sheet shadow, `#1D4ED8` primary save action.

---

### Theme 06 — Brutalist Technical Catalog (`06-brutalist-mono`)
- **Reference HTML:** `themes/06-brutalist-mono.html` (header `<header class="title-block">` inside `.blueprint-frame`)
- **Palette & Theme Vars:** `--paper: #F2EFE9`, `--paper-2: #E6E1D6`, `--sheet: #FAF8F4`, `--ink: #0A0A0A`, `--ink-2: #363430`, `--ink-3: #66625A`, `--yellow: #FFE600`, `--red: #E63926`. **ZERO alpha transparency soup, ZERO rounded corners!**
- **Typography:** Heavy brutalist Sans (`Helvetica Neue, Arial`) + bold Mono (`weight: 700–900`), ALL-CAPS section stamps (`BÖLÜM 01`, `letter-spacing: 0.08em`), oversized `30px–32px` `weight: 900` mono figures (`letter-spacing: -0.04em`).
- **Component Geometry:** Strict `0px` corners, **`2px solid #0A0A0A` shared edge-to-edge architectural blueprint borders** (`gap: 0`), **hard offset shadow `3px 3px 0 #0A0A0A`** ONLY on interactive buttons & drawers (shifts `translate(-1px,-1px); box-shadow: 4px 4px 0 #0A0A0A` + `#FFE600` fill on hover).
- **Tab Bar Style:** Edge-to-edge architectural tab strip (`border-bottom: 2px solid #0A0A0A; background: #E6E1D6; padding: 0; gap: 0`), tabs separated by `1.5px solid #0A0A0A` vertical rules, bold uppercase mono (`01 // GENEL BAKIŞ`…), active tab fills solid opaque `#FFE600` (acid yellow) with `#0A0A0A` ink!
- **Meter Style:** **`12px` tall `45°` diagonal hatched stripe bar** (`border: 1.5px solid #0A0A0A; background: #FAF8F4`; fill uses `repeating-linear-gradient(-45deg, #0A0A0A 0 5px, #F2EFE9 5px 9px)` ok, yellow hatch `#FFE600` warn, red hatch `#E63926` crit, `border-right: 1.5px solid #0A0A0A`).
- **Table Style:** Full-bleed blueprint table (`table.tm-sessions`), `#E6E1D6` header (`border-bottom: 2px solid #0A0A0A`, `1px` vertical column borders, `weight: 800` uppercase mono), `1.5px solid #0A0A0A` rows, opaque `#FFE600` hover highlight.
- **Spacing Density:** Edge-to-edge architectural plate (`padding: 0; max-width: none; gap: 0` — zero outer whitespace margins inside `.blueprint-frame`).
- **Signature Elements:** Solid black inverted `BÖLÜM 01`..`04` section banner bars (`background: #0A0A0A; color: #F2EFE9`), opaque `#FFE600` hot-active cells, `3px 3px 0 #0A0A0A` hard-shadow buttons, `45°` hatched stripe bars.
- **Overview Tab Layout:**
  - Full-bleed zero-gap blueprint plate (`padding: 0; gap: 0`):
    - Inverted black bar `BÖLÜM 01 // SAĞLAYICI MATRİSİ` → 3-column flush `providers` grid (`gap: 0`, `border-bottom: 2px solid #0A0A0A`, `1.5px solid #0A0A0A` vertical dividers, running provider card gets solid `#FFE600` highlight header!).
    - Middle 2-column shared-border blueprint split (`grid-template-columns: minmax(0, 1.35fr) minmax(0, 0.9fr); border-bottom: 2px solid #0A0A0A`): Left `BÖLÜM 02 // ŞU AN ÇALIŞANLAR` + Right `BÖLÜM 03 // SON ETKİNLİK` (`border-left: 2px solid #0A0A0A`, vertical stack).
    - Bottom full-width `BÖLÜM 04 // CROSS ÇALIŞMALAR`.
- **Codex Tab Layout:**
  - Full-bleed zero-gap blueprint plate:
    - `BÖLÜM 01 // CODEX HESAPLARI`: Flush `1.5px solid #0A0A0A` account specification cells, each with a top uppercase mono banner (`background: #E6E1D6`; active cell banner fills opaque `#FFE600`), diagonal hatched stripe meters, hard-shadow `+ HESAP EKLE` button.
    - `BÖLÜM 02 // OTURUM PAFTASI`: Shared-border command strip + full-bleed `.bp-table` grid.
- **JS Hooks (`06-brutalist-mono.js`):** `overviewLayout` & `codexLayout` (inject solid black `BÖLÜM 0X` architectural section bars + shared-border split layout), `tabBar` (uppercase catalog tabs with `01/`..`04/` code stamps).
- **Drawer & Modal:** Crisp `#FAF8F4` architectural spec sheet with `2px solid #0A0A0A` border and hard `-6px 0 0 #0A0A0A` / `6px 6px 0 #0A0A0A` offset shadow.

---

### Theme 07 — Desktop System Monitor / macOS Native (`07-macos-native`)
- **Reference HTML:** `themes/07-macos-native.html` (header `<header class="title-toolbar">` inside `100vh` locked `.app-window`; supports BOTH `html[data-theme="dark"]` AND `html[data-theme="light"]`!)
- **Palette & Theme Vars (Auto-Tracks Dark & Light!):** MUST use the theme's own semantic CSS vars directly: `var(--win-bg)`, `var(--toolbar-bg)`, `var(--toolbar-border)`, `var(--sidebar-bg)`, `var(--panel-bg)`, `var(--inspector-bg)`, `var(--surface-elev)`, `var(--surface-input)`, `var(--row-even)`, `var(--row-odd)`, `var(--row-hover)`, `var(--row-selected)`, `var(--row-selected-text)`, `var(--border)`, `var(--border-soft)`, `var(--text)`, `var(--text-sec)`, `var(--text-muted)`, `var(--accent)` (`#0A84FF` dark / `#0066CC` light), `var(--green)`, `var(--amber)`, `var(--red)`, `var(--bar-track)`, `var(--seg-bg)`, `var(--seg-active)`, `var(--btn-bg)`, `var(--btn-border)`.
- **Typography:** `-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, sans-serif` (`12.5px / 1.38`), `SF Mono` / `ui-monospace` `tabular-nums` for metrics. Subtle uppercase `10.5px` `weight: 600` sidebar section headers.
- **Component Geometry:** Native macOS desktop radii (`6px` cards/sidebar items, `5px` buttons/segmented control/inputs, `4px` inner segments & tags, `2px` progress track), crisp `1px solid var(--border)` hairline separators.
- **Tab Bar Style:** Native `34px` macOS toolbar strip (`background: var(--toolbar-bg); border-bottom: 1px solid var(--toolbar-border); justify-content: center; padding: 4px 12px`) containing a **centered macOS segmented control** (`background: var(--seg-bg); border: 1px solid var(--border); border-radius: 6px; padding: 2px`), active tab pops with `background: var(--seg-active); color: var(--text); border-radius: 4px; box-shadow: 0 1px 1px rgba(0,0,0,0.16)`.
- **Meter Style:** Native `5px` macOS bar (`background: var(--bar-track); border-radius: 2px`) with system semantic colors (`var(--green)`, `var(--amber)`, `var(--red)` or `var(--accent)`).
- **Table Style:** Native macOS Activity Monitor **zebra-striped process table** (`tr:nth-child(odd) { background: var(--row-even) }`, `tr:nth-child(even) { background: var(--row-odd) }`, `height: 36px`, sticky `26px` `var(--toolbar-bg)` header with `1px` vertical column hairlines, `var(--row-selected)` system-blue focus/hover).
- **Spacing Density:** Locked **`100vh` 2-pane desktop application** (`#tmProviderWorkspace` fills remaining flex height inside `.app-window`, `overflow: hidden` on desktop, each pane scrolls independently!).
- **Signature Elements:** Full dark/light mode parity via theme CSS variables, centered native segmented tab bar, `262px–280px` left Source List sidebar (`var(--sidebar-bg)`), zebra process table, docked inspector feel.
- **Overview Tab Layout:**
  - **`100vh` Locked 2-Pane macOS Window** (`padding: 0; max-width: none; height: 100%; gap: 0; grid-template-columns: 280px minmax(0, 1fr); overflow: hidden`):
    - **Left Source Sidebar (`280px`, `background: var(--sidebar-bg)`, `border-right: 1px solid var(--border)`, internal `overflow-y: auto`):** `[data-tm-region="overview-providers"]` stacked vertically as compact macOS source cards (`padding: 9px 10px; border-radius: 6px`) + summary status footer.
    - **Right Main Split Pane (`display: grid; grid-template-rows: minmax(0, 1fr) auto; overflow-y: auto; background: var(--panel-bg)`):** Top `[data-tm-region="overview-active"]` (zebra process list) → middle `[data-tm-region="overview-cross"]` → bottom docked `[data-tm-region="overview-recent"]` inspector strip (`background: var(--inspector-bg); border-top: 1px solid var(--toolbar-border)`).
- **Codex Tab Layout:**
  - **`100vh` Locked 2-Pane Activity Monitor** (`padding: 0; max-width: none; height: 100%; gap: 0; grid-template-columns: 272px minmax(0, 1fr); grid-template-areas: "accounts sessions"; overflow: hidden`):
    - **Left Account Sidebar (`272px`, `background: var(--sidebar-bg)`, `border-right: 1px solid var(--border)`, `overflow-y: auto`):** `[data-tm-region="codex-accounts"]` with compact macOS `sb-acc-item` cards (`padding: 8px 9px`, compact `36px 1fr 34px` inline bars).
    - **Right Process Pane (`background: var(--panel-bg)`, `display: flex; flex-direction: column; overflow: hidden`):** Top `sub-toolbar` (`background: var(--toolbar-bg)`, native segmented filter + `26px` search field) + scrollable zebra `sessions` process table.
- **JS Hooks (`07-macos-native.js`):** `tabBar` (wraps tabs inside a native `.tm-macos-seg` segmented control), `overviewLayout` (structures left source-list sidebar + right docked inspector stack).
- **Drawer & Modal:** Native macOS sheet (`background: var(--inspector-bg); border-left: 1px solid var(--toolbar-border)`), `28px` toolbar title strip, crisp native `os-btn` buttons.

---

### Theme 08 — Warm Obsidian & Copper Cockpit (`08-solarized-cockpit`)
- **Reference HTML:** `themes/08-solarized-cockpit.html` (header `<header class="top-ribbon">` inside `.shell` `max-width: 1420px`)
- **Palette & Theme Vars:** `--stone-bg: #161412`, `--espresso: #1F1C19`, `--walnut: #27231F`, `--walnut-hover: #2E2924`, `--input-bg: #141210`, `--border: #302B26`, `--border-soft: #26221E`, `--border-strong: #423B34`, `--parchment: #EDE6DC`, `--sand: #9E9386`, `--clay: #6F665C`, `--copper: #D97742`, `--copper-tint: #2D1F17`, `--copper-border: #6B3D24`, `--sage: #6B9E78`, `--sage-tint: #1C2820`, `--sage-border: #35543D`, `--ochre: #D4A048`, `--brick: #C95648`. **Zero cold blue/cyan!**
- **Typography:** Warm Sans (`13.5px / 1.48`) + **Georgia Serif (`var(--serif)`)** for section titles & featured account headings (`16px–19px`, `weight: 600`) + `var(--mono)` `tabular-nums` for all telemetry readouts.
- **Component Geometry:** Warm instrument radii (`6px` main decks/ribbons, `4px` gauges/buttons/pills, `3px` tags, `2px` bar tracks), `1px solid #302B26` warm walnut borders, zero glowing neon shadows.
- **Tab Bar Style:** Warm espresso instrument bar inside `.shell` (`background: var(--espresso); border: 1px solid var(--border); border-radius: 6px; margin-bottom: 16px; padding: 4px 10px`), warm sand labels, active tab highlighted in burnt copper (`color: #D97742; background: #2D1F17; border: 1px solid #6B3D24; border-radius: 4px`).
- **Meter Style:** `7px` precision linear cockpit bar in a `#27231F` walnut track (`border-radius: 2px`), filled with sage green `#6B9E78` (ok), ochre `#D4A048` (warn), or brick `#C95648` (crit); copper `#D97742` accent for context/active gauges.
- **Table Style:** Breathing espresso ledger (`background: var(--espresso); border: 1px solid var(--border); border-radius: 6px`), `#1A1715` uppercase sand header (`10.5px`, `letter-spacing: 0.07em`), generous `12px 13px` row padding, `#26221E` soft dividers.
- **Spacing Density:** Calm Leica/cockpit breathing room (`max-width: 1420px`, `padding: 0 0 40px`, `gap: 18px`).
- **Signature Elements:** Warm stone/espresso palette, burnt copper `#D97742` & sage `#6B9E78`, serif titles, **Horizontal Accordion Account Deck** (compact quick-switch account pills across top + expanded active-account cockpit bay below!).
- **Overview Tab Layout:**
  - Inside `.shell` (`padding: 0; gap: 18px`):
    - Top `[data-tm-region="overview-providers"]`: **Unified single horizontal instrument ribbon** (`background: var(--espresso); border: 1px solid var(--border); border-radius: 6px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0`, separated by `1px solid var(--border)`).
    - Lower 2-column editorial cockpit split (`grid-template-columns: minmax(0, 1.55fr) minmax(290px, 0.85fr); gap: 18px`):
      - Left: `[data-tm-region="overview-active"]` stacked above `[data-tm-region="overview-cross"]` (copper AG segment + sage CDX segment!).
      - Right: `[data-tm-region="overview-recent"]` warm espresso log column (`grid-template-columns: 1fr`).
- **Codex Tab Layout:**
  - Signature **Horizontal Accordion Account Deck (`JS codexLayout`)**:
    - Top `.tm-cockpit-deck` (`background: var(--espresso); border: 1px solid var(--border); border-radius: 6px`):
      1. Header bar (`Codex Hesapları` serif title + copper `+ Hesap Ekle` button).
      2. **Quick-switch horizontal pill strip** (`background: var(--stone-bg); border-bottom: 1px solid var(--border-soft); padding: 10px 14px`) showing ALL Codex accounts as compact single-row clickable pills (`name · 5h% · 7d%`, sage left-bar on active, click `[data-action="switch"]` to focus/activate!).
      3. **Featured Cockpit Bay** (`grid-template-columns: 260px minmax(0, 1fr)`): Expanded full card for the currently active/editing Codex account (with rename, delete, DnD grip, large 5h & 7d walnut gauge cards, last sync) — while still keeping all account `[data-account]` cards accessible & draggable!
    - Below: `[data-tm-region="codex-sessions"]` editorial filter bar + espresso ledger table.
- **JS Hooks (`08-solarized-cockpit.js`):** `codexLayout` (signature quick-switch horizontal accordion strip + expanded featured account bay), `overviewLayout` (unified top ribbon + 1.55fr/0.85fr split).
- **Drawer & Modal:** Warm `#1F1C19` espresso sheet (`border-left: 1px solid #423B34`), Georgia serif heading, copper primary buttons.

---

### Theme 09 — Classic Dark (`09-classic`)
- **Reference HTML:** `themes/09-classic.html` (header `<header>` inside `.container`)
- **Palette & Theme Vars:** `--bg: #0B0F17`, `--bg-elev: #111827`, `--bg-card: #151E2E`, `--bg-hover: #1B263B`, `--border: #233047`, `--border-soft: #1B2538`, `--text: #E5EDF8`, `--text-dim: #8EA0BC`, `--text-muted: #5D708F`, `--emerald: #10B981`, `--emerald-bg: rgba(16,185,129,0.14)`, `--amber: #F59E0B`, `--cyan: #38BDF8`, `--rose: #FB7185`. *(Note: Classic preserves the user's original v1/v2 theme aesthetic faithfully!)*
- **Typography:** `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif` (`14px / 1.45`), bold `700` headings, `24px–26px` bold mono KPI figures (`letter-spacing: -0.03em`).
- **Component Geometry:** Generous rounded cards (`12px` outer panel cards, `10px` inner account cards, `8px` buttons, `999px` pill status badges & filter pills), `1px solid #1B2538` borders, pulsing emerald live dot (`box-shadow` pulse ring).
- **Tab Bar Style:** Rounded pill-tab bar inside `.container` (`background: var(--bg-elev); border: 1px solid var(--border); border-radius: 12px; padding: 5px; margin-bottom: 18px; gap: 6px`), active tab gets emerald-tinted pill (`background: rgba(16,185,129,0.16); color: #34D399; border: 1px solid rgba(16,185,129,0.4); border-radius: 8px`).
- **Meter Style:** Rounded `7px` dark track (`#0B0F17`, `border-radius: 999px`) with smooth `#10B981` emerald / `#F59E0B` amber / `#FB7185` rose fill (and `#38BDF8` cyan for context).
- **Table Style:** Rounded `#151E2E` `.table-wrap` (`border-radius: 12px; border: 1px solid #1B2538`), `#111827` header, comfortable `12px 10px` padding, `#1B263B` hover.
- **Spacing Density:** Comfortable modern dark dashboard (`padding: 0 0 32px`, `gap: 18px` inside `.container`).
- **Signature Elements:** Classic `#0B0F17` / `#151E2E` rounded card panels, emerald `#10B981` pulsing live indicator + top emerald highlight card wash (`linear-gradient(180deg, rgba(16,185,129,0.08), #151E2E)`), `999px` status pills, nested `#0B0F17/55%` account cards inside a `#151E2E` quota panel.
- **Overview Tab Layout:**
  - Classic centered stacked dashboard (`padding: 0; gap: 18px`):
    - Top 3-column elevated rounded `providers` cards (`border-radius: 12px`, `gap: 14px`; cards with running sessions get the emerald top-wash highlight!).
    - Full-width rounded `active` card (`border-radius: 12px`).
    - Full-width rounded `cross` card (cyan AG + emerald CDX split bar!).
    - Bottom 3-column rounded `recent` cards (`border-radius: 12px`, `gap: 14px`).
- **Codex Tab Layout:**
  - Classic quota-panel-over-table architecture:
    - Top single outer `#151E2E` `.quota-panel` (`border-radius: 12px; padding: 15px 17px`) containing header + emerald `+ Hesap Ekle` button + 4-up grid of inner `rgba(11,15,23,0.55)` rounded (`10px`) account cards (`border: 1px solid #1B2538`; active card has emerald border).
    - Below: Pill filter toolbar (`999px` filter pills + rounded search input) + `#151E2E` rounded (`12px`) sessions table.
- **JS Hooks (`09-classic.js`):** `codexLayout` (wraps accounts inside the signature single `#151E2E` `.tm-classic-quota-panel` outer shell matching Classic Antigravity), `renderStatus` (emerald pulsing `.pill` badge for RUNNING).
- **Drawer & Modal:** `#111827` / `#151E2E` rounded dialog (`border-radius: 14px`, `border: 1px solid #233047`), emerald primary actions.

---

### Theme 10 — Japanese Washi & Sumi Ink Ledger (`10-japanese-washi`)
- **Reference HTML:** `themes/10-japanese-washi.html` (header `<header class="washi-masthead">` inside `<main class="folio-canvas">`, which ALREADY sits to the right of the persistent `64px` `<aside class="vertical-spine">` with indigo thread binding!)
- **Palette & Theme Vars:** `--washi: #F3EFE6`, `--washi-deep: #EAE4D7`, `--rice: #FAF8F3`, `--rice-pure: #FDFCFA`, `--sumi: #1C1B19`, `--sumi-soft: #3D3B37`, `--ash: #6A655D`, `--ash-light: #948E83`, `--rule: #D4CEC2`, `--rule-hair: #E3DDD1`, `--rule-dotted: #C8C2B6`, `--indigo: #2B4C65`, `--indigo-tint: #EBF0F4`, `--tea-amber: #7C5B27`, `--hanko: #B8332A`.
- **STRICT COLOR MANDATE:** Hanko vermilion `#B8332A` MUST be used **ONLY** on the square `[AKTİF]` Hanko seal stamp on the active account/provider — NEVER on buttons, meters, or generic accents! Use indigo `#2B4C65` and sumi `#1C1B19` for all other accents.
- **Typography:** `var(--serif)` (`"Hiragino Mincho ProN", "Yu Mincho", Georgia, serif`) for headings & large calligraphic numerals (`26px–30px`, `weight: 400`), `var(--sans)` (`13px / 1.5`) for prose, `var(--mono)` (`10px–11px`) for indices & timestamps.
- **Component Geometry:** Strict `0px` corners, **zero box-shadows**, `1.5px solid var(--sumi)` ledger top/bottom rules, **`1px dotted var(--rule-dotted)`** horizontal row dividers (`Daifukucho` bookbinding aesthetic).
- **Tab Bar Style:** Calm rice-paper horizontal ledger strip (`background: var(--washi); border-bottom: 1.5px solid var(--sumi); padding: 0; gap: 0`), tabs in serif/mono with indigo stitch hover; active tab gets `background: var(--rice); color: var(--indigo); border-bottom: 2px solid var(--indigo)` (never Hanko red!).
- **Meter Style (`JS renderMeter`):** **24-tooth Japanese fine comb gauge** (`.tm-washi-comb`, `grid-template-columns: repeat(24, 1fr)`, `gap: 2px`, `height: 8px`, `align-items: end`; lit teeth in `var(--indigo)` / `var(--sumi)` / `var(--tea-amber)`, unlit shorter `3px` ticks in `var(--rule)`).
- **Table Style:** Serene open rice-paper sicil ledger (`background: var(--rice); border-top: 1.5px solid var(--sumi); border-bottom: 1.5px solid var(--sumi)`), **horizontal `1px dotted #C8C2B6` row dividers**, zero vertical borders, generous `13px 10px` padding.
- **Spacing Density:** Calm Japanese breathing room (`padding: 18px 0 36px`, `gap: 24px` inside `.folio-canvas`, preserving the left `64px` vertical spine!).
- **Signature Elements:** Persistent `64px` indigo-stitched vertical spine (already in page DOM!), **square double-bordered `#B8332A` Hanko seal stamp** (`border: 2px solid #B8332A` + `::after` inner `1px` inset border) ONLY on the active seal, 24-tooth comb meters, dotted horizontal ledger lines, asymmetric `28% / 72%` upper Daifukucho spread.
- **Overview Tab Layout:**
  - **Asymmetric Two-Wing Upper Daifukucho Spread** (`border-top: 1.5px solid var(--sumi); border-bottom: 1.5px solid var(--sumi); background: var(--rice)`):
    - Top asymmetric grid (`grid-template-columns: minmax(250px, 30%) minmax(0, 70%)`):
      - Left wing (`border-right: 1px solid var(--rule)`): `[data-tm-region="overview-recent"]` calligraphic summary & recent ledger entries (vertical stack with dotted rules).
      - Right wing: `[data-tm-region="overview-providers"]` as rice-paper Hanko slips (`grid-template-columns: repeat(3, minmax(0, 1fr))` or auto-fit, 24-tooth comb meters, indigo index tags).
    - Below: Full-width dotted-rule `[data-tm-region="overview-active"]` + `[data-tm-region="overview-cross"]` (indigo AG + sumi charcoal CDX track).
- **Codex Tab Layout:**
  - Top `[data-tm-region="codex-accounts"]`: Rice-paper Hanko slip deck (`background: var(--washi); border-top: 1.5px solid var(--sumi); border-bottom: 1.5px solid var(--sumi)`), each account card is a `#FAF8F3` slip with serif name, `24`-tooth comb meters, and **the active account displays the square double-bordered `#B8332A` `[AKTİF]` Hanko seal**!
  - Below `[data-tm-region="codex-sessions"]`: Quiet filter ribbon + generous dotted-rule sicil table.
- **JS Hooks (`10-japanese-washi.js`):** `renderMeter` (24-tooth comb ticks), `renderAccountCard` (square double-bordered Hanko vermilion seal ONLY on active card), `overviewLayout` (asymmetric 30%/70% upper Daifukucho spread).
- **Drawer & Modal:** Rice-paper `#FAF8F3` folio sheet (`border-left: 1.5px solid var(--sumi)`), dotted internal dividers, indigo primary action.


---

### Theme 11 — 1969 Houston Apollo FIDO Flight Console (`11-nasa-apollo-fido`)
- **Reference HTML:** `themes/11-nasa-apollo-fido.html` (header `<header class="fido-frame flight-deck">` inside `.console-shell` on a `32px×32px` CRT reticle coordinate grid)
- **Palette & Theme Vars:** `--crt-bg: #0A100D`, `--crt-bay: #0D1511`, `--crt-well: #101A15`, `--crt-hover: #14211B`, `--reticle: #182620`, `--frame-dim: #24392F`, `--frame-bright: #436B58`, `--vector: #D2F5E3`, `--vector-mid: #88AE9B`, `--vector-dim: #537363`, `--gold: #E5B842`, `--gold-dim: #332A12`, `--abort: #D94E34`, `--abort-dim: #331611`.
- **Typography:** `var(--mono)` (`12px / 1.4`, `tabular-nums`, crisp vector phosphor `#D2F5E3`) + uppercase `var(--sans)` (`11px–12.5px`, `weight: 700`, `letter-spacing: 0.08em–0.14em`) strictly for NASA telemetry bay titles.
- **Component Geometry:** Strict `0px` corners, **double-framed `.fido-frame` telemetry blocks** (`border: 1px solid var(--frame-bright); outline: 1px solid var(--reticle); outline-offset: -4px; background: var(--crt-bay)`) with **four corner `+` crosshair ticks** (`tl`, `tr`, `bl`, `br` in `var(--vector-dim)`).
- **Tab Bar Style (`JS tabBar`):** Flight-console channel latch bar (`background: var(--crt-bay); border: 1px solid var(--frame-bright); padding: 5px 10px; gap: 6px`), uppercase mono latch buttons (`BUS-01 OVERVIEW`, `BUS-02 ANTIGRAVITY`, `BUS-03 CODEX`, `BUS-04 CLAUDE`), active latch switches to inverted vector phosphor (`background: #D2F5E3; color: #0A100D; font-weight: 700`).
- **Meter Style (`JS renderMeter`):** **Dual-Scale CRT SVG Reticle Gauge** (crisp inline `<svg>` showing `0 · 25 · 50 · 75 · 100` graduated reticle tick marks on `#0A100D` well + glowing vector phosphor `#D2F5E3` / gold `#E5B842` / abort `#D94E34` bar trace & pointer diamond!).
- **Table Style:** `.fido-log-table` inside a `.fido-frame` bay — `#101A15` header with **signal gold `#E5B842`** uppercase `9.5px` (`letter-spacing: 0.09em`) labels, `1px solid #182620` vertical & horizontal reticle grid lines, vector phosphor hover highlight.
- **Spacing Density:** Telemetry flight console spacing (`padding: 12px 0 28px`, `gap: 14px`, showing the `32px` CRT grid behind the bays!).
- **Signature Elements:** `32px×32px` CRT coordinate grid canvas (`transparent` workspace background so the body's reticle shines through!), `+` corner crosshairs on every bay, double-line outline frames, gold `#E5B842` telemetry headers, `CH-01..CH-N` channel latch switches, dual-scale SVG reticle gauges.
- **Overview Tab Layout:**
  - Transparent `#tmProviderWorkspace` (letting `32px` CRT grid show between frames!):
    - Top **58% / 42% Flight Deck Split** (`grid-template-columns: minmax(0, 58%) minmax(280px, 42%); gap: 14px`):
      - Left `.fido-frame` (`+` crosshairs): `[data-tm-region="overview-providers"]` styled as DSKY register blocks (`grid-template-columns: repeat(3, minmax(0, 1fr))` or 2×2 DSKY boxes with dual-scale SVG reticles).
      - Right `.fido-frame` (`+` crosshairs): `[data-tm-region="overview-active"]` live active telemetry monitor.
    - Lower full-width `.fido-frame` bays: `[data-tm-region="overview-cross"]` (`TRAJECTORY LINK`) + `[data-tm-region="overview-recent"]` (`MISSION LOG`, 3-col reticle strip).
- **Codex Tab Layout:**
  - Two double-framed `.fido-frame` bays with `+` corner crosshairs:
    - Top Bay (`CH-01..CH-N // CODEX CHANNELS`): Horizontal channel strip where each account card is a latched console module (`inset 0 2px 0 var(--vector)` on latched/active channel, dual-scale SVG reticle gauges, `[LATCHED]` / `[LATCH]` switch).
    - Bottom Bay (`VECTOR TELEMETRY LOG`): Gold-header `.fido-log-table` + latch-style filter tabs + CRT search input (`border-color: var(--gold)` on focus).
- **JS Hooks (`11-nasa-apollo-fido.js`):** `renderMeter` (dual-scale `0..25..50..75..100` SVG reticle gauge), `tabBar` (`BUS-01`..`04` latch keys), `overviewLayout` & `codexLayout` (wrap blocks in `.fido-frame` with the 4 `+` `.xhair` corner ticks).
- **Drawer & Modal:** CRT `#0D1511` double-framed oscilloscope inspector (`border-left: 1px solid #436B58`), gold section headings, crisp square vector buttons.

---

### Theme 12 — Edward Tufte Academic Monograph (`12-tufte-sparkline`)
- **Reference HTML:** `themes/12-tufte-sparkline.html` (header `<header class="running-head">` inside `.monograph`)
- **Palette & Theme Vars:** `--paper: #FCFBF8`, `--paper-tint: #F5F3EC`, `--ink: #111111`, `--graphite: #555555`, `--muted: #82807A`, `--hairline: #DCD9D0`, `--crimson: #9E1B1B`.
- **STRICT DATA-INK MANDATE:** **ZERO boxes, ZERO cards, ZERO borders around KPIs/panels, ZERO box-shadows, ZERO filled pill buttons!** Maximize data-ink ratio faithfully to *The Visual Display of Quantitative Information*.
- **Typography:**
  - Prose, headings & italic table headers: `var(--serif)` (`"Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif`), `14.5px / 1.52`, italic `font-style: italic` for section subtitles and `booktabs` `thead th`.
  - Inline quantitative values: `var(--mono)`, `0.86em`, `tabular-nums`, crisp `21px` measure figures.
- **Component Geometry:** Strict `0px` corners, **no card borders or backgrounds** (`background: transparent; border: none`), pure typographic underline links (`border-bottom: 1px solid var(--hairline)`, hover `border-bottom-color: var(--ink)`), LaTeX **`booktabs`** rules (`border-top: 1.6px solid #111111`, header `border-bottom: 1px solid #111111`, `border-bottom: 1.6px solid #111111`, **ZERO vertical lines!**).
- **Tab Bar Style:** Minimalist academic running-head chapter strip (`background: transparent; border-bottom: 1px solid var(--hairline); gap: 20px; padding: 6px 0`), pure Palatino serif text links (`§ I. Overview`, `§ II. Antigravity`, `§ III. Codex`, `§ IV. Claude`), active chapter uses `color: #111111; font-style: italic; border-bottom: 1.5px solid #9E1B1B` (tiny crimson accent rule).
- **Meter Style (`JS renderMeter`):** **Tufte Range-Frame Dot-Dash SVG Plot** (frameless inline `<svg>` with thin `1px` `0 · 50 · 100` horizontal hairline axis, tick marks at 0/50/100, thicker black ink segment from 0 to value, and a `2.5px` micro crimson `#9E1B1B` dot at the endpoint when active/warning/critical!).
- **Table Style:** Pure **LaTeX `booktabs` table** (`border-top: 1.6px solid #111111; border-bottom: 1.6px solid #111111; background: transparent`), italic serif `#555555` `thead th` (`border-bottom: 1px solid #111111`), **zero vertical cell rules**, subtle `#F5F3EC` hover tint only.
- **Spacing Density:** Classic book monograph proportions (`padding: 24px 0 48px`, `42px` column gap between main prose and right margin sidenotes!).
- **Signature Elements:** Zero boxes/cards, right-hand **`330px` academic margin sidenote column** with superscript crimson numbers (`¹`, `²`, `³`), LaTeX `booktabs` tables, inline dot-dash SVG range frames, crimson `#9E1B1B` micro outlier dots, pure underline text actions (no button boxes!).
- **Overview Tab Layout:**
  - **Signature Tufte 2-Column Monograph Grid** (`grid-template-columns: minmax(0, 1fr) 330px; column-gap: 42px; row-gap: 32px; align-items: start`):
    - **Left Main Prose Column (`minmax(0, 1fr)`):**
      - `§ 1. Provider Quantitative Abstract`: Frameless `[data-tm-region="overview-providers"]` (`grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 28px`, zero boxes/borders, just `booktabs` top/bottom `1.6px` rules and dot-dash SVG range plots!).
      - `§ 2. Active Sessions`: Frameless `booktabs`-ruled `[data-tm-region="overview-active"]`.
      - `§ 3. Cross-Provider Attribution`: Frameless `[data-tm-region="overview-cross"]` with thin `3px` ink/crimson split rule.
    - **Right Margin Sidenotes Column (`330px`):**
      - Numbered crimson sidenotes (`1`, `2`, `3`): `[data-tm-region="overview-recent"]` rendered as academic marginalia (`12.5px` Palatino, zero boxes, `padding-left: 14px`, crimson superscript index) + cross-split ratio annotation!
    - Collapses to 1 column at `@container (max-width: 940px)` with `border-top: 1px solid var(--ink)` above marginalia.
- **Codex Tab Layout:**
  - **Signature Tufte 2-Column Monograph Grid** (`grid-template-columns: minmax(0, 1fr) 310px; column-gap: 40px`):
    - **Left Main Prose Column:**
      - `§ 1. Codex Accounts`: Frameless `booktabs-top booktabs-bottom` account list (`[data-tm-region="codex-accounts"]`, zero card borders, hairline row separators, dot-dash SVG range plots, typographic underline `[Set Active]` / `[Rename]` text actions).
      - `§ 2. Session Ledger`: Prose filter bar (`underline` links for `All` / `Running` + bottom-bordered minimal search line) + LaTeX `booktabs` `sessions` table.
    - **Right Margin Sidenote Column (`310px`):** Numbered crimson marginalia summarizing active Codex account count, running sessions, cumulative token formula, and offline/sync note.
- **JS Hooks (`12-tufte-sparkline.js`):** `renderMeter` (Tufte `0·50·100` range-frame dot-dash SVG), `tabBar` (`§` chapter prose tabs), `overviewLayout` & `codexLayout` (genuine 2-column `.tufte-grid` placing `recent` / telemetry marginalia in the right `margin-column` with crimson superscript numbers!).
- **Drawer & Modal:** Appendix Monograph Sheet (`background: #FCFBF8; border-left: 1.5px solid #111111; box-shadow: none`), italic Palatino headings, `booktabs` turn table.

---

### Theme 13 — 1926 Dessau Bauhaus Poster Grid (`13-bauhaus-atelier`)
- **Reference HTML:** `themes/13-bauhaus-atelier.html` (header `<header class="masthead-grid">` inside `.poster-frame` with `3px solid #121212` outer poster border)
- **Palette & Theme Vars:** `--gypsum: #EFECE4`, `--gypsum-bright: #F7F5EE`, `--gypsum-deep: #E4E0D5`, `--black: #121212`, `--charcoal: #4A4843`, `--muted: #6E6A61`, `--hairline: #B8B3A6`, `--red: #C92A2A` (Weimar Red), `--cobalt: #1B498A` (Bauhaus Cobalt), `--ochre: #D99B26` (Mustard Ochre). **Flat solid primary colors ONLY — ZERO gradients, ZERO shadows, ZERO rounded corners!**
- **Typography:** Geometric Sans (`"Futura", "Avenir Next", "Century Gothic", "Helvetica Neue", sans-serif`) with bold `800–900` UPPERCASE constructivist headings & `90°` rotated spines (`letter-spacing: 0.22em`), heavy `30px–32px` mono `800` figures.
- **Component Geometry:** Strict `0px` corners, **`3px solid #121212` horizontal structural beams** separating bands, `1px–2px solid #121212` inner plate dividers, **ZERO `box-shadow`**.
- **Tab Bar Style:** Bold constructivist color-bar navigation (`border-bottom: 3px solid #121212; padding: 0; gap: 0; background: var(--gypsum-bright)`), tabs separated by `2px solid #121212`, each tab carries a tiny geometric SVG primitive (circle/triangle/square/bar); active tab fills solid Weimar Red (`#C92A2A`) or Cobalt (`#1B498A`) with `#F7F5EE` ink!
- **Meter Style (`JS renderMeter`):** Solid flat geometric color-blocked bar (`height: 10px; border: 1.5px solid #121212; background: var(--gypsum-bright)`) with pure opaque Bauhaus primary fills (`#1B498A` cobalt ok, `#D99B26` ochre warn, `#C92A2A` red crit) and `2px solid #121212` end rule.
- **Table Style:** Razor-sharp `.bauhaus-table` inside a spined constructivist band — `2px solid #121212` header rule, solid `#121212` inverted `Σ` stamp, **left `5px solid #C92A2A` bar** on running rows, **geometric SVG status glyphs** (`●` filled red circle = RUNNING, `■` black square = IDLE — zero pills!).
- **Spacing Density:** Edge-to-edge constructivist poster bands inside `.poster-frame` (`padding: 0; max-width: none; gap: 0`).
- **Signature Elements:** **`46px` left `90°` rotated vertical section spine** (`writing-mode: vertical-rl; transform: rotate(180deg)`) on EVERY horizontal band (`01 SAĞLAYICI`, `02 AKTİF`, `03 CROSS`, `04 AKIŞ` / `01 KOTA`, `02 TELEMETRİ`), `3px` black beams, geometric SVG circle/triangle/square glyphs, flat primary color blocks (`#C92A2A`, `#1B498A`, `#D99B26`).
- **Overview Tab Layout:**
  - Stacked edge-to-edge `.tm-bauhaus-band` rows (`grid-template-columns: 46px minmax(0, 1fr); border-bottom: 3px solid #121212`):
    - **Band `01` (Rotated Spine `01 SAĞLAYICI`):** Asymmetric 3-column constructivist grid (`grid-template-columns: 1.25fr 1fr 0.95fr; gap: 0`) where each provider plate has a distinct primary-color top beam (Weimar Red for AG, Bauhaus Cobalt for Codex, Mustard Ochre for Claude).
    - **Band `02` (Rotated Spine `02 AKTİF`):** Full-width razor-sharp active list with geometric SVG state glyphs.
    - **Band `03` (Rotated Spine `03 CROSS`):** Cross-provider runs with solid Weimar Red (AG) vs Bauhaus Cobalt (CDX) geometric bar!
    - **Band `04` (Rotated Spine `04 AKIŞ`):** 3-column flush recent activity plates separated by `2px solid #121212`.
- **Codex Tab Layout:**
  - Two edge-to-edge `.tm-bauhaus-band` rows (`grid-template-columns: 46px minmax(0, 1fr); border-bottom: 3px solid #121212`):
    - **Band `01` (Rotated Spine `01 KOTA`):** Heavy-ruled numbered plates (`01`, `02`, `03`...) in `#F7F5EE`, active plate stamped with solid `#C92A2A` `[AKTİF]` flag, geometric meters.
    - **Band `02` (Rotated Spine `02 TELEMETRİ`):** Constructivist filter bar + razor-sharp sessions table with geometric SVG state glyphs.
- **JS Hooks (`13-bauhaus-atelier.js`):** `overviewLayout` & `codexLayout` (wrap every region in a `46px` `90°`-rotated vertical spine `.tm-bauhaus-band`), `renderStatus` (geometric SVG filled red circle for RUNNING / solid black square for IDLE), `renderMeter` (solid flat primary-color geometric bar).
- **Drawer & Modal:** Constructivist `#F7F5EE` inspection poster (`border-left: 3px solid #121212`), `3px` black band rules, zero shadow, primary-color header blocks.

---

### Theme 14 — E-Ink Carta 1300 Monochrome Reader (`14-eink-carta`)
- **Reference HTML:** `themes/14-eink-carta.html` (header `<header class="reader-bezel">` inside `.ereader-viewport`)
- **Palette & Theme Vars:** **STRICTLY 0% COLOR SATURATION (ZERO HUES!)** — ONLY `--paper: #ECEAE2`, `--paper-tone: #E4E1D7`, `--grey-light: #CFCBC1`, `--grey-mid: #76746E`, `--ink: #191918`.
- **STRICT MOTION MANDATE:** `transition: none !important; animation: none !important; box-shadow: none !important; border-radius: 0 !important;` EVERYWHERE — including `.tm-dot` (no pulsing animation; solid or dithered square ink mark!).
- **Typography:** `var(--serif)` (`Georgia`, `weight: 700`) for section titles, card titles, and `24px–25px` folio figures; `var(--mono)` (`11px`, `weight: 700`, UPPERCASE) for bezel chips, stamps, and buttons; `var(--sans)` (`12.5px / 1.38`) for table prose.
- **Component Geometry:** Strict `0px` corners, crisp `1.5px` and `2px solid #191918` ink rules, **1-bit CSS dither/halftone/checkerboard surfaces** (`repeating-conic-gradient(#191918 0% 25%, #ECEAE2 0% 50%)` at `4px 4px` and `-45deg` diagonal ink hatching) instead of colored fills!
- **Tab Bar Style:** E-Reader chapter bezel (`background: var(--paper-tone); border-bottom: 2px solid var(--ink); padding: 5px 12px; gap: 6px`), crisp `1.5px solid var(--ink)` rectangular ink keys; active tab snaps instantly to solid inverted black (`background: #191918; color: #ECEAE2`).
- **Meter Style (`JS renderMeter`):** **10-Cell Segmented 1-Bit Dithered E-Ink Battery Bar** (`.tm-eink-bat`, `grid-template-columns: repeat(10, 1fr)`, `gap: 1.5px`, `padding: 2px`, `height: 15px`, `border: 1.5px solid #191918`; filled cells use solid `#191918` for ok, `4px` 1-bit checkerboard dither for medium/warn, diagonal ink hatch for critical, empty `#ECEAE2`!).
- **Table Style:** Crisp e-paper `.eink-ledger` — `2px solid #191918` header border, `1px solid #CFCBC1` row rules, zero hover animation (instant inverted/paper-tone highlight), solid `#191918` `[RUN]` badge vs dashed-border `[IDLE]`.
- **Spacing Density:** Compact e-reader folio (`padding: 0; max-width: none; gap: 0` inside `.ereader-viewport`).
- **Signature Elements:** 100% 4-tone monochrome (zero hues), zero CSS transitions/animations, 1-bit checkerboard & radial dot dither textures, 10-cell battery bars, solid black inverted active stamps, serif headline figures.
- **Overview Tab Layout:**
  - Crisp edge-to-edge e-paper folio (`padding: 0; gap: 0`):
    - Top `[data-tm-region="overview-providers"]`: 3-column e-paper folio strip (`border-bottom: 2px solid #191918`, `1.5px solid #191918` vertical dividers, serif provider titles, 10-cell dithered battery meters).
    - Lower **2-Column E-Paper Folio Spread** (`grid-template-columns: minmax(0, 62%) minmax(280px, 38%)`):
      - Left (`border-right: 2px solid #191918`): `[data-tm-region="overview-active"]` stacked above `[data-tm-region="overview-cross"]` (solid `#191918` AG segment vs `4px` checkerboard dither CDX segment!).
      - Right: `[data-tm-region="overview-recent"]` monochrome reader index (`grid-template-columns: 1fr`, `paper-tone` subheaders).
- **Codex Tab Layout:**
  - Top `[data-tm-region="codex-accounts"]`: `#E4E1D7` bezel header + crisp **`2×2` e-paper folio grid** (`grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0; border-bottom: 2px solid #191918`, cells separated by `1.5px solid #191918`; active account gets a 1-bit dithered top header strip + solid inverted `#191918` `[AKTİF]` stamp + 10-cell dithered battery bars).
  - Bottom `[data-tm-region="codex-sessions"]`: Inverted-label `SEARCH` bezel bar + high-contrast e-paper ledger table.
- **JS Hooks (`14-eink-carta.js`):** `renderMeter` (10-cell segmented 1-bit dithered battery bar), `renderStatus` (solid black `[■ RUN]` vs outline `[□ IDLE]` zero-animation ink stamps), `overviewLayout` (62%/38% e-paper folio spread).
- **Drawer & Modal:** E-paper Reading Sheet (`background: #ECEAE2; border-left: 2px solid #191918; animation: none !important`), inverted `#191918` title bezel, crisp `1.5px` monochrome buttons.

---

### Theme 15 — Industrial SCADA / Power Grid HMI (`15-scada-isometric`)
- **Reference HTML:** `themes/15-scada-isometric.html` (header `<header class="scada-topbar">` inside `.scada-shell`)
- **Palette & Theme Vars:** ISA-101 High-Performance Neutral Slate — `--hmi-canvas: #2B2E33`, `--hmi-panel: #34383E`, `--hmi-panel-alt: #2F3339`, `--hmi-sunken: #222529`, `--hmi-well: #1D2024`, `--hmi-etched: #4A4F57`, `--hmi-etched-dark: #181A1E`, `--hmi-text: #E6E8EB`, `--hmi-muted: #9FA6B0`, `--hmi-dim: #6C737E`. **Color reserved strictly for live states/alarms:** `--isa-energized: #4DA3FF`, `--isa-running: #5CE68A`, `--isa-amber: #FFB84D`, `--isa-trip: #F05A5A`.
- **Typography:** ISA-101 Sans (`12px / 1.35`) + UPPERCASE `var(--mono)` (`10px–11px`, `weight: 700`, `letter-spacing: 0.04em`) for substation tags (`BARA-100`, `Q01`, `TR-AG`, `TR-CDX`, `TR-CLD`).
- **Component Geometry:** Strict `0px` corners, zero shadows, **beveled etched HMI faceplates** (`border: 1px solid #4A4F57`; raised buttons have `border-top/left: #575D66`, `border-right/bottom: #181A1E`; sunken wells `#222529`).
- **Tab Bar Style:** Substation HMI mode selector (`background: var(--hmi-panel-alt); border-bottom: 2px solid var(--hmi-etched); padding: 4px 8px; gap: 4px`), beveled faceplate buttons (`[SYS-00] OVERVIEW`, `[TR-01] ANTIGRAVITY`, `[TR-02] CODEX`, `[TR-03] CLAUDE`); active tab locks sunken with energized blue border (`background: var(--hmi-sunken); border: 1px solid var(--isa-energized); color: var(--isa-energized)`).
- **Meter Style (`JS renderMeter`):** **ISA-101 Segmented Process Load Bar** (`height: 9px; background: #1D2024; border: 1px solid #4A4F57`, segmented into 10 discrete ISA blocks — `#4DA3FF` energized / `#5CE68A` healthy / `#FFB84D` high load / `#F05A5A` trip alarm).
- **Table Style:** `.isa-grid` process alarm table — `#222529` sunken header (`border-bottom: 2px solid #4A4F57`, `1px` vertical etched dividers), compact `6px 7px` cells, `#5CE68A` left border on running rows.
- **Spacing Density:** Tight industrial control room (`padding: 0; max-width: none; gap: 0` inside `.scada-shell`).
- **Signature Elements:** **Live Interactive SVG Sinoptik Bara / Mimik Akış Diyagramı (`JS`)** on BOTH Overview AND Codex tabs! Clickable SVG IEC breaker nodes (`data-tab="..."` on Overview, `data-action="switch" data-account="..."` on Codex!) wired directly into `provider-tabs.js` event delegation!
- **Overview Tab Layout:**
  - Full-bleed substation HMI inside `.scada-shell`:
    - **Top Interactive SVG Mimic Busbar Deck (`JS overviewLayout`):** Full-width `#222529` sunken mimic frame drawing `HOST TELEMETRY` → main energized busbar `BARA-100` → live clickable IEC breaker nodes for each visible provider (`TR-01 AG`, `TR-02 CDX`, `TR-03 CLD` showing live `%` quota & running count, clicking switches tab via `data-tab="..."`) → consumer bus `BARA-200`!
    - Middle docked faceplate strip: `[data-tm-region="overview-providers"]` (compact ISA-101 feeder faceplates).
    - Bottom 2-pane HMI split (`grid-template-columns: minmax(0, 1.45fr) minmax(290px, 0.85fr); border-top: 2px solid var(--hmi-etched)`): Left `[data-tm-region="overview-active"]` + `[data-tm-region="overview-cross"]` (energized blue AG vs running green CDX bus bar!) + Right `[data-tm-region="overview-recent"]` annunciator tile panel.
- **Codex Tab Layout:**
  - **Top Interactive SVG Codex Feeder Busbar (`JS codexLayout`):** Live SVG mimic diagram showing `CODEX BUS` → clickable IEC feeder breakers `Q01..QN` (active account breaker shown **CLOSED** in `#5CE68A` green, others **OPEN** in `#6C737E`, clicking any breaker switches active account via `data-action="switch" data-account="<id>"`!).
  - Middle `[data-tm-region="codex-accounts"]`: Docked `feeder-grid` HMI faceplates (`border-left: 3px solid var(--isa-running)` on active bay, `Q01` bay codes, ISA segmented bars).
  - Bottom `[data-tm-region="codex-sessions"]`: Setpoint filter bank + etched `.isa-grid` process table.
- **JS Hooks (`15-scada-isometric.js`):** `overviewLayout` (interactive SVG provider busbar mimic diagram + 2-pane HMI split), `codexLayout` (interactive SVG `Q01..QN` Codex breaker mimic diagram), `renderMeter` (ISA-101 10-segment process bar), `tabBar` (substation tag tabs).
- **Drawer & Modal:** Docked-feel `#34383E` HMI faceplate inspector (`border-left: 2px solid #4A4F57`), `#222529` sunken register wells, beveled ISA buttons.

---

### Theme 16 — Paris Architecture Atelier & Technical Zine (`16-french-atelier-zine`)
- **Reference HTML:** `themes/16-french-atelier-zine.html` (header `<header class="masthead">` inside `<section class="conservatory-deck"> <div class="folio-wrap">`, which has dark botanical pine `#111C18` background!)
- **Palette & Theme Vars (Two-Tone Split Horizon!):**
  - **Upper Conservatory Deck (Dark Pine):** `--pine-deep: #111C18`, `--pine-card: #16241F`, `--pine-elev: #1D2E28`, `--pine-line: #2B4038`, `--pistachio: #C5D6C8`, `--pistachio-dim: #8FA695`, `--cream-on-pine: #F4F0E8`.
  - **Lower Folio Ledger (Warm Linen):** `--linen: #F4F0E8`, `--linen-bright: #FAF7F1`, `--linen-pressed: #EAE4D7`, `--linen-hover: #E3DCCD`, `--ink: #1A1917`, `--ink-sec: #524E46`, `--ink-muted: #80796D`, `--rule-light: #D5CEBF`, `--rule-mid: #B8AF9E`.
  - **Shared Atelier Accents:** `--brass: #9C8253`, `--brass-light: #C2A673`, `--forest-active: #1F5C42`, `--ochre-warn: #8F6822`, `--carmine-crit: #9E3424`.
- **Typography:**
  - Headings, italicized rubrics & table headers: `var(--font-serif)` (`"Palatino Linotype", "Book Antiqua", Georgia, serif`), `font-style: italic` for column headers & Latin/Roman rubrics.
  - Body: `var(--font-sans)` (`Optima, Candara, Segoe UI`, `13px / 1.45`).
  - Lot codes, burette percentages & tokens: `var(--font-mono)`, `tabular-nums`.
- **Component Geometry:** Strict `0px` corners, **double hairline rules (`3px double var(--ink)`)** on the linen folio, antique brass `#9C8253` accents, **1px solid `#2B4038`** dark botanical pine borders on the upper deck.
- **Tab Bar Style:** Integrated into the dark pine conservatory (`background: var(--pine-deep); border-bottom: 1px solid var(--pine-line); padding: 0; gap: 0`), tabs styled as refined folio range-tabs with Roman indices (`I.`, `II.`, `III.`, `IV.`) in antique brass `var(--brass-light)`; active tab uses `background: var(--pine-elev); color: var(--cream-on-pine); border-bottom: 2px solid var(--brass-light)`.
- **Meter Style (`JS renderMeter`):** **10%-Graduated Apothecary Burette Tube** (`.tm-atelier-burette`, `height: 8px; border: 1px solid var(--pine-line)` on dark / `var(--rule-mid)` on linen, with `::after` `repeating-linear-gradient(90deg, ...)` every `10%` showing crisp laboratory graduation ticks! Fill in pistachio `#C5D6C8` / forest `#1F5C42`, brass `#C2A673` warn, carmine `#D45B47` crit).
- **Table Style:** `.folio-table` on warm linen `#FAF7F1`, framed by **`border-top: 3px double #1A1917; border-bottom: 3px double #1A1917`**, `#EAE4D7` italic Palatino `thead th`, `1px solid #D5CEBF` vertical & horizontal rules, `3px solid var(--brass)` left border on parent rows.
- **Spacing Density:** Editorial architectural plate (`padding: 0; max-width: none; gap: 0` so the upper pine band and lower linen sheet span seamlessly full width across `.folio-wrap`!).
- **Signature Elements:** **Dramatic Two-Tone Split Horizon** (Upper dark botanical pine `#111C18` deck → Antique Brass `#9C8253` + `3px double` horizon divider → Lower warm linen `#F4F0E8` folio!), `LOT 01..N` apothecary bottle labels, `10%`-graduated burette tubes, `Planche I / II` italic Palatino rubrics!
- **Overview Tab Layout (`JS overviewLayout`):**
  - **Two-Tone Split Horizon:**
    - **Upper Pine Conservatory (`background: var(--pine-deep); color: var(--cream-on-pine); padding: 18px 0 22px`):** `[data-tm-region="overview-providers"]` styled as `LOT I`..`LOT III` dark-pine apothecary specimen cards (`background: var(--pine-card); border: 1px solid var(--pine-line)`, brass lot codes, pistachio `10%` burette tubes).
    - **Antique Brass Horizon Divider:** `height: 4px; background: linear-gradient(90deg, var(--brass), var(--brass-light), var(--brass)); border-bottom: 3px double var(--ink)`.
    - **Lower Warm Linen Folio (`background: var(--linen); color: var(--ink); padding: 22px 24px 36px; margin: 0 -24px` or clean full-bleed linen container):** `Planche I — Active Specimens` (`[data-tm-region="overview-active"]`), `Planche II — Cross-Attribution` (`[data-tm-region="overview-cross"]` with forest-pine AG + antique-brass CDX split), and `Planche III — Recent Folios` (`[data-tm-region="overview-recent"]`, 3-col double-ruled linen cards).
- **Codex Tab Layout (`JS codexLayout`):**
  - **Two-Tone Split Horizon:**
    - **Upper Pine Apothecary Cabinet (`#111C18`):** `[data-tm-region="codex-accounts"]` — dark pine `LOT 01..N` apothecary bottle cards (`#16241F`, pistachio `[AKTİF]` seal, `10%` graduated burette tubes, brass `+ FORMÜL EKLE` button).
    - **Antique Brass Horizon Divider.**
    - **Lower Warm Linen Sheet (`#F4F0E8`):** `Planche II — Codex Oturum Sicili` (`[data-tm-region="codex-sessions"]`, `3px double #1A1917` bordered `.folio-table` with italic serif column headers).
- **JS Hooks (`16-french-atelier-zine.js`):** `overviewLayout` & `codexLayout` (creates the two-tone dark-pine conservatory + brass horizon divider + warm-linen folio architecture), `renderMeter` (10%-graduated burette tube), `renderAccountCard` (`LOT 01` apothecary label card), `tabBar` (Roman-numeral brass folio tabs).
- **Drawer & Modal:** Warm linen `#F4F0E8` architectural plate (`border-left: 3px double #1A1917`), italic Palatino titles, antique brass accents.

---

### Theme 17 — 1991 NeXTSTEP / SunOS Motif Workstation (`17-amiga-workstation`)
- **Reference HTML:** `themes/17-amiga-workstation.html` (header `<header class="wm-menubar">` inside `100vh` `.workstation-screen` over a `2px` X11/NeXTSTEP root stipple desktop!)
- **Palette & Theme Vars:** `--pewter-dark: #AEAEAE`, `--platinum: #CCCCCC`, `--platinum-light: #DFDFDF`, `--well-bg: #F2F2F2`, `--well-alt: #E5E5E5`, `--well-child: #DCDCDC`, `--titlebar-active: #222222`, `--titlebar-text: #FFFFFF`, `--hi: #FFFFFF`, `--sh: #555555`, `--frame-black: #000000`, `--ink: #111111`, `--crt-black: #0A0F0D`, `--phosphor: #007F66`, `--phosphor-bright: #2CE6B8`, `--led-amber: #D99B1E`, `--led-red: #D13426`.
- **Typography:** Classic Helvetica (`"Helvetica Neue", Helvetica, Arial, sans-serif`, `12px / 1.32`) + `Lucida Console` / `Consolas` Mono (`9.5px–11px`, `tabular-nums`, crisp phosphor `#2CE6B8` inside black CRT wells).
- **Component Geometry:** Strict `0px` corners, **authentic `1px` chiseled 3D Motif/NeXT bevels**:
  - Raised: `border-top/left: 1px solid #FFFFFF; border-right/bottom: 1px solid #555555; background: #CCCCCC`.
  - Recessed: `border-top/left: 1px solid #555555; border-right/bottom: 1px solid #FFFFFF; background: #F2F2F2` (or `#0A0F0D` for CRT LED wells).
  - Every tiled window has `border: 1px solid #000000`, a **`#222222` charcoal titlebar** with white bold title & tiny `14×14px` beveled close/shade squares!
- **Tab Bar Style:** NeXTSTEP Workspace Manager bar (`height: 30px; background: var(--platinum); border-bottom: 1px solid #000000; box-shadow: inset 0 1px 0 #FFFFFF, inset 0 -1px 0 #555555; padding: 3px 6px; gap: 4px`), beveled push-buttons; active tab is **depressed** (`border-top/left: #555555; border-right/bottom: #FFFFFF; background: #222222; color: #FFFFFF`) with a tiny `7×7px` square phosphor LED!
- **Meter Style (`JS renderMeter`):** **20-Segment Recessed Black-Well Phosphor LED Strip** (`.tm-nx-led`, `grid-template-columns: repeat(20, 1fr)`, `gap: 2px`, `height: 8px`, `padding: 1px`, `background: #050807`, `border: 1px solid #18302A`; lit blocks `#2CE6B8` phosphor bright / `#D99B1E` amber / `#D13426` red, unlit `#004739`).
- **Table Style:** Motif `.motif-table` inside a recessed `#F2F2F2` scroll well — beveled `#CCCCCC` column headers (`border-bottom: 1px solid #000000`), zebra `#F2F2F2`/`#E5E5E5` rows (`height: 34px`), inverted `#222222` black highlight on active/selected hover, square beveled `[+]` tree expanders.
- **Spacing Density:** **`100vh` Tiled Window Manager** (`padding: 5px; gap: 5px; max-width: none; height: 100%`; `#tmProviderWorkspace` keeps `background: transparent` so the `2px` X11 stipple desktop peeks through the `5px` tile gutters!).
- **Signature Elements:** `2px` stipple desktop background, `#222222` NeXTSTEP window titlebars with `14×14px` beveled window buttons, `1px` chiseled 3D bevels everywhere, recessed `#0A0F0D` CRT gauge wells with `#2CE6B8` 20-segment phosphor LEDs.
- **Overview Tab Layout (`JS overviewLayout`):**
  - **`100vh` Multi-Window Tiled Desktop** (`padding: 5px; gap: 5px; height: 100%; grid-template-rows: auto minmax(0, 1fr)`):
    - **Top Window `[ Provider Telemetry ]`:** Platinum `.nx-window` with `#222222` titlebar containing `[data-tm-region="overview-providers"]` rendered as dark `#0A0F0D` recessed CRT LED gauge boxes!
    - **Lower Tiled 2-Window Split (`grid-template-columns: minmax(0, 1.45fr) minmax(290px, 0.85fr); gap: 5px; min-height: 0`):**
      - Left `.nx-window` `[ Active Processes & Cross Bus ]`: recessed scroll well containing `[data-tm-region="overview-active"]` + `[data-tm-region="overview-cross"]`.
      - Right `.nx-window` `[ Recent Activity Log ]`: recessed scroll well containing `[data-tm-region="overview-recent"]` (vertical stack).
- **Codex Tab Layout (`JS codexLayout`):**
  - **`100vh` Tiled 2-Window Workstation** (`padding: 5px; gap: 5px; height: 100%; grid-template-columns: 292px minmax(0, 1fr); overflow: hidden`):
    - **Left Tiled Window (`292px`) `[ Codex Account Manager ]`:** Beveled toolbar + recessed scroll well (`[data-tm-region="codex-accounts"]`) with platinum account cards (`inset 3px 0 0 #007F66` on active) & recessed `#0A0F0D` 20-seg phosphor LED meters!
    - **Right Tiled Window `[ Codex Process Table ]`:** Beveled Motif filter toolbar + recessed `#F2F2F2` scroll well hosting `.motif-table`.
- **JS Hooks (`17-amiga-workstation.js`):** `overviewLayout` & `codexLayout` (wraps regions in authentic `.tm-nx-window` tiled windows with `#222222` titlebars + `14×14px` beveled window buttons), `renderMeter` (20-segment recessed `#0A0F0D` phosphor LED strip), `renderStatus` (`7×7px` bordered phosphor LED lamp + mono tag).
- **Drawer & Modal:** Tiled platinum NeXTSTEP window (`background: #CCCCCC; border: 1px solid #000000`), `#222222` titlebar with beveled `[×]` close box, `#0A0F0D` phosphor stat registers.

---

### Theme 18 — Apple Liquid Glass (Light · macOS Tahoe) (`18-apple-liquid-glass`)
- **Reference HTML:** `themes/18-apple-liquid-glass.html` + Apple Human Interface Guidelines (Liquid Glass & Pro Studio rules) (header `<header class="glass-shell topbar-capsule">` inside `.tahoe-stage` over daylight sky gradient `#E3ECF7 → #EEF3FA → #F5F7FB`)
- **Palette & Theme Vars:** `--canvas-top: #E3ECF7`, `--canvas-mid: #EEF3FA`, `--canvas-bot: #F5F7FB`, `--glass-shell: rgba(255,255,255,0.66)`, `--glass-card: rgba(255,255,255,0.78)`, `--glass-content: rgba(255,255,255,0.88)` (high-contrast data layer!), `--glass-well: rgba(15,23,42,0.038)`, `--hairline: rgba(15,23,42,0.075)`, `--hairline-strong: rgba(15,23,42,0.13)`, `--rim-specular: inset 0 1px 0 rgba(255,255,255,0.94), inset 1px 0 0 rgba(255,255,255,0.64)`, `--shadow-shell: 0 1px 2px rgba(15,23,42,0.045), 0 12px 30px -14px rgba(15,23,42,0.13)`, `--label: #1D1D1F`, `--label-sec: rgba(29,29,31,0.66)`, `--blue: #007AFF`, `--green: #1F9D45` / `#28CD41`, `--orange: #C86A00` / `#FF9500`, `--red: #D92D20` / `#FF3B30`.
- **Typography (Apple HIG Optical Scale):**
  - `<=19px`: `var(--font-ui)` (`SF Pro Text`), `13px / 1.42`, `letter-spacing: -0.005em`.
  - `>=20px`: `var(--font-display)` (`SF Pro Display`), `weight: 600`, `letter-spacing: -0.025em`..`-0.03em`.
  - All numbers: `font-variant-numeric: tabular-nums; font-feature-settings: "tnum" 1`.
- **Component Geometry (Strict Concentric Radii Law `R_outer = R_inner + padding`):**
  - Outer Liquid Glass Shell: `border-radius: 22px`, `padding: 8px`, `backdrop-filter: blur(24px) saturate(180%)`, `border: 1px solid var(--hairline)`, `box-shadow: var(--rim-specular), var(--shadow-shell)`.
  - Inner Glass Card: `border-radius: 14px` (`22 - 8`), `padding: 12px 13px`, `background: var(--glass-card)`.
  - Inner Control / Input / Button: `border-radius: 9px` (`14 - 5`).
  - `999px` pill ONLY on segmented controls, search pill, and primary action capsules (NEVER badge/tag soup — inline badges use `5px–6px`!).
- **Tab Bar Style (`JS tabBar`):** Floating optical Liquid Glass capsule (`border-radius: 22px; background: rgba(255,255,255,0.72); backdrop-filter: blur(24px) saturate(180%); box-shadow: var(--rim-specular), var(--shadow-shell); padding: 6px 10px; margin-top: 10px`), housing an Apple Pill Segmented Control (`.tm-apple-seg`, `border-radius: 999px; background: var(--glass-well); padding: 3px`); active segment pops white (`rgba(255,255,255,0.96); box-shadow: var(--shadow-pill)`).
- **Meter Style:** Smooth `6px` rounded optical track (`background: var(--glass-well-strong); border-radius: 999px`), pure single-hue semantic Apple fill (`#28CD41` ok, `#FF9500` warn, `#FF3B30` crit, `#007AFF` context/brand — ZERO neon multi-color gradients!).
- **Table Style:** **High-opacity content layer** (`background: rgba(255,255,255,0.88)` — no per-row `backdrop-filter`!), wrapped inside a `22px` outer glass shell (`padding: 8px`), inner `14px` rounded table sheet, `11.5px` secondary-label header, crisp `separator` hairlines.
- **Spacing Density:** Calm macOS Tahoe stage (`padding: 12px 0 32px`, `gap: 14px`, `#tmProviderWorkspace` transparent over the daylight sky canvas!).
- **Spring Motion:** `--spring-snappy: 180ms cubic-bezier(0.22, 1, 0.36, 1)` & `--spring-smooth: 280ms cubic-bezier(0.25, 0.9, 0.3, 1)` (with `transition: none !important` during `.tm-dragging` and `prefers-reduced-motion`).
- **Overview Tab Layout:**
  - **Control Center Bento Top Deck** (`gap: 14px`, transparent workspace):
    - Top Bento Row (`grid-template-columns: minmax(0, 1.58fr) minmax(300px, 1.02fr); gap: 12px; align-items: stretch`):
      - Left `22px` Liquid Glass shell (`padding: 8px`): `[data-tm-region="overview-providers"]` (`14px` concentric provider tiles inside the glass tray!).
      - Right `22px` Liquid Glass shell (`padding: 8px`): `[data-tm-region="overview-recent"]` compact stacked glass activity cards!
    - Middle & Bottom High-Contrast Glass Content Shells (`22px` outer → `14px` `rgba(255,255,255,0.88)` inner sheet): `[data-tm-region="overview-active"]` + `[data-tm-region="overview-cross"]` (`#007AFF` Apple blue AG + `#28CD41` Apple green CDX split).
- **Codex Tab Layout:**
  - Tier 1 (`22px` Liquid Glass Shell, `padding: 8px`): `[data-tm-region="codex-accounts"]` — `14px` concentric glass account cards (active card gets subtle daylight blue tint `linear-gradient(180deg, rgba(255,255,255,0.94), rgba(242,248,255,0.88))` + `var(--blue-border)` + `var(--rim-specular)`), `9px` inner controls, `#007AFF` primary add pill.
  - Tier 2 (`22px` Liquid Glass Shell, `padding: 8px`): Pill segmented filter bar (`All`/`Running`) + `999px` optical search field + high-opacity (`0.88`) `14px` `sessions` table sheet.
- **JS Hooks (`18-apple-liquid-glass.js`):** `tabBar` (wraps tabs in `.tm-apple-seg` pill segmented control inside the floating capsule), `overviewLayout` (Control Center Bento `1.58fr 1.02fr` top deck grouping `providers` left + `recent` right).
- **Drawer & Modal:** Floating `22px` Liquid Glass sheet (`background: rgba(252,253,255,0.88); backdrop-filter: blur(28px) saturate(180%); box-shadow: var(--rim-specular), 0 24px 60px -12px rgba(15,23,42,0.22)`), concentric `14px` stat tiles, `#007AFF` primary pill.

---

### Theme 19 — Apple Liquid Glass Dark (macOS Tahoe Dark) (`19-apple-liquid-glass-dark`)
- **Reference HTML:** `themes/19-apple-liquid-glass-dark.html` + Apple Human Interface Guidelines (Liquid Glass & Pro Studio rules) (header `<header class="glass-shell topbar-capsule">` inside `.tahoe-stage` over space-black `#0C0D10 → #111318 → #16181E` canvas — ZERO Tailwind navy!)
- **Palette & Theme Vars:** `--canvas-top: #0C0D10`, `--canvas-mid: #111318`, `--canvas-bot: #16181E`, `--glass-shell: rgba(28,30,36,0.64)`, `--glass-card: rgba(36,38,46,0.72)`, `--glass-card-hover: rgba(45,48,57,0.84)`, `--glass-content: rgba(24,26,32,0.90)`, `--glass-well: rgba(255,255,255,0.055)`, `--hairline: rgba(255,255,255,0.085)`, `--hairline-strong: rgba(255,255,255,0.155)`, `--rim-specular: inset 0 1px 0 rgba(255,255,255,0.16), inset 1px 0 0 rgba(255,255,255,0.08)`, `--label: #F5F5F7`, `--label-sec: rgba(235,235,245,0.68)`, `--blue: #0A84FF`, `--green: #32D74B`, `--orange: #FF9F0A`, `--red: #FF453A`.
- **Typography & Concentric Radii:** Exact Apple HIG Dark optics (`SF Pro Display` / `SF Pro Text` / `SF Mono`, `tabular-nums`, strict `22px → 14px → 9px` concentric shells, dark glass specular rim `rgba(255,255,255,0.16)`, Apple spring motion).
- **Structural Differentiation from Theme 18 (So 18 and 19 Are ALSO Structurally Distinct!):**
  While preserving 100% authentic macOS Tahoe Dark Liquid Glass material & concentric `22→14→9px` geometry, Theme 19 adopts a **Nocturnal Floating Glass Sidebar Architecture** (like macOS Tahoe System Settings / Control Sidebar) so its region bounding boxes and grid template differ cleanly from Theme 18's top Bento deck:
- **Tab Bar Style (`JS tabBar`):** Left-aligned dark translucent Liquid Glass navigation dock (`border-radius: 22px; background: rgba(28,30,36,0.76); backdrop-filter: blur(24px) saturate(180%); box-shadow: var(--rim-specular), var(--shadow-shell)`), dark segmented capsule where active tab illuminates with `rgba(255,255,255,0.14)` + subtle top specular line.
- **Meter Style:** Smooth `6px` dark glass well (`rgba(255,255,255,0.08); border-radius: 999px`) with Apple HIG Dark semantic fills (`#32D74B` ok, `#FF9F0A` warn, `#FF453A` crit, `#0A84FF` systemBlue).
- **Overview Tab Layout:**
  - **Nocturnal Floating Glass Sidebar Stage** (`grid-template-columns: 356px minmax(0, 1fr); gap: 14px; align-items: start`):
    - **Left Floating Dark Glass Sidebar (`356px`):** Two stacked `22px` translucent glass shells — top `[data-tm-region="overview-providers"]` (vertical stack of `14px` dark glass provider cards) + bottom `[data-tm-region="overview-recent"]` (compact nocturnal feed).
    - **Right Main Content Stage (`1fr`):** High-contrast dark content glass shells (`22px` shell → `14px` `rgba(24,26,32,0.90)` inner sheet) for `[data-tm-region="overview-active"]` + `[data-tm-region="overview-cross"]` (`#0A84FF` blue AG + `#32D74B` green CDX split).
    - Collapses to 1 column at `@container (max-width: 940px)`.
- **Codex Tab Layout:**
  - **Nocturnal Floating Glass Split (`grid-template-columns: 344px minmax(0, 1fr); grid-template-areas: "accounts sessions"; gap: 14px; align-items: start`):**
    - **Left Floating `22px` Dark Glass Rail (`344px`):** `[data-tm-region="codex-accounts"]` vertical stack of `14px` dark glass cards (active card gets subtle anodized dark-blue specular wash `linear-gradient(180deg, rgba(44,48,60,0.90), rgba(28,36,52,0.86))` + `var(--blue-border)`).
    - **Right High-Contrast `22px` Dark Glass Content Sheet:** `[data-tm-region="codex-sessions"]` — pill filter control + dark glass search + `rgba(24,26,32,0.90)` high-legibility sessions table.
- **JS Hooks (`19-apple-liquid-glass-dark.js`):** `tabBar` (dark Tahoe segmented dock), `overviewLayout` (left `356px` floating dark glass sidebar + right primary stage).
- **Drawer & Modal:** Dark Tahoe glass sheet (`background: rgba(26,28,34,0.90); backdrop-filter: blur(28px) saturate(180%); border: 1px solid rgba(255,255,255,0.12); box-shadow: var(--rim-specular), 0 24px 64px rgba(0,0,0,0.68)`).

---

### Theme 20 — Apple Pro Studio / Xcode Instruments (`20-apple-pro-studio`)
- **Reference HTML:** `themes/20-apple-pro-studio.html` + Apple Human Interface Guidelines (Liquid Glass & Pro Studio rules) (header `<header class="transport-bar">` inside `100vh` locked `.studio-console`)
- **Palette & Theme Vars:** `--chassis: #0E0F12`, `--rack: #16181D`, `--rack-deep: #121419`, `--well: #1E2027`, `--lcd-bg: #0A0B0E`, `--ctrl-bg: #262933`, `--row-even: #13151A`, `--row-odd: #16181E`, `--row-hover: #1E222B`, `--row-selected: rgba(10,132,255,0.19)`, `--hairline: rgba(255,255,255,0.075)`, `--hairline-strong: rgba(255,255,255,0.13)`, `--bevel-top: inset 0 1px 0 rgba(255,255,255,0.08)`, `--bevel-recess: inset 0 1px 2px rgba(0,0,0,0.48), 0 1px 0 rgba(255,255,255,0.05)`, `--label: #F5F5F7`, `--label-sec: rgba(235,235,245,0.68)`, `--label-ter: rgba(235,235,245,0.42)`, `--blue: #0A84FF`, `--green: #32D74B`, `--orange: #FF9F0A`, `--red: #FF453A`, `--led-off: #232630`.
- **Typography:** Tight Pro Studio `SF Pro Text` (`12px / 1.38`) + `SF Mono` (`10px–11px`, `tabular-nums`, uppercase `letter-spacing: 0.07em` on rack headers).
- **Component Geometry (Strict Tight Pro Radii `10px → 7px → 5px` — ZERO PILLS!):**
  - Outer Rack: `10px` (or flush console borders inside `100vh` console), Inner Channel Well: `7px`, Inner Controls/Buttons/Segments: `5px` (`3px–4px` micro tags — **NEVER `999px` pill buttons!**).
  - Raised machined controls carry `box-shadow: var(--bevel-top)` + dark anodized gradient (`linear-gradient(180deg, #2B2F3B 0%, #22252F 100%)`).
  - Recessed data/LCD wells carry `background: var(--lcd-bg)` + `box-shadow: var(--bevel-recess)`.
- **Tab Bar Style (`JS tabBar`):** Anodized Pro Console mode strip (`height: 36px; background: var(--rack-deep); border-bottom: 1px solid var(--hairline-strong); padding: 0 12px; gap: 10px`) featuring a recessed `#0A0B0E` **Pro Segmented Control** (`.tm-pro-seg`, `border-radius: 5px; box-shadow: var(--bevel-recess); padding: 2px`), active segment raises with `background: var(--ctrl-bg); box-shadow: var(--bevel-top); border-radius: 4px` + a live `7px` status LED (`#32D74B` glow) + a right-side recessed LCD readout pill showing total running sessions!
- **Meter Style (`JS renderMeter`):** **16-Segment Discrete Precision LED Strip** (`.tm-pro-led`, `grid-template-columns: repeat(16, 1fr)`, `gap: 1.5px`, `height: 7px`, `padding: 1px`, `background: var(--lcd-bg)`, `border-radius: 2px`, `border: 1px solid rgba(255,255,255,0.05)`; lit LEDs `#32D74B` ok / `#0A84FF` blue context / `#FF9F0A` warn / `#FF453A` crit, unlit `#232630`).
- **Table Style:** Dense `.trace-table` inside `100vh` Instruments console — `#13151A`/`#16181E` zebra striping, `#121419` sticky header (`10px` uppercase mono), `rgba(10,132,255,0.19)` row selection highlight, tight `7px 8px` cell density.
- **Spacing Density:** **`100vh` Locked Anodized Studio Console** (`#tmProviderWorkspace` fills remaining height inside `.studio-console`, `overflow: hidden` on desktop, upper meter rack + lower scrollable split panes!).
- **Signature Elements:** `#0E0F12` anodized space-black chassis, recessed `#0A0B0E` LCD wells (`--bevel-recess`), `1px` top specular bevel (`--bevel-top`), **16-segment discrete LED meters**, `10→7→5px` tight pro radii (zero pills!), docked right Instruments inspector column.
- **Overview Tab Layout (`JS overviewLayout`):**
  - **`100vh` Locked 2-Zone Instruments Console** (`padding: 0; max-width: none; gap: 0; height: 100%; grid-template-rows: auto minmax(0, 1fr); overflow: hidden`):
    - **Zone 1 (Top Machined Meter Rack, `background: var(--rack-deep); border-bottom: 1px solid var(--hairline-strong); padding: 10px 12px`):** `[data-tm-region="overview-providers"]` — horizontal 3-channel anodized strip (`background: var(--rack); border-radius: 7px; box-shadow: var(--bevel-top)`) with 16-segment LED meters!
    - **Zone 2 (Lower Instruments Split, `grid-template-columns: minmax(0, 1fr) 368px; min-height: 0; overflow: hidden`):**
      - Left Trace Pane (`overflow-y: auto; background: var(--chassis)`): `[data-tm-region="overview-active"]` + `[data-tm-region="overview-cross"]` (`#0A84FF` blue AG + `#32D74B` green CDX recessed track).
      - Right Docked Console Inspector (`368px`, `background: var(--rack); border-left: 1px solid var(--hairline-strong); overflow-y: auto`): `[data-tm-region="overview-recent"]` (vertical stack of dark `#1E2027` inspector wells!).
- **Codex Tab Layout (`JS codexLayout`):**
  - **`100vh` Locked 2-Zone Instruments Console** (`padding: 0; max-width: none; gap: 0; height: 100%; grid-template-rows: auto minmax(0, 1fr); overflow: hidden`):
    - **Zone 1 (Top Machined Account Channel Rack, `background: var(--rack-deep); border-bottom: 1px solid var(--hairline-strong); padding: 10px 12px`):** `[data-tm-region="codex-accounts"]` — 4-up anodized channel strips (`border-radius: 7px; max-height: 196px; overflow-y: auto`, active channel highlighted in `linear-gradient(180deg, #1B212E, #161A23)` + `#0A84FF` hairline border, 16-segment discrete LED meters!).
    - **Zone 2 (Full-Height Trace Table Pane, `display: flex; flex-direction: column; min-height: 0; overflow: hidden`):** Recessed Pro Segmented filter bar + recessed `#0A0B0E` search well + independently scrollable dense zebra `.trace-table`.
- **JS Hooks (`20-apple-pro-studio.js`):** `renderMeter` (16-segment discrete LED strip), `tabBar` (recessed Pro Segmented control + right LCD live counter), `overviewLayout` (2-zone top meter rack + lower `1fr 368px` Instruments split), `codexLayout` (2-zone top scrollable channel rack + lower full-height trace pane).
- **Drawer & Modal:** Anodized `#16181D` Instruments inspector dock (`border-left: 1px solid rgba(255,255,255,0.13); border-radius: 0`), `#0A0B0E` recessed stat LCD wells, `5px` machined buttons.

---

## Part 3 — Structural Distinctness Verification Matrix

QA (`@qa`) checks that NO pair of themes shares near-identical structural signatures (`grid-template`, `font-family` set, `border-radius` set, region bounding boxes). Summary of distinct architectural families across all 20 themes:

| Theme | Layout Topology (Overview / Codex) | Primary Font Identity | Radius Signature | Meter Craft |
|---|---|---|---|---|
| `01` Swiss | 1-col archival ruled ledger (gap:0 3-col bar) / Flush ticket strip + ruled sheet | Georgia Serif + Sans + Mono | `0px` | 20-tick ruler |
| `02` Linear | `316px` left rail + main / `316px` left account rail + full-height table | Inter Sans (`12.5px`) + Mono | `4px` / `3px` | 4px flat bar |
| `03` Bloomberg | Zero-gap `1px` matrix (`1.5fr / 0.85fr`) / Zero-gap slot matrix + 5px table | 100% Monospace UPPERCASE | `0px` | ASCII `[████░░]` |
| `04` TE | Recessed `MOD-01..04` aluminum bays (`1.3fr / 0.9fr`) / Cartridge bank + tape | Helvetica + Mono bay stamps | `2px` (`0 2px 0` shadow) | 20-seg recessed LCD |
| `05` Nordic | Unified 1-piece white ledger + `1.38fr / 1fr` / Active summary ribbon + underline tabs | Clean Sans (`13.5px`) | `8px` / `6px` | 5px cobalt rounded |
| `06` Brutalist | Edge-to-edge `2px` blueprint (`1.35fr / 0.9fr`) + `BÖLÜM` bars / Flush `1.5px` cells | Heavy Sans + 900-wt Mono | `0px` (`3px 3px 0` btn) | 45° diagonal hatch |
| `07` macOS | `100vh` `280px` left source sidebar + bottom dock / `100vh` `272px` sidebar + zebra | SF Pro Text (`12.5px`) | `6px` / `5px` / `4px` | 5px native OS bar |
| `08` Cockpit | Unified top espresso ribbon + `1.55fr / 0.85fr` / **Horizontal accordion account deck** | Georgia Serif + Warm Sans | `6px` / `4px` | 7px copper/sage bar |
| `09` Classic | Elevated `12px` rounded cards + emerald wash / Nested `#0B0F17` cards in `#151E2E` shell | Sans (`14px`) + Mono | `12px` / `10px` / `999px` | 7px pill-round bar |
| `10` Washi | `64px` vertical spine + `30% / 70%` Daifukucho spread / Hanko slips (`#B8332A` seal ONLY) | Hiragino Mincho / Georgia | `0px` (dotted rules) | 24-tooth comb |
| `11` Apollo | `32px` CRT grid + `+` crosshair `58% / 42%` FIDO bays / `CH-01..N` latched strip | 100% Mono + NASA Sans tags | `0px` (double outline) | Dual-scale SVG reticle |
| `12` Tufte | **Zero boxes!** `1fr / 330px` prose + right margin sidenotes / `1fr / 310px` booktabs | Palatino Serif (`14.5px`) | `0px` (booktabs only) | `0·50·100` SVG dot-dash |
| `13` Bauhaus | `46px` `90°`-rotated vertical spine bands (`1.25/1/0.95fr`) / 2 spined bands + geo glyphs | Futura / Geometric Sans | `0px` (`3px` black beams) | Solid primary color block |
| `14` E-Ink | 0-hue 4-grey folio (`62% / 38%`), zero motion / `2×2` dithered e-paper grid | Georgia Serif + Mono | `0px` (1-bit dither) | 10-cell dither battery |
| `15` SCADA | Interactive SVG busbar mimic + `1.45fr / 0.85fr` HMI / Interactive `Q01..QN` breaker SVG | ISA-101 Sans + Mono tags | `0px` (etched bevels) | 10-seg ISA process bar |
| `16` Atelier | **Split-Horizon** dark pine top + brass bar + warm linen bottom (Overview & Codex) | Palatino Italic + Optima | `0px` (`3px double` rule) | 10%-graduated burette |
| `17` NeXTSTEP | `100vh` tiled `#222222`-titlebar windows over `2px` stipple / `292px` + `1fr` tiled windows | Classic Helvetica + Lucida | `0px` (`1px` 3D bevel) | 20-seg `#0A0F0D` phosphor |
| `18` Glass Light | Control Center Bento (`1.58fr / 1.02fr`) over daylight sky / Concentric floating glass tiers | SF Pro Display / Text | `22→14→9px` (+ `999px` seg) | 6px Apple semantic bar |
| `19` Glass Dark | **Nocturnal `356px` left glass sidebar** + stage / **`344px` left dark glass rail** + sheet | SF Pro Display / Text | `22→14→9px` (+ `999px` seg) | 6px Dark HIG bar |
| `20` Pro Studio | `100vh` top meter rack + `1fr / 368px` Instruments dock / `100vh` top rack + trace table | SF Pro Text (`12px`) + Mono | `10→7→5px` (zero pills!) | 16-seg discrete LED |
