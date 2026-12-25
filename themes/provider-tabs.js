/* Token Monitor · Provider navigation, live local telemetry, and extensible per-theme skin architecture. */
(() => {
  "use strict";
  if (window.TM_PROVIDER_TABS && window.TM_PROVIDER_TABS.__loaded) return;

  const THEME_SLUGS = {
    "01": "01-swiss-editorial",
    "02": "02-linear-graphite",
    "03": "03-bloomberg-terminal",
    "04": "04-teenage-engineering",
    "05": "05-nordic-daylight",
    "06": "06-brutalist-mono",
    "07": "07-macos-native",
    "08": "08-solarized-cockpit",
    "09": "09-classic",
    "10": "10-japanese-washi",
    "11": "11-nasa-apollo-fido",
    "12": "12-tufte-sparkline",
    "13": "13-bauhaus-atelier",
    "14": "14-eink-carta",
    "15": "15-scada-isometric",
    "16": "16-french-atelier-zine",
    "17": "17-amiga-workstation",
    "18": "18-apple-liquid-glass",
    "19": "19-apple-liquid-glass-dark",
    "20": "20-apple-pro-studio"
  };

  const TABS = ["overview", "antigravity", "codex", "claude"];
  const PROVIDERS = TABS.slice(1);
  const QUERY = "?limit=60&range=7d&provider=antigravity";
  const offline = location.protocol === "file:";
  const currentScriptEl = document.currentScript;

  const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
  function write(key, value) {
    try { localStorage.setItem(key, value); } catch { /* Private browsing. */ }
  }
  const validOrder = v => Array.isArray(v) && v.length === 4 && TABS.every(k => v.includes(k));
  let order = TABS.slice();
  try {
    const saved = JSON.parse(read("tm_tab_order"));
    if (validOrder(saved)) order = saved;
  } catch { /* Ignore damaged preferences. */ }
  let active = read("tm_active_tab");
  if (!TABS.includes(active)) active = "overview";
  const CROSS_METRICS = ["net", "weighted", "raw"];
  let crossMetric = read("tm_cross_metric");
  if (!CROSS_METRICS.includes(crossMetric)) crossMetric = "net";

  let header, bar, workspace, drawer, sourcesModal, switchModal, lang;
  let currentThemeId = "02", currentThemeSlug = THEME_SLUGS["02"];
  let snapshot = {}, received = false, tabTouched = false, orderTouched = false;
  // When the snapshot's serverEpoch arrived, on a clock that ignores changes to the system time.
  const nowMono = () => typeof performance !== "undefined" && typeof performance.now === "function" ? performance.now() : Date.now();
  let snapshotAt = 0;
  let drag = null, pendingRender = false, editor = null, saving = false, editError = false;
  let query = "", codexFilter = "all", detail = null, connectionError = false;
  // Claude keeps its own search, filter, and calibration bar draft state.
  let claudeQuery = "", claudeFilter = "all";
  let claudeCal = { accountId: "", remaining5hPct: "", remaining7dPct: "" };
  let claudeObsOpen = false;
  const expanded = new Set();
  const expandedCross = new Set();
  let highlightTimer;
  const hidden = new Set();

  // --- Skin Registry (supports both TMProviderSkins.register("NN", def) and TMProviderSkins["NN"] = def) ---
  const skinStore = new Map();
  function normalizeThemeKey(raw) {
    if (raw == null) return "";
    const str = String(raw).trim();
    const numPart = str.split("-")[0];
    return /^\d+$/.test(numPart) ? numPart.padStart(2, "0") : str;
  }
  function notifySkinUpdated(id) {
    if (normalizeThemeKey(id) !== currentThemeId) return;
    if (bar && workspace) {
      barMarkup = "";
      pageMarkup = "";
      render();
      if (detail) renderDetail();
      if (sourceEditor) renderSourcesModal();
    }
  }
  const existingSkins = (window.TMProviderSkins && typeof window.TMProviderSkins === "object")
    ? window.TMProviderSkins : {};
  const skinRegistry = Object.assign(existingSkins, {
    register(id, def) {
      const key = normalizeThemeKey(id);
      if (!key || !def || typeof def !== "object") return;
      skinStore.set(key, def);
      skinRegistry[key] = def;
      if (THEME_SLUGS[key]) skinRegistry[THEME_SLUGS[key]] = def;
      notifySkinUpdated(key);
    },
    get(id) {
      const key = normalizeThemeKey(id ?? currentThemeId);
      const slug = THEME_SLUGS[key];
      const direct = skinStore.get(key) || skinRegistry[key] || (slug && skinRegistry[slug]);
      return direct && typeof direct === "object" && !direct.register ? direct : null;
    },
    getThemeInfo() {
      return { id: currentThemeId, slug: currentThemeSlug };
    }
  });
  window.TMProviderSkins = skinRegistry;
  // Ingest any pre-registered skins attached before provider-tabs.js loaded.
  for (const [k, v] of Object.entries(existingSkins)) {
    if (v && typeof v === "object" && !v.register && /^(\d\d)(?:-[\w-]+)?$/.test(k)) {
      skinStore.set(normalizeThemeKey(k), v);
    }
  }
  const activeSkin = () => skinRegistry.get(currentThemeId);

  const list = value => Array.isArray(value) ? value : [];
  const escapes = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  // For values the user can edit or search with: never translated.
  const escRaw = value => String(value ?? "").replace(/[&<>"']/g, ch => escapes[ch]);
  // The server writes these defaults in Turkish, and i18n.js skips the provider views.
  const serverText = new Map([["Alt Ajan", "Subagent"], ["Swarm İşçisi", "Swarm Worker"], ["Özel Limit", "Custom Limit"]]);
  const localText = text => lang !== "en" ? text : text.split(" · ").map(part =>
    serverText.get(part) || part.replace(/^Hesap (\d+)(?= \(Active\)$|$)/, "Account $1")).join(" · ");
  const esc = value => escRaw(localText(String(value ?? "")));
  const num = value => value == null || value === "" || !Number.isFinite(Number(value)) ? null : Number(value);
  const clamp = value => Math.min(100, Math.max(0, num(value) ?? 0));
  const t = (tr, en) => lang === "en" ? en : tr;
  const locale = () => t("tr-TR", "en-US");
  const formats = new Map();
  function fmt(value) {
    if (num(value) == null) return "—";
    if (!formats.has(lang)) formats.set(lang, new Intl.NumberFormat(locale()));
    return formats.get(lang).format(num(value));
  }
  function fmtCompact(value) {
    const n = num(value);
    if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
    if (n >= 1e3) return (n / 1e3).toFixed(n >= 1e5 ? 0 : 1) + "K";
    return fmt(n);
  }
  function fmtUsd(value) {
    const n = num(value);
    if (n == null) return "";
    if (n === 0) return "$0.00";
    return "$" + n.toFixed(n < 0.01 ? 4 : 2);
  }
  const pct = value => num(value) == null ? "—" : (Math.round(clamp(value) * 10) / 10) + "%";
  function language() {
    const value = window.AG_I18N?.getLang?.() || read("ag_lang") || document.documentElement.lang || "tr";
    return /^en\b/i.test(value) ? "en" : "tr";
  }
  function label(key) {
    return key === "overview" ? t("Genel Bakış", "Overview") : providerMeta(key).label;
  }
  // `cls` and `open` are the hooks theme skins style; other providers use the generic ones.
  const BUILTIN_META = {
    antigravity: { label: "Antigravity", short: "AG", cls: "tm-ag-segment", open: "data-open-ag" },
    codex: { label: "Codex", short: "CDX", cls: "tm-cdx-segment", open: "data-open" },
    claude: { label: "Claude", short: "CLD", cls: "tm-cld-segment", open: "data-open-claude" }
  };
  const FALLBACK_COLORS = ["#5B7C99", "#8A7A3D", "#4F8A6B", "#9A5F7A", "#6F6BA8", "#A0673F"];
  function providerMeta(id) {
    const key = String(id ?? ""), known = Object.hasOwn(BUILTIN_META, key) ? BUILTIN_META[key] : null;
    const all = snapshot.providerMeta;
    const served = (Array.isArray(all) ? all.find(m => m?.id === key) : all?.[key]) || snapshot.providers?.items?.[key] || {};
    const name = known?.label || served.displayName || served.label ||
      key.split(/[-_\s]+/).filter(Boolean).map(w => w[0].toUpperCase() + w.slice(1)).join(" ") || "AI";
    const hash = Array.from(key).reduce((sum, ch) => sum + ch.codePointAt(0), 0);
    return {
      id: key, label: name,
      short: known?.short || served.shortCode || name.replace(/[^\p{L}\p{N}]/gu, "").slice(0, 3).toUpperCase() || "AI",
      color: /^#[0-9a-f]{6}$/i.test(served.color || "") ? served.color : FALLBACK_COLORS[hash % FALLBACK_COLORS.length]
    };
  }
  function providerState() {
    const p = snapshot.providers;
    const visibleProviders = Array.isArray(p?.visibleProviders)
      ? [...new Set(p.visibleProviders.filter(key => PROVIDERS.includes(key)))] : PROVIDERS;
    const singleProviderMode = Boolean(p?.singleProviderMode) || visibleProviders.length === 1;
    const primaryProvider = visibleProviders.includes(p?.primaryProvider)
      ? p.primaryProvider : visibleProviders[0] || "antigravity";
    const allowed = !orderTouched && Array.isArray(p?.visibleTabs) ? p.visibleTabs : null;
    const visibleTabs = singleProviderMode ? [primaryProvider] : order.filter(key =>
      (key === "overview" || visibleProviders.includes(key)) && (!allowed || allowed.includes(key)));
    if (!visibleTabs.length) visibleTabs.push("overview");
    const effectiveActiveTab = visibleTabs.includes(p?.effectiveActiveTab) ? p.effectiveActiveTab : visibleTabs[0];
    return {visibleProviders, singleProviderMode, primaryProvider, visibleTabs, effectiveActiveTab};
  }
  function epoch(value) {
    const n = num(value);
    if (n != null) return n > 1e11 ? n / 1000 : n;
    return Date.parse(value || "") / 1000 || 0;
  }
  const updated = s => epoch(s.updatedAt || s.updatedEpoch || s.effectiveUpdateEpoch || s.updateEpoch || s.metrics?.lastActivityEpoch);
  function relative(s) {
    const at = updated(s);
    if (!at) return "—";
    const seconds = Math.max(0, Date.now() / 1000 - at);
    if (seconds < 60) return t("Şimdi", "Now");
    const [div, unit] = seconds < 3600 ? [60, t("dk", "m")] :
      seconds < 86400 ? [3600, t("sa", "h")] : [86400, t("g", "d")];
    return Math.floor(seconds / div) + " " + unit + t(" önce", " ago");
  }

  function themeId() {
    const source = document.querySelector("script[data-theme-id]")?.dataset.themeId ||
      new URLSearchParams(location.search).get("theme") ||
      location.pathname.match(/(\d\d-[\w-]+)\.html/i)?.[1] || read("ag_ui_theme") || "02";
    const id = String(source).split("-")[0].padStart(2, "0");
    return THEME_SLUGS[id] ? id : "02";
  }
  function resolveBaseDir() {
    try {
      if (currentScriptEl && currentScriptEl.src) {
        return currentScriptEl.src.replace(/[^/?#]+([?#].*)?$/, "");
      }
    } catch { /* ignore */ }
    try {
      const scripts = document.getElementsByTagName("script");
      for (let i = scripts.length - 1; i >= 0; i--) {
        const sSrc = scripts[i].src || "";
        if (sSrc.includes("provider-tabs.js")) return sSrc.replace(/[^/?#]+([?#].*)?$/, "");
      }
    } catch { /* ignore */ }
    if (offline) {
      const p = (location.pathname || "").replace(/\\/g, "/").toLowerCase();
      return p.includes("/themes/") ? "./" : "./themes/";
    }
    return "/themes/";
  }

  function applyThemeAttributes() {
    const hosts = [bar, workspace, drawer, sourcesModal, switchModal].filter(Boolean);
    document.documentElement.dataset.tmTheme = currentThemeId;
    document.documentElement.dataset.tmSlug = currentThemeSlug;
    document.documentElement.dataset.tmActiveTab = active;
    for (const el of hosts) {
      el.dataset.tmRoot = "1";
      el.dataset.tmTheme = currentThemeId;
      el.dataset.tmSlug = currentThemeSlug;
      el.dataset.tmActiveTab = active;
    }
  }

  function loadThemeSkin() {
    const baseDir = resolveBaseDir();
    const head = document.head || document.documentElement;
    if (!head) return;
    const cssHref = baseDir + "provider-skins/" + currentThemeSlug + ".css";
    const jsSrc = baseDir + "provider-skins/" + currentThemeSlug + ".js";

    const existingCss = document.getElementById("tmProviderSkinCss");
    if (!existingCss || existingCss.dataset.tmSkinCss !== currentThemeId) {
      existingCss?.remove();
      const link = document.createElement("link");
      link.id = "tmProviderSkinCss";
      link.rel = "stylesheet";
      link.dataset.tmSkinCss = currentThemeId;
      link.href = cssHref;
      link.onload = () => {
        for (const el of [bar, workspace, drawer, sourcesModal, switchModal]) {
          if (el) el.dataset.tmSkinCssLoaded = "1";
        }
      };
      link.onerror = () => { /* Graceful fallback to structural base CSS. */ };
      head.appendChild(link);
    }

    const existingJs = document.getElementById("tmProviderSkinJs");
    if (!existingJs || existingJs.dataset.tmSkinJs !== currentThemeId) {
      existingJs?.remove();
      const script = document.createElement("script");
      script.id = "tmProviderSkinJs";
      script.dataset.tmSkinJs = currentThemeId;
      script.src = jsSrc;
      script.async = true;
      script.onload = () => {
        for (const el of [bar, workspace, drawer, sourcesModal, switchModal]) {
          if (el) el.dataset.tmSkinJsLoaded = "1";
        }
        notifySkinUpdated(currentThemeId);
      };
      script.onerror = () => { /* Optional JS module absent; CSS + default semantic markup remain active. */ };
      head.appendChild(script);
    }
  }

  // Fallback token sampling from the active theme so unskinned/loading states stay readable and contrast-safe.
  const rgb = c => "rgb(" + c.slice(0, 3).join(",") + ")";
  const mix = (a, b, amount) => a.slice(0, 3).map((v, i) => Math.round(v + (b[i] - v) * amount));
  function luminance(c) {
    const [r, g, b] = c.map(v => v / 255).map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b;
  }
  function skin() {
    if (!header || !bar || !workspace) return;
    currentThemeId = themeId();
    currentThemeSlug = THEME_SLUGS[currentThemeId] || "02-linear-graphite";
    applyThemeAttributes();

    const id = currentThemeId, ink = id === "14", glass = id === "18" || id === "19";
    const root = getComputedStyle(document.documentElement);
    const body = getComputedStyle(document.body), top = getComputedStyle(header);
    const prop = (...keys) => keys.map(k => root.getPropertyValue("--" + k).trim()).find(Boolean);
    const probe = document.createElement("span");
    probe.hidden = true;
    header.appendChild(probe);
    function color(value, base) {
      if (!value || !CSS.supports("color", value)) return null;
      probe.style.setProperty("color", value, "important");
      const css = getComputedStyle(probe).color;
      if (!css.startsWith("rgb")) return null;
      const c = css.match(/[\d.]+/g).map(Number);
      return c[3] === 0 ? null : c.length === 3 ? c : base ? mix(base, c, c[3]) : null;
    }
    const white = [255, 255, 255], black = [0, 0, 0];
    const canvas = color(body.backgroundColor) || color(root.backgroundColor) ||
      color(prop("bg", "canvas-mid", "win-bg")) || (luminance(color(body.color) || black) > .45 ? black : white);
    const bg = ink ? [236, 234, 226] : color(prop("bg", "canvas-mid", "win-bg", "pine-deep", "platinum", "chassis")) || canvas;
    const dark = luminance(bg) < .179;
    const solid = dark ? white : black;
    const surfaceColor = prop("surface", "panel", "panel-bg", "card", "glass-card", "surface-2", "pine-card",
      "sheet", "bg-panel", "module", "espresso", "bg-card", "rice", "crt-bay", "paper-tint",
      "gypsum-bright", "hmi-panel", "platinum-light", "rack");
    let surface = ink ? bg : color(surfaceColor, bg) || color(top.backgroundColor, bg) || mix(bg, solid, .04);
    if (Math.abs(luminance(surface) - luminance(bg)) > .19) surface = mix(bg, solid, .04);
    const wash = mix(surface, solid, .055);
    const ratio = (a, b) => (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    function readable(candidate) {
      if (ink) return [25, 25, 24];
      for (let i = 0; i <= 20; i++) {
        const c = mix(candidate || solid, solid, i / 20);
        if ([bg, surface, wash].every(base => ratio(luminance(base), luminance(c)) >= 4.5)) return c;
      }
      return solid;
    }
    const fg = readable(color(prop("text", "fg", "cream-on-pine", "ink", "label"), bg) || color(body.color, bg));
    const muted = readable(color(prop("muted", "text-sec", "text-dim", "label-sec", "pistachio-dim",
      "ink-sec", "hmi-muted", "vector-mid"), bg) || mix(bg, fg, .65));
    const accent = readable(color(prop("accent", "blue", "brass-light", "vermilion", "orange", "copper",
      "emerald", "hanko", "gold", "crimson", "cobalt", "isa-energized", "phosphor", "amber"), bg) || color(top.color, bg) || fg);
    const high = Math.max(...accent), range = high - Math.min(...accent);
    const complement = range < 32 ? (dark ? [46, 201, 234] : [0, 100, 182]) :
      accent.map(channel => Math.round(255 * (high - channel) / range));
    const accent2 = ink ? black : readable(complement);
    const accent3 = readable([201, 111, 50]), warn = readable([200, 58, 44]);
    const line = ink ? fg : color(prop("border", "line", "hairline-strong", "pine-line", "rule"), surface) || mix(surface, fg, .2);
    const radius = ["01", "03", "06", "10", "11", "12", "13", "14", "15", "16", "17"].includes(id) ? 0 : glass ? 14 : 8;
    const vars = {
      bg: rgb(bg), fg: rgb(fg), muted: rgb(muted), accent: rgb(accent), accent2: rgb(accent2), accent3: rgb(accent3), warn: rgb(warn), line: rgb(line),
      surface: glass ? "rgba(" + surface.join(",") + ",.84)" : rgb(surface),
      wash: rgb(ink ? bg : wash), track: rgb(mix(surface, fg, .18)),
      radius: radius + "px", small: Math.round(radius * .72) + "px",
      font: prop("font", "font-ui", "font-sans", "sans") || body.fontFamily,
      mono: prop("mono", "font-mono") || "ui-monospace, Consolas, monospace"
    };
    probe.remove();
    for (const el of [bar, workspace, drawer, sourcesModal, switchModal]) {
      el.dataset.skin = ink ? "ink" : glass ? "glass" : "plain";
      el.dataset.tmMode = dark ? "dark" : "light";
      el.style.colorScheme = dark ? "dark" : "light";
      for (const [k, v] of Object.entries(vars)) el.style.setProperty("--tm-" + k, v);
    }
  }

  // Minimal structural base CSS only — low specificity ([data-tm-root]) so per-theme skin CSS
  // loaded afterwards in themes/provider-skins/NN-<slug>.css overrides every visual & layout property cleanly.
  function styles() {
    if (document.getElementById("tmProviderBaseCss")) return;
    const style = document.createElement("style");
    style.id = "tmProviderBaseCss";
    style.textContent = `
.tm-hidden-by-tabs {display:none!important}
[data-tm-host][hidden] {display:none!important}
@keyframes tmBeat {50% {opacity:.32}}
@keyframes tmEnter {from {transform:translateX(32px);opacity:0}}

/* Structural containment & protective reset against bare theme HTML element rules */
[data-tm-root] {min-width:0;max-width:100%;box-sizing:border-box;color:var(--tm-fg);font:13px/1.45 var(--tm-font);
  font-variant-numeric:tabular-nums;letter-spacing:normal;text-transform:none;text-align:left;overflow-x:hidden}
[data-tm-root] *, [data-tm-root] *::before, [data-tm-root] *::after {box-sizing:border-box;min-width:0}
[data-tm-root] :is(button,input,select,form,h2,h3,p,code,table,thead,tbody,tr,td,th,section,article,aside) {all:revert;
  box-sizing:border-box;margin:0;min-width:0;color:inherit;font:inherit;font-variant-numeric:inherit;
  letter-spacing:inherit;text-align:inherit}
[data-tm-root] :is(button,input) {appearance:none;background:transparent;border:0;border-radius:var(--tm-small);padding:0}
[data-tm-root] button, [data-tm-root] [data-open], [data-tm-root] [data-open-ag], [data-tm-root] [data-open-claude] {cursor:pointer}
[data-tm-root] button:disabled {opacity:.52;cursor:default}
[data-tm-root] :focus-visible {outline:2px solid var(--tm-accent);outline-offset:-2px}
[data-tm-root] svg {display:block;flex:none;max-width:100%}
[data-tm-root] svg.tm-svg-icon {pointer-events:none}
[data-tm-root] span.ag-info-btn {opacity:1}

/* Structural primitives */
[data-tm-root] h2 {font-size:15px;font-weight:650}
[data-tm-root] h3 {font-size:13.5px;font-weight:650}
[data-tm-root] strong {font-weight:650}
[data-tm-root] code, [data-tm-root] .tm-number {font-family:var(--tm-mono);overflow-wrap:anywhere}
[data-tm-root] .tm-dim {font-size:12px;color:var(--tm-muted)}
[data-tm-root] .tm-flex, [data-tm-root] .tm-between, [data-tm-root] .tm-controls, [data-tm-root] .tm-inline {display:flex;align-items:center;gap:8px}
[data-tm-root] .tm-between {justify-content:space-between}
[data-tm-root] .tm-inline {display:inline-flex;gap:5px}
[data-tm-root] .tm-controls {flex-wrap:wrap}
[data-tm-root] .tm-grow {flex:1 1 auto}
[data-tm-root] .tm-stack {display:grid;align-content:start;gap:12px}
[data-tm-root] .tm-section {display:grid;align-content:start;gap:10px}
[data-tm-root] .tm-section-head {display:flex;align-items:center;gap:8px;flex-wrap:wrap}
[data-tm-root] .tm-cut {display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
[data-tm-root] .tm-wrap {overflow-wrap:anywhere}
[data-tm-root] .tm-right {text-align:right}

/* Minimal structural controls & badges */
[data-tm-root] .tm-tag, [data-tm-root] .tm-live {display:inline-flex;align-items:center;gap:5px;padding:2px 7px;flex:none;
  border-radius:var(--tm-small);background:var(--tm-wash);font-size:11px;line-height:1.45;font-weight:600}
[data-tm-root] .tm-live {color:var(--tm-accent)}
[data-tm-root] .tm-dot {display:inline-block;width:6px;height:6px;border-radius:50%;flex:none;background:currentColor;
  animation:tmBeat 1.8s ease-in-out infinite}
[data-tm-root] .tm-btn, [data-tm-root] .tm-icon, [data-tm-root] input, [data-tm-root] select {display:inline-flex;align-items:center;justify-content:center;
  gap:6px;padding:5px 10px;min-height:30px;border:1px solid var(--tm-line);background:var(--tm-surface);font-size:12px;font-weight:550}
[data-tm-root] .tm-icon {padding:4px;width:28px;min-height:28px;flex:none;border-color:transparent;background:transparent}
[data-tm-root] .tm-btn[aria-pressed=true], [data-tm-root] .tm-primary {border-color:var(--tm-accent);color:var(--tm-accent)}
[data-tm-root] input, [data-tm-root] select {background:var(--tm-bg);flex:1 1 130px;font-weight:400}
[data-tm-root] select {border-radius:var(--tm-small);max-width:100%}
[data-tm-root] input::placeholder {color:var(--tm-muted);opacity:1}
[data-tm-root] .tm-filter {display:flex;gap:4px}
[data-tm-root] .tm-search {max-width:340px;flex:1 1 200px}

/* Drag & drop structural hooks */
[data-tm-root] .tm-grip {cursor:grab;color:var(--tm-muted)}
[data-tm-root] [draggable=true] {-webkit-user-drag:element;user-select:none}
[data-tm-root] [data-drop] {box-shadow:inset 3px 0 var(--tm-accent)}
[data-tm-root] [data-drop=after] {box-shadow:inset -3px 0 var(--tm-accent)}
[data-tm-root] .tm-dragging {opacity:.5}

/* Host containers */
[data-tm-host=bar] {display:flex;flex:0 0 auto;align-items:stretch;gap:3px;padding:0 clamp(6px,1.5vw,20px);
  border-bottom:1px solid var(--tm-line);background:var(--tm-surface);container-type:inline-size}
[data-tm-host=bar] .tm-tab {display:flex;align-items:center;justify-content:center;gap:7px;min-height:40px;
  padding:6px clamp(6px,1.15vw,16px);color:var(--tm-muted);font-weight:600;border-radius:0;border-bottom:2px solid transparent}
[data-tm-host=bar] .tm-tab[aria-current=page] {color:var(--tm-accent);border-bottom-color:currentColor}
[data-tm-host=workspace] {flex:1 1 auto;min-height:0;overflow-y:auto;background:var(--tm-bg);container-type:inline-size}
[data-tm-root] .tm-notice-bar {padding:8px clamp(12px,2vw,24px);border-bottom:1px solid var(--tm-line)}

/* Structural page & grid layout */
[data-tm-root] .tm-page {display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:20px;
  padding:clamp(12px,2vw,24px);max-width:1540px;margin:0 auto}
:where([data-tm-root] .tm-grid) {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;align-items:stretch}
:where([data-tm-root] .tm-grid[data-tm-part="provider-grid"][data-cols="3"]) {grid-template-columns:repeat(3,minmax(0,1fr));align-items:stretch}
:where([data-tm-root] .tm-grid[data-cols="2"]) {grid-template-columns:repeat(2,minmax(0,1fr))}
:where([data-tm-root] .tm-grid[data-cols="1"]) {grid-template-columns:minmax(0,1fr)}
:where([data-tm-root] .tm-grid > .tm-card) {height:100%}
[data-tm-root] .tm-quota-warn {display:none!important}

/* Global Codex-only calibration/OLS hide rules for native themes (01..20) */
html[data-tm-active-provider="codex"] :is(
  .calibration-ledger, .rail-calibration, .calib-deck, .calibration-card, .cal-dock,
  .bay-calibrate, .learning-footer, .hanko-calibration, .ols-footnote, .fido-cal-bus,
  .ols-telemetry-line, .calib-grid, .calibration-ruler, .learning-bar, .hmi-cal-bar,
  .hmi-learn-bar, .calibration-apothecary, #calToggleBtn, #calDrawer, .cal-frame,
  .ols-readout, .cal-card, .cal-bay, .ols-well, #applyLearnedBtn, .learn-strip,
  .learning-strip, .learn-bar, #obsHistoryToggle, #obsToggleBtn, #kpiLearnSub,
  .quota-sync-bar, .model-status-row, .cal-tray, .sync-bar, .ols-panel,
  [data-param="ols_apply_learned"], [data-param="ols_estimator"]
) {display:none!important}
html[data-tm-active-provider="codex"] :is(#accountsGrid, #accountsContainer, #accountsList, #accGrid, #accountRack, #channelRack, .accounts-grid, .account-grid, .acc-matrix, .hanko-slips-grid, .account-items, .account-cards, .bay-grid, .channel-rack-pane) select:disabled {
  appearance:none;-webkit-appearance:none;background-image:none!important;cursor:default;opacity:0.92;pointer-events:none;
}
[data-tm-root] .tm-accounts {display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),320px));gap:12px;align-items:start}
[data-tm-root] .tm-panel {background:var(--tm-surface);border:1px solid var(--tm-line);border-radius:var(--tm-radius);overflow:hidden}
[data-tm-root] .tm-pad {padding:14px 16px}
[data-tm-root] .tm-card {display:flex;flex-direction:column;gap:10px;text-align:left;width:100%;padding:13px 15px}
[data-tm-root] .tm-card > * {width:100%}
[data-tm-root] .tm-selected, [data-tm-root] button.tm-card:hover {border-color:var(--tm-accent)}
[data-tm-root] .tm-name {font-size:13.5px;font-weight:650;overflow-wrap:anywhere}
[data-tm-root] .tm-acc-head {display:flex;align-items:center;justify-content:space-between;gap:6px;min-width:0}
[data-tm-root] .tm-acc-title-wrap {display:flex;align-items:center;gap:5px;min-width:0;flex:1 1 auto}
[data-tm-root] .tm-acc-idx {display:inline-flex;align-items:center;justify-content:center;padding:1px 5px;font-size:10.5px;
  font-weight:700;border-radius:var(--tm-small);background:var(--tm-wash);color:var(--tm-muted);flex:none}
[data-tm-root] .tm-acc-actions {display:inline-flex;align-items:center;gap:4px;flex:none}
[data-tm-root] .tm-btn-xs {min-height:24px;padding:2px 7px;font-size:11px;line-height:1.25}
[data-tm-root] .tm-acc-active-pill {padding:2px 7px;font-size:10.5px;line-height:1.3}
[data-tm-root] .tm-btn-del {width:24px;min-height:24px;padding:3px}
[data-tm-root] .tm-acc-confirm {padding:6px 0;border-top:1px solid var(--tm-line);font-size:12px}
[data-tm-root] .tm-plan-row {display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-width:0}
[data-tm-root] .tm-plan-select {flex:1 1 108px;min-width:92px;max-width:160px;min-height:26px;padding:2px 7px;font-size:11.5px;font-weight:550}
[data-tm-root] .tm-plan-mult {font-size:10.5px;font-weight:650;letter-spacing:.03em;white-space:nowrap}
[data-tm-root] .tm-acc-subfoot {padding-top:4px;border-top:1px solid var(--tm-line);font-size:11px}
[data-tm-root] .tm-quota-remain-lbl {font-size:11px;font-weight:500}
[data-tm-root] .tm-ols-summary {margin:0;line-height:1.45;overflow-wrap:anywhere}
[data-tm-root] .tm-status-legend {display:inline-flex;align-items:center;flex-wrap:wrap;gap:6px 12px;font-size:11.5px;margin-right:auto}
[data-tm-root] .tm-legend-item {display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
[data-tm-root] .tm-legend-mark {display:inline-flex;align-items:center;justify-content:center;flex:none}
[data-tm-root] .tm-legend-item[data-tm-legend="running"] .tm-legend-mark {color:var(--tm-accent)}
[data-tm-root] .tm-legend-item[data-tm-legend="subagent"] .tm-legend-mark {color:var(--tm-accent2)}
[data-tm-root] .tm-legend-item[data-tm-legend="idle"] .tm-legend-mark {color:var(--tm-muted)}
[data-tm-root] .tm-quotas {display:grid;gap:10px;margin-top:auto}
[data-tm-root] .tm-quota {display:grid;gap:5px}
[data-tm-root] .tm-meter {display:block;height:5px;border-radius:var(--tm-small);overflow:hidden;background:var(--tm-track)}
[data-tm-root] .tm-meter > span {display:block;height:100%;background:var(--tm-accent)}
[data-tm-root] .tm-empty {padding:24px 14px;color:var(--tm-muted);text-align:center}

/* Claude quota warning, limits & calibration forms */
[data-tm-root] .tm-quota-warn {display:inline-flex;align-items:center;max-width:100%;padding:2px 7px;flex:0 1 auto;
  border:1px solid currentColor;border-radius:var(--tm-small);color:var(--tm-warn,#c0392b);font-size:11px;line-height:1.45;font-weight:650}
[data-tm-root] .tm-quota-source {margin-left:auto;font-size:10.5px}
[data-tm-root] .tm-quota-source[data-tm-source=uncalibrated] {border-bottom:1px dotted currentColor}
[data-tm-root] .tm-quota-foot {flex-wrap:wrap;gap:2px 6px}
[data-tm-root] .tm-codex-freshness {min-width:0;max-width:100%;white-space:normal;overflow-wrap:anywhere}
[data-tm-root] .tm-codex-freshness[data-tm-part="card-freshness"] {grid-column:1/-1;font-size:10.5px;line-height:1.4}
[data-tm-root]:where(:not([data-skin=ink])) .tm-codex-freshness[data-tm-state="external"] {color:color-mix(in srgb,currentColor 55%,#d98a00)}
[data-tm-root]:where(:not([data-skin=ink])) :is(.tm-codex-freshness[data-tm-state="shared"], .tm-ols-shared-note) {color:color-mix(in srgb,currentColor 75%,#d98a00)}
[data-tm-root]:where([data-skin=ink]) :is(.tm-codex-freshness[data-tm-state="shared"], .tm-ols-shared-note) {color:inherit}
[data-tm-root] [data-tm-upper-bound] {white-space:nowrap}
/* Skins style every [data-param] in a quota as a label. These two are values, so they keep the line's own type. */
[data-tm-root] .tm-quota :is(.tm-quota-burn,.tm-learned-limit)[data-tm-part] {max-width:100%;font:inherit;font-family:var(--tm-mono);
  color:inherit;letter-spacing:normal;text-transform:none;overflow-wrap:anywhere}
[data-tm-root] .tm-cost {font-size:11px;color:var(--tm-muted);white-space:nowrap}
[data-tm-root] .tm-peak {display:block}
[data-tm-root] .tm-claude-tools {display:grid;grid-column:1/-1;gap:10px}
[data-tm-root] form[data-edit=limits], [data-tm-root] form[data-edit=observe] {display:grid;gap:8px;
  grid-template-columns:repeat(auto-fit,minmax(min(100%,118px),1fr));padding-top:10px;border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-field {display:grid;align-content:end;gap:3px;font-size:11px;color:var(--tm-muted)}
[data-tm-root] .tm-field > input, [data-tm-root] .tm-field > select {width:100%;color:var(--tm-fg)}
[data-tm-root] .tm-form-wide {grid-column:1/-1}
[data-tm-root] .tm-obs-list {display:grid;gap:2px;font-size:11.5px}
[data-tm-root] .tm-obs {display:flex;align-items:center;gap:8px;border-top:1px solid var(--tm-line);padding-top:2px}

/* Rows, tables & cross-runs */
[data-tm-root] .tm-row {display:grid;grid-template-columns:46px minmax(0,2fr) minmax(0,1fr) minmax(0,1fr) minmax(0,1fr);
  width:100%;align-items:center;gap:12px;padding:11px 14px;border-radius:0;text-align:left}
[data-tm-root] .tm-recent {display:grid;gap:4px;width:100%;padding:10px 14px;text-align:left;border-radius:0}
[data-tm-root] .tm-row + .tm-row, [data-tm-root] .tm-recent, [data-tm-root] .tm-rule {border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-list {table-layout:fixed;width:100%;border-collapse:collapse;font-size:12px}
[data-tm-root] .tm-list :is(th,td) {vertical-align:middle;white-space:normal;overflow-wrap:anywhere;padding:10px 8px;border:0}
[data-tm-root] .tm-list th {font-size:11px;color:var(--tm-muted);font-weight:600;background:var(--tm-wash)}
[data-tm-root] .tm-list td {border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-list td:first-child, [data-tm-root] .tm-list th:first-child {padding-left:14px}
[data-tm-root] .tm-child td:first-child {padding-left:32px}
[data-tm-root] .tm-project {display:inline-block;max-width:100%;font-size:11px;color:var(--tm-accent);font-weight:600;
  background:var(--tm-wash);border-radius:var(--tm-small);padding:1px 6px;margin-bottom:2px}
[data-tm-root] .tm-tokens {display:flex;gap:1px 7px;flex-wrap:wrap;font-size:10.5px;color:var(--tm-muted)}
[data-tm-root] .tm-status {font-size:10.5px;font-weight:650;letter-spacing:.025em;flex:0 0 auto;white-space:nowrap}
[data-tm-root] :is(.tm-row,.tm-recent,.tm-btn,.tm-icon,.tm-tab,tr[data-open]):hover:not(:disabled) {background:var(--tm-wash)}
[data-tm-root] .tm-claude {max-width:720px;width:100%;margin:4vh auto;padding:clamp(18px,3vw,34px);gap:18px}
[data-tm-root] .tm-big {font-size:24px;line-height:1.2}

/* Cross-provider runs */
[data-tm-root] .tm-cross-badge {display:inline-block;vertical-align:middle;max-width:100%;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;font:600 10.5px/1.45 var(--tm-font,sans-serif);color:var(--tm-accent,currentColor);padding:1px 5px;
  border:1px solid currentColor;border-radius:var(--tm-small,3px);background:transparent;cursor:pointer}
[data-tm-root] .tm-cross-badge:hover {text-decoration:underline}
[data-tm-root] .tm-cross-item {padding:14px 16px;display:grid;gap:10px;scroll-margin-block:60px}
[data-tm-root] .tm-cross-item + .tm-cross-item {border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-cross-highlight {box-shadow:inset 0 0 0 2px var(--tm-accent);background:var(--tm-wash)}
[data-tm-root] .tm-cross-heading {flex:1 1 260px;display:flex;align-items:center;gap:8px;font-size:13.5px;font-weight:650}
[data-tm-root] .tm-cross-heading:hover {color:var(--tm-accent)}
[data-tm-root] .tm-cross-heading .tm-cut {text-align:left}
[data-tm-root] .tm-cross-heading .tm-caret {flex:none;width:14px;color:var(--tm-accent)}
[data-tm-root] .tm-cross-accounts {max-width:min(100%,380px);flex-wrap:nowrap}
[data-tm-root] .tm-cross-accounts .tm-tag {display:block;flex:0 1 auto}
[data-tm-root] .tm-cross-track {display:flex;height:7px;overflow:hidden;border-radius:var(--tm-small);background:var(--tm-track)}
[data-tm-root] .tm-ag-segment {background:var(--tm-accent)}
[data-tm-root] .tm-cdx-segment {background:var(--tm-accent2)}
[data-tm-root] .tm-cld-segment {background:var(--tm-accent3,#c96f32)}
[data-tm-root]:where([data-skin=ink]) .tm-cld-segment {background:repeating-linear-gradient(90deg,var(--tm-fg) 0 1px,var(--tm-bg) 1px 3px)}
[data-tm-root] .tm-ext-segment {background:var(--tm-seg-color,var(--tm-accent))}
[data-tm-root]:where([data-skin=ink]) .tm-ext-segment {background:repeating-linear-gradient(0deg,var(--tm-fg) 0 1px,var(--tm-bg) 1px 3px)}
[data-tm-root] .tm-breakdown {gap:5px 12px;font-size:12px}
[data-tm-root] .tm-breakdown > span {display:inline-flex;align-items:center;gap:6px}
[data-tm-root] .tm-breakdown .tm-sep {color:var(--tm-muted)}
[data-tm-root] .tm-breakdown i {width:9px;height:9px;flex:none;border-radius:2px}
[data-tm-root] .tm-chain {display:grid;border-top:1px solid var(--tm-line);padding-top:10px;gap:3px}
[data-tm-root] .tm-chain h3 {font-size:12px;color:var(--tm-muted);margin-bottom:4px}
[data-tm-root] .tm-node {display:flex;align-items:center;gap:8px;padding:6px 8px;margin-left:calc(var(--depth) * 18px);
  border-left:2px solid var(--tm-line);font-size:12px;text-align:left}
[data-tm-root] .tm-node:hover {background:var(--tm-wash);border-color:var(--tm-accent)}
[data-tm-root] .tm-node .tm-tag {display:block;max-width:30%;color:var(--tm-accent)}
[data-tm-root] .tm-node[data-open] .tm-tag {color:var(--tm-accent2)}
[data-tm-root] .tm-node[data-open-claude] .tm-tag {color:var(--tm-accent3,#c96f32)}
[data-tm-root]:where(:not([data-skin=ink])) .tm-node[data-open-node] .tm-tag {color:var(--tm-seg-color,var(--tm-accent))}
[data-tm-root] .tm-node-title {flex:1 1 130px}
[data-tm-root] .tm-node-meta {justify-content:flex-end;gap:5px 10px;max-width:55%;font-size:11px}
[data-tm-root] .tm-node-meta .tm-number {flex:none}

/* Overlay hosts: Drawer & Sources Modal */
[data-tm-host=drawer] {position:fixed;inset:0;z-index:2147482000;display:flex;justify-content:flex-end;background:rgba(0,0,0,.42)}
[data-tm-host=modal] {position:fixed;inset:0;z-index:2147482500;display:flex;align-items:center;justify-content:center;
  background:rgba(0,0,0,.46);padding:clamp(6px,2vw,24px);overscroll-behavior:contain}
[data-tm-host=modal] .tm-dialog {display:flex;flex-direction:column;width:min(100%,680px);max-height:100%;
  background:var(--tm-bg);overflow:auto;overscroll-behavior:contain;overflow-wrap:anywhere;container-type:inline-size}
[data-tm-root] .tm-modal-head, [data-tm-root] .tm-modal-foot {flex:none;padding:12px 16px}
[data-tm-root] .tm-modal-foot {justify-content:flex-end}
[data-tm-root] .tm-modal-body {display:flex;flex-direction:column;flex:1 1 auto;overflow:auto;overscroll-behavior:contain;padding:0 16px 16px;min-height:min(65px,30vh)}
[data-tm-root] .tm-modal-body > * {flex:none}
[data-tm-root] .tm-modal-error {background:var(--tm-wash);border-left:3px solid currentColor;padding:10px;font-weight:600}
[data-tm-root] .tm-source {padding:12px;gap:7px}
[data-tm-root] .tm-source .tm-tag, [data-tm-root] .tm-source .tm-live {max-width:100%;white-space:normal}
[data-tm-root] .tm-source-meta {display:flex;gap:4px 12px;flex-wrap:wrap}
[data-tm-root] .tm-source-meta code {flex:1 1 200px;white-space:pre-wrap}
[data-tm-root] .tm-source-config {display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:end}
[data-tm-root] .tm-source-config label, [data-tm-root] .tm-source-config .tm-dim {display:block;margin:0 0 4px;font:inherit;font-size:12px;color:var(--tm-muted)}
[data-tm-root] .tm-source-config input {width:100%;font-family:var(--tm-mono)}
[data-tm-root] .tm-source-sharing {display:grid;gap:5px;padding-top:9px;border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-sharing-head {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:5px 10px;font-size:12px}
[data-tm-root] .tm-sharing-label {color:var(--tm-muted)}
[data-tm-root] .tm-sharing-summary {flex:1 1 150px;overflow-wrap:anywhere}
[data-tm-root] .tm-sharing-list {display:grid}
[data-tm-root] .tm-sharing-row {display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:center;padding:7px 0;border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-sharing-name {display:flex;align-items:baseline;flex-wrap:wrap;gap:1px 7px;font-size:12px;overflow-wrap:anywhere}
[data-tm-root] .tm-sharing-caption {font-size:11px;line-height:1.4;color:var(--tm-muted);overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
[data-tm-root] .tm-source-sharing .tm-segments button {padding:3px 9px;min-height:24px;font-size:11.5px;white-space:nowrap}
[data-tm-root]:where([data-skin=ink]) :is(.tm-sharing-label, .tm-sharing-caption) {color:inherit}
[data-tm-root] .tm-segments {display:flex;border:1px solid var(--tm-line);border-radius:var(--tm-small);overflow:hidden}
[data-tm-root] .tm-cross-metric {flex:none}
[data-tm-root] .tm-cross-metric button {padding:3px 9px;min-height:24px;font-size:11.5px;white-space:nowrap}
[data-tm-root] .tm-segments button {flex:1 1 auto;padding:5px 9px;min-height:28px;text-align:center;border-radius:0;font-size:12px}
[data-tm-root] .tm-segments button:hover {background:var(--tm-wash)}
[data-tm-root] .tm-segments [aria-pressed=true], [data-tm-root] .tm-modal-foot .tm-primary:not(:disabled) {background:var(--tm-accent);color:var(--tm-bg);font-weight:600}
/* Account switch correction: structure only, every skin arranges and dresses it */
[data-tm-host=modal] .tm-switch-fix {width:min(100%,760px)}
[data-tm-root] .tm-sf-body {display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:16px}
[data-tm-root] .tm-switch-fix :is(p,ul) {margin:0;padding:0;list-style:none}
[data-tm-root] .tm-sf-now {display:flex;flex-wrap:wrap;gap:2px 8px;align-items:baseline}
[data-tm-root] .tm-sf-step, [data-tm-root] .tm-sf-effect, [data-tm-root] [data-sf-effect], [data-tm-root] .tm-sf-done {display:grid;align-content:start;gap:8px}
[data-tm-root] .tm-sf-accounts {display:flex;flex-wrap:wrap;gap:6px}
[data-tm-root] .tm-sf-account {padding:6px 12px;min-height:32px;border:1px solid var(--tm-line);background:var(--tm-surface);max-width:100%;overflow-wrap:anywhere}
[data-tm-root] .tm-sf-starts {display:grid;grid-auto-rows:max-content;max-height:228px;overflow:auto;overscroll-behavior:contain;border:1px solid var(--tm-line)}
[data-tm-root] :is(.tm-sf-cols,.tm-sf-start) {display:grid;grid-template-columns:104px minmax(0,1fr) minmax(0,1fr) 72px;gap:2px 12px;align-items:baseline;width:100%;padding:7px 10px;text-align:start}
[data-tm-root] .tm-sf-cols {position:sticky;top:0;z-index:1;padding-block:5px;background:var(--tm-bg);font-size:11px;color:var(--tm-muted)}
[data-tm-root] .tm-sf-cols > :last-child {text-align:end}
[data-tm-root] .tm-sf-start {min-height:32px;border-radius:0;white-space:normal}
[data-tm-root] .tm-sf-start:not(:first-child) {border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-sf-start:hover, [data-tm-root] .tm-sf-account:hover {background:var(--tm-wash)}
[data-tm-root] .tm-sf-gap, [data-tm-root] .tm-sf-owner {font-size:12px;color:var(--tm-muted);overflow-wrap:anywhere}
[data-tm-root] .tm-sf-count {text-align:end}
[data-tm-root] :is(.tm-sf-account,.tm-sf-start)[aria-pressed=true] {background:var(--tm-accent);color:var(--tm-bg);font-weight:600}
[data-tm-root] .tm-sf-start[aria-pressed=true] :is(.tm-sf-gap,.tm-sf-owner) {color:inherit}
[data-tm-root] .tm-sf-older {justify-self:start;margin:6px}
[data-tm-root] .tm-sf-count {white-space:nowrap}
[data-tm-root] .tm-sf-custom, [data-tm-root] .tm-sf-until {display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center}
[data-tm-root] .tm-sf-until select {flex:1 1 260px}
[data-tm-root] .tm-switch-fix input[type=datetime-local] {appearance:auto;flex:0 1 210px;font-family:var(--tm-mono)}
[data-tm-root] .tm-switch-fix input[type=checkbox] {appearance:auto;flex:none;width:16px;height:16px;min-height:0;margin:0;padding:0;accent-color:var(--tm-accent)}
[data-tm-root] .tm-sf-check {display:flex;gap:8px;align-items:center;min-height:26px;cursor:pointer}
[data-tm-root] .tm-sf-total strong {font-size:22px;line-height:1.1}
[data-tm-root] .tm-sf-moves {display:grid;gap:4px}
[data-tm-root] .tm-sf-move {display:grid;grid-template-columns:minmax(0,auto) auto minmax(0,1fr) auto;gap:8px;align-items:center;overflow-wrap:anywhere}
[data-tm-root] .tm-sf-note {font-size:12px;line-height:1.45}
[data-tm-root] div.tm-sf-note {display:grid;gap:4px;padding-top:8px;border-top:1px solid var(--tm-line)}
[data-tm-root] .tm-sf-note li {overflow-wrap:anywhere}
[data-tm-root] .tm-sf-undo {margin-inline-end:auto}
@container (max-width:520px) {
  [data-tm-root] .tm-sf-start {grid-template-columns:minmax(0,1fr) auto}
  [data-tm-root] .tm-sf-cols {display:none}
}
/* Top 4-Box KPI Strip */
[data-tm-root] .tm-kpi-section {gap:10px}
[data-tm-root] .tm-kpi-strip {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
[data-tm-root] .tm-kpi-card {display:flex;flex-direction:column;gap:6px;padding:13px 15px;min-width:0}
[data-tm-root] .tm-kpi-label {font-size:11px;font-weight:600;color:var(--tm-muted);display:flex;align-items:center;gap:4px}
[data-tm-root] .tm-kpi-value {font-size:24px;line-height:1.15;font-weight:700;letter-spacing:-.02em}
[data-tm-root] .tm-kpi-foot {font-size:11px;color:var(--tm-muted);margin-top:auto;overflow-wrap:anywhere}
[data-tm-root] .tm-kpi-bar {display:flex;height:5px;border-radius:var(--tm-small);overflow:hidden;background:var(--tm-track);gap:1px}
[data-tm-root] .tm-kpi-seg-in {background:var(--tm-accent)}
[data-tm-root] .tm-kpi-seg-ca {background:var(--tm-accent2)}
[data-tm-root] .tm-kpi-seg-out {background:var(--tm-accent3,#c96f32)}

/* Claude Calibration & Plan-Normalized OLS Bar */
[data-tm-root] .tm-claude-cal-bar {display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:14px;padding:12px 14px;align-items:start}
[data-tm-root] .tm-cal-controls {display:flex;flex-wrap:wrap;align-items:center;gap:6px}
[data-tm-root] .tm-cal-label {font-size:11px;font-weight:700;letter-spacing:.03em;color:var(--tm-muted);flex:none;display:inline-flex;align-items:center}
[data-tm-root] .tm-cal-controls select {flex:1 1 130px;min-width:110px;max-width:200px}
[data-tm-root] .tm-cal-controls input {flex:0 1 74px;min-width:64px;max-width:86px;text-align:right}
[data-tm-root] .tm-ols-panel {display:grid;gap:6px;padding-left:14px;border-left:1px solid var(--tm-line);min-width:0}
[data-tm-root] .tm-ols-head {gap:8px}
[data-tm-root] .tm-ols-title {font-size:12px;font-weight:650;display:inline-flex;align-items:center}
[data-tm-root] .tm-ols-readout {font-size:11.5px;line-height:1.45;display:grid;gap:2px;overflow-wrap:anywhere}
[data-tm-root] .tm-ols-history {display:grid;gap:4px;padding-top:8px;margin-top:4px;border-top:1px solid var(--tm-line);font-size:11.5px}

[data-tm-root] .tm-drawer {height:100%;width:min(100%,880px);max-width:100%;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;
  background:var(--tm-bg);border-left:1px solid var(--tm-line);animation:tmEnter .17s ease-out;container-type:inline-size;box-sizing:border-box;margin:0;padding:0}
[data-tm-root] .tm-drawer-head {position:sticky;top:0;background:var(--tm-bg);z-index:2;border-bottom:1px solid var(--tm-line);
  padding:14px 20px;display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin:0}
[data-tm-root] .tm-drawer-head-main {display:grid;gap:4px;min-width:0;flex:1 1 auto}
[data-tm-root] .tm-drawer-kicker-row {display:flex;align-items:center;gap:8px;flex-wrap:wrap}
[data-tm-root] .tm-drawer-kicker {font-size:10.5px;font-weight:700;letter-spacing:.06em;color:var(--tm-muted);text-transform:uppercase}
[data-tm-root] .tm-drawer-title {font-size:16px;font-weight:700;line-height:1.3}
[data-tm-root] .tm-drawer-meta {display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;font-size:11.5px}
[data-tm-root] .tm-drawer-id {font-size:11px;padding:1px 5px;border-radius:var(--tm-small);background:var(--tm-wash)}
[data-tm-root] .tm-drawer-cwd {font-size:11px;display:block;overflow-wrap:anywhere}
[data-tm-root] .tm-drawer-head-actions {display:flex;align-items:center;gap:6px;flex:none}
[data-tm-root] .tm-drawer .tm-drawer-body {display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:16px;
  padding:18px 20px 28px;max-width:100%;margin:0;box-sizing:border-box}
[data-tm-root] .tm-stats {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(118px,100%),1fr));gap:12px}
[data-tm-root] .tm-drawer-kpi-grid {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
[data-tm-root] .tm-drawer-stat-card {display:flex;flex-direction:column;gap:3px;padding:11px 13px;min-width:0}
[data-tm-root] .tm-drawer-stat-k {font-size:11px;font-weight:600;display:inline-flex;align-items:center}
[data-tm-root] .tm-drawer-stat-v {font-size:18px;font-weight:700;line-height:1.2}
[data-tm-root] .tm-drawer-stat-sub {font-size:10.5px;overflow-wrap:anywhere}
[data-tm-root] .tm-ctx-card, [data-tm-root] .tm-chart-card {gap:10px}
[data-tm-root] .tm-ctx-segments {display:flex;height:10px;border-radius:var(--tm-small);overflow:hidden;background:var(--tm-track);gap:1px}
[data-tm-root] .tm-seg-cache-read {background:var(--tm-accent)}
[data-tm-root] .tm-seg-cache-write {background:var(--tm-accent3,#c96f32)}
[data-tm-root] .tm-seg-input {background:var(--tm-accent2)}
[data-tm-root] .tm-seg-free {background:transparent}
[data-tm-root] .tm-ctx-legend {display:flex;flex-wrap:wrap;gap:6px 14px;font-size:11.5px;color:var(--tm-muted)}
[data-tm-root] .tm-ctx-legend-item {display:inline-flex;align-items:center;gap:5px}
[data-tm-root] .tm-ctx-legend-item i {display:inline-block;width:8px;height:8px;border-radius:2px;flex:none;border:1px solid var(--tm-line)}
[data-tm-root] .tm-ctx-legend-item strong {color:var(--tm-fg)}
[data-tm-root] .tm-ctx-svg {width:100%;height:auto;max-height:165px;display:block;overflow:hidden}
[data-tm-root] .tm-turns-card {gap:0}
[data-tm-root] .tm-turns-head {padding:12px 14px;border-bottom:1px solid var(--tm-line)}
[data-tm-root] .tm-table-scroll {width:100%;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}
[data-tm-root] .tm-turns {text-align:right;font-size:11.5px;table-layout:auto;min-width:100%}
[data-tm-root] .tm-turns :is(th,td) {padding:9px 6px;white-space:nowrap}
[data-tm-root] .tm-turns :is(th,td):first-child {text-align:left;padding-left:14px}
[data-tm-root] .tm-turns :is(th,td):last-child {padding-right:14px;white-space:normal}
[data-tm-root] .tm-turns td:last-child .tm-cut {max-width:220px}

/* Reduced motion & container responsiveness safety net */
@media (prefers-reduced-motion:reduce) { [data-tm-root] * {animation:none!important;transition:none!important} }
@container (max-width:560px) {
  [data-tm-root] :is(.tm-source-config, .tm-sharing-row) {grid-template-columns:minmax(0,1fr)}
  [data-tm-root] .tm-modal-head, [data-tm-root] .tm-modal-body, [data-tm-root] .tm-modal-foot {padding:10px}
  [data-tm-root] .tm-source {padding:10px}
  [data-tm-root] .tm-drawer-kpi-grid {grid-template-columns:repeat(2,minmax(0,1fr))}
  [data-tm-root] .tm-drawer-head {padding:12px 14px}
  [data-tm-root] .tm-drawer .tm-drawer-body {padding:14px 14px 24px}
}
@container (max-width:859px) {
  [data-tm-root] .tm-kpi-strip {grid-template-columns:repeat(2,minmax(0,1fr))}
  [data-tm-root] .tm-claude-cal-bar {grid-template-columns:minmax(0,1fr)}
  [data-tm-root] .tm-ols-panel {padding-left:0;padding-top:10px;border-left:0;border-top:1px solid var(--tm-line)}
  [data-tm-root] .tm-node {flex-wrap:wrap;margin-left:calc(var(--depth) * 12px)}
  [data-tm-root] .tm-node-meta {flex:1 0 100%;max-width:100%;justify-content:flex-start}
  [data-tm-root] .tm-node .tm-tag {max-width:46%}
  [data-tm-root] .tm-cross-heading {flex-basis:100%}
  [data-tm-root] .tm-grid[data-cols] {grid-template-columns:minmax(0,1fr)}
  [data-tm-root] .tm-row {grid-template-columns:42px minmax(0,1fr) minmax(0,1fr);gap:8px}
  [data-tm-root] .tm-row .tm-context {grid-column:2}
  [data-tm-root] .tm-sessions thead {position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  [data-tm-root] .tm-sessions, [data-tm-root] .tm-sessions tbody {display:block}
  [data-tm-root] .tm-sessions tr {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;padding:12px;border-top:1px solid var(--tm-line)}
  [data-tm-root] .tm-sessions td, [data-tm-root] .tm-sessions td:first-child {padding:0;border:none}
  [data-tm-root] .tm-sessions td:first-child, [data-tm-root] .tm-sessions td:nth-child(5) {grid-column:span 2}
  [data-tm-root] .tm-sessions td[data-label]::before {display:block;content:attr(data-label);color:var(--tm-muted);font-size:10px}
  [data-tm-root] .tm-sessions .tm-child {padding-left:26px}
}
@container (max-width:610px) {
  [data-tm-root] .tm-cross-item {padding:12px;gap:8px}
  [data-tm-root] .tm-breakdown {font-size:11px;gap:4px 7px}
  [data-tm-root] .tm-cross-accounts {flex-basis:100%}
  [data-tm-host=bar] .tm-tab {flex:1 1 auto;gap:3px;font-size:12px;padding:5px 2px}
  [data-tm-host=bar] .tm-live {padding:1px 4px}
  [data-tm-root] .tm-search {max-width:none;flex-basis:100%}
  [data-tm-root] .tm-turns, [data-tm-root] .tm-turns tbody {display:block;min-width:0}
  [data-tm-root] .tm-turns thead {display:none}
  [data-tm-root] .tm-turns tr {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));padding:8px;border-top:1px solid var(--tm-line)}
  [data-tm-root] .tm-turns td, [data-tm-root] .tm-turns td:first-child {padding:4px;border:none;text-align:left;white-space:normal}
  [data-tm-root] .tm-turns td::before {display:block;content:attr(data-label);color:var(--tm-muted);font-size:10px}
  [data-tm-host=drawer]:is([data-mode=antigravity],[data-mode=claude]) .tm-turns td:last-child {grid-column:1/-1}
}
@container (max-width:435px) {
  [data-tm-root] .tm-kpi-strip {grid-template-columns:minmax(0,1fr)}
  [data-tm-root] .tm-cross-item {padding:10px}
  [data-tm-root] .tm-node .tm-tag {max-width:100%}
  [data-tm-root] .tm-node-title {white-space:normal;overflow-wrap:anywhere}
  [data-tm-root] .tm-node-meta {gap:4px 8px}
  [data-tm-host=bar] .tm-tab {flex-direction:column;font-size:11px;gap:2px;overflow-wrap:anywhere}
  [data-tm-root] .tm-row {padding:10px 8px}
  [data-tm-root] .tm-tag, [data-tm-root] .tm-live {font-size:10px;padding:2px 4px}
  [data-tm-root] .tm-card {padding:12px}
}
`;
    document.head.appendChild(style);
  }

  const paths = {
    grip: "M9 5v1m6-1v1M9 11v1m6-1v1M9 17v1m6-1v1",
    plus: "M12 5v14M5 12h14", close: "M6 6l12 12M6 18L18 6",
    remove: "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    arrow: "M5 12h14m-6-6 6 6-6 6", right: "m9 5 7 7-7 7", down: "m5 9 7 7 7-7"
  };
  function icon(name) {
    return `<svg class="tm-svg-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
  }
  function scan(el) {
    if (window.AG_TOOLTIPS && typeof window.AG_TOOLTIPS.scan === "function") window.AG_TOOLTIPS.scan(el);
  }
  const codexAccounts = () => list(snapshot.codex?.accounts);
  const claudeAccounts = () => list(snapshot.claude?.accounts);
  const cliAccounts = provider => provider === "claude" ? claudeAccounts() : codexAccounts();
  // Account and session controls without an explicit provider belong to the open tab.
  const cliTab = () => active === "claude" ? "claude" : "codex";
  const claudeReady = () => claudeAccounts().length > 0 || sessions("claude").length > 0 || !!snapshot.claude?.available;
  // Only Claude accounts carry quotaSource5h. Skins written before Claude support pass true for any CLI account.
  const isClaudeAccount = a => !!a?.quotaSource5h;
  const accountProvider = a => isClaudeAccount(a) ? "claude" : "codex";
  function activeAccount(key) {
    const cli = key === "codex" || key === "claude";
    const source = cli ? snapshot[key] : snapshot.windowUsage;
    const accounts = cli ? cliAccounts(key) : list(snapshot.accounts ?? source?.accounts);
    const id = source?.activeAccountId ?? (key === "antigravity" ? snapshot.activeAccountId : null);
    return accounts.find(a => a.id === id) || accounts.find(a => a.active || a.isActive) || accounts[0] || {};
  }
  function sessions(key) {
    const source = key === "antigravity" ? snapshot : snapshot[key];
    return list(source?.conversations ?? source?.sessions);
  }
  function running(s) {
    return !!(s.isRunning || s.runState === "RUN_STATE_RUNNING" || s.activeSubagents > 0 ||
      s.activeChildrenCount > 0 || s.cumulative?.runningSubagents > 0 || /^running$/i.test(s.status));
  }
  const latest = (a, b) => updated(b) - updated(a);
  const model = s => [s.model || s.metrics?.model || s.cumulativeMetrics?.model, s.effort].filter(Boolean).join(" · ") || "—";
  function title(s) {
    const name = s.taskTitle || s.title || s.task || s.summary || t("Başlıksız oturum", "Untitled session");
    // The server names compaction calls in English.
    return s.provider === "claude" && s.isSubagent
      ? String(name).replace(/^Auto-Compaction\b/, t("Oto-Sıkıştırma", "Auto-Compaction")) : name;
  }
  const total = s => s.cumulative?.totalTokens ?? s.cumulativeMetrics?.totalTokens ?? s.totalTokens ?? s.metrics?.totalTokens;
  function meterLevel(value, kind) {
    const n = num(value);
    if (n == null) return "none";
    if (kind === "context") return n > 85 ? "crit" : n > 65 ? "warn" : "ok";
    return n <= 15 ? "crit" : n <= 35 ? "warn" : "ok";
  }
  function defaultMeter(value, opts = {}) {
    const kind = opts.kind || "quota";
    const level = opts.level || meterLevel(value, kind);
    const p = clamp(value);
    const spanAttr = opts.span ? ` data-tm-span="${esc(opts.span)}"` : "";
    return `<span class="tm-meter" data-tm-part="meter" data-tm-kind="${esc(kind)}" data-tm-level="${level}"${spanAttr} data-tm-pct="${Math.round(p)}" style="--tm-pct:${p}%"><span style="width:${p}%"></span></span>`;
  }
  function meter(value, opts = {}) {
    const sk = activeSkin();
    const kind = opts.kind || "quota";
    const enriched = { ...opts, kind, level: opts.level || meterLevel(value, kind), pct: num(value) == null ? null : clamp(value) };
    if (sk && typeof sk.renderMeter === "function") {
      try {
        const custom = sk.renderMeter(value, enriched, helpers());
        if (typeof custom === "string" && custom) return custom;
      } catch { /* Fall back to default meter on skin error. */ }
    }
    return defaultMeter(value, enriched);
  }
  const dot = '<span class="tm-dot" aria-hidden="true"></span>';
  const live = n => n ? `<span class="tm-live" data-tm-part="live-badge">${dot}${esc(n)}</span>` : "";
  function defaultStatus(s) {
    return running(s) ? `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="running" style="color:var(--tm-accent)">${dot} RUNNING</span>`
      : '<span class="tm-status tm-dim" data-tm-part="status" data-tm-state="idle">IDLE</span>';
  }
  function status(s) {
    const sk = activeSkin();
    const isRun = running(s);
    if (sk && typeof sk.renderStatus === "function") {
      try {
        const custom = sk.renderStatus(s, isRun, helpers());
        if (typeof custom === "string" && custom) return custom;
      } catch { /* Fallback. */ }
    }
    return defaultStatus(s);
  }
  function planShortName(account) {
    if (!account) return "";
    const key = String(account.planType || account.plan || "").toLowerCase();
    if (key === "custom") return t("Özel", "Custom");
    if (account.planShortLabel) return String(account.planShortLabel);
    const names = {
      pro: "Pro", plus: "Plus", "ultra-5x": "Ultra 5×", "ultra-20x": "Ultra 20×",
      "max-5x": "Max 5×", "max-20x": "Max 20×", team: "Team", enterprise: "Enterprise",
      custom: t("Özel", "Custom")
    };
    return names[key] || account.planLabel || account.planType || account.plan || "";
  }
  function plan(account) {
    const full = account?.planLabel || account?.planShortLabel || account?.planType || account?.plan;
    if (!full) return "";
    const name = planShortName(account) || full;
    return `<span class="tm-tag tm-wrap" data-tm-part="plan" style="max-width:45%"${name === full ? "" : ` title="${esc(full)}"`}>${esc(name)}</span>`;
  }
  function context(s, showPeakTip = false) {
    const m = s.cumulativeMetrics || s.metrics || s;
    const used = m.contextUsed ?? m.contextTokens ?? m.currentContextTokens;
    const limit = m.contextWindow ?? m.contextLimit ?? m.contextWindowLimit;
    const p = num(m.contextPct) ?? (limit > 0 && num(used) != null ? 100 * used / limit : null);
    const peakUsed = num(m.peakContextUsed);
    const peakPct = num(m.peakContextPct) ?? (limit > 0 && peakUsed != null ? 100 * peakUsed / limit : null);
    const peak = peakUsed != null && num(used) != null && peakUsed > used * 1.05
      ? `<span class="tm-dim tm-peak"${showPeakTip ? ' data-param="claude_peak_context"' : ""} title="${esc(t("Oturumdaki en yüksek bağlam: ", "Highest context in this session: ") +
        fmt(peakUsed) + " / " + fmt(limit))}">${t("Tepe", "Peak")} ${pct(peakPct)} (${fmtCompact(peakUsed)})</span>` : "";
    return `<span class="tm-context" data-tm-part="context"><strong>${pct(p == null ? null : Math.round(p * 10) / 10)}</strong>
      ${meter(p, { kind: "context" })}<span class="tm-dim">${fmt(used)} / ${fmt(limit)}</span>${peak}</span>`;
  }
  function countdown(seconds) {
    if (seconds <= 0) return t("Sıfırlandı", "Reset");
    const two = n => String(n).padStart(2, "0");
    const days = Math.floor(seconds / 86400);
    return (days ? days + t("g ", "d ") : "") +
      [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60].map(two).join(":");
  }
  // The third argument is "antigravity" | "codex" | "claude", or the original codex boolean.
  function quotaInfo(a, span, providerOrCodex) {
    a = a || {};
    const claude = providerOrCodex === "claude" || isClaudeAccount(a);
    const codex = !claude && (providerOrCodex === true || providerOrCodex === "codex");
    if (claude) return claudeQuotaInfo(a, span);
    const win = a["last" + span] || a["window" + span] || {};
    const used = num(a["used" + span + "Pct"]);
    const remain = a["remaining" + span + "Pct"] ?? a["remain" + span + "Pct"] ??
      win.remainingPct ?? win.remainPct ?? (used == null ? null : 100 - used);
    const nowSec = Date.now() / 1000;
    if (!codex) {
      const effectiveUsed = num(win.effectiveUsed ?? win.usedTokens ?? win.weightedTokens);
      const limit = num(win.limit) ?? num(a["limit" + span]);
      const turns = num(win.turns);
      const nextRoll = epoch(win.nextRollOffEpoch);
      const at = (effectiveUsed > 0 && nextRoll > nowSec) ? nextRoll : 0;
      const left = at > 0 ? Math.ceil(at - nowSec) : 0;
      const value = remain;
      const level = meterLevel(value, "quota");
      // The observation count alone proves nothing: observations of shared accounts are never learned from.
      const learning = snapshot.windowUsage?.learning || {};
      const hasLearned = learning.hasLearnedLimit === true || (learning.hasLearnedLimit !== false &&
        ["pairCount", "baseLimit5h", "baseLimit7d", "consistencyPct", "fitPct"].some(key => num(learning[key]) > 0));
      return {
        value, level, at, left, reset: false, param: "quota_" + span + "_window", text: quotaLabel(span),
        tokens: a["tokens" + span], provider: "antigravity",
        belowThreshold: num(value) != null && num(value) <= 15,
        source: hasLearned ? "ols_learned" : "", effectiveUsed, limit, turns
      };
    }
    const at = epoch(a["resets" + span + "At"]);
    const left = Math.ceil(at - nowSec);
    const reset = !!(a["reset" + span + "Expired"] || (at > 0 && left <= 0));
    const value = reset ? 100 : a.hasTelemetry === false ? null : remain;
    const level = meterLevel(value, "quota");
    return { value, level, at, left, reset, param: "codex_quota_" + span, text: quotaLabel(span), tokens: a["tokens" + span],
      provider: "codex", belowThreshold: false, source: "" };
  }
  const quotaLabel = span => span === "5h" ? t("5s Kalan", "5h Remaining") : t("7g Kalan", "7d Remaining");
  const quotaWindowTitle = span => span === "5h" ? t("5 Saatlik Pencere", "5h Window") : t("7 Günlük Pencere", "7d Window");
  const warnThreshold = a => num(a?.warnThresholdPct) ?? 15;
  function claudeQuotaInfo(a, span) {
    const at = epoch(a["resets" + span + "At"]), left = Math.ceil(at - Date.now() / 1000);
    // Once the server reports an expired reset, its percentage already covers the new window.
    // Show 100% only while the browser clock is ahead of that snapshot.
    const expired = !!a["reset" + span + "Expired"];
    const justReset = !expired && at > 0 && left <= 0;
    const value = justReset ? 100 : a["remaining" + span + "Pct"] ?? null;
    const n = num(value), threshold = warnThreshold(a);
    const belowThreshold = !justReset && (!!a["belowThreshold" + span] || (n != null && n <= threshold));
    const level = belowThreshold ? "crit" : n == null ? "none" : n <= threshold + 20 ? "warn" : "ok";
    return { value, level, at, left, reset: expired || justReset, param: "claude_quota_" + span, text: quotaLabel(span),
      tokens: a["tokens" + span], provider: "claude", belowThreshold, source: a["quotaSource" + span] || "", threshold,
      weightedTokens: a["weightedTokens" + span], costUsd: a["costUsd" + span], learnedLimit: a["learnedLimit" + span],
      effectiveLimit: a["effectiveLimit" + span], budgetUsd: a["budgetUsd" + span], isCalibrated: !!a.isCalibrated };
  }
  function quotaSource(source, learnedLimit) {
    const learned = learnedLimit > 0;
    const [name, tip] = {
      uncalibrated: [t("Tahmin (Kalibre Et)", "Est. (Calibrate)"),
        t("Maliyet ağırlıklı tahmin. Gerçek kalan % değerini Kalibrasyon çubuğundan girene kadar plan varsayılanı kullanılır.",
          "Cost-weighted estimate. Uses the plan default until you enter the actual remaining % in the calibration bar.")],
      budget: [t("Özel Bütçe", "Custom Budget"), t("Belirlediğiniz ağırlıklı token bütçesinden hesaplandı", "Calculated from the weighted token budget you set")],
      calibrated: [learned ? t("Kalibre · Öğr.", "Calib. · Learned") : t("Kalibre", "Calib."),
        t("Girdiğiniz son kalan % değerine göre hesaplandı", "Calculated from your latest remaining % entry") +
        (learned ? " · " + t("Öğrenilen limit: ", "Learned limit: ") + fmtCompact(learnedLimit) : "")],
      exact: [t("Kesin", "Exact"), t("Yerel kayıttaki gerçek limit verisi", "Actual limit data from local logs")],
      ols_learned: [t("OLS · Öğr.", "OLS · Learned"),
        t("Plan-normalize OLS gözlemlerinden öğrenilen ağırlıklı kota tahmini",
          "Weighted quota estimate learned from plan-normalized OLS observations")]
    }[source] || [];
    return name ? `<span class="tm-quota-source" data-tm-part="quota-source" data-tm-source="${source}" title="${esc(tip)}">${name}</span>` : "";
  }
  // Weighted tokens drive the Claude quota. Tab account cards (full) match Antigravity's clean used/limit rhythm.
  function claudeBurn(q, full) {
    const gross = num(q.tokens), weighted = num(q.weightedTokens);
    if (weighted == null) return full && gross != null ? `<span>${fmtCompact(gross)} token</span>` : "";
    const cost = fmtUsd(q.costUsd), limit = num(q.effectiveLimit), budget = fmtUsd(q.budgetUsd);
    const text = full
      ? (limit > 0 ? `${fmtCompact(weighted)} / ${fmtCompact(limit)}` : `${fmtCompact(weighted)} ${t("ağırl.", "wgt")}`)
      : [`${fmtCompact(weighted)} ${t("ağırl.", "wgt")}`, cost].filter(Boolean).join(" · ");
    const tip = [
      t("Ağırlıklı: ", "Weighted: ") + fmt(weighted) + (limit > 0 ? " / " + fmt(limit) : ""),
      cost && t("API eşdeğeri: ", "API equivalent: ") + cost + (budget ? " / " + budget : ""),
      gross != null && t("Brüt token: ", "Raw tokens: ") + fmt(gross),
      q.learnedLimit > 0 && t("Öğrenilen limit: ", "Learned limit: ") + fmt(q.learnedLimit)
    ].filter(Boolean).join(" · ");
    return `<span class="tm-quota-burn tm-number" data-tm-part="quota-burn"${full ? ' data-param="claude_weighted_quota"' : ""} title="${esc(tip)}">${esc(text)}</span>`;
  }
  function quota(a, span, providerOrCodex, tokens) {
    const q = quotaInfo(a, span, providerOrCodex);
    const claude = q.provider === "claude", ag = q.provider === "antigravity";
    const full = !!tokens;
    const headLabel = full ? quotaWindowTitle(span) : q.text;
    // Local tokens explain only part of a shared account's usage. An exact 0% from the provider is still a fact.
    const exactZero = claude && q.source === "exact" && num(q.value) === 0;
    const isUpperBound = a?.sharedAccountEffective === true && (ag || claude) && !exactZero && num(q.value) != null;
    const strong = `<strong data-tm-pct${isUpperBound ? ' data-tm-upper-bound="true"' : ""}>${(isUpperBound ? "≤ " : "") + pct(q.value)}</strong>`;
    const valueHtml = full
      ? `<span class="tm-inline">${strong} <span class="tm-dim tm-quota-remain-lbl">${t("Kalan", "Left")}</span></span>`
      : strong;

    let footHtml = "";
    if (ag) {
      const leftTxt = q.effectiveUsed != null && q.limit > 0
        ? `${fmtCompact(q.effectiveUsed)} / ${fmtCompact(q.limit)}`
        : q.effectiveUsed != null ? fmtCompact(q.effectiveUsed) : "0";
      const rightCore = q.at > 0 && q.left > 0
        ? `<span class="tm-number" data-tm-countdown="${q.at}">${countdown(q.left)}</span>`
        : span === "5h"
          ? `<span class="tm-number">${t("hazır", "ready")}</span>`
          : `<span class="tm-number">${q.turns != null ? fmt(q.turns) + " " + t("tur", "turns") : "—"}</span>`;
      footHtml = `<span class="tm-between tm-dim tm-quota-foot">
        <span class="tm-quota-burn tm-number" data-tm-part="quota-burn">${esc(leftTxt)}</span>
        <span class="tm-inline">${rightCore}${quotaSource(q.source, 0)}</span>
      </span>`;
    } else if (claude) {
      const time = q.reset ? countdown(0) : q.at > 0 ? countdown(q.left) : "";
      const cost = fmtUsd(q.costUsd);
      const rightTime = time
        ? `<span class="tm-number" ${q.at > 0 && !q.reset ? `data-tm-countdown="${q.at}"` : ""}>${time}</span>`
        : (full && cost ? `<span class="tm-number" data-param="claude_cost">${esc(cost)}</span>` : "");
      footHtml = `<span class="tm-between tm-dim tm-quota-foot">
        ${claudeBurn(q, full)}
        <span class="tm-inline">${rightTime}${quotaSource(q.source, q.learnedLimit)}</span>
      </span>`;
    } else {
      const time = q.reset ? countdown(0) : q.at > 0 ? countdown(q.left) : "—";
      const leftTok = q.tokens != null ? `<span class="tm-quota-burn tm-number" data-tm-part="quota-burn" title="${esc(fmt(q.tokens) + " token")}">${esc(fmtCompact(q.tokens))} token</span>` : "";
      const rightTime = `<span class="tm-number" ${q.at > 0 && !q.reset ? `data-tm-countdown="${q.at}"` : ""}>${time}</span>`;
      footHtml = `<span class="tm-between tm-dim tm-quota-foot">${leftTok}${rightTime}</span>`;
    }

    return `<span class="tm-quota" data-tm-part="quota" data-tm-span="${esc(span)}" data-tm-level="${q.level}"${claude || ag ? ` data-tm-below-threshold="${q.belowThreshold}"` : ""}>
      <span class="tm-between"><span class="tm-dim" data-param="${q.param}">${headLabel}</span>${valueHtml}</span>
      ${meter(q.value, { kind: "quota", span, level: q.level })}
      ${footHtml}
    </span>`;
  }
  function agQuotaWarnBadge() { return ""; }
  function claudeQuotaWarnBadge() { return ""; }
  let shownAges = "";
  function tick() {
    if (!workspace) return;
    const ages = workspace.hidden ? "" : [
      ...codexAccounts().map(a => accountLastSync(a, "codex")), ...claudeAccounts().map(a => accountLastSync(a, "claude")),
      accountLastSync(activeAccount("antigravity"), "antigravity")
    ].join("");
    if (ages !== shownAges) {
      shownAges = ages;
      render();
    }
    const now = Date.now() / 1000;
    let expired = false;
    workspace.querySelectorAll("[data-tm-countdown]").forEach(el => {
      const left = Math.ceil(Number(el.dataset.tmCountdown) - now);
      el.textContent = countdown(left);
      if (left <= 0) {
        const block = el.closest(".tm-quota");
        const pctEl = block?.querySelector("[data-tm-pct]");
        if (pctEl) pctEl.textContent = (pctEl.dataset.tmUpperBound ? "≤ " : "") + "100%";
        const fillEl = block?.querySelector(".tm-meter > span");
        if (fillEl) fillEl.style.width = "100%";
        el.removeAttribute("data-tm-countdown");
        expired = true;
      }
    });
    if (expired) {
      pageMarkup = "";
      render();
    }
  }

  function claudeInfo() {
    const c = snapshot.claude || {};
    const ready = c.available || /^(ready|available)$/i.test(c.status);
    return `<span class="tm-between"><span class="tm-tag" data-tm-part="claude-state">${ready ? t("Hazır", "Ready") : t("Bekleniyor", "Waiting")}</span>
      <span>${t("Oturumlar", "Sessions")} <strong>${fmt(c.sessionsCount ?? sessions("claude").length)}</strong></span></span>
      <code class="tm-dim">${esc(c.projectsDir || "~/.claude/projects")}</code>`;
  }
  // Provider card body once Claude data exists. claudeInfo() remains the setup and status fallback.
  function claudeCardBody(a = activeAccount("claude")) {
    return `<span class="tm-between" data-tm-part="card-account"><span class="tm-cut" title="${esc(a.name)}">${esc(a.name || "—")}</span>${plan(a)}</span>
      <span class="tm-quotas" data-tm-part="quotas">${quota(a, "5h", "claude")}${quota(a, "7d", "claude")}${cardFreshness(a, "claude")}</span>`;
  }
  function defaultClaudeView() {
    if (claudeReady()) return claudeKpiSection() + claudeAccountsSection() + claudeSessionsSection();
    return `<section class="tm-section" data-tm-region="claude-status"><div class="tm-panel tm-stack tm-claude">
      <h2 class="tm-big">Claude Code</h2>${claudeInfo()}
      <p>${t("Claude Code yüklendiğinde oturumlarınız bu dizinden otomatik olarak okunup burada görünür. İzleme işlemi LLM tokenı tüketmez.",
        "Once Claude Code is installed, sessions from this directory will appear here automatically. Monitoring consumes zero LLM tokens.")}</p>
    </div></section>`;
  }
  function claudeView() {
    const sk = activeSkin();
    if (sk && typeof sk.claudeLayout === "function") {
      try {
        const data = {
          snapshot, claude: snapshot.claude || {}, accounts: claudeAccounts(), activeAccount: activeAccount("claude"),
          sessions: sessions("claude"), visibleProviders: providerState().visibleProviders,
          runningOnly: claudeFilter === "running", filter: claudeFilter, query: claudeQuery, editor, saving, editError,
          lang, themeId: currentThemeId, slug: currentThemeSlug
        };
        const custom = sk.claudeLayout(data, helpers());
        // Early skins only draw the setup panel. Use the full workspace when there is data to show.
        const statusOnly = typeof custom === "string" && custom.includes("claude-status") && !/claude-(?:accounts|sessions)/.test(custom);
        if (typeof custom === "string" && custom && !(statusOnly && claudeReady())) return custom;
      } catch { /* Fallback. */ }
    }
    return defaultClaudeView();
  }
  function defaultProviderCard(key, count, account) {
    const a = account || activeAccount(key);
    return `<button class="tm-card tm-panel" data-tab="${key}" data-tm-provider="${key}" data-tm-part="provider-card">
      <span class="tm-between" data-tm-part="card-head"><strong class="tm-name">${label(key)}</strong>
        <span class="tm-inline tm-dim" data-tm-part="card-running">${live(count) || "0"} ${t("çalışan", "running")} ${icon("arrow")}</span></span>
      ${key === "claude" ? (claudeReady() ? claudeCardBody(a) : claudeInfo()) : `
        <span class="tm-between" data-tm-part="card-account"><span class="tm-cut" title="${esc(a.name)}">${esc(a.name || "—")}</span>${plan(a)}</span>
        <span class="tm-quotas" data-tm-part="quotas">${quota(a, "5h", key)}${quota(a, "7d", key)}${cardFreshness(a, key)}</span>`}
    </button>`;
  }
  function providerCard(key, count) {
    const a = activeAccount(key);
    const sk = activeSkin();
    if (sk && typeof sk.renderProviderCard === "function") {
      try {
        const custom = sk.renderProviderCard(key, count, a, helpers());
        // Swap the status block of early skins for live quotas while keeping their card chrome.
        if (typeof custom === "string" && custom) {
          const html = key === "claude" && claudeReady() ? custom.replace(claudeInfo(), () => claudeCardBody(a)) : custom;
          return withCardFreshness(html, a, key);
        }
      } catch { /* Fallback. */ }
    }
    return defaultProviderCard(key, count, a);
  }
  function sessionButton(key, s, recent) {
    const name = (key !== "antigravity" && s.projectName && s.projectName !== title(s) ? s.projectName + " · " : "") + title(s);
    const action = key === "codex" ? `data-open="${esc(s.id)}"`
      : key === "claude" ? `data-open-claude="${esc(s.id)}"`
      : s.id ? `data-open-ag="${esc(s.id)}"` : `data-tab="${key}"`;
    const task = `<strong class="tm-cut" title="${esc(name)}">${esc(name)}</strong>`;
    if (recent) return `<button class="tm-recent" data-tm-provider="${key}" data-tm-part="recent-item" ${action}>${task}
      <span class="tm-between tm-dim"><span class="tm-cut">${esc(model(s))}</span><span>${relative(s)}</span></span></button>`;
    const abbr = esc(providerMeta(key).short);
    return `<button class="tm-row" data-tm-provider="${key}" data-tm-part="active-row" ${action}><span class="tm-tag" data-tm-part="provider-abbr">${abbr}</span>${task}
      <span class="tm-dim tm-cut" title="${esc(model(s))}">${esc(model(s))}</span>${context(s)}
      <strong class="tm-right tm-number">${fmt(total(s))}</strong></button>`;
  }
  const empty = text => `<div class="tm-empty" data-tm-part="empty">${text}</div>`;
  function sharePct(value) {
    const n = clamp(value).toFixed(1);
    return t("%" + n, n + "%");
  }
  // splitText(ag, cdx, separator?) or splitText(ag, cdx, claude, separator?)
  function splitText(ag, cdx, cldOrSep, sep = " · ") {
    if (typeof cldOrSep !== "number") return "AG " + sharePct(ag) + (cldOrSep ?? sep) + "CDX " + sharePct(cdx);
    const parts = ["AG " + sharePct(ag)];
    if (cdx > 0 || !(cldOrSep > 0)) parts.push("CDX " + sharePct(cdx));
    if (cldOrSep > 0) parts.push("CLD " + sharePct(cldOrSep));
    return parts.join(sep);
  }
  // Works for any set of providers: {antigravity: 40, codex: 60} -> "AG 40% · CDX 60%"
  function splitTextForMap(shares, order, sep = " · ") {
    const map = shares || {};
    const ids = (list(order).length ? order : Object.keys(map)).filter(id => num(map[id]) != null);
    const used = ids.filter(id => num(map[id]) > 0);
    return (used.length ? used : ids).map(id => providerMeta(id).short + " " + sharePct(map[id])).join(sep) || "—";
  }
  function splitTextForSummary(summary, sep) {
    const s = summary || {};
    if (s.providerShares) return splitTextForMap(s.providerShares, s.providersInvolved, sep);
    const cdx = num(s.overallCodexSharePct) || 0, cld = num(s.overallClaudeSharePct) || 0;
    return splitTextForMap({antigravity: 100 - cdx - cld, codex: cdx, claude: cld}, PROVIDERS, sep);
  }
  const directionName = id => id === "antigravity" ? "AG" : providerMeta(id).label;
  const joinNames = ids => ids.map(directionName).join(" + ");
  const flatTree = node => [node, ...list(node.children).flatMap(flatTree)];
  const treeEdges = node => list(node.children).flatMap(kid => [[node, kid], ...treeEdges(kid)]);
  const byProvider = ids => [...new Set(ids)].sort((a, b) =>
    (PROVIDERS.indexOf(a) + 1 || 99) - (PROVIDERS.indexOf(b) + 1 || 99));
  // Providers reached at each depth: [["claude"], ["codex"]]
  function treeLevels(root) {
    const levels = [];
    for (let row = list(root.children); row.length; row = row.flatMap(n => list(n.children))) {
      levels.push(byProvider(row.map(n => n.provider)));
    }
    return levels;
  }
  function crossLabel(runs) {
    const direct = new Map(), chains = new Set();
    for (const tree of list(runs).flatMap(run => list(run.trees))) {
      const levels = treeLevels(tree);
      if (levels.length > 1) chains.add([directionName(tree.provider), ...levels.map(joinNames)].join(" → "));
      else if (levels.length) direct.set(tree.provider, [...(direct.get(tree.provider) || []), ...levels[0]]);
    }
    const labels = [...[...direct].map(([caller, callees]) =>
      directionName(caller) + " → " + joinNames(byProvider(callees))), ...chains];
    return labels.slice(0, 3).join(" · ") + (labels.length > 3 ? " +" + (labels.length - 3) : "");
  }
  // Built-in providers keep their own attributes because the theme skins style them.
  function openHook(provider, id) {
    const hook = BUILTIN_META[provider]?.open;
    return hook ? `${hook}="${esc(id)}"`
      : `data-open-node="${esc(id)}" data-open-provider="${esc(provider)}"`;
  }
  function crossChain(run) {
    const providerSessions = runSessions(run);
    function node(depth, provider, id, badge, name, state, tokens, info = "", extra = "", hint = "") {
      const color = BUILTIN_META[provider] ? "" : `;--tm-seg-color:${providerMeta(provider).color}`;
      return `<button type="button" class="tm-node" data-tm-part="chain-node" data-tm-depth="${esc(depth)}" style="--depth:${esc(depth)}${color}" ${openHook(provider, id)}>
        <span class="tm-tag tm-cut" title="${esc([badge, hint].filter(Boolean).join(" · "))}">${esc(badge)}</span>
        <span class="tm-node-title tm-cut" title="${esc(name)}">${esc(name)}</span>
        <span class="tm-controls tm-node-meta">
          ${info ? `<span class="tm-dim tm-cut" title="${esc(info)}">${esc(info)}</span>` : ""}
          ${state ? status(state) : ""}<strong class="tm-number">${esc(fmtCompact(tokens))}</strong>
          ${extra ? `<span class="tm-dim">${esc(extra)}</span>` : ""}
        </span></button>`;
    }
    // A session may launch others itself or through one of its subagents, at any depth.
    function branch(n, depth) {
      const {label: name} = providerMeta(n.provider), ag = n.provider === "antigravity";
      const session = list(providerSessions[n.provider]).find(s => s.id === n.id);
      const kids = list(n.children), launchedBy = id => kids.filter(k => k.callerMemberId === id && k.callerIsRoot === false);
      const signal = n.matchSignal ? `${t("Eşleşme", "Match")}: ${n.matchSignal} (${n.confidence})` : "";
      const out = [node(depth, n.provider, n.id, depth ? `↳ ${name} CLI` : t("ANA", "MAIN") + " " + directionName(n.provider),
        n.title || n.projectName || n.id, n, nodeTokens(n), depth ? model(n) : "",
        depth && num(n.cacheHitPct) != null ? "Cache " + pct(n.cacheHitPct) : "", signal)];
      const drawn = new Set();
      for (const sub of list(session?.subagents)) {
        const launched = launchedBy(sub.id);
        if (ag && !launched.length) continue; // Workers without a launch belong to the native view.
        launched.forEach(k => drawn.add(k));
        const role = sub.agentNickname ? "@" + String(sub.agentNickname).replace(/^@/, "") : sub.agentId || sub.agentRole;
        const badge = ag ? launched[0].callerRole || "@worker"
          : [`↳ ${name} ${t("Alt Ajanı", "Subagent")}`, role].filter(Boolean).join(" · ");
        out.push(node(depth + 1, n.provider, sub.id, badge, sub.title || sub.id, sub.isRunning || !ag ? sub : null, nodeTokens(sub)));
        out.push(...launched.flatMap(k => branch(k, depth + 2)));
      }
      out.push(...kids.filter(k => !drawn.has(k)).flatMap(k => branch(k, depth + 1)));
      return out;
    }
    const nodes = list(run.trees).flatMap(tree => branch(tree, 0));
    return `<div class="tm-chain" data-tm-part="cross-chain"><h3>${t("Çağrı Zinciri", "Call Chain")}</h3>${nodes.join("")}</div>`;
  }
  function segment(id, tag, width) {
    const known = BUILTIN_META[id], color = known ? "" : `--tm-seg-color:${providerMeta(id).color}`;
    const style = [width == null ? "" : `width:${width}%`, color].filter(Boolean).join(";");
    return `<${tag} class="${known ? known.cls : "tm-ext-segment"}" data-tm-segment="${esc(id)}"${style ? ` style="${esc(style)}"` : ""}></${tag}>`;
  }
  function crossItem(run) {
    const open = expandedCross.has(String(run.id));
    const ids = list(run.providersInvolved), shares = run.providerShares || {}, tokens = run.providerTokens || {};
    const accounts = ids.map(id => run.providerAccounts?.[id]?.name || run[id + "AccountName"]).filter(Boolean)
      .map(name => `<span class="tm-tag tm-cut" title="${esc(name)}">${esc(name)}</span>`).join(" ↔ ");
    const calls = {};
    for (const [, callee] of list(run.trees).flatMap(treeEdges)) calls[callee.provider] = (calls[callee.provider] || 0) + 1;
    return `<div class="tm-cross-item" data-tm-part="cross-item" data-cross-run="${esc(run.id)}">
      <div class="tm-controls">
        <button type="button" class="tm-cross-heading" data-expand-cross="${esc(run.id)}" aria-expanded="${esc(open)}">
          <span aria-hidden="true" class="tm-caret">${open ? "▾" : "▸"}</span>
          <span class="tm-cut" title="${esc(run.title)}">${esc(run.title)}</span>${run.isRunning ? status(run) : ""}
        </button>
        ${accounts ? `<span class="tm-inline tm-cross-accounts">${accounts}</span>` : ""}
        ${byProvider(Object.keys(calls)).map(id => `<span class="tm-tag">${esc(calls[id])} ${esc(providerMeta(id).label)}</span>`).join("")}
        <span class="tm-dim">${esc(relative(run))}</span>
      </div>
      <div class="tm-cross-track" data-tm-part="cross-track" aria-hidden="true">${
        ids.filter(id => shares[id] > 0).map(id => segment(id, "span", clamp(shares[id]))).join("")}</div>
      <div class="tm-between tm-controls">
        <div class="tm-controls tm-breakdown tm-number">
          <span data-tm-part="cross-direction">${esc(crossLabel([run]))}</span>
          ${ids.map(id => `<span>${segment(id, "i")}${esc(providerMeta(id).short)} ${esc(fmtCompact(tokens[id]))} (${esc(sharePct(shares[id]))})</span>
          <span class="tm-sep" aria-hidden="true">·</span>`).join("")}
          <strong>Σ ${esc(fmtCompact(run.combinedTokens))}</strong>
        </div>
        <span class="${run.targetBandOk ? "tm-live" : "tm-tag"}" data-param="cross_split">${esc(splitTextForMap(shares, ids, " / "))}</span>
      </div>${open ? crossChain(run) : ""}
    </div>`;
  }

  // Field name for the selected metric: providerTokens, netProviderTokens or weightedProviderTokens
  const metricKey = name => crossMetric === "raw" ? name : crossMetric + name[0].toUpperCase() + name.slice(1);
  const nodeTokens = n => num(crossMetric === "raw" ? n.cumulativeTokens ?? n.totalTokens : n[crossMetric + "Tokens"])
    ?? num(n.cumulativeTokens ?? n.totalTokens) ?? 0;
  // A provider without a tab of its own counts as visible unless the server says otherwise.
  function crossVisible() {
    const {visibleProviders} = providerState();
    return id => visibleProviders.includes(id) ||
      (!PROVIDERS.includes(id) && snapshot.providers?.items?.[id]?.visible !== false);
  }
  // Snapshots without `tree` only describe Antigravity roots and their workers.
  function legacyTree(run) {
    return {
      provider:"antigravity", id:run.rootAntigravityId, title:run.title, isRunning:run.isRunning, totalTokens:run.antigravityTokens,
      netTokens:run.netAntigravityTokens, weightedTokens:run.weightedAntigravityTokens,
      children:list(run.spawnerWorkers).flatMap(w => ["codex", "claude"].flatMap(provider => list(w[provider + "Sessions"])
        .map(s => ({...s, provider, callerMemberId:w.agId, callerRole:w.agRole, callerIsRoot:isRootWorker(run, w), children:[]}))))
    };
  }
  const isRootWorker = (run, w) => w.isRoot ?? String(w.agId) === String(run.rootAntigravityId);
  // Those snapshots have no `providerSessions` either, but the workers hold the same sessions and hierarchy.
  function runSessions(run) {
    if (run.providerSessions) return run.providerSessions;
    const workers = list(run.spawnerWorkers);
    return {
      antigravity:[{id:run.rootAntigravityId, title:run.title, subagents:workers.filter(w => !isRootWorker(run, w)).map(w => ({
        id:w.agId, title:w.agTitle, agentRole:w.agRole, isRunning:w.isRunning,
        totalTokens:w.agTokens, netTokens:w.agNetTokens, weightedTokens:w.agWeightedTokens
      }))}],
      codex:workers.flatMap(w => list(w.codexSessions)),
      claude:workers.flatMap(w => list(w.claudeSessions))
    };
  }
  function calleesOf(run) {
    if (!run) return [];
    if (Array.isArray(run.calleeProviders)) return run.calleeProviders;
    return byProvider([
      ...list(run.tree?.children).map(n => n.provider),
      ...["codex", "claude"].filter(id => num(run[id + "Count"]) > 0 ||
        list(run.spawnerWorkers).some(w => list(w[id + "Sessions"]).length))
    ]);
  }
  // Cut hidden providers out of the call tree. Each remaining connected part is one tree.
  function visibleTrees(node, show) {
    const detached = [];
    function keep(n) {
      const children = [];
      for (const kid of list(n.children)) {
        if (show(kid.provider)) children.push(keep(kid));
        else detached.push(...list(kid.children).flatMap(k => visibleTrees(k, show)));
      }
      return {...n, children};
    }
    if (!show(node.provider)) return list(node.children).flatMap(k => visibleTrees(k, show));
    return [keep(node), ...detached];
  }
  function sharesOf(tokens) {
    const sum = Object.values(tokens).reduce((a, b) => a + b, 0);
    return Object.fromEntries(Object.entries(tokens).map(([id, n]) => [id, sum > 0 ? 100 * n / sum : 0]));
  }
  // Recompute tokens and shares for the selected metric and the visible part of the run.
  function projectCrossRun(run) {
    const whole = run?.tree || (run?.rootAntigravityId ? legacyTree(run) : null);
    if (!whole) return null;
    const trees = visibleTrees(whole, crossVisible()).filter(tree => list(tree.children).length);
    if (!trees.length) return null;
    const nodes = trees.flatMap(flatTree);
    const complete = nodes.length === flatTree(whole).length, served = complete && run[metricKey("providerTokens")];
    const caller = trees[0].provider;
    const providersInvolved = [caller, ...byProvider(nodes.map(n => n.provider)).filter(id => id !== caller)];
    const providerTokens = {}, providerCounts = {};
    for (const id of providersInvolved) {
      const own = nodes.filter(n => n.provider === id);
      providerCounts[id] = own.length;
      providerTokens[id] = num(served?.[id]) ?? own.reduce((sum, n) => sum + nodeTokens(n), 0);
    }
    const providerShares = sharesOf(providerTokens);
    // The balance compares the root session with everything below it. The caller's provider may appear again
    // further down (A → B → A), so its total share says nothing about the balance.
    const tokensOf = group => group.reduce((sum, n) => sum + nodeTokens(n), 0);
    const allTokens = tokensOf(nodes), rootShare = allTokens > 0 ? 100 * tokensOf(trees) / allTokens : 0;
    const servedBand = complete ? [run[metricKey("targetBandOk")], run.targetBandOk].find(v => typeof v === "boolean") : undefined;
    const next = Object.assign({}, run, {
      providerSessions:runSessions(run), trees, providersInvolved, providerTokens, providerShares, providerCounts, callerProvider:caller,
      title:complete ? run.title : trees[0].title || run.title,
      isRunning:complete ? run.isRunning : nodes.some(running),
      combinedTokens:Object.values(providerTokens).reduce((a, b) => a + b, 0),
      targetBandOk:servedBand ?? (rootShare >= 30 && rootShare <= 70)
    });
    if (!next.isRunning) next.status = "IDLE";
    for (const id of PROVIDERS) {
      next[id + "Tokens"] = providerTokens[id] || 0;
      next[id + "SharePct"] = providerShares[id] || 0;
      if (id !== "antigravity") next[id + "Count"] = providerCounts[id] || 0;
    }
    return next;
  }
  function crossMetricToggle() {
    const opts = [
      ["net", t("Net", "Net"), t("Cache hariç (yeni girdi + çıktı)", "Excluding cache (uncached input + output)")],
      ["weighted", t("Ağırlıklı", "Weighted"), t("Maliyet eşdeğeri: 0.1× cache + 1× girdi + 5× çıktı", "Cost-weighted: 0.1× cache + 1× input + 5× output")],
      ["raw", t("Ham", "Raw"), t("Cache dahil kümülatif toplam token", "Cumulative total tokens including cache")]
    ];
    return `<div class="tm-segments tm-cross-metric" role="group" aria-label="${esc(t("Pay hesaplama modu", "Share metric mode"))}">${
      opts.map(([id, labelTxt, tip]) =>
        `<button type="button" class="tm-btn" data-cross-metric="${id}" aria-pressed="${crossMetric === id}" title="${esc(tip)}">${esc(labelTxt)}</button>`
      ).join("")
    }</div>`;
  }
  const visibleCrossRuns = () => list(snapshot.crossRuns).map(projectCrossRun).filter(Boolean);
  // Every session belongs to at most one run, so adding up the runs never counts one twice.
  function visibleCrossSummary(runs) {
    const providersInvolved = byProvider(runs.flatMap(run => run.providersInvolved));
    const providerTokens = Object.fromEntries(providersInvolved.map(id =>
      [id, runs.reduce((sum, run) => sum + (num(run.providerTokens[id]) || 0), 0)]));
    const providerShares = sharesOf(providerTokens);
    const directions = new Map();
    for (const [caller, callee] of runs.flatMap(run => run.trees).flatMap(treeEdges)) {
      const directionCode = caller.provider + "->" + callee.provider;
      const entry = directions.get(directionCode) || {directionCode, count:0, callerProvider:caller.provider,
        calleeProvider:callee.provider, directionLabel:directionName(caller.provider) + " → " + directionName(callee.provider)};
      entry.count++;
      directions.set(directionCode, entry);
    }
    return {
      totalRuns: runs.length,
      runningRuns: runs.filter(running).length,
      providersInvolved, providerTokens, providerShares,
      directions: [...directions.values()].sort((a, b) => b.count - a.count),
      antigravityTokens: providerTokens.antigravity || 0,
      codexTokens: providerTokens.codex || 0,
      claudeTokens: providerTokens.claude || 0,
      combinedTokens: Object.values(providerTokens).reduce((a, b) => a + b, 0),
      overallCodexSharePct: providerShares.codex || 0,
      overallClaudeSharePct: providerShares.claude || 0
    };
  }
  function defaultCrossSection() {
    const runs = visibleCrossRuns();
    const summary = visibleCrossSummary(runs);
    const count = num(summary.runningRuns) ?? runs.filter(running).length;
    const combined = num(summary.combinedTokens) || 0;
    return `<section class="tm-section tm-stack" data-tm-region="overview-cross">
      <div class="tm-section-head tm-between tm-controls" data-tm-part="section-head">
        <div class="tm-controls">
          <h2 data-param="cross_runs">${t("Cross Çalışmalar", "Cross-Provider Runs")} <span class="tm-dim">(${esc(crossLabel(runs))})</span></h2>
          <span class="tm-tag">${esc(summary.totalRuns ?? runs.length)}</span>${count > 0 ? live(count) : ""}
          ${combined > 0 ? `<span class="tm-tag" data-param="cross_split">${esc(splitTextForSummary(summary))}</span>` : ""}
        </div>
        ${crossMetricToggle()}
      </div>
      <div class="tm-panel" data-tm-part="cross-list">${runs.map(crossItem).join("")}</div>
    </section>`;
  }
  function crossSection() {
    const runs = visibleCrossRuns();
    const summary = visibleCrossSummary(runs);
    const sk = activeSkin();
    if (sk && typeof sk.renderCrossSection === "function") {
      try {
        let custom = sk.renderCrossSection(runs, summary, helpers());
        if (typeof custom === "string" && custom) {
          if (!custom.includes("data-cross-metric")) {
            const idx = custom.indexOf("</h2>");
            if (idx !== -1) custom = custom.slice(0, idx + 5) + crossMetricToggle() + custom.slice(idx + 5);
          }
          return custom;
        }
      } catch { /* Fallback. */ }
    }
    return defaultCrossSection();
  }

  function overviewProvidersSection(counts) {
    const {visibleProviders} = providerState();
    return `<section class="tm-section" data-tm-region="overview-providers">
      <div class="tm-grid" data-tm-part="provider-grid" data-cols="${visibleProviders.length}">
        ${visibleProviders.map(key => providerCard(key, counts[key])).join("")}
      </div>
    </section>`;
  }
  function overviewActiveSection(activeRows) {
    return `<section class="tm-section tm-stack" data-tm-region="overview-active">
      <div class="tm-section-head" data-tm-part="section-head">
        <h2 data-param="provider_overview">${t("Şu An Çalışanlar", "Active Now")} ${live(activeRows.length)}</h2>
      </div>
      <div class="tm-panel" data-tm-part="active-list">${activeRows.map(({key, s}) => sessionButton(key, s, false)).join("") ||
        empty(t("Şu an çalışan oturum yok", "No sessions currently running"))}</div>
    </section>`;
  }
  function overviewRecentSection() {
    const {visibleProviders} = providerState();
    return `<section class="tm-section tm-stack" data-tm-region="overview-recent">
      <div class="tm-section-head" data-tm-part="section-head">
        <h2>${t("Son Etkinlik", "Recent Activity")}</h2>
      </div>
      <div class="tm-grid" data-tm-part="recent-grid" data-cols="${visibleProviders.length}">
        ${visibleProviders.map(key => `<div class="tm-panel" data-tm-provider="${key}" data-tm-part="recent-provider">
          <h3 class="tm-pad">${label(key)}</h3>
          ${sessions(key).slice().sort(latest).slice(0, 2).map(s => sessionButton(key, s, true)).join("") ||
            empty(t("Henüz oturum yok", "No sessions yet"))}</div>`).join("")}
      </div>
    </section>`;
  }
  function defaultOverview(counts, activeRows, hasCross) {
    return `${overviewProvidersSection(counts)}${overviewActiveSection(activeRows)}${hasCross ? crossSection() : ""}${overviewRecentSection()}`;
  }
  function overview(counts) {
    const {visibleProviders} = providerState();
    const activeRows = visibleProviders.flatMap(key => sessions(key).filter(running).map(s => ({key, s})))
      .sort((a, b) => latest(a.s, b.s));
    const crossRuns = visibleCrossRuns();
    const hasCross = visibleProviders.length >= 2 && crossRuns.length > 0;
    const sk = activeSkin();
    if (sk && typeof sk.overviewLayout === "function") {
      try {
        const activeAccounts = Object.fromEntries(visibleProviders.map(k => [k, activeAccount(k)]));
        const recentByProvider = Object.fromEntries(visibleProviders.map(k => [k, sessions(k).slice().sort(latest).slice(0, 2)]));
        const data = {
          snapshot, counts, visibleProviders, activeRows, crossRuns, hasCross,
          crossSummary: visibleCrossSummary(crossRuns), activeAccounts, recentByProvider,
          lang, themeId: currentThemeId, slug: currentThemeSlug
        };
        const custom = sk.overviewLayout(data, helpers());
        if (typeof custom === "string" && custom) return custom;
      } catch { /* Fall back to default semantic overview on skin error. */ }
    }
    return defaultOverview(counts, activeRows, hasCross);
  }

  const DEFAULT_CLAUDE_PLANS = [
    { id: "pro", label: "Claude Pro", shortLabel: "Pro", multiplier: 1 },
    { id: "team", label: "Claude Team", shortLabel: "Team", multiplier: 3 },
    { id: "max-5x", label: "Claude Max (5×)", shortLabel: "Max 5×", multiplier: 5 },
    { id: "enterprise", label: "Claude Enterprise", shortLabel: "Enterprise", multiplier: 10 },
    { id: "max-20x", label: "Claude Max (20×)", shortLabel: "Max 20×", multiplier: 20 },
    { id: "custom", label: "Özel Limit", shortLabel: "Özel", multiplier: null }
  ];
  const claudePlans = () => {
    const p = list(snapshot.claude?.plans);
    return p.length ? p : DEFAULT_CLAUDE_PLANS;
  };
  function planSelect() {
    return `<select name="plan" aria-label="${t("Claude planı", "Claude plan")}">${claudePlans().map(p =>
      `<option value="${esc(p.id)}" ${p.id === editor.plan ? "selected" : ""}>${esc(p.id === "custom" ? t("Özel", "Custom") : p.label || p.id)}</option>`).join("")}</select>`;
  }
  function formButtons(submit) {
    return `<button type="submit" class="tm-btn tm-primary" ${saving ? "disabled" : ""}>${submit}</button>
      <button type="button" class="tm-btn" data-action="cancel">${t("İptal", "Cancel")}</button>`;
  }
  function accountForm() {
    const add = editor.action === "add";
    return `<form class="tm-controls" data-edit>
      <input name="name" required ${cliTab() === "claude" ? 'maxlength="40" ' : ""}autocomplete="off" placeholder="${t("Hesap adı", "Account name")}"
        aria-label="${t("Hesap adı", "Account name")}" value="${escRaw(editor.name)}">
      ${add && cliTab() === "claude" && claudePlans().length ? planSelect() : ""}
      ${formButtons(add ? t("Ekle", "Add") : t("Kaydet", "Save"))}</form>`;
  }
  function field(name, text, attrs) {
    return `<label class="tm-field"><span>${text}</span><input type="number" name="${name}" required ${attrs} value="${esc(editor[name])}"></label>`;
  }
  function limitsForm() {
    if (editor?.action !== "limits") return "";
    return `<form data-edit="limits" data-tm-part="limits-form">
      <label class="tm-field"><span>Plan</span>${planSelect()}</label>
      ${field("limit5h", t("5s ağırlıklı limit", "5h weighted limit"), 'min="1" step="1"')}
      ${field("limit7d", t("7g ağırlıklı limit", "7d weighted limit"), 'min="1" step="1"')}
      ${field("warnThresholdPct", t("Uyarı eşiği (%)", "Warning threshold (%)"), 'min="1" max="50" step="any"')}
      <div class="tm-controls tm-form-wide">${formButtons(t("Kaydet", "Save"))}</div></form>`;
  }
  function observeForm() {
    if (editor?.action !== "observe") return "";
    const account = claudeAccounts().find(a => String(a.id) === editor.id);
    const recent = list(account?.observations).slice().sort((a, b) => epoch(b.at) - epoch(a.at)).slice(0, 5);
    const windows = {"5h": t("5s", "5h"), "7d": t("7g", "7d")};
    const note = t("Not (isteğe bağlı)", "Note (optional)");
    return `<form data-edit="observe" data-tm-part="observe-form">
      <label class="tm-field"><span>${t("Pencere", "Window")}</span><select name="window">${Object.entries(windows).map(([id, name]) =>
        `<option value="${id}" ${id === editor.window ? "selected" : ""}>${name}</option>`).join("")}</select></label>
      ${field("remainingPct", t("Kalan %", "Remaining %"), 'min="0" max="100" step="any"')}
      <label class="tm-field"><span>${t("Sıfırlanma (dk)", "Reset in (min)")}</span><input type="number" name="resetInMinutes" min="1" step="1"
        placeholder="${t("ör. 180", "e.g. 180")}" value="${esc(editor.resetInMinutes)}"></label>
      <label class="tm-field tm-form-wide"><span>${note}</span><input name="note" maxlength="500" autocomplete="off" value="${escRaw(editor.note)}"></label>
      <div class="tm-controls tm-form-wide">${formButtons(t("Kaydet", "Save"))}
        <button type="button" class="tm-btn" data-action="reset-window" data-param="calib_reset_window" ${saving ? "disabled" : ""}>${t("%100 Yenilendi", "100% Reset")}</button></div>
      ${recent.length ? `<div class="tm-obs-list tm-form-wide" data-tm-part="obs-list"><strong>${t("Son gözlemler", "Recent observations")}</strong>${recent.map(o =>
        `<div class="tm-obs"><span class="tm-number">${esc(windows[o.window] || o.window)} · ${pct(o.remainingPct)}</span>${
            o.isReset ? `<span class="tm-tag" data-tm-part="obs-reset">${t("Yenilendi", "Reset")}</span>` : ""}
          <span class="tm-dim tm-cut tm-grow" title="${esc(o.note)}">${esc([relative({updatedEpoch:o.at}), o.note].filter(Boolean).join(" · "))}</span>
          <button type="button" class="tm-icon" data-action="delete-obs" data-obs-id="${esc(o.id)}"
            aria-label="${t("Gözlemi sil", "Delete observation")}" ${saving ? "disabled" : ""}>${icon("remove")}</button></div>`).join("")}</div>` : ""}
    </form>`;
  }
  function claudePlanRow(a, meta) {
    const id = String(a.id);
    const planId = String(a.plan || a.planType || "pro");
    const plans = claudePlans();
    const matched = plans.find(p => p.id === planId);
    const mult = num(matched?.multiplier ?? a.planMultiplier);
    const action = meta?.editorAction ?? (editor?.id === id ? editor.action : null);
    const isDisabled = meta?.saving ?? saving ? "disabled" : "";
    const multLabel = mult ? `${mult}× ${t("PRO BAZ", "PRO BASE")}` : t("ÖZEL LİMİT", "CUSTOM LIMIT");
    return `<div class="tm-plan-row" data-tm-part="plan-row">
      <select class="tm-plan-select" data-action="claude-plan" data-account-id="${esc(id)}" aria-label="${t("Claude planı", "Claude plan")}" ${isDisabled}>${
        plans.map(p => `<option value="${esc(p.id)}" ${p.id === planId ? "selected" : ""}>${esc(p.id === "custom" ? t("Özel", "Custom") : (p.shortLabel || p.label || p.id))}</option>`).join("")
      }</select>
      <span class="tm-plan-mult tm-dim tm-number" data-tm-part="plan-multiplier">${esc(multLabel)}</span>
      <button type="button" class="tm-btn tm-btn-xs" data-action="limits" data-param="claude_limits" aria-expanded="${action === "limits"}" ${isDisabled}>${t("Limitler", "Limits")}</button>
    </div>`;
  }
  function codexPlanRow(a) {
    const badge = plan(a), sync = accountLastSync(a, "codex");
    if (!badge && !sync) return "";
    return `<div class="tm-plan-row tm-between" data-tm-part="plan-row">${badge}${sync}</div>`;
  }
  // Inline Claude plan selector, limits trigger, warning badge and open limits form.
  // Calibration lives exclusively in the unified bottom Calibration + OLS bar (claudeOlsSection).
  function claudeAccountControls(a, meta) {
    const action = meta?.editorAction ?? (editor?.id === String(a.id) ? editor.action : null);
    const warn = claudeQuotaWarnBadge(a);
    return `<div class="tm-claude-tools" data-tm-part="claude-tools">
      ${claudePlanRow(a, meta)}
      ${warn ? `<div class="tm-controls">${warn}</div>` : ""}
      ${action === "limits" ? limitsForm() : ""}</div>`;
  }
  // The bridge owns the wording, so these views and the native Codex tab always agree.
  function freshnessLine(a, part, staleOnly, provider = "codex") {
    const bridge = window.__TM_BRIDGE;
    const options = { lang, serverEpoch: num(snapshot.serverEpoch), elapsedSeconds: (nowMono() - snapshotAt) / 1000 };
    const codex = provider === "codex";
    const info = codex ? bridge?.codexFreshness?.(a, options) : bridge?.sharedAccountLine?.(a, provider, options);
    if (!info || (codex && staleOnly && !(info.showOnCard ?? info.stale))) return "";
    return `<span class="tm-dim tm-number tm-codex-freshness" data-tm-part="${part}" data-tm-state="${info.state}" data-i18n-skip="1" title="${esc(info.title)}">${esc(info.text)}</span>`;
  }
  function accountLastSync(a, provider = accountProvider(a)) {
    return freshnessLine(a, "account-sync", false, provider);
  }
  // Overview cards stay clean until the record is old enough to matter or the account is shared.
  function cardFreshness(a, provider = "codex") {
    return freshnessLine(a, "card-freshness", true, provider);
  }
  // Skins draw their own card, so the line goes at the end of its quota block, inside that block's padding.
  function withCardFreshness(html, a, provider = "codex") {
    const line = html.includes("tm-codex-freshness") ? "" : cardFreshness(a, provider);
    return line ? html.replace(/(?:<\/span>\s*)?<\/button>\s*$/, end => line + end) : html;
  }
  const claudeAccountFoot = a => claudeQuotaWarnBadge(a) + freshnessLine(a, "account-sync", false, "claude");
  const accountFoot = foot => foot ? `<div class="tm-between tm-controls tm-acc-subfoot" data-tm-part="account-foot">${foot}</div>` : "";
  // Most skins draw their own account card without the shared-account line, so it goes at the end of the card.
  function withAccountCardFreshness(html, a, provider) {
    if (provider !== "claude" || html.includes("tm-codex-freshness")) return html;
    const foot = accountFoot(claudeAccountFoot(a));
    return foot ? html.replace(/<\/\w+>\s*$/, end => foot + end) : html;
  }
  function defaultAccountCard(a, index, count, provider = accountProvider(a)) {
    const claude = provider === "claude";
    const id = String(a.id), selected = a.id === activeAccount(provider).id;
    const editing = editor?.id === id, disabled = saving ? "disabled" : "";
    return `<div class="tm-panel tm-card ${selected ? "tm-selected" : ""}" data-account="${esc(id)}" data-tm-provider="${provider}"${
      claude ? ` data-tm-below-threshold="${a.belowThreshold ? "true" : "false"}"` : ""} data-tm-part="account-card" data-tm-selected="${selected ? "true" : "false"}" data-tm-index="${index + 1}">
      <div class="tm-acc-head" data-tm-part="account-head">
        <div class="tm-acc-title-wrap">
          <button type="button" class="tm-icon tm-grip" draggable="true" data-drag="account" aria-label="${t("Hesabı sırala", "Reorder account")}" ${disabled}>${icon("grip")}</button>
          <span class="tm-acc-idx tm-number" data-tm-part="account-index">${String(index + 1).padStart(2, "0")}</span>
          <button type="button" class="tm-name tm-cut" data-action="update" ${disabled} title="${t("Yeniden adlandır", "Rename")}">${esc(a.name)}</button>
        </div>
        <div class="tm-acc-actions" data-tm-part="account-actions">
          <button type="button" class="tm-btn tm-btn-xs" data-action="update" ${disabled} title="${t("Yeniden adlandır", "Rename")}">${t("Ad", "Name")}</button>
          ${selected
            ? `<span class="tm-live tm-acc-active-pill" data-tm-part="active-seal">${t("Aktif", "Active")}</span>`
            : `<button type="button" class="tm-btn tm-btn-xs" data-action="switch" ${disabled}>${t("Aktif Yap", "Activate")}</button>`}
          ${count > 1 ? `<button type="button" class="tm-icon tm-btn-del" data-action="delete" aria-label="${t("Hesabı sil", "Delete account")}" ${disabled}>${icon("close")}</button>` : ""}
        </div>
      </div>
      ${editing && editor.action === "update" ? accountForm() : ""}
      ${editing && editor.action === "delete" ? `<div class="tm-acc-confirm tm-controls">
        <strong>${t("Hesap silinsin mi?", "Delete account?")}</strong>
        <button type="button" class="tm-btn tm-primary" data-action="confirm" ${disabled}>${t("Sil", "Delete")}</button>
        <button type="button" class="tm-btn" data-action="cancel">${t("İptal", "Cancel")}</button>
      </div>` : ""}
      ${claude ? claudePlanRow(a, { editorAction: editing ? editor.action : null, saving }) : codexPlanRow(a)}
      <div class="tm-quotas" data-tm-part="quotas">${quota(a, "5h", provider, true)}${quota(a, "7d", provider, true)}</div>
      ${claude && editing && editor.action === "limits" ? limitsForm() : ""}
      ${claude ? accountFoot(claudeAccountFoot(a)) : ""}
    </div>`;
  }
  function accountCard(a, index, count, provider = accountProvider(a)) {
    const sk = activeSkin();
    if (sk && typeof sk.renderAccountCard === "function") {
      try {
        const id = String(a.id), selected = a.id === activeAccount(provider).id;
        const editing = editor?.id === id;
        const meta = { selected, editing, saving, editorAction: editing ? editor.action : null, provider };
        const custom = sk.renderAccountCard(a, index, count, meta, helpers());
        if (typeof custom === "string" && custom) {
          if (provider !== "claude" || custom.includes('data-action="limits"')) return withAccountCardFreshness(custom, a, provider);
          // This skin predates Claude, so add the controls and state hooks inside its own card.
          const card = custom.replace(/<\/\w+>\s*$/, end => claudeAccountControls(a, meta) + end)
            .replace("data-account=", () => `data-tm-provider="claude" data-tm-below-threshold="${a.belowThreshold ? "true" : "false"}" data-account=`);
          if (card.includes('data-action="limits"')) return withAccountCardFreshness(card, a, provider);
        }
      } catch { /* Fallback. */ }
    }
    return defaultAccountCard(a, index, count, provider);
  }
  function providerKpiSection(provider) {
    const claude = provider === "claude";
    const summary = snapshot[provider]?.summary || {};
    const roots = sessions(provider);
    const allNodes = roots.flatMap(s => [s, ...list(s.subagents)]);
    const runningNodes = allNodes.filter(running);
    const totalParents = num(summary.totalParents) ?? roots.length;
    const totalSubagents = num(summary.totalSubagents) ?? Math.max(0, allNodes.length - roots.length);
    const runningCount = num(summary.runningCount) ?? runningNodes.length;
    const idleCount = num(summary.idleCount) ?? Math.max(0, allNodes.length - runningCount);
    const activeContextTokens = num(summary.activeContextTokens) ??
      runningNodes.reduce((acc, s) => acc + (num(s.contextUsed ?? s.contextTokens) || 0), 0);
    const activeTotalTokens = num(summary.activeTotalTokens) ??
      runningNodes.reduce((acc, s) => acc + (num(s.totalTokens) || 0), 0);

    const has7d = num(summary.window7dTokens) != null;
    const cumTotal = has7d ? num(summary.window7dTokens) : (num(summary.totalTokens) ?? 0);
    let inTok, caTok, outTok;
    if (has7d) {
      inTok = num(summary.window7dInputTokens) ?? 0;
      caTok = (num(summary.window7dCacheReadTokens) ?? 0) + (num(summary.window7dCacheWriteTokens) ?? 0);
      outTok = num(summary.window7dOutputTokens) ?? 0;
      if (!claude && inTok >= caTok && inTok + caTok + outTok > cumTotal * 1.05) {
        inTok = Math.max(0, inTok - caTok);
      }
    } else if (claude) {
      inTok = num(summary.inputTokens) ?? 0;
      caTok = (num(summary.cacheReadTokens) ?? 0) + (num(summary.cacheCreationTokens) ?? 0);
      outTok = num(summary.outputTokens) ?? 0;
    } else {
      caTok = num(summary.cachedInputTokens) ?? 0;
      const rawIn = num(summary.inputTokens) ?? 0;
      inTok = Math.max(0, rawIn - caTok);
      outTok = num(summary.outputTokens) ?? 0;
    }
    const segSum = inTok + caTok + outTok;
    const inPct = segSum > 0 ? Math.min(100, Math.max(0, (100 * inTok) / segSum)) : 0;
    const caPct = segSum > 0 ? Math.min(100 - inPct, Math.max(0, (100 * caTok) / segSum)) : 0;
    const outPct = segSum > 0 ? Math.max(0, 100 - inPct - caPct) : 0;
    const cacheHitVal = num(summary.cacheHitPct) ?? (inTok + caTok > 0 ? (100 * caTok) / (inTok + caTok) : null);

    const activeFoot = `${fmt(idleCount)} ${t("BOŞTA", "IDLE")} · ${fmt(totalParents)} ${t("ANA", "MAIN")} (+${fmt(totalSubagents)} ${t("AJAN", "AGENT")})`;
    const ctxFoot = `${t("KÜMÜLATİF:", "CUMULATIVE:")} ${fmtCompact(activeTotalTokens)}`;
    const cumFoot = `IN ${fmtCompact(inTok)} · CA ${fmtCompact(caTok)} · OUT ${fmtCompact(outTok)}`;

    return `<section class="tm-section tm-kpi-section" data-tm-region="${provider}-kpis">
      <div class="tm-kpi-strip" data-tm-part="kpi-strip">
        <div class="tm-kpi-card tm-panel" data-tm-part="kpi-card" data-tm-kpi="active">
          <div class="tm-kpi-label" data-param="kpi_active_sessions">${t("Aktif Süreçler", "Active Processes")}</div>
          <div class="tm-kpi-value tm-number">${esc(fmt(runningCount))}</div>
          <div class="tm-kpi-foot tm-dim tm-number">${esc(activeFoot)}</div>
        </div>
        <div class="tm-kpi-card tm-panel" data-tm-part="kpi-card" data-tm-kpi="context">
          <div class="tm-kpi-label" data-param="kpi_active_context">${t("Aktif Bağlam Yükü", "Active Context Load")}</div>
          <div class="tm-kpi-value tm-number">${esc(fmtCompact(activeContextTokens))}</div>
          <div class="tm-kpi-foot tm-dim tm-number">${esc(ctxFoot)}</div>
        </div>
        <div class="tm-kpi-card tm-panel" data-tm-part="kpi-card" data-tm-kpi="cumulative">
          <div class="tm-kpi-label" data-param="kpi_cumulative_tokens">${t("Kümülatif Token (7 Gün)", "Cumulative Tokens (7d)")}</div>
          <div class="tm-kpi-value tm-number">${esc(fmtCompact(cumTotal))}</div>
          <div class="tm-kpi-bar" data-tm-part="kpi-bar" aria-hidden="true">
            <span class="tm-kpi-seg-in" style="width:${inPct.toFixed(1)}%"></span>
            <span class="tm-kpi-seg-ca" style="width:${caPct.toFixed(1)}%"></span>
            <span class="tm-kpi-seg-out" style="width:${outPct.toFixed(1)}%"></span>
          </div>
          <div class="tm-kpi-foot tm-dim tm-number">${esc(cumFoot)}</div>
        </div>
        <div class="tm-kpi-card tm-panel" data-tm-part="kpi-card" data-tm-kpi="cache">
          <div class="tm-kpi-label" data-param="kpi_cache_hit">${t("Cache İsabet", "Cache Hit")}</div>
          <div class="tm-kpi-value tm-number">${esc(pct(cacheHitVal))}</div>
          <div class="tm-kpi-foot tm-dim">${t("Önbellek Verimi", "Cache Efficiency")}</div>
        </div>
      </div>
    </section>`;
  }
  const codexKpiSection = () => providerKpiSection("codex");
  const claudeKpiSection = () => providerKpiSection("claude");

  function fmtWeightX(v) {
    const n = num(v);
    if (n == null) return "—";
    const r = Math.round(n * 100) / 100;
    return (Number.isInteger(r) ? r.toFixed(1) : r.toString()) + "x";
  }
  function olsSharedNote(accountId) {
    return claudeAccounts().find(a => String(a.id) === String(accountId))?.sharedAccountEffective === true
      ? t("Seçili hesap paylaşımlı — OLS öğrenmesine dahil edilmez.", "Selected account is shared — excluded from OLS learning.")
      : t("Paylaşımlı hesaplar OLS öğrenmesine dahil edilmez.", "Shared accounts are excluded from OLS learning.");
  }
  function claudeOlsSection() {
    const accounts = claudeAccounts();
    const activeId = String(activeAccount("claude").id || "");
    const ols = snapshot.claude?.olsEstimate || null;
    const selectedId = accounts.some(a => String(a.id) === String(claudeCal.accountId))
      ? String(claudeCal.accountId) : String(activeId || accounts[0]?.id || "");
    const allObs = accounts.flatMap(a =>
      list(a.observations).map(o => ({ ...o, accountId: a.id, accountName: a.name }))
    ).sort((a, b) => epoch(b.at) - epoch(a.at));
    const obsCount = num(ols?.observationCount) ?? allObs.length;
    const pairCount = num(ols?.pairCount) ?? 0;
    const windows = { "5h": t("5s", "5h"), "7d": t("7g", "7d") };
    const disabled = saving ? "disabled" : "";

    let readoutText = "";
    const hasLearned = ols && (ols.status === "learned" || ols.canApply || num(ols.proBase5h) > 0 || num(ols.proBase7d) > 0);
    if (hasLearned) {
      const tw = ols.tokenWeights || {};
      const twStr = [
        `In ${fmtWeightX(tw.input ?? 1)}`,
        `CW ${fmtWeightX(tw.cacheWrite ?? 1.25)}`,
        `CR ${fmtWeightX(tw.cacheRead ?? 0.1)}`,
        `Out ${fmtWeightX(tw.output ?? 5)}`
      ].join(" · ");
      const mmStr = ols.modelMultipliers && typeof ols.modelMultipliers === "object"
        ? Object.entries(ols.modelMultipliers)
            .filter(([, val]) => num(val) != null)
            .map(([k, val]) => `${k.toLowerCase()} ${fmtWeightX(val)}`)
            .join(" · ")
        : "";
      const limParts = [
        num(ols.proBase5h) > 0 && `${t("5s", "5h")} ≈ ${fmtCompact(ols.proBase5h)}`,
        num(ols.proBase7d) > 0 && `${t("7g", "7d")} ≈ ${fmtCompact(ols.proBase7d)}`
      ].filter(Boolean);
      const obsInfo = `${fmt(obsCount)} ${t("gözlem", "obs")}` + (pairCount > 0 ? ` · ${fmt(pairCount)} ${t("çift", "pairs")}` : "");
      const fitStr = num(ols.fitPct) != null
        ? (lang === "en" ? ` • fit ${Math.round(num(ols.fitPct))}%` : ` • uyum %${Math.round(num(ols.fitPct))}`)
        : "";
      readoutText = `${t("Otomatik ağırlık", "Auto weights")} (${obsInfo}): ${twStr}` +
        (mmStr ? ` | ${t("Modeller:", "Models:")} ${mmStr}` : "") +
        (limParts.length ? ` | Pro 1×: ${limParts.join(" · ")}` : "") +
        fitStr;
    } else {
      readoutText = `${t("Otomatik ağırlık (varsayılan):", "Auto weights (default):")} In 1.0x · CW 1.25x · CR 0.1x · Out 5.0x • ` +
        t("En az 2 kalibrasyon gözlemi bekleniyor", "Waiting for at least 2 calibration observations") +
        (obsCount > 0 ? ` (${fmt(obsCount)}/2)` : "");
    }
    const anyShared = accounts.some(a => a.sharedAccountEffective === true) || (num(ols?.excludedSharedCount) || 0) > 0;
    const readoutHtml = `<p class="tm-ols-summary">${esc(readoutText)}</p>` +
      (anyShared ? `<p class="tm-ols-shared-note" data-tm-part="ols-shared-note">${esc(olsSharedNote(selectedId))}</p>` : "");

    const historyHtml = claudeObsOpen ? `<div class="tm-ols-history" data-tm-part="ols-history">${
      allObs.length ? allObs.slice(0, 12).map(o => `<div class="tm-obs">
        <span class="tm-tag">${esc(o.accountName || o.accountId || "—")}</span>
        <span class="tm-number">${esc(windows[o.window] || o.window)} · ${pct(o.remainingPct)}</span>
        ${o.isReset ? `<span class="tm-tag" data-tm-part="obs-reset">${t("Yenilendi", "Reset")}</span>` : ""}
        <span class="tm-dim tm-cut tm-grow" title="${esc(o.note)}">${esc([relative({ updatedEpoch: o.at }), o.note].filter(Boolean).join(" · "))}</span>
        <button type="button" class="tm-icon" data-action="delete-obs" data-obs-id="${esc(o.id)}"
          aria-label="${t("Gözlemi sil", "Delete observation")}" ${disabled}>${icon("remove")}</button>
      </div>`).join("") : `<div class="tm-dim">${t("Henüz kayıtlı kalibrasyon gözlemi yok.", "No calibration observations recorded yet.")}</div>`
    }</div>` : "";

    return `<div class="tm-claude-cal-bar tm-panel" data-tm-region="claude-ols" data-tm-part="claude-ols-bar">
      <form class="tm-cal-controls" data-tm-part="claude-cal-controls" data-claude-cal-form>
        <span class="tm-cal-label" data-param="claude_calibration">${t("KALİBRASYON:", "CALIBRATION:")}</span>
        <select name="accountId" aria-label="${t("Kalibrasyon hesabı", "Calibration account")}" ${disabled}>${
          accounts.map(a => {
            const pShort = planShortName(a);
            const isAct = a.isActive || a.active || String(a.id) === activeId;
            const optLabel = `${a.name}${pShort ? " · " + pShort : ""}${isAct ? " " + t("(Aktif)", "(Active)") : ""}`;
            return `<option value="${esc(a.id)}" ${String(a.id) === selectedId ? "selected" : ""}>${esc(optLabel)}</option>`;
          }).join("")
        }</select>
        <input type="number" name="remaining5hPct" min="0" max="100" step="0.1" placeholder="${t("5s %", "5h %")}"
          aria-label="${t("5 saatlik kalan yüzde", "5-hour remaining percentage")}" value="${esc(claudeCal.remaining5hPct)}" ${disabled}>
        <input type="number" name="remaining7dPct" min="0" max="100" step="0.1" placeholder="${t("7g %", "7d %")}"
          aria-label="${t("7 günlük kalan yüzde", "7-day remaining percentage")}" value="${esc(claudeCal.remaining7dPct)}" ${disabled}>
        <button type="button" class="tm-btn tm-primary" data-action="claude-calibrate" ${disabled}>${t("Eşitle", "Sync")}</button>
        <button type="button" class="tm-btn" data-action="claude-reset-5h" data-param="calib_reset_window" ${disabled}>${t("5s Sıfırla", "Reset 5h")}</button>
        <button type="button" class="tm-btn" data-action="claude-reset-7d" ${disabled}>${t("7g Sıfırla", "Reset 7d")}</button>
      </form>
      <div class="tm-ols-panel" data-tm-part="claude-ols-panel">
        <div class="tm-between tm-controls tm-ols-head">
          <span class="tm-ols-title" data-param="ols_estimator">${t("Plan-Normalize OLS Tahmin Motoru", "Plan-Normalized OLS Estimator")}</span>
          <button type="button" class="tm-btn" data-action="claude-obs-toggle" data-param="obs_history" aria-expanded="${claudeObsOpen ? "true" : "false"}">${t("Gözlem Geçmişi", "Observations")} (${fmt(obsCount)})</button>
        </div>
        <div class="tm-ols-readout tm-dim tm-number" data-tm-part="claude-ols-readout">${readoutHtml}</div>
        ${historyHtml}
      </div>
    </div>`;
  }

  const claudeAccountCard = (a, index, count) => accountCard(a, index, count, "claude");
  const defaultClaudeAccountCard = (a, index, count) => defaultAccountCard(a, index, count, "claude");
  const accountSection = () => accountsSection("codex");
  const claudeAccountsSection = () => accountsSection("claude");
  function accountsSection(provider) {
    const accounts = cliAccounts(provider), claude = provider === "claude";
    const canApplyLearned = claude && !!snapshot.claude?.olsEstimate?.canApply;
    return `<section class="tm-section tm-stack" data-tm-region="${provider}-accounts">
      <div class="tm-section-head tm-between tm-controls" data-tm-part="section-head">
        <div class="tm-controls">
          <h2>${claude ? t("Claude Hesapları", "Claude Accounts") : t("Codex Hesapları", "Codex Accounts")} <span class="tm-tag">${accounts.length}</span></h2>
          ${claude ? claudeQuotaWarnBadge(snapshot.claude) : ""}
        </div>
        <div class="tm-controls">
          ${claude ? `<button type="button" class="tm-btn" data-action="claude-apply-learned" data-param="ols_apply_learned" ${!canApplyLearned || saving ? "disabled" : ""}>${t("Öğrenilen Limitleri Uygula", "Apply Learned Limits")}</button>` : ""}
          <button type="button" class="tm-btn" data-action="add" ${accounts.length >= 16 || saving ? "disabled" : ""}>${icon("plus")} ${t("Hesap Ekle", "Add Account")}</button>
        </div>
      </div>
      ${editError ? `<p role="alert">${t("Değişiklik kaydedilemedi. Yeniden deneyin.", "Could not save changes. Try again.")}</p>` : ""}
      ${editor?.action === "add" ? accountForm() : ""}
      <div class="tm-accounts" data-tm-part="accounts-grid">${accounts.map((a, idx) => accountCard(a, idx, accounts.length, provider)).join("")}</div>
      ${claude ? claudeOlsSection() : ""}
    </section>`;
  }

  const fields = ["inputTokens", "cachedInputTokens", "outputTokens", "reasoningTokens"];
  const claudeFields = ["inputTokens", "cacheReadTokens", "cacheCreationTokens", "outputTokens", "thinkingTokens"];
  function tokenCell(s, hasKids) {
    const c = s.cumulative || {}, claude = s.provider === "claude";
    const names = claude ? ["In", "Cache", "C.Write", "Out", "Think"] : ["In", "Cache", "Out", "Reas"];
    const cost = claude ? num(c.costUsd ?? s.costUsd) : null, weighted = claude ? num(c.weightedTokens ?? s.weightedTokens) : null;
    const parts = (claude ? claudeFields : fields).map((field, i) => {
      const value = c[field] ?? s[field];
      return field === "thinkingTokens" && !(value > 0) ? "" : `<span>${names[i]} ${fmt(value)}</span>`;
    }).join("") + (weighted != null ? `<span title="${esc(t("Ağırlıklı token: ", "Weighted tokens: ") + fmt(weighted))}">${t("Ağırl.", "Wgt")} ${fmtCompact(weighted)}</span>` : "");
    return `<strong>${fmt(total(s))}</strong> ${hasKids ? `<span data-param="${claude ? "claude_subagents" : "col_sigma_rollup"}">Σ</span>` : ""}
      ${cost != null ? `<span class="tm-cost tm-number" title="${esc(t("Yerel fiyat oranlarından hesaplanan API eşdeğeri maliyet", "API-equivalent cost calculated from local model rates"))}">${esc(fmtUsd(cost))}</span>` : ""}
      <div class="tm-tokens">${parts}</div>`;
  }
  function claudeCounts(s, turns) {
    const n = num(turns);
    return [num(s.promptCount) > 0 && fmt(s.promptCount) + " " + (lang === "en" && num(s.promptCount) === 1 ? "prompt" : t("istem", "prompts")),
      n > 0 && fmt(n) + " " + (lang === "en" && n === 1 ? "turn" : t("tur", "turns"))].filter(Boolean).join(" · ");
  }
  function headers() {
    return [
      ["col_conversation", t("Başlık", "Title"), 23],
      ["col_model_tool", t("Model ve Efor", "Model & Effort"), 13],
      ["col_status", t("Durum", "Status"), 11],
      ["col_context", t("Bağlam %", "Context %"), 13],
      ["col_cumulative", t("Kümülatif Token", "Cumulative Tokens"), 20],
      ["col_cache_pct", "Cache %", 9],
      ["col_conversation", t("Son Güncelleme", "Last Updated"), 11]
    ];
  }
  // {crossId, text, title} for one conversation: "← Claude", "→ Codex" or "← AG · → Codex"
  function crossBadgeInfo(run, link) {
    const show = crossVisible(), parts = [], tips = [t("Cross çalışmasına git", "Go to cross-provider run")];
    const caller = link?.crossId ? link.callerProvider || "antigravity" : "";
    if (caller && show(caller)) {
      parts.push("← " + directionName(caller));
      tips.push(link.callerTitle || link.rootAgTitle);
      const role = link.callerRole || link.spawnerRole;
      if (role && role !== "ANA") tips.push(role);
    }
    const callees = calleesOf(run).filter(show);
    if (callees.length) parts.push("→ " + joinNames(callees));
    if (!parts.length) return null;
    const source = callees.length ? run : link;
    const shares = source[metricKey("providerShares")];
    if (shares) tips.push(splitTextForMap(shares, source.providersInvolved));
    return {crossId:String(source.crossId || source.id), text:parts.join(" · "), title:tips.filter(Boolean).join(" · ")};
  }
  function crossBadge(link, provider, run) {
    const info = crossBadgeInfo(run, link);
    return info ? `<button type="button" class="tm-cross-badge" data-jump-cross="${esc(info.crossId)}"
      title="${esc(info.title)}">${esc(info.text)}</button>` : "";
  }
  function sessionRow(s, child, open, columns, showCross) {
    const id = esc(s.id), hasKids = !child && list(s.subagents).length > 0, claude = s.provider === "claude";
    const badge = claude ? (child ? [t("Alt ajan", "Subagent"), s.agentId] : [s.projectName, gitBranch(s)]).filter(Boolean).join(" · ")
      : child ? (s.agentNickname ? "@" + String(s.agentNickname).replace(/^@/, "") : s.agentPath || "thread_spawn") : s.projectName;
    const counts = claude && !child && num(s.promptCount) > 0 ? claudeCounts(s, s.cumulative?.turns ?? s.turns) : "";
    const heading = `<div class="tm-flex">
      ${hasKids ? `<button class="tm-icon" data-expand="${id}" aria-expanded="${open}"
        aria-label="${t("Alt ajanlar", "Subagents")}">${icon(open ? "down" : "right")}</button>` : ""}
      <div class="tm-grow">${badge ? `<span class="tm-project tm-cut" title="${esc(badge)}">${esc(badge)}</span>` : ""}
      <strong class="tm-cut" title="${esc([title(s), counts].filter(Boolean).join(" · "))}">${esc(title(s))}</strong>${showCross ? crossBadge(s.crossLink, s.provider, s.crossRun) : ""}</div></div>`;
    const cells = [heading, esc(model(s)), status(s), context(s), tokenCell(s, hasKids), pct(hasKids ? (s.cumulative?.cacheHitPct ?? s.cacheHitPct) : s.cacheHitPct), relative(s)];
    return `<tr class="${child ? "tm-child" : ""}${running(s) ? " tm-row-running" : ""}" tabindex="0" data-open="${id}"${claude ? ' data-open-provider="claude"' : ""}>${cells.map((cell, i) =>
      `<td${i >= 3 ? ` data-label="${columns[i][1]}"` : ""}>${cell}</td>`).join("")}</tr>`;
  }
  // A detached checkout reports HEAD instead of a branch name.
  const gitBranch = s => s.gitBranch && s.gitBranch !== "HEAD" ? s.gitBranch : "";
  const isLargeContext = s => {
    const m = s.cumulativeMetrics || s.metrics || s;
    const used = num(m.contextUsed ?? m.contextTokens ?? m.currentContextTokens) || 0;
    return used >= 100000;
  };
  const claudeSessionTable = () => sessionTable("claude");
  function sessionTable(provider) {
    const claude = (["codex", "claude"].includes(provider) ? provider : cliTab()) === "claude";
    const curFilter = claude ? claudeFilter : codexFilter;
    const onlyRunning = curFilter === "running";
    const onlyLarge = curFilter === "large";
    const matchesFilter = item => onlyRunning ? running(item) : onlyLarge ? isLargeContext(item) : true;
    const {visibleProviders} = providerState();
    const showCross = visibleProviders.length >= 2;
    const needle = (claude ? claudeQuery : query).trim().toLocaleLowerCase(locale());
    const match = s => [title(s), s.projectName, s.model, s.effort, s.agentNickname, s.agentPath, s.gitBranch, s.agentId,
      ...(showCross ? [s.crossLink?.rootTitle ?? s.crossLink?.rootAgTitle, s.crossLink?.callerTitle, s.crossLink?.spawnerRole,
        s.crossLink?.directionLabel, s.crossRun?.directionLabel] : [])]
      .join(" ").toLocaleLowerCase(locale()).includes(needle);
    const columns = headers();
    const rows = sessions(claude ? "claude" : "codex").map(s => {
      const children = list(s.subagents);
      if ((onlyRunning || onlyLarge) && !matchesFilter(s) && !children.some(matchesFilter)) return "";
      const ownMatch = match(s);
      if (!ownMatch && !children.some(match)) return "";
      const open = expanded.has(String(s.id)) || !ownMatch;
      return sessionRow(s, false, open, columns, showCross) + (open ? children.filter(k => (ownMatch || match(k)) &&
        matchesFilter(k)).map(k => sessionRow(k, true, false, columns, showCross)).join("") : "");
    }).join("");
    return rows ? `<table class="tm-list tm-sessions"><thead><tr>${columns.map(([param, name, width]) =>
      `<th scope="col" data-param="${param}" style="width:${width}%">${name}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`
      : empty(claude && !sessions("claude").length ? t("Henüz Claude Code oturumu yok", "No Claude Code sessions yet")
        : t("Gösterilecek oturum yok", "No sessions to display"));
  }
  function statusLegend() {
    const circle = '<svg class="tm-legend-svg" width="8" height="8" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="3.2" fill="currentColor"/></svg>';
    const triangle = '<svg class="tm-legend-svg" width="8" height="8" viewBox="0 0 8 8" aria-hidden="true"><polygon points="4,0.8 7.4,7 0.6,7" fill="currentColor"/></svg>';
    const square = '<svg class="tm-legend-svg" width="8" height="8" viewBox="0 0 8 8" aria-hidden="true"><rect x="1.1" y="1.1" width="5.8" height="5.8" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>';
    return `<div class="tm-status-legend tm-dim" data-tm-part="status-legend" aria-hidden="true">
      <span class="tm-legend-item" data-tm-legend="running"><span class="tm-legend-mark">${circle}</span>${t("Çalışıyor", "Running")}</span>
      <span class="tm-legend-item" data-tm-legend="subagent"><span class="tm-legend-mark">${triangle}</span>${t("Alt Ajan / Swarm", "Subagent / Swarm")}</span>
      <span class="tm-legend-item" data-tm-legend="idle"><span class="tm-legend-mark">${square}</span>${t("Boşta", "Idle")}</span>
    </div>`;
  }
  const codexSessionsSection = () => sessionsSection("codex");
  const claudeSessionsSection = () => sessionsSection("claude");
  function sessionsSection(provider) {
    const claude = provider === "claude", curFilter = claude ? claudeFilter : codexFilter;
    const placeholder = t("Oturum, proje veya model ara…", "Search session, project or model…");
    return `<section class="tm-section tm-stack" data-tm-region="${provider}-sessions">
      <div class="tm-section-head tm-controls" data-tm-region="${provider}-controls" data-tm-part="section-head">
        <h2>${t("Oturumlar", "Sessions")}</h2>
        <div class="tm-filter" data-tm-part="filter-group">
          <button type="button" class="tm-btn" data-filter="all" aria-pressed="${curFilter === "all"}">${t("Tümü", "All")}</button>
          <button type="button" class="tm-btn" data-filter="running" aria-pressed="${curFilter === "running"}">${t("Aktif", "Active")}</button>
          <button type="button" class="tm-btn" data-filter="large" aria-pressed="${curFilter === "large"}">${t("Bağlam >100K", "Context >100K")}</button>
        </div>
        ${statusLegend()}
        <input class="tm-search" type="search" placeholder="${placeholder}" aria-label="${placeholder}" value="${escRaw(claude ? claudeQuery : query)}">
      </div>
      <div class="tm-panel" data-sessions data-tm-region="${provider}-table" data-tm-part="sessions-panel">${sessionTable(provider)}</div>
    </section>`;
  }
  function defaultCodexView() {
    return `${codexKpiSection()}${accountSection()}${codexSessionsSection()}`;
  }
  function codexView() {
    const sk = activeSkin();
    if (sk && typeof sk.codexLayout === "function") {
      try {
        const accounts = codexAccounts();
        const data = {
          snapshot, accounts, activeAccount: activeAccount("codex"), sessions: sessions("codex"),
          visibleProviders: providerState().visibleProviders, runningOnly: codexFilter === "running", filter: codexFilter,
          query, editor, saving, editError, lang, themeId: currentThemeId, slug: currentThemeSlug
        };
        const custom = sk.codexLayout(data, helpers());
        if (typeof custom === "string" && custom) return custom;
      } catch { /* Fall back to default Codex layout on skin error. */ }
    }
    return defaultCodexView();
  }
  function refreshSessionTable() {
    const panel = workspace.querySelector("[data-sessions]");
    if (!panel) return;
    panel.innerHTML = sessionTable();
    pageMarkup = "";
    scan(panel);
  }

  // Helper bag passed to every per-theme JS skin hook so skins compose rather than duplicate logic.
  function helpers() {
    return {
      esc, t, fmt, fmtCompact, fmtUsd, pct, clamp, num, list, relative, updated, epoch,
      label, model, title, total, running, activeAccount, sessions, codexAccounts,
      countdown, sharePct, splitText, splitTextForSummary, splitTextForMap, providerMeta, icon, dot, live, meterLevel, quotaInfo, quotaSource, accountLastSync,
      meter, defaultMeter, status, defaultStatus, statusLegend, plan, planShortName, context, quota, claudeInfo, empty,
      providerCard, defaultProviderCard, sessionButton, crossBadge, crossChain, crossItem,
      crossSection, defaultCrossSection, accountForm, accountCard, defaultAccountCard,
      accountSection, headers, tokenCell, sessionRow, sessionTable,
      overviewProvidersSection, overviewActiveSection, overviewCrossSection: crossSection,
      overviewRecentSection, codexKpiSection, claudeKpiSection, claudeOlsSection,
      codexAccountsSection: accountSection, codexSessionsSection,
      defaultOverview, defaultCodexView, defaultClaudeView,
      claudeAccounts, claudeReady, claudeCardBody, claudeQuotaWarnBadge, agQuotaWarnBadge,
      claudeAccountControls, claudePlanRow, codexPlanRow,
      claudeAccountCard, defaultClaudeAccountCard, claudeAccountsSection, claudeSessionsSection, claudeSessionTable,
      limitsForm, observeForm, crossLabel, openClaudeDrawer,
      providerState, themeId: currentThemeId, slug: currentThemeSlug, lang
    };
  }

  // Drawer requests are tied to an individual opening, so late responses cannot replace a newer session.
  function closeDrawer() {
    if (!detail) return;
    const old = detail;
    detail = null;
    old.controller.abort();
    drawer.hidden = true;
    drawer.replaceChildren();
    const target = old.focus?.isConnected ? old.focus :
      Array.from(workspace.querySelectorAll("[data-open],[data-open-ag],[data-open-claude],[data-open-node]")).find(({dataset:d}) =>
        d.openNode != null ? d.openNode === old.id && d.openProvider === old.mode :
        old.mode === "antigravity" ? d.openAg === old.id :
          old.mode === "claude" ? d.openClaude === old.id || (d.openProvider === "claude" && d.open === old.id) :
            d.open === old.id && d.openProvider !== "claude");
    (target || bar.querySelector("[aria-current]"))?.focus({preventScroll:true});
  }
  // AG reports uncached input separately. In Codex the cached count is part of input.
  function cacheHit(input, cached, ag) {
    const tokens = num(input), hits = num(cached);
    if (tokens == null || hits == null) return null;
    const prompt = ag ? tokens + hits : tokens;
    return prompt > 0 ? Math.round(1000 * hits / prompt) / 10 : null;
  }
  // Cache writes are billed by lifetime.
  const cacheWriteSplit = s => [["1h", s.cacheCreation1hTokens], ["5m", s.cacheCreation5mTokens]]
    .filter(([, value]) => num(value) != null).map(([name, value]) => name + ": " + fmt(value)).join(" · ");
  function claudeTurnTable(turns, time) {
    const names = ["#", t("Saat", "Time"), "Input", "Cache", "C.Write", "Output", "Thinking",
      t("Bağlam", "Context"), "Cache %", "Model", t("Araçlar", "Tools")];
    const params = {4:"claude_cache_write", 6:"claude_thinking"};
    const rows = turns.map((r, i) => {
      const at = epoch(r.epoch ?? r.timestamp);
      const prompt = r.promptTokens ?? (num(r.inputTokens) ?? 0) + (num(r.cacheCreationTokens) ?? 0) + (num(r.cacheReadTokens) ?? 0);
      const hit = r.cacheHitPct ?? cacheHit(prompt, r.cacheReadTokens, false);
      const tools = list(r.tools).map(tool => typeof tool === "string" ? tool : tool?.name).filter(Boolean).join(", ");
      const tip = [tools, r.promptPreview && t("İstek: ", "Prompt: ") + r.promptPreview,
        r.replyPreview && t("Yanıt: ", "Reply: ") + r.replyPreview].filter(Boolean).join("\n");
      const tokens = key => [fmtCompact(r[key]), fmt(r[key])];
      const cost = [num(r.costUsd) != null && t("Maliyet: ", "Cost: ") + fmtUsd(r.costUsd),
        num(r.weightedTokens) != null && t("Ağırlıklı: ", "Weighted: ") + fmt(r.weightedTokens)].filter(Boolean).join(" · ");
      const cells = [
        [(r.isSidechain ? "↳ " : "") + fmt(r.turn ?? r.index ?? i + 1),
          [r.isSidechain && t("Alt ajan turu (sidechain)", "Subagent turn (sidechain)"), cost].filter(Boolean).join(" · ")],
        [at && Math.abs(at) < 8.64e12 ? time.format(at * 1000) : "—", cost],
        tokens("inputTokens"), tokens("cacheReadTokens"),
        [fmtCompact(r.cacheCreationTokens), [fmt(r.cacheCreationTokens), cacheWriteSplit(r)].filter(Boolean).join(" · ")], tokens("outputTokens"), tokens("thinkingTokens"),
        [fmtCompact(r.contextUsed), fmt(r.contextUsed) + " / " + fmt(r.contextWindow)], [pct(hit)],
        [String(r.model || "—").replace(/^claude-/, ""), [r.model, r.effort, r.advisorModel && "Advisor: " + r.advisorModel].filter(Boolean).join(" · ")],
        [tools || (tip ? "…" : "—"), tip]
      ];
      return `<tr>${cells.map(([value, hint], k) => `<td data-label="${esc(names[k])}"${hint ? ` title="${esc(hint)}"` : ""}>${
        k === 10 ? `<span class="tm-cut">${esc(value)}</span>` : esc(value)}</td>`).join("")}</tr>`;
    }).join("");
    return `<table class="tm-list tm-turns"><thead><tr>${names.map((n, i) =>
      `<th scope="col"${params[i] ? ` data-param="${params[i]}"` : ""}>${esc(n)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
  }
  function turnTable(turns, mode) {
    if (!turns.length) return empty(t("Henüz tur yok", "No turns yet"));
    if (mode === "claude") {
      return claudeTurnTable(turns, new Intl.DateTimeFormat(locale(), {hour:"2-digit", minute:"2-digit", second:"2-digit"}));
    }
    const ag = mode === "antigravity";
    const hasTools = ag || turns.some(r => list(r.tools).length > 0 || (typeof r.tools === "string" && r.tools.trim()));
    const names = ["#", t("Saat", "Time"), "Input", ag ? "Cache" : "Cached", "Output",
      ...(ag ? [] : ["Reasoning"]), t("Bağlam", "Context"), "Cache %"];
    if (ag) names.push("Model");
    if (hasTools) names.push(t("Araçlar", "Tools"));
    const time = new Intl.DateTimeFormat(locale(), {hour:"2-digit", minute:"2-digit", second:"2-digit"});
    const rows = turns.map((r, i) => {
      const at = epoch(r.epoch ?? r.timestamp ?? r.at ?? r.ts ?? r.time ?? r.createdAt ?? r.updatedAt);
      const input = r.inputTokens ?? r.input;
      const cached = (ag ? r.cacheReadTokens : r.cachedInputTokens) ?? r.cachedTokens ?? r.cached ?? r.cache;
      const hit = r.cacheHitPct ?? cacheHit(input, cached, ag);
      const cells = [fmt(r.turn ?? r.index ?? i + 1), at && Math.abs(at) < 8.64e12 ? time.format(at * 1000) : "—",
        fmt(input), fmt(cached), fmt(r.outputTokens ?? r.output), ...(ag ? [] : [fmt(r.reasoningTokens ?? r.reasoning)]),
        fmt(r.contextUsed ?? r.contextTokens ?? r.context), pct(hit)];
      if (ag) cells.push(r.model || "—");
      if (hasTools) {
        const tools = Array.isArray(r.tools) ? r.tools.map(tool => typeof tool === "string" ? tool : tool?.name)
          .filter(Boolean).join(", ") : typeof r.tools === "string" ? r.tools : "";
        cells.push(tools || "—");
      }
      return `<tr>${cells.map((value, k) => `<td data-label="${esc(names[k])}">${esc(value)}</td>`).join("")}</tr>`;
    }).join("");
    return `<table class="tm-list tm-turns"><thead><tr>${names.map(n => `<th scope="col">${esc(n)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
  }
  function buildContextBreakdown(s, m, turns, mode) {
    const claude = mode === "claude", ag = mode === "antigravity";
    const lastTurn = turns.length ? turns[turns.length - 1] : null;
    const cb = s.contextBreakdown || null;
    const win = num(cb?.contextWindow ?? lastTurn?.contextWindow ?? m.contextWindow ?? m.contextLimit ?? m.contextWindowLimit) || 0;
    const used = num(cb?.contextUsed ?? lastTurn?.contextUsed ?? lastTurn?.contextTokens ?? m.contextUsed ?? m.contextTokens ?? m.currentContextTokens) || 0;
    const usedPct = win > 0 ? Math.round((1000 * used) / win) / 10 : null;
    const free = Math.max(0, num(cb?.freeTokens) ?? (win > 0 ? win - used : 0));

    let segs;
    if (claude) {
      const cacheRead = Math.max(0, num(cb?.cacheReadTokens ?? lastTurn?.cacheReadTokens) || 0);
      const cacheWrite = Math.max(0, num(cb?.cacheWriteTokens ?? lastTurn?.cacheCreationTokens) || 0);
      const newInput = Math.max(0, num(cb?.newInputTokens ?? lastTurn?.inputTokens) ?? Math.max(0, used - cacheRead - cacheWrite));
      segs = [
        { cls: "tm-seg-cache-read", label: "Cache Read", value: cacheRead },
        { cls: "tm-seg-cache-write", label: "Cache Write", value: cacheWrite },
        { cls: "tm-seg-input", label: t("Yeni Input", "New Input"), value: newInput },
        { cls: "tm-seg-free", label: t("Boş", "Free"), value: free }
      ];
    } else {
      const cached = Math.max(0, num(cb?.cachedTokens ?? cb?.cacheReadTokens ??
        (ag ? lastTurn?.cacheReadTokens : lastTurn?.cachedInputTokens) ?? lastTurn?.cachedTokens) || 0);
      const rawIn = num(lastTurn?.inputTokens);
      const fallbackNew = ag ? (rawIn ?? Math.max(0, used - cached)) : Math.max(0, (rawIn ?? used) - cached);
      const newInput = Math.max(0, num(cb?.newInputTokens) ?? fallbackNew);
      segs = [
        { cls: "tm-seg-cache-read", label: ag ? "Cache" : "Cached", value: cached },
        { cls: "tm-seg-input", label: t("Yeni Input", "New Input"), value: newInput },
        { cls: "tm-seg-free", label: t("Boş", "Free"), value: free }
      ];
    }
    const segSum = segs.reduce((acc, item) => acc + item.value, 0) || Math.max(win, used, 1);
    const summaryRight = win > 0 ? `${pct(usedPct)} (${fmtCompact(used)} / ${fmtCompact(win)})` : fmtCompact(used);
    const barHtml = segs.map(seg => {
      const w = Math.max(0, Math.min(100, (100 * seg.value) / segSum));
      return w > 0 || seg.cls === "tm-seg-free"
        ? `<span class="${seg.cls}" style="width:${w.toFixed(2)}%" title="${esc(seg.label + ": " + fmt(seg.value))}"></span>` : "";
    }).join("");
    const legendHtml = segs.map(seg =>
      `<span class="tm-ctx-legend-item"><i class="${seg.cls}" aria-hidden="true"></i><span>${esc(seg.label)}</span><strong>${esc(fmtCompact(seg.value))}</strong></span>`
    ).join("");
    return { summaryRight, barHtml, legendHtml, used, win, usedPct };
  }
  function renderContextSvg(turns, mode, win) {
    const W = 600, H = 150, padL = 50, padR = 16, padT = 16, padB = 24;
    const pw = W - padL - padR, ph = H - padT - padB;
    const accent = "var(--tm-chart-accent, var(--tm-accent, #2563EB))";
    const ag = mode === "antigravity", claude = mode === "claude";
    const aria = t("Tur bazlı bağlam büyümesi grafiği", "Turn-by-turn context growth chart");
    if (!turns.length) {
      return `<svg class="tm-ctx-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(aria)}">
        <line x1="${padL}" y1="${padT + ph}" x2="${W - padR}" y2="${padT + ph}" stroke="currentColor" stroke-opacity="0.2" stroke-dasharray="3 3"/>
        <text x="${W / 2}" y="${H / 2 + 4}" text-anchor="middle" fill="currentColor" fill-opacity="0.55" font-size="11.5">${esc(t("Henüz tur verisi yok", "No turn data yet"))}</text>
      </svg>`;
    }
    const timeFmt = new Intl.DateTimeFormat(locale(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const pts = turns.map((r, i) => {
      const val = Math.max(0, num(r.contextUsed ?? r.contextTokens ?? r.context) || 0);
      const at = epoch(r.epoch ?? r.timestamp ?? r.at ?? r.ts ?? r.time ?? r.createdAt ?? r.updatedAt);
      const timeStr = at && Math.abs(at) < 8.64e12 ? timeFmt.format(at * 1000) : "—";
      const prompt = claude
        ? (r.promptTokens ?? (num(r.inputTokens) ?? 0) + (num(r.cacheCreationTokens) ?? 0) + (num(r.cacheReadTokens) ?? 0))
        : (r.inputTokens ?? r.input);
      const cached = claude ? r.cacheReadTokens : ((ag ? r.cacheReadTokens : r.cachedInputTokens) ?? r.cachedTokens ?? r.cached);
      const hit = r.cacheHitPct ?? cacheHit(prompt, cached, ag);
      return { turn: r.turn ?? r.index ?? i + 1, val, timeStr, hit };
    });
    const peak = pts.reduce((mx, p) => Math.max(mx, p.val), 0);
    const yMax = Math.max(peak * 1.12, win > 0 && peak > win * 0.75 ? win : 0, 1000);
    const yOf = v => padT + ph - (Math.min(v, yMax) / yMax) * ph;
    const xOf = i => pts.length === 1 ? padL + pw / 2 : padL + (i / (pts.length - 1)) * pw;
    const coords = pts.map((p, i) => ({ ...p, x: xOf(i), y: yOf(p.val) }));

    const grid = [0, 0.5, 1].map(frac => {
      const y = padT + ph * (1 - frac);
      const v = Math.round(yMax * frac);
      return `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="currentColor" stroke-opacity="0.16" stroke-dasharray="3 3"/>
        <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="currentColor" fill-opacity="0.58" font-size="10">${esc(v === 0 ? "0" : fmtCompact(v))}</text>`;
    }).join("");

    let shape = "";
    if (coords.length === 1) {
      const c = coords[0];
      shape = `<line x1="${padL}" y1="${c.y.toFixed(1)}" x2="${W - padR}" y2="${c.y.toFixed(1)}" stroke="${accent}" stroke-width="1.5" stroke-opacity="0.5" stroke-dasharray="4 4"/>`;
    } else {
      const lineStr = coords.map(c => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
      const baseY = (padT + ph).toFixed(1);
      const areaStr = `${coords[0].x.toFixed(1)},${baseY} ${lineStr} ${coords[coords.length - 1].x.toFixed(1)},${baseY}`;
      shape = `<polygon points="${areaStr}" fill="${accent}" fill-opacity="0.14"/>
        <polyline points="${lineStr}" fill="none" stroke="${accent}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    }

    const rDot = coords.length > 50 ? 2.2 : coords.length > 25 ? 2.8 : 3.4;
    const step = coords.length > 120 ? Math.ceil(coords.length / 120) : 1;
    const dots = coords.filter((_, idx) => idx % step === 0 || idx === coords.length - 1).map(c => {
      const tip = `#${c.turn} · ${c.timeStr} · ${t("Bağlam", "Context")}: ${fmt(c.val)} · Cache: ${pct(c.hit)}`;
      return `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="${rDot}" fill="${accent}"><title>${esc(tip)}</title></circle>`;
    }).join("");

    const xTicks = coords.length === 1
      ? `<text x="${coords[0].x.toFixed(1)}" y="${H - 6}" text-anchor="middle" fill="currentColor" fill-opacity="0.58" font-size="10">#${esc(coords[0].turn)}</text>`
      : [
          `<text x="${padL}" y="${H - 6}" text-anchor="start" fill="currentColor" fill-opacity="0.58" font-size="10">#${esc(coords[0].turn)}</text>`,
          coords.length >= 3 ? `<text x="${(padL + pw / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle" fill="currentColor" fill-opacity="0.58" font-size="10">#${esc(coords[Math.floor(coords.length / 2)].turn)}</text>` : "",
          `<text x="${W - padR}" y="${H - 6}" text-anchor="end" fill="currentColor" fill-opacity="0.58" font-size="10">#${esc(coords[coords.length - 1].turn)}</text>`
        ].join("");

    return `<svg class="tm-ctx-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(aria)}" style="font-family:var(--tm-mono,ui-monospace,monospace)">${grid}${shape}${dots}${xTicks}</svg>`;
  }
  function renderDetail() {
    if (!detail) return;
    const headEl = drawer.querySelector('[data-tm-region="drawer-head"]');
    const bodyEl = drawer.querySelector('[data-tm-region="drawer-body"]');
    if (!headEl || !bodyEl) return;
    const closeHadFocus = document.activeElement?.matches?.("[data-close]") && headEl.contains(document.activeElement);
    const s = detail.session || {};
    const turns = list(detail.turns);
    const ag = detail.mode === "antigravity", claude = detail.mode === "claude";
    const m = ag && s.metrics ? s.metrics : s;
    const heading = ag && !s.title && m.inferredTitle ? m.inferredTitle : title(s);
    const shortId = detail.id.length > 20 ? detail.id.slice(0, 8) + "…" + detail.id.slice(-6) : detail.id;
    const kicker = claude ? t("TUR DENETÇİSİ · CLAUDE", "TURN INSPECTOR · CLAUDE")
      : ag ? t("TUR DENETÇİSİ · ANTIGRAVITY", "TURN INSPECTOR · ANTIGRAVITY")
      : t("TUR DENETÇİSİ · CODEX", "TURN INSPECTOR · CODEX");

    const turnCount = num(s.turnCount) ?? (turns.length || (Array.isArray(s.turns) ? s.turns.length : num(s.turns)) || 0);
    const counts = claude ? claudeCounts(s, turnCount) : (turnCount > 0 ? `${fmt(turnCount)} ${turnCount === 1 ? t("tur", "turn") : t("tur", "turns")}` : "");
    const models = claude ? Object.keys(s.modelUsage || {}) : [];
    const modelText = models.length > 1 ? [models.join(", "), s.effort].filter(Boolean).join(" · ") : model(s);
    const branch = claude ? gitBranch(s) : "";

    headEl.innerHTML = `<div class="tm-drawer-head-main">
        <div class="tm-drawer-kicker-row">
          <span class="tm-drawer-kicker" data-param="drawer_turn_breakdown">${esc(kicker)}</span>
          ${status(s)}
        </div>
        <h2 id="tmDetailTitle" class="tm-drawer-title tm-wrap">${esc(heading)}</h2>
        <div class="tm-drawer-meta tm-dim">
          <code class="tm-drawer-id" title="${esc(detail.id)}">${esc(shortId)}</code>
          ${s.projectName ? `<strong>${esc(s.projectName)}</strong>` : ""}
          ${branch ? `<span class="tm-tag tm-wrap" data-tm-part="git-branch">${esc(branch)}</span>` : ""}
          <span>${esc(modelText)}</span>
          ${counts ? `<span class="tm-tag tm-number" data-tm-part="session-counts">${esc(counts)}</span>` : ""}
          ${claude && s.advisorModel ? `<span>Advisor: ${esc(s.advisorModel)}</span>` : ""}
        </div>
        ${!ag && s.cwd ? `<code class="tm-drawer-cwd tm-dim">${esc(s.cwd)}</code>` : ""}
      </div>
      <div class="tm-drawer-head-actions">
        ${ag ? `<button type="button" class="tm-btn tm-primary" data-tab="antigravity">${t("Antigravity sekmesine git", "Go to Antigravity tab")}</button>` : ""}
        <button type="button" class="tm-btn tm-drawer-close" data-close aria-label="${t("Kapat", "Close")}">${t("Kapat", "Close")}</button>
      </div>`;

    const inputTok = num(m.totalInputTokens ?? m.inputTokens);
    const cacheTok = num(claude || ag ? (m.totalCacheReadTokens ?? m.cacheReadTokens) : (m.cachedInputTokens ?? m.cacheReadTokens));
    const cacheWriteTok = claude ? num(m.cacheCreationTokens) : null;
    const outputTok = num(m.totalOutputTokens ?? m.outputTokens);
    const totalTok = num(m.totalTokens ?? total(s));
    const cachePct = num(m.cacheHitPct) ?? cacheHit(inputTok, cacheTok, ag);
    const breakdown = buildContextBreakdown(s, m, turns, detail.mode);
    const peakCtx = Math.max(
      num(m.peakContextUsed) || 0,
      turns.reduce((mx, r) => Math.max(mx, num(r.contextUsed ?? r.contextTokens ?? r.context) || 0), 0),
      breakdown.used
    );
    const claudeTotalSub = claude
      ? [num(s.weightedTokens) != null && `${t("Ağırlıklı", "Weighted")} ${fmtCompact(s.weightedTokens)}`, fmtUsd(s.costUsd)].filter(Boolean).join(" · ")
      : (turnCount > 0 ? `${fmt(turnCount)} ${t("tur", "turns")}` : "");
    const inputSub = !claude && !ag && inputTok != null && cacheTok != null
      ? `${t("Yeni:", "New:")} ${fmtCompact(Math.max(0, inputTok - cacheTok))}`
      : t("Girdi Token", "Input Tokens");
    const cacheSub = claude
      ? `${t("Yazma:", "Write:")} ${fmtCompact(cacheWriteTok ?? 0)}`
      : t("Önbellekten Okunan", "Served from Cache");
    const outputSub = claude
      ? `${t("Thinking:", "Thinking:")} ${fmtCompact(num(s.thinkingTokens) ?? 0)}`
      : !ag
        ? `${t("Reasoning:", "Reasoning:")} ${fmtCompact(num(s.reasoningTokens) ?? 0)}`
        : t("Üretilen Yanıt", "Generated Output");

    const statCards = [
      {
        label: t("Bağlam", "Context"),
        value: fmtCompact(breakdown.used),
        title: fmt(breakdown.used) + (breakdown.win > 0 ? " / " + fmt(breakdown.win) : ""),
        param: "col_context",
        sub: breakdown.win > 0 ? `${pct(breakdown.usedPct)} · / ${fmtCompact(breakdown.win)}` : ""
      },
      {
        label: t("Toplam", "Total"),
        value: fmtCompact(totalTok),
        title: fmt(totalTok),
        param: "col_cumulative",
        sub: claudeTotalSub,
        subParam: claude ? "claude_weighted_quota" : ""
      },
      {
        label: "Cache %",
        value: pct(cachePct),
        title: pct(cachePct),
        param: "col_cache_pct",
        sub: t("Önbellek İsabeti", "Cache Hit Rate")
      },
      {
        label: "Input",
        value: fmtCompact(inputTok),
        title: fmt(inputTok),
        sub: inputSub
      },
      {
        label: "Cache",
        value: fmtCompact(cacheTok),
        title: fmt(cacheTok),
        sub: cacheSub,
        subParam: claude ? "claude_cache_write" : "",
        subTitle: claude ? cacheWriteSplit(s) : ""
      },
      {
        label: "Output",
        value: fmtCompact(outputTok),
        title: fmt(outputTok),
        sub: outputSub,
        subParam: claude ? "claude_thinking" : (!ag ? "codex_reasoning" : "")
      }
    ];

    const chartMeta = `${t("Tavan:", "Peak:")} ${fmtCompact(peakCtx)} (${fmt(turns.length)}t)`;

    bodyEl.innerHTML = `<div class="tm-drawer-kpi-grid tm-stats" data-tm-region="drawer-stats">${
        statCards.map(c => `<div class="tm-drawer-stat-card tm-panel" data-tm-part="drawer-stat-card"${c.title ? ` title="${esc(c.title)}"` : ""}>
          <div class="tm-drawer-stat-k tm-dim"${c.param ? ` data-param="${c.param}"` : ""}>${esc(c.label)}</div>
          <div class="tm-drawer-stat-v tm-number">${esc(c.value)}</div>
          ${c.sub ? `<div class="tm-drawer-stat-sub tm-dim tm-number"${c.subParam ? ` data-param="${c.subParam}"` : ""}${c.subTitle ? ` title="${esc(c.subTitle)}"` : ""}>${esc(c.sub)}</div>` : ""}
        </div>`).join("")
      }</div>
      <div class="tm-ctx-card tm-panel tm-pad tm-stack" data-tm-region="drawer-context" data-tm-part="drawer-context">
        <div class="tm-between tm-controls">
          <h3 data-param="col_context">${t("Bağlam Penceresi Dağılımı", "Context Window Breakdown")}</h3>
          <span class="tm-dim tm-number">${esc(breakdown.summaryRight)}</span>
        </div>
        <div class="tm-ctx-segments" data-tm-part="ctx-segments">${breakdown.barHtml}</div>
        <div class="tm-ctx-legend tm-number" data-tm-part="ctx-legend">${breakdown.legendHtml}</div>
      </div>
      <div class="tm-chart-card tm-panel tm-pad tm-stack" data-tm-region="drawer-chart" data-tm-part="drawer-chart">
        <div class="tm-between tm-controls">
          <h3 data-param="col_sparkline">${t("Tur Bazlı Bağlam Büyümesi", "Turn-by-Turn Context Growth")}</h3>
          <span class="tm-dim tm-number">${esc(chartMeta)}</span>
        </div>
        ${renderContextSvg(turns, detail.mode, breakdown.win)}
      </div>
      <div class="tm-turns-card tm-panel tm-stack" data-tm-region="drawer-turns" data-tm-part="drawer-turns">
        <div class="tm-between tm-controls tm-turns-head">
          <h3 data-param="drawer_turn_breakdown">${t("Model Turları & Araç Çağrıları", "Model Turns & Tool Calls")}</h3>
          <span class="tm-tag tm-number" data-tm-part="drawer-model-badge">${esc(modelText)}</span>
        </div>
        <div class="tm-table-scroll" aria-live="polite">${detail.error ? empty(t("Tur bilgileri alınamadı.", "Unable to load turn details.")) :
          detail.loading ? empty(t("Yükleniyor…", "Loading…")) : turnTable(turns, detail.mode)}</div>
      </div>`;
    scan(drawer);
    if (closeHadFocus) drawer.querySelector("[data-close]")?.focus({ preventScroll: true });
  }
  function agSession(key) {
    const current = sessions("antigravity").flatMap(s => [s, ...list(s.children)]).find(s => String(s.id) === key);
    if (current) return current;
    for (const run of list(snapshot.crossRuns)) {
      if (String(run.rootAntigravityId) === key) return {title:run.title, isRunning:run.isRunning};
      const worker = list(run.spawnerWorkers).find(w => String(w.agId) === key);
      if (worker) return {title:worker.agTitle || run.title, isRunning:worker.isRunning};
    }
  }
  // Older sessions may have left the live list but remain in a cross-run.
  function claudeSession(key) {
    const linked = list(snapshot.crossRuns).flatMap(run =>
      [...list(run.claudeSessions), ...list(run.spawnerWorkers).flatMap(w => list(w.claudeSessions))]);
    return [...sessions("claude"), ...linked].flatMap(s => [s, ...list(s.subagents)]).find(s => String(s.id) === key);
  }
  const openClaudeDrawer = id => openDrawer("claude", id);
  const openCodexDrawer = id => openDrawer("codex", id);
  const openAgDrawer = id => openDrawer("antigravity", id);
  async function openDrawer(mode, id) {
    if (!drawer || id == null || id === "") return;
    const key = String(id);
    const ag = mode === "antigravity";
    const current = ag ? agSession(key) : mode === "claude" ? claudeSession(key) : [...sessions(mode),
      ...list(snapshot.crossRuns).flatMap(run => list(run.providerSessions?.[mode]))]
      .flatMap(s => [s, ...list(s.subagents)]).find(s => String(s.id) === key);
    const focus = detail?.focus || document.activeElement;
    detail?.controller.abort();
    const request = detail = { mode, id:key, focus, loading:true, session:current || {}, controller:new AbortController() };
    drawer.dataset.mode = mode;
    drawer.innerHTML = `<div class="tm-drawer" data-tm-region="drawer" role="dialog" aria-modal="true" aria-labelledby="tmDetailTitle">
      <div class="tm-drawer-head" data-tm-region="drawer-head"></div>
      <div class="tm-page tm-drawer-body" data-tm-region="drawer-body"></div></div>`;
    drawer.hidden = false;
    renderDetail();
    drawer.querySelector("[data-close]")?.focus({preventScroll:true});
    try {
      if (offline) throw new Error("Offline");
      const path = ag ? "/api/conversation/" : `/api/${encodeURIComponent(mode)}/conversation/`;
      const res = await fetch(path + encodeURIComponent(key), {signal:request.controller.signal, cache:"no-store"});
      if (!res.ok) throw new Error("Detail request failed");
      const data = await res.json();
      if (detail !== request) return;
      const s = data.conversation || data.session || data;
      request.session = {...current, ...data.summary, ...s, ...(data.contextBreakdown ? {contextBreakdown:data.contextBreakdown} : {})};
      request.turns = ([data.turns, s.turns, data.history, s.history].find(Array.isArray) || [])
        .filter(turn => turn && typeof turn === "object");
    } catch {
      if (detail !== request) return;
      request.error = true;
    }
    request.loading = false;
    renderDetail();
  }
  function dialogKeys(event) {
    if (!sourceEditor && !switchFix && !detail) return;
    const modal = !!(sourceEditor || switchFix), host = sourceEditor ? sourcesModal : switchFix ? switchModal : drawer;
    // The themes listen for shortcuts such as P, / and 1-9 on the document. Typing and default actions still work.
    if (modal) event.stopPropagation();
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      if (sourceEditor) closeSourcesModal();
      else if (switchFix) closeSwitchFix();
      else closeDrawer();
    } else if (event.key === "Tab") {
      const nodes = host.querySelectorAll('button:enabled,input:enabled,select:enabled,[tabindex="0"]');
      const first = nodes[0], last = nodes[nodes.length - 1];
      if (!first || !last) {
        // Every control is disabled while the settings are being saved.
        if (modal) event.preventDefault();
        return;
      }
      if (!host.contains(document.activeElement) || document.activeElement === (event.shiftKey ? first : last)) {
        event.preventDefault();
        (event.shiftKey ? last : first).focus();
      }
    }
  }

  const sourceModes = ["auto", "show", "hide"];
  const sharingModes = ["auto", "shared", "single"];
  const placeholders = {antigravity:"~/.gemini/antigravity/brain", codex:"D:\\CodexData · ~/.codex", claude:"~/.claude/projects"};
  let sourceEditor = null;

  function detectionLabel(key, item) {
    if (!item.detected) return t("Bulunamadı", "Not Found");
    const names = {
      custom:t("Özel Klasör", "Custom Folder"),
      env:key === "codex" ? "CODEX_HOME" : key === "claude" ? "CLAUDE_CONFIG_DIR" : t("Ortam Değişkeni", "Env Var"),
      wsl:"WSL", alt_drive:t("Alternatif Disk", "Alternate Drive"), cli:"CLI", binary:t("CLI İkili", "CLI Binary")
    };
    return t("Algılandı · ", "Detected · ") + (names[item.detectionSource] || t("Varsayılan", "Default"));
  }

  function sharingLabels() {
    return {auto:t("Otomatik", "Auto"), shared:t("Paylaşımlı", "Shared"), single:t("Tek Kişi", "Single")};
  }
  function sharingReasonText(reason) {
    return {
      gap_jump:t("dış sıçrama", "external jump"), zero_token_drop:t("tokensız düşüş", "zero-token drop"),
      early_429:t("erken 429 limit", "early 429 limit")
    }[reason] || "";
  }
  // Describes the raw detection as well, so a manual choice never hides what was found.
  function sharingStatusText(acc, draftMode) {
    const detected = acc.externalUsageDetected === true;
    const reason = sharingReasonText(acc.externalReason), count = num(acc.externalJumpCount) || 0;
    const at = epoch(acc.lastExternalJumpAt);
    const events = count > 0 ? (reason ? `${count}×` : `${count} ${t("olay", "events")}`) : "";
    const detail = [
      [reason, events].filter(Boolean).join(" "),
      at > 0 && new Date(at * 1000).toLocaleDateString(locale(), {day:"2-digit", month:"short"})
    ].filter(Boolean).join(" · ");
    const inParens = detail ? ` (${detail})` : "";
    if (draftMode === "single") {
      const manual = t("Tek Kişi (Elle)", "Single (Manual)");
      return detected ? `${manual} · ${t("Otomatik algı", "Auto-detect")}${inParens} ${t("bastırıldı", "suppressed")}` : manual;
    }
    if (draftMode === "shared") {
      return [t("Paylaşımlı (Elle)", "Shared (Manual)"), detected && detail].filter(Boolean).join(" · ");
    }
    return detected ? t("Otomatik · Dış kullanım algılandı", "Auto · External usage detected") + inParens
      : t("Otomatik (Tek cihaz)", "Auto (Single device)");
  }
  function sharingSummary(accounts, draft) {
    const labels = sharingLabels();
    const used = ["shared", "single", "auto"].map(mode => [mode, accounts.filter(a => draft[a.id] === mode).length]).filter(([, n]) => n);
    const detected = accounts.filter(a => a.externalUsageDetected === true).length;
    return [
      ...(used.length === 1 ? [`${t("Tümü", "All")} ${labels[used[0][0]]}`] : used.map(([mode, n]) => `${n} ${labels[mode]}`)),
      detected && `${detected} ${t("algılandı", "detected")}`
    ].filter(Boolean).join(" · ");
  }
  function sharingPills(key, acc) {
    const labels = sharingLabels(), aid = String(acc.id), draftMode = sourceEditor.sharingDraft[key][aid];
    const disabled = sourceEditor.saving || offline ? "disabled" : "";
    return `<div class="tm-segments" role="group" aria-label="${esc((acc.name || aid) + " · " + t("Hesap Paylaşımı", "Account Sharing"))}">
      ${sharingModes.map(mode => `<button type="button" data-share-provider="${esc(key)}" data-share-account="${esc(aid)}" data-share-mode="${mode}"
        aria-pressed="${draftMode === mode}" ${disabled}>${labels[mode]}</button>`).join("")}
    </div>`;
  }
  function sharingSection(key) {
    const accounts = sourceEditor.sharingAccounts[key], draft = sourceEditor.sharingDraft[key];
    if (!accounts.length) return "";
    const caption = acc => `<span class="tm-sharing-caption">${esc(sharingStatusText(acc, draft[acc.id]))}</span>`;
    const heading = `<span class="tm-sharing-label">${t("Hesap Paylaşımı", "Account Sharing")}</span>`;
    if (accounts.length === 1) {
      return `<div class="tm-source-sharing"><div class="tm-sharing-head">${heading}${sharingPills(key, accounts[0])}</div>
        ${caption(accounts[0])}</div>`;
    }
    const open = !!sourceEditor.expandedSharing[key];
    return `<div class="tm-source-sharing"><div class="tm-sharing-head">${heading}
        <span class="tm-sharing-summary">${esc(sharingSummary(accounts, draft))}</span>
        <button type="button" class="tm-btn tm-btn-xs" data-toggle-sharing="${esc(key)}" aria-expanded="${open}" ${sourceEditor.saving ? "disabled" : ""}>${open ? "▾" : "▸"} ${t("Hesaplar", "Accounts")} (${accounts.length})</button></div>
      ${open ? `<div class="tm-sharing-list">${accounts.map(acc => `<div class="tm-sharing-row">
        <div><span class="tm-sharing-name"><strong>${esc(acc.name || acc.id)}</strong><span class="tm-dim">${esc(acc.planLabel || acc.plan)}</span></span>
          ${caption(acc)}</div>
        ${sharingPills(key, acc)}</div>`).join("")}</div>` : ""}</div>`;
  }

  function sourceCard(key) {
    const item = sourceEditor.items[key] || {}, draft = sourceEditor.draft[key];
    const modes = {auto:t("Otomatik", "Auto"), show:t("Göster", "Show"), hide:t("Gizle", "Hide")};
    const visibility = t("Görünürlük", "Visibility");
    const disabled = sourceEditor.saving || offline ? "disabled" : "";
    return `<div class="tm-source tm-panel tm-stack" data-tm-provider="${key}">
      <div class="tm-between tm-controls"><h3>${esc(label(key))}</h3>
        <span class="${item.detected ? "tm-live" : "tm-tag"}">${esc(detectionLabel(key, item))}</span></div>
      <div class="tm-source-meta tm-dim"><span>${esc(fmt(item.sessionsCount ?? 0))} ${t("oturum", "sessions")}</span>
        <code class="tm-dim tm-wrap">${esc(item.activePath || "—")}</code></div>
      <div class="tm-source-config">
        <div><label for="tmSource-${key}">${t("Özel Klasör Yolu", "Custom Folder Path")}</label>
          <div class="tm-flex"><input type="text" id="tmSource-${key}" data-source-path="${key}" value="${escRaw(draft.customPath)}"
            placeholder="${esc(placeholders[key])}" spellcheck="false" autocomplete="off" ${disabled}>
            <button type="button" class="tm-btn" data-clear-path="${key}" ${disabled}>${modes.auto}</button></div></div>
        <div><span class="tm-dim">${visibility}</span>
          <div class="tm-segments" role="group" aria-label="${esc(label(key) + ' · ' + visibility)}">
            ${sourceModes.map(mode => `<button type="button" data-source-vis="${key}:${mode}"
              aria-pressed="${draft.visibility === mode}" ${disabled}>${modes[mode]}</button>`).join("")}
          </div></div>
      </div>
      ${sharingSection(key)}
    </div>`;
  }

  // Identifies a control across renders. Opening an account list shifts the position of everything below it.
  function controlKey({dataset:d}) {
    if (d.shareMode != null) return ["share", d.shareProvider, d.shareAccount, d.shareMode].join("|");
    const name = ["toggleSharing", "sourceVis", "sourcePath", "clearPath", "saveSources"].find(key => d[key] != null);
    return name ? name + "|" + d[name] : "";
  }
  function renderSourcesModal() {
    const {draft, saving, error, loading} = sourceEditor;
    const controls = () => Array.from(sourcesModal.querySelectorAll("button,input"));
    const index = controls().indexOf(document.activeElement);
    // Saving disables every control, so remember which one to return to afterwards.
    if (index >= 0) sourceEditor.focusKey = controlKey(document.activeElement);
    const newError = !!error && error !== sourceEditor.shownError;
    sourceEditor.shownError = error;
    const scroll = sourcesModal.querySelector(".tm-modal-body")?.scrollTop || 0;
    const message = offline ? t("Ayarları değiştirmek için yerel sunucuyu başlatın.", "Start the local server to edit settings.") : error;
    const locked = saving ? "disabled" : "";
    sourcesModal.innerHTML = `<form class="tm-dialog tm-panel" data-tm-region="modal" role="dialog" aria-modal="true" tabindex="-1" style="outline:0" aria-labelledby="tmSourcesTitle" aria-describedby="tmSourcesHelp">
      <div class="tm-modal-head tm-between" data-tm-region="modal-head">
        <h2 id="tmSourcesTitle" data-param="provider_sources">${esc(t("AI Kaynakları & Klasörler", "AI Sources & Folders"))}</h2>
        <button type="button" class="tm-icon" data-close-sources aria-label="${t("Kapat", "Close")}" ${locked}>${icon("close")}</button>
      </div>
      <div class="tm-modal-body tm-stack" data-tm-region="modal-body">
        <p id="tmSourcesHelp" class="tm-dim">${t("Oturum klasörleri otomatik algılanır. Her kaynak için özel bir klasör seçebilir, kaynağı gösterebilir veya gizleyebilirsiniz.",
          "Session folders are detected automatically. You can set a custom folder and choose whether to show or hide each source.")}</p>
        ${message ? `<div class="tm-modal-error" role="alert">${esc(message)}</div>` : ""}
        ${loading ? `<p role="status">${t("Yükleniyor…", "Loading…")}</p>` : draft ? PROVIDERS.map(sourceCard).join("") : ""}
      </div>
      <div class="tm-modal-foot tm-rule tm-controls" data-tm-region="modal-foot">
        <button type="button" class="tm-btn" data-close-sources ${locked}>${t("İptal", "Cancel")}</button>
        <button type="submit" class="tm-btn tm-primary" data-save-sources ${!draft || saving || offline ? "disabled" : ""}>
          ${saving ? t("Kaydediliyor…", "Saving…") : t("Kaydet", "Save")}</button>
      </div></form>`;
    scan(sourcesModal);
    sourcesModal.querySelector(".tm-modal-body").scrollTop = newError ? 0 : scroll;
    const key = sourceEditor.focusKey, usable = el => el && !el.disabled;
    const focus = [key && controls().find(el => controlKey(el) === key), controls()[index],
      sourcesModal.querySelector("[data-close-sources]")].find(usable) || sourcesModal.querySelector(".tm-dialog");
    focus.focus({preventScroll:true});
  }

  async function openSourcesModal() {
    if (!sourcesModal || sourceEditor || switchFix) return;
    closeDrawer();
    const state = sourceEditor = {focus:document.activeElement, items:snapshot.providers?.items};
    sourcesModal.hidden = false;
    // Account names, sharing choices and detections change while the page is open, so always ask the server.
    if (!offline) {
      state.loading = true;
      renderSourcesModal();
      try {
        const res = await fetch("/api/settings/providers", {cache:"no-store"});
        const data = await res.json();
        if (!res.ok || data?.ok === false) throw new Error();
        state.items = (data.providers || data).items;
        if (!state.items) throw new Error();
      } catch {
        state.items = snapshot.providers?.items;
        if (!state.items) state.error = t("Kaynak ayarları yüklenemedi.", "Unable to load source settings.");
      }
      if (state !== sourceEditor) return;
      state.loading = false;
    }
    if (!state.error) {
      state.items ||= {};
      state.draft = {};
      state.sharingAccounts = {};
      state.sharingDraft = {};
      state.expandedSharing = {};
      for (const key of PROVIDERS) {
        const item = state.items[key] || {};
        state.draft[key] = {customPath:item.customPath || "", visibility:sourceModes.includes(item.visibility) ? item.visibility : "auto"};
        const accounts = Array.isArray(item.accounts) || !offline ? list(item.accounts)
          : key === "antigravity" ? list(snapshot.accounts ?? snapshot.windowUsage?.accounts) : cliAccounts(key);
        state.sharingAccounts[key] = accounts;
        state.sharingDraft[key] = Object.fromEntries(accounts.map(a =>
          [String(a.id), sharingModes.includes(a.sharedMode) ? a.sharedMode : "auto"]));
      }
      const frozenCopy = map => Object.freeze(Object.fromEntries(Object.entries(map).map(([key, value]) => [key, Object.freeze({...value})])));
      state.initialDraft = frozenCopy(state.draft);
      state.initialSharingDraft = frozenCopy(state.sharingDraft);
    }
    renderSourcesModal();
  }

  function closeSourcesModal() {
    // Closing during a save would hide its error.
    if (!sourceEditor || sourceEditor.saving) return;
    const focus = sourceEditor.focus;
    sourceEditor = null;
    sourcesModal.hidden = true;
    sourcesModal.replaceChildren();
    (focus?.isConnected && focus !== document.body ? focus : document.getElementById("tmSourcesBtn"))?.focus({preventScroll:true});
  }

  function sourceClick(event) {
    if (event.target === sourcesModal || event.target.closest("[data-close-sources]")) return closeSourcesModal();
    const button = event.target.closest("button");
    if (!button || sourceEditor.saving) return;
    const {clearPath, sourceVis, toggleSharing, shareProvider, shareAccount, shareMode} = button.dataset;
    if (offline && !toggleSharing) return;
    if (toggleSharing || shareMode) {
      if (toggleSharing) sourceEditor.expandedSharing[toggleSharing] = !sourceEditor.expandedSharing[toggleSharing];
      else sourceEditor.sharingDraft[shareProvider][shareAccount] = shareMode;
      // Some browsers do not focus a clicked button, and rendering restores the focused control.
      button.focus({preventScroll:true});
      renderSourcesModal();
    } else if (clearPath) {
      const input = sourcesModal.querySelector(`[data-source-path="${clearPath}"]`);
      input.value = sourceEditor.draft[clearPath].customPath = "";
      input.focus();
    } else if (sourceVis) {
      const [key, mode] = sourceVis.split(":");
      sourceEditor.draft[key].visibility = mode;
      for (const option of button.parentElement.querySelectorAll("button")) {
        option.setAttribute("aria-pressed", String(option === button));
      }
    }
  }

  // Only what the user changed. Resending the rest would undo changes made elsewhere while the page was open.
  function sourceChanges({draft, initialDraft, sharingDraft, initialSharingDraft}) {
    const changed = (now, before) => Object.fromEntries(Object.entries(now).filter(([key, value]) => value !== before[key]));
    const filled = entries => entries.filter(([, value]) => Object.keys(value).length);
    const providers = filled(PROVIDERS.map(key => [key, changed(draft[key], initialDraft[key])])).map(([key]) => [key, draft[key]]);
    const sharing = filled(PROVIDERS.map(key => [key, changed(sharingDraft[key], initialSharingDraft[key])]));
    return {
      ...(providers.length ? {providers:Object.fromEntries(providers)} : {}),
      ...(sharing.length ? {accountSharing:Object.fromEntries(sharing)} : {})
    };
  }

  async function saveSources(event) {
    event.preventDefault();
    const state = sourceEditor;
    if (!state?.draft || state.saving || offline) return;
    const changes = sourceChanges(state);
    if (!Object.keys(changes).length) return closeSourcesModal();
    state.saving = true;
    state.error = "";
    renderSourcesModal();
    try {
      const res = await fetch("/api/settings/providers", {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(changes),
        // The page cannot be closed while saving, so a server that never answers must not lock it.
        signal:typeof AbortSignal !== "undefined" ? AbortSignal.timeout?.(30000) : undefined
      });
      const body = await res.json();
      if (!res.ok || body?.ok === false) {
        state.error = body?.error;
        throw new Error();
      }
    } catch {
      if (state !== sourceEditor) return;
      state.saving = false;
      state.error ||= t("Kaynak ayarları kaydedilemedi.", "Unable to save source settings.");
      renderSourcesModal();
      return;
    }
    state.saving = false;
    if (state === sourceEditor) closeSourcesModal();
    await refresh();
    window.__TM_BRIDGE?.refreshSnapshot?.();
  }

  // --- Correcting a recorded Antigravity account switch ---
  // The dialog only collects who was used from when until when. The server works out and describes the effect.
  const SWITCH_API = "/api/accounts/switch/", SWITCH_QUERY = "?provider=antigravity";
  let switchFix = null;

  const switchName = id => localText(switchFix.names.get(String(id)) || "") || t("Silinmiş hesap", "Deleted account");
  function switchTime(epoch) {
    const at = new Date(epoch * 1000), year = at.getFullYear() !== new Date().getFullYear();
    return at.toLocaleString(locale(), {day:"numeric", month:"short", ...(year ? {year:"numeric"} : {}),
      hour:"2-digit", minute:"2-digit", hourCycle:"h23"});
  }
  function switchPause(seconds) {
    const m = Math.max(1, Math.round(seconds / 60)), h = Math.floor(m / 60), d = Math.floor(h / 24);
    if (d) return t(`${d} gün ara`, `${d} d pause`);
    if (h) return m % 60 ? t(`${h} sa ${m % 60} dk ara`, `${h} h ${m % 60} min pause`) : t(`${h} sa ara`, `${h} h pause`);
    return t(`${m} dk ara`, `${m} min pause`);
  }
  // Value of a datetime-local field, which has no time zone and means local time.
  function switchField(epoch) {
    const at = new Date(epoch * 1000), two = n => String(n).padStart(2, "0");
    return `${at.getFullYear()}-${two(at.getMonth() + 1)}-${two(at.getDate())}T${two(at.getHours())}:${two(at.getMinutes())}`;
  }
  function switchError(code) {
    return ({
      stale:t("Pencere açıkken hesap değişti. Liste yenilendi, seçimini kontrol et.", "The account changed while this was open. The list was refreshed, please check your choice."),
      future:t("Gelecekteki bir saat seçilemez.", "The time cannot be in the future."),
      "before-first":t("Bu saat ilk kayıtlı geçişten önce.", "This time is before the first recorded switch."),
      order:t("Bitiş, başlangıçtan sonra olmalı.", "The end must be after the start."),
      unchanged:t("Bu aralık zaten bu hesapta kayıtlı.", "This period is already recorded on this account."),
      crosses:t("Bu düzeltme başka geçişleri de siler. Önce onaylaman gerekiyor.", "This would also remove other switches. Please confirm that first."),
      time:t("Geçerli bir tarih ve saat gir.", "Enter a valid date and time."),
      // The answer never arrived, so the change may or may not have been saved.
      lost:t("Sunucudan yanıt gelmedi. İşlem kaydedilmiş olabilir, kayıtlı hesabı ve saati kontrol et.", "The server did not answer. The change may have been saved, please check the recorded account and time."),
      offline:t("Sunucuya ulaşılamadı. Seçimini yeniden dene.", "The server could not be reached. Please try your choice again."),
      account:t("Bu hesap artık yok.", "This account no longer exists."),
      "no-undo":t("Geri alınacak bir düzeltme kalmadı.", "There is no correction left to undo.")
    })[code] || t("Sunucu isteği tamamlayamadı. Hiçbir şey değişmedi.", "The server could not complete the request. Nothing was changed.");
  }

  // Rejects with a string code only when the server answered. Browser errors can carry a numeric one.
  const refusal = error => typeof error.code === "string" ? error.code : "";
  async function switchRequest(path, body, signal) {
    const res = await fetch(SWITCH_API + path, {
      cache:"no-store", signal:signal || (typeof AbortSignal !== "undefined" ? AbortSignal.timeout?.(30000) : undefined),
      ...(body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {})
    });
    const data = await res.json();
    if (!res.ok || data?.ok !== true) throw Object.assign(new Error(), {code:data?.code || "server"});
    return data;
  }
  async function loadSwitchContext(state) {
    const data = await switchRequest("context" + SWITCH_QUERY + (state.short ? "&short=1" : ""));
    Object.assign(state, {ctx:data, starts:data.starts, more:data.more, loadingStarts:false,
      names:new Map(data.accounts.map(a => [String(a.id), a.name]))});
  }

  // Everything the server needs, or null while a required choice is missing.
  function switchChoice({ctx, account, from, until, to}) {
    if (!ctx || !account || !Number.isFinite(from) || (until === "custom" && !Number.isFinite(to))) return null;
    const end = until === "now" ? null : until === "custom" ? to : Number(until);
    return {accountId:account, from, rev:ctx.rev, ...(end == null ? {} : {to:end})};
  }
  function previewSwitchFix(delay = 0) {
    const state = switchFix, choice = switchChoice(state);
    clearTimeout(state.timer);
    state.request?.abort();
    state.plan = null;
    state.planError = "";
    state.planning = !!choice;
    drawSwitchEffect();
    if (!choice) return;
    const request = state.request = new AbortController();
    state.timer = setTimeout(async () => {
      try {
        const query = Object.entries(choice).map(([key, value]) => `&${key}=${encodeURIComponent(value)}`).join("");
        const plan = await switchRequest("preview" + SWITCH_QUERY + query, null, request.signal);
        if (state !== switchFix || state.request !== request) return;
        state.plan = plan;
        state.resets = new Set(plan.resets.filter(r => r.late).map(r => r.id));
        state.confirmed = false;
      } catch (error) {
        if (state !== switchFix || state.request !== request) return;
        if (error.code === "stale") return refreshSwitchFix("stale");
        state.planError = switchError(refusal(error) || "offline");
      }
      state.planning = false;
      drawSwitchEffect();
    }, delay);
  }
  // Reads the switches again after someone changed them, keeping what the user already chose.
  async function refreshSwitchFix(code) {
    const state = switchFix, before = state.ctx?.rev;
    let loaded = false;
    try {
      await loadSwitchContext(state);
      loaded = true;
    } catch { /* The message below still explains what happened. */ }
    if (state !== switchFix) return;
    if (!state.names.has(state.account)) state.account = "";
    const ends = ["now", "custom", ...(state.ctx?.recent || []).slice(1).map(sw => String(sw.at))];
    if (!ends.includes(String(state.until))) state.until = "now";
    state.error = switchError(code);
    state.planning = false;
    renderSwitchFix();
    // Asking again without anything new would only get the same refusal.
    if (loaded && (code !== "stale" || state.ctx.rev !== before)) previewSwitchFix();
  }

  function switchEffect(state) {
    const {plan} = state;
    if (state.planError) return `<p class="tm-sf-note" data-tm-part="sf-problem" role="alert">${esc(state.planError)}</p>`;
    if (!plan) {
      return `<p class="tm-sf-hint tm-dim">${state.planning ? t("Hesaplanıyor…", "Calculating…")
        : t("Hesabı ve başlangıcı seçince neyin değişeceği burada görünür.", "Choose the account and the start to see what will change.")}</p>`;
    }
    const day = at => `<span class="tm-number">${esc(switchTime(at))}</span>`;
    const moved = plan.moved.map(m => `<li class="tm-sf-move" data-tm-part="sf-move"><span class="tm-sf-from">${esc(switchName(m.fromAccountId))}</span>
      <span class="tm-sf-arrow" aria-label="${t("şuraya:", "to")}">${icon("arrow")}</span><span class="tm-sf-to">${esc(switchName(m.toAccountId))}</span>
      <span class="tm-sf-turns tm-number">${esc(t(`${fmt(m.turns)} tur`, `${fmt(m.turns)} turns`))}</span></li>`).join("");
    const notes = [];
    if (plan.activeAccountId !== state.ctx.activeAccountId) {
      notes.push(`<p class="tm-sf-note" data-tm-part="sf-active">${t("Aktif hesap değişecek:", "The active account will change to:")} <strong>${esc(switchName(plan.activeAccountId))}</strong></p>`);
    }
    if (plan.resets.length) {
      notes.push(`<div class="tm-sf-note" data-tm-part="sf-resets"><p>${t("Bu aralıkta kota sıfırlaması var. Geçişle birlikte bastıysan o da taşınmalı:",
        "This period has quota resets. If you pressed them together with the switch, they should move too:")}</p>${plan.resets.map(r =>
        `<label class="tm-sf-check"><input type="checkbox" data-sf-reset="${esc(r.id)}" ${state.resets.has(r.id) ? "checked" : ""}>
        <span>${r.window === "5h" ? t("5 saatlik", "5-hour") : t("7 günlük", "7-day")} · ${day(r.at)}</span></label>`).join("")}</div>`);
    }
    if (plan.readings.length) {
      const shown = plan.readings.slice(-4), rest = plan.readings.length - shown.length;
      notes.push(`<div class="tm-sf-note" data-tm-part="sf-readings"><p>${t("Bu aralıkta girilen yüzdeler kendi kartında kalır. Yanlış karta girdiğin varsa sonra doğru karta yeniden gir:",
        "Percentages entered in this period stay on their card. If one went on the wrong card, enter it again on the right one afterwards:")}</p>
        <ul>${shown.map(r => `<li><span>${esc(switchName(r.accountId))}</span> · <span class="tm-number">${r.window === "5h" ? t("5 sa", "5 h") : t("7 gün", "7 d")}
        ${esc(t(`%${fmt(r.remainPct)}`, `${fmt(r.remainPct)}%`))}</span> · ${day(r.at)}</li>`).join("")}${rest > 0 ? `<li>${t(`ve ${fmt(rest)} giriş daha`, `and ${fmt(rest)} more`)}</li>` : ""}</ul></div>`);
    }
    if (plan.dropped.length) {
      const shown = plan.dropped.slice(-6), rest = plan.dropped.length - shown.length;
      notes.push(`<div class="tm-sf-note tm-sf-warn" data-tm-part="sf-dropped"><p>${t("Bu aralıktaki şu geçişler silinecek:", "These switches inside the period will be removed:")}</p>
        <ul>${shown.map(d => `<li>${esc(switchName(d.accountId))} · ${day(d.at)}</li>`).join("")}${rest > 0 ? `<li>${t(`ve ${fmt(rest)} geçiş daha`, `and ${fmt(rest)} more`)}</li>` : ""}</ul>
        <label class="tm-sf-check"><input type="checkbox" data-sf-confirm ${state.confirmed ? "checked" : ""}><span>${t("Evet, bunlar silinsin", "Yes, remove them")}</span></label></div>`);
    }
    return `<p class="tm-sf-total" data-tm-part="sf-total"><strong class="tm-number">${esc(fmt(plan.movedTurns))}</strong> <span>${t("tur taşınacak", "turns will move")}</span></p>
      ${moved ? `<ul class="tm-sf-moves">${moved}</ul>` : ""}${notes.join("")}`;
  }
  // Only the parts that depend on the choice, so a date that is being typed keeps its caret.
  function drawSwitchEffect() {
    const box = switchModal.querySelector("[data-sf-effect]");
    if (!box) return;
    const state = switchFix, html = switchEffect(state);
    if (state.effectHtml !== html) box.innerHTML = state.effectHtml = html;
    box.setAttribute("aria-busy", String(state.planning));
    const press = (name, on) => { for (const el of switchModal.querySelectorAll(`[${name}]`)) el.setAttribute("aria-pressed", String(on(el.getAttribute(name)))); };
    press("data-sf-account", id => id === state.account);
    press("data-sf-start", at => state.picked && Number(at) === state.from);
    syncSwitchButton();
  }
  function syncSwitchButton() {
    const {plan, saving, confirmed} = switchFix, button = switchModal.querySelector("[data-sf-apply]");
    if (button) button.disabled = !plan || saving || (plan.dropped.length > 0 && !confirmed);
  }

  const switchStart = s => `<button type="button" class="tm-sf-start" data-tm-part="sf-start" data-sf-start="${s.at}" aria-pressed="false">
    <span class="tm-sf-time tm-number">${esc(switchTime(s.at))}</span>
    <span class="tm-sf-gap">${s.gap == null ? t("ilk kayıt", "first record") : esc(switchPause(s.gap))}</span>
    <span class="tm-sf-owner">${esc((s.accountIds.length > 2 ? [s.accountIds[0], "…", s.accountIds.at(-1)] : s.accountIds).map(id => id === "…" ? id : switchName(id)).join(" → "))}</span>
    <span class="tm-sf-count tm-number">${esc(t(`${fmt(s.turns)} tur`, `${fmt(s.turns)} turns`))}</span></button>`;
  function switchForm(state) {
    const {ctx} = state;
    // Later switches are the likely end of a period on an account that was forgotten in between.
    const ends = ctx.recent.slice(1).reverse();
    const option = (value, text) => `<option value="${esc(value)}" ${String(state.until) === String(value) ? "selected" : ""}>${esc(text)}</option>`;
    const field = (name, value, label) => `<input type="datetime-local" data-sf-${name} aria-label="${label}" value="${Number.isFinite(value) ? switchField(value) : ""}"
      min="${switchField(ctx.first + 60)}" max="${switchField(ctx.now)}">`;
    return `<section class="tm-sf-step" data-tm-part="sf-step" data-sf-step="account" role="group" aria-labelledby="tmSfAccount">
        <h3 id="tmSfAccount">${t("Hangi hesabı kullandın?", "Which account did you use?")}</h3>
        <div class="tm-sf-accounts">${ctx.accounts.map(a => `<button type="button" class="tm-sf-account" data-tm-part="sf-account" data-sf-account="${esc(a.id)}" aria-pressed="false">${esc(a.name)}</button>`).join("")}</div>
      </section>
      <section class="tm-sf-step" data-tm-part="sf-step" data-sf-step="from" role="group" aria-labelledby="tmSfFrom">
        <h3 id="tmSfFrom">${t("Ne zaman başladın?", "When did you start?")}</h3>
        <div class="tm-sf-starts" tabindex="-1">${state.starts.length ? `<div class="tm-sf-cols" data-tm-part="sf-cols"><span>${t("Başlangıç", "Start")}</span><span>${t("Öncesinde", "Before it")}</span>
          <span>${t("Kayıtlı hesap", "Recorded on")}</span><span>${t("Çalışma", "Work")}</span></div>` + state.starts.map(switchStart).join("")
          : `<p class="tm-sf-hint tm-dim">${t("Kayıtlı çalışma bulunamadı. Saati aşağıya yaz.", "No recorded work was found. Enter the time below.")}</p>`}
          ${state.more ? `<button type="button" class="tm-btn tm-sf-older" data-sf-older ${state.loadingStarts ? "disabled" : ""}>${t("Daha eski", "Older")}</button>` : ""}</div>
        <div class="tm-sf-custom"><span>${t("Çalışırken değiştirdiysen tam saati yaz", "Changed it while working? Enter the exact time")}</span>${field("from", state.picked && state.starts.some(s => s.at === state.from) ? NaN : state.from, t("Başlangıç tarihi ve saati", "Start date and time"))}
          ${state.short ? "" : `<button type="button" class="tm-btn tm-sf-short" data-sf-short ${state.loadingStarts ? "disabled" : ""}>${t("Kısa araları göster", "Show short pauses")}</button>`}</div>
      </section>
      <section class="tm-sf-step" data-tm-part="sf-step" data-sf-step="until" role="group" aria-labelledby="tmSfUntil">
        <h3 id="tmSfUntil">${t("Ne zamana kadar?", "Until when?")}</h3>
        <div class="tm-sf-until"><select data-sf-until aria-labelledby="tmSfUntil">
          ${option("now", t("Hâlâ bu hesaptayım", "I am still on this account"))}
          ${ends.map(sw => option(sw.at, t(`${switchTime(sw.at)} · ${switchName(sw.accountId)} geçişine kadar`, `${switchTime(sw.at)} · switch to ${switchName(sw.accountId)}`))).join("")}
          ${option("custom", t("Başka bir saat…", "Another time…"))}</select>
          ${state.until === "custom" ? field("to", state.to, t("Bitiş tarihi ve saati", "End date and time")) : ""}</div>
      </section>
      <section class="tm-sf-effect" data-tm-part="sf-effect" aria-labelledby="tmSfEffect">
        <h3 id="tmSfEffect">${t("Değişecekler", "What will change")}</h3>
        <div data-sf-effect aria-live="polite"></div>
      </section>`;
  }
  function renderSwitchFix() {
    const state = switchFix, {ctx, saving, done} = state;
    const focusKey = el => ["sfAccount", "sfStart", "sfFrom", "sfUntil", "sfTo", "sfOlder", "sfShort", "sfApply", "sfUndo"].filter(k => el?.dataset?.[k] != null).map(k => k + el.dataset[k])[0];
    const key = switchModal.contains(document.activeElement) && focusKey(document.activeElement);
    if (key) state.focusKey = key;
    const scroll = name => switchModal.querySelector(name)?.scrollTop || 0;
    const top = scroll(".tm-modal-body"), listTop = scroll(".tm-sf-starts");
    const listLeft = switchModal.querySelector(".tm-sf-starts")?.scrollLeft || 0;
    const message = offline ? t("Düzeltme yapmak için yerel sunucuyu başlat.", "Start the local server to make a correction.") : state.error;
    const locked = saving ? "disabled" : "", since = ctx?.baseAt;
    state.effectHtml = null;
    switchModal.innerHTML = `<form class="tm-dialog tm-panel tm-switch-fix" novalidate data-tm-region="switch-fix" data-sf-state="${done ? "done" : ctx ? "form" : "empty"}" role="dialog" aria-modal="true" tabindex="-1" style="outline:0" aria-labelledby="tmSwitchFixTitle">
      <div class="tm-modal-head tm-between" data-tm-region="modal-head">
        <h2 id="tmSwitchFixTitle" data-param="switch_fix">${t("Hesap geçişini düzelt", "Correct account switch")}</h2>
        <button type="button" class="tm-icon" data-sf-close aria-label="${t("Kapat", "Close")}" ${locked}>${icon("close")}</button>
      </div>
      <div class="tm-modal-body tm-sf-body" data-tm-region="modal-body">
        ${message ? `<div class="tm-modal-error" role="alert">${esc(message)}</div>` : ""}
        ${state.loading ? `<p role="status">${t("Yükleniyor…", "Loading…")}</p>` : ""}
        ${ctx && !done ? `<p class="tm-sf-now" data-tm-part="sf-now"><span>${t("Şu an kayıtlı", "Recorded now")}</span> <strong>${esc(switchName(ctx.activeAccountId))}</strong> <span class="tm-number">${since ? esc(switchTime(since)) : ""}</span></p>${switchForm(state)}` : ""}
        ${done ? `<div class="tm-sf-done" data-tm-part="sf-done" role="status"><p class="tm-sf-total"><strong class="tm-number">${esc(fmt(done.turns))}</strong>
          <span>${done.undone ? t("tur eski yerine döndü", "turns moved back") : t("tur taşındı", "turns moved")}</span></p>
          <p>${t("Aktif hesap:", "Active account:")} <strong>${esc(switchName(done.accountId))}</strong> · <span class="tm-number">${esc(switchTime(done.at))}</span></p></div>` : ""}
      </div>
      <div class="tm-modal-foot tm-rule tm-controls" data-tm-region="modal-foot">
        ${ctx?.canUndo ? `<button type="button" class="tm-btn tm-sf-undo" data-sf-undo ${locked}>${done ? t("Geri al", "Undo") : t("Son düzeltmeyi geri al", "Undo last correction")}</button>` : ""}
        <button type="button" class="tm-btn" data-sf-close ${locked}>${done ? t("Kapat", "Close") : t("Vazgeç", "Cancel")}</button>
        ${done ? "" : `<button type="submit" class="tm-btn tm-primary" data-sf-apply disabled>${saving ? t("Kaydediliyor…", "Saving…") : t("Düzelt", "Correct")}</button>`}
      </div></form>`;
    if (ctx && !done) drawSwitchEffect();
    if (saving) for (const el of switchModal.querySelectorAll("button,input,select")) el.disabled = true;
    scan(switchModal);
    switchModal.querySelector(".tm-modal-body").scrollTop = state.error && state.error !== state.shownError ? 0 : top;
    state.shownError = state.error;
    const starts = switchModal.querySelector(".tm-sf-starts");
    if (starts) Object.assign(starts, {scrollTop:listTop, scrollLeft:listLeft});
    const usable = el => el && !el.disabled;
    const target = [...switchModal.querySelectorAll("button,input,select")].filter(el => state.focusKey && focusKey(el) === state.focusKey);
    [...target, switchModal.querySelector(".tm-modal-foot [data-sf-close]")].find(usable)?.focus({preventScroll:true});
    if (!switchModal.contains(document.activeElement)) switchModal.querySelector(".tm-dialog").focus({preventScroll:true});
  }

  async function openSwitchFix() {
    if (!switchModal || switchFix || sourceEditor) return;
    closeDrawer();
    const state = switchFix = {focus:document.activeElement, names:new Map(), starts:[], account:"", from:NaN, picked:false,
      until:"now", to:NaN, plan:null, resets:new Set(), confirmed:false, error:"", loading:!offline};
    switchModal.hidden = false;
    renderSwitchFix();
    if (offline) return;
    try { await loadSwitchContext(state); }
    catch { state.error = t("Geçiş kayıtları yüklenemedi.", "Unable to load the recorded switches."); }
    if (state !== switchFix) return;
    state.loading = false;
    renderSwitchFix();
    (switchModal.querySelector("[data-sf-account]") || switchModal.querySelector("[data-sf-close]")).focus({preventScroll:true});
  }
  function closeSwitchFix() {
    // Closing during a save would hide its error.
    if (!switchFix || switchFix.saving) return;
    const {focus, timer, request} = switchFix;
    clearTimeout(timer);
    request?.abort();
    switchFix = null;
    switchModal.hidden = true;
    switchModal.replaceChildren();
    // The card may have been rendered again meanwhile.
    const back = focus?.isConnected && focus !== document.body ? focus : document.querySelector("[data-tm-switch-fix]");
    back?.focus({preventScroll:true});
  }
  function switchFixClick(event) {
    if (event.target === switchModal || event.target.closest("[data-sf-close]")) return closeSwitchFix();
    const button = event.target.closest("button"), state = switchFix;
    if (!button || !state || state.saving) return;
    const {sfAccount, sfStart, sfOlder, sfShort, sfUndo} = button.dataset;
    if (sfAccount != null) {
      state.account = sfAccount;
      previewSwitchFix();
    } else if (sfStart != null) {
      state.from = Number(sfStart);
      state.picked = true;
      switchModal.querySelector("[data-sf-from]").value = "";
      previewSwitchFix();
    } else if (sfOlder != null) loadStarts(state.starts.at(-1).at);
    else if (sfShort != null) loadStarts();
    else if (sfUndo != null) saveSwitchFix("undo", {rev:state.ctx.rev});
  }
  function switchFixInput(event) {
    const state = switchFix, el = event.target;
    if (!state || state.saving) return;
    const {sfFrom, sfTo, sfUntil, sfReset, sfConfirm} = el.dataset;
    const time = () => el.value ? new Date(el.value).getTime() / 1000 : NaN;
    if (sfReset != null) state.resets[el.checked ? "add" : "delete"](sfReset);
    else if (sfConfirm != null) {
      state.confirmed = el.checked;
      syncSwitchButton();
    } else if (sfUntil != null) {
      if (state.until === el.value) return;
      state.until = el.value;
      renderSwitchFix();
      previewSwitchFix();
    } else if (sfFrom != null || sfTo != null) {
      const at = time(), name = sfFrom != null ? "from" : "to";
      // Browsers send both input and change for one edit.
      if (Object.is(at, state[name]) && !(sfFrom != null && state.picked)) return;
      state[name] = at;
      if (sfFrom != null) state.picked = false;
      previewSwitchFix(250);
    }
  }
  // Adds the page before an epoch, or starts over with short pauses included.
  async function loadStarts(before) {
    const state = switchFix, short = before == null || state.short, ctx = state.ctx;
    if (state.loadingStarts) return;
    state.loadingStarts = true;
    renderSwitchFix();
    let data;
    try {
      data = await switchRequest("context" + SWITCH_QUERY + (short ? "&short=1" : "") + (before == null ? "" : "&before=" + encodeURIComponent(before)));
    } catch { /* The button can be pressed again. */ }
    // The whole list may have been read again meanwhile.
    if (state !== switchFix || state.ctx !== ctx) return;
    state.loadingStarts = false;
    if (data) {
      state.short = short;
      state.starts = before == null ? data.starts : [...state.starts, ...data.starts];
      state.more = data.more;
      // Continue at the first new row, unless the user has moved on.
      if (["sfOlder", "sfShort"].includes(state.focusKey) && data.starts.length) state.focusKey = "sfStart" + data.starts[0].at;
    }
    renderSwitchFix();
  }

  function applySwitchFix() {
    const state = switchFix, choice = state && switchChoice(state);
    if (!choice || !state.plan || state.saving || offline || (state.plan.dropped.length && !state.confirmed)) return;
    saveSwitchFix("correct", {...choice, moveResets:[...state.resets], ...(state.confirmed ? {confirmDrops:true} : {})});
  }
  async function saveSwitchFix(action, body) {
    const state = switchFix;
    clearTimeout(state.timer);
    state.request?.abort();
    state.request = null;
    state.saving = true;
    state.error = "";
    renderSwitchFix();
    let result, code;
    try { result = await switchRequest(action + SWITCH_QUERY, body); } catch (error) { code = refusal(error) || "lost"; }
    if (state !== switchFix) return;
    state.saving = false;
    // Only a failed save leaves everything on the screen valid.
    if (code && code !== "save") {
      state.done = null;
      await refreshSwitchFix(code);
      if (code === "lost") {
        await refresh();
        window.__TM_BRIDGE?.refreshSnapshot?.();
      }
      return;
    }
    if (code) state.error = switchError(code);
    else {
      state.done = {undone:action === "undo", turns:result.movedTurns, accountId:result.activeAccountId, at:result.baseAt};
      Object.assign(state.ctx, {rev:result.rev, canUndo:result.canUndo});
      state.focusKey = "";
    }
    renderSwitchFix();
    if (code) {
      if (!state.done && !state.plan) previewSwitchFix();
      return;
    }
    await refresh();
    window.__TM_BRIDGE?.refreshSnapshot?.();
  }

  function crossTarget(id) {
    return Array.from(workspace.querySelectorAll("[data-cross-run]")).find(el => el.dataset.crossRun === id);
  }
  function jumpToCrossRun(crossId) {
    const {singleProviderMode, visibleTabs} = providerState();
    if (!workspace || !crossId || singleProviderMode || !visibleTabs.includes("overview")) return;
    const id = String(crossId);
    expandedCross.add(id);
    if (active === "overview") {
      closeDrawer();
      render();
    } else setTab("overview");
    requestAnimationFrame(() => {
      const item = crossTarget(id);
      if (!item) return;
      clearTimeout(highlightTimer);
      workspace.querySelector(".tm-cross-highlight")?.classList.remove("tm-cross-highlight");
      item.classList.add("tm-cross-highlight");
      item.querySelector("[data-expand-cross]")?.focus({preventScroll:true});
      const still = workspace.dataset.skin === "ink" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      item.scrollIntoView({behavior:still ? "instant" : "smooth", block:"start"});
      highlightTimer = setTimeout(() => item.classList.remove("tm-cross-highlight"), 1800);
    });
  }

  function hideAfter(node) {
    for (let el = node.nextElementSibling; el; el = el.nextElementSibling) {
      if (el.matches("#tmProviderTabBar,#tmProviderWorkspace,#tmCodexDrawerHost,#tmSourcesModal,#tmSwitchFix,script,style,link,#agThemeSwitcherMenu,#agParamPopover,.ag-param-popover")) continue;
      if (el.hidden || getComputedStyle(el).display === "none") continue;
      el.classList.add("tm-hidden-by-tabs");
      hidden.add(el);
    }
  }
  function usesNativeThemeView(tab = active) {
    if (tab === "antigravity" || tab === "codex") return true;
    if (tab === "claude") return claudeReady() || !received;
    return false;
  }
  function layout() {
    applyThemeAttributes();
    const nativeMode = usesNativeThemeView(active);
    workspace.hidden = nativeMode;
    if (nativeMode) {
      for (const el of hidden) el.classList.remove("tm-hidden-by-tabs");
      hidden.clear();
      workspace.replaceChildren();
      window.__TM_BRIDGE?.setProvider(active);
    } else {
      hideAfter(header);
      const deck = header.parentElement.parentElement;
      if (deck?.classList.contains("conservatory-deck") && deck.parentElement === document.body) hideAfter(deck);
    }
  }
  function defaultTabBar(visibleTabs, counts) {
    return visibleTabs.map(key => `<button type="button" draggable="true" data-drag="tab" class="tm-tab"
      data-tab="${key}" ${key === active ? 'aria-current="page"' : ""}><span class="tm-tab-label">${label(key)}</span>${live(counts[key])}</button>`).join("");
  }
  function drawBar(counts, visibleTabs) {
    bar.setAttribute("aria-label", t("Sağlayıcılar", "Providers"));
    const sk = activeSkin();
    let html = "";
    if (sk && typeof sk.tabBar === "function") {
      try {
        const custom = sk.tabBar({ visibleTabs, active, counts, lang, themeId: currentThemeId, slug: currentThemeSlug }, helpers());
        if (typeof custom === "string" && custom) html = custom;
      } catch { /* Fallback. */ }
    }
    if (!html) html = defaultTabBar(visibleTabs, counts);
    if (html !== barMarkup) {
      const focus = bar.contains(document.activeElement) && document.activeElement.dataset.tab;
      bar.innerHTML = barMarkup = html;
      if (focus) bar.querySelector('[data-tab="' + focus + '"]')?.focus({preventScroll:true});
    }
  }
  let barMarkup = "", pageMarkup = "", renderedProviders = "";
  function render() {
    if (!bar) return;
    if (drag || window.__agDndDragging) {
      pendingRender = true;
      return;
    }
    pendingRender = false;
    applyThemeAttributes();
    const counts = {overview:0};
    const {visibleProviders, visibleTabs} = providerState();
    for (const key of visibleProviders) {
      counts[key] = sessions(key).filter(running).length;
      counts.overview += counts[key];
    }
    drawBar(counts, visibleTabs);
    if (usesNativeThemeView(active)) {
      if (!workspace.hidden) layout();
      pageMarkup = "";
      return;
    }
    if (workspace.hidden) layout();
    const providersChanged = renderedProviders !== visibleProviders.join(",");
    renderedProviders = visibleProviders.join(",");
    if (workspace.querySelector(':is(form[data-edit],form[data-claude-cal-form]) :is(input,select):focus, select[data-action="claude-plan"]:focus')) {
      // Keep the account/calibration/plan draft focused while updating cross links after a visibility change.
      if (providersChanged) refreshSessionTable();
      pendingRender = true;
      return;
    }
    const content = active === "overview" ? overview(counts) : active === "codex" ? codexView() : claudeView();
    const hasCross = active === "overview" && visibleProviders.length >= 2 && visibleCrossRuns().length > 0;
    const notice = offline ? t("Çevrimdışı görünüm", "Offline view") :
      connectionError ? t("Canlı bağlantı kesildi. Yeniden deneniyor…", "Disconnected. Reconnecting…") : "";
    const noticeHtml = notice ? `<div role="status" class="tm-dim tm-notice-bar" data-tm-region="notice">${notice}</div>` : "";
    const html = `${noticeHtml}<div class="tm-page" data-tm-region="page" data-tm-view="${active}" data-has-cross="${hasCross ? "1" : "0"}" data-cols="${visibleProviders.length}">${content}</div>`;
    if (html === pageMarkup) return;
    const search = document.activeElement?.matches(".tm-search") ? document.activeElement : null;
    const focused = workspace.contains(document.activeElement) && document.activeElement;
    const crossKey = focused && ["expandCross", "openAg", "openClaude", "openNode", "jumpCross", "open"].find(key => focused.dataset[key] != null);
    const pos = search && [search.selectionStart, search.selectionEnd];
    const scroll = workspace.scrollTop;
    workspace.innerHTML = pageMarkup = html;
    scan(workspace);
    const sk = activeSkin();
    if (sk && typeof sk.onRender === "function") {
      try {
        sk.onRender({ active, workspace, bar, themeId: currentThemeId, slug: currentThemeSlug, snapshot });
      } catch { /* Never break core rendering on skin post-hook error. */ }
    }
    if (search && (active === "codex" || active === "claude")) {
      const input = workspace.querySelector(".tm-search");
      if (input) {
        input.focus({preventScroll:true});
        input.setSelectionRange(...pos);
      }
    } else if (crossKey) {
      const group = el => el.closest("[data-cross-run]")?.dataset.crossRun ?? el.closest("tr[data-open]")?.dataset.open;
      const owner = group(focused);
      Array.from(workspace.querySelectorAll("button,tr[data-open]")).find(el =>
        el.dataset[crossKey] === focused.dataset[crossKey] && group(el) === owner)?.focus({preventScroll:true});
    }
    workspace.scrollTop = scroll;
  }
  function flush() {
    if (pendingRender) render();
  }
  async function post(url, payload) {
    if (offline) throw new Error("Offline");
    const res = await fetch(url, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    if (!res.ok) throw new Error("Save failed");
  }
  function rememberTabs() {
    write("tm_tab_order", JSON.stringify(order));
    write("tm_active_tab", active);
  }
  // Serialize preference writes so an older click cannot win on a slow server.
  let savingTabs = false, queuedTabs = null;
  async function persistTabs() {
    rememberTabs();
    if (offline) return;
    queuedTabs = {tabOrder:order.slice(), activeTab:active};
    if (savingTabs) return;
    savingTabs = true;
    while (queuedTabs) {
      const payload = queuedTabs;
      queuedTabs = null;
      try { await post("/api/ui/tabs", payload); } catch { /* Local preferences remain available. */ }
    }
    savingTabs = false;
  }
  function activate(key) {
    closeDrawer();
    if (active !== key) {
      active = key;
      editor = null;
      editError = false;
      if (workspace) {
        if (workspace.contains(document.activeElement)) document.activeElement.blur();
        workspace.scrollTop = 0;
        layout();
      }
    }
  }
  function setTab(key) {
    if (!providerState().visibleTabs.includes(key)) return;
    tabTouched = true;
    activate(key);
    render();
    persistTabs();
  }
  function receive(data) {
    if (!data || typeof data !== "object" || Array.isArray(data)) return;
    if (data.serverEpoch !== snapshot.serverEpoch) snapshotAt = nowMono();
    snapshot = data;
    connectionError = false;
    const prefs = !received && data.uiTabs;
    if (!orderTouched && validOrder(prefs?.tabOrder)) order = prefs.tabOrder.slice();
    const {singleProviderMode, primaryProvider, visibleTabs, effectiveActiveTab} = providerState();
    const preferred = !tabTouched && TABS.includes(prefs?.activeTab) ? prefs.activeTab : active;
    const next = singleProviderMode ? primaryProvider : visibleTabs.includes(preferred) ? preferred : effectiveActiveTab;
    const modeChanged = bar.hidden !== singleProviderMode;
    bar.hidden = singleProviderMode;
    if (next !== active) activate(next);
    else {
      if (detail && PROVIDERS.includes(detail.mode) && !visibleTabs.includes(detail.mode)) closeDrawer();
      if (modeChanged || workspace.hidden !== usesNativeThemeView(active)) layout();
    }
    if (prefs) {
      if (tabTouched || orderTouched) persistTabs();
      else rememberTabs();
    }
    received = true;
    render();
  }
  let revision = 0, source, retryTimer, delay = 1000;
  async function refresh() {
    if (offline || !workspace) return;
    const request = ++revision;
    try {
      const res = await fetch("/api/snapshot" + QUERY, {cache:"no-store"});
      if (!res.ok) throw new Error("Snapshot request failed");
      const data = await res.json();
      if (request === revision) receive(data);
    } catch {
      if (request === revision) {
        connectionError = true;
        render();
      }
    }
  }
  function connect() {
    if (offline) return;
    function retry() {
      source?.close();
      source = null;
      connectionError = true;
      render();
      clearTimeout(retryTimer);
      retryTimer = setTimeout(() => { refresh(); connect(); }, delay);
      delay = Math.min(30000, delay * 2);
    }
    try {
      const stream = source = new EventSource("/api/events" + QUERY);
      const update = event => {
        if (source !== stream) return;
        let data;
        try { data = JSON.parse(event.data); } catch { return; }
        ++revision;
        delay = 1000;
        receive(data);
      };
      stream.addEventListener("snapshot", update);
      stream.onmessage = update;
      stream.onerror = () => { if (source === stream) retry(); };
    } catch { retry(); }
  }

  const CLAUDE_ROUTES = {switch:"accounts/activate", update:"accounts/rename", "delete-obs":"observations/delete"};
  async function saveAccount(action, payload) {
    if (saving) return;
    saving = true;
    editError = false;
    const old = editor;
    const url = cliTab() === "claude" ? "/api/claude/" + (CLAUDE_ROUTES[action] || "accounts/" + action)
      : "/api/codex/accounts/" + action;
    render();
    try {
      await post(url, payload);
      // Keep the calibration form open while its history is being tidied.
      if (editor === old && action !== "delete-obs") editor = null;
      await refresh();
    } catch { editError = true; }
    finally { saving = false; render(); }
  }
  function resetWindow() {
    if (editor?.action !== "observe") return;
    const form = workspace.querySelector('form[data-edit="observe"]');
    const minutes = form?.elements.resetInMinutes;
    if (minutes && !minutes.reportValidity()) return;
    // A focused field would hold back the refreshed view.
    if (form?.contains(document.activeElement)) document.activeElement.blur();
    const note = editor.note.trim();
    return saveAccount("observe", {accountId:editor.id, window:editor.window || "5h", remainingPct:100, isReset:true,
      ...resetMinutes(), ...(note ? {note} : {})});
  }
  function resetMinutes() {
    const resetInMinutes = num(editor.resetInMinutes);
    return resetInMinutes > 0 ? {resetInMinutes} : {};
  }
  function resolveClaudeCalAccountId(form) {
    const accounts = claudeAccounts();
    const fromSelect = form?.elements.accountId?.value;
    if (fromSelect && accounts.some(a => String(a.id) === String(fromSelect))) return fromSelect;
    if (claudeCal.accountId && accounts.some(a => String(a.id) === String(claudeCal.accountId))) return claudeCal.accountId;
    return activeAccount("claude").id || accounts[0]?.id || "";
  }
  async function claudeCalibrate() {
    if (saving || offline) return;
    const form = workspace.querySelector("form[data-claude-cal-form]");
    const accountId = resolveClaudeCalAccountId(form);
    const rem5 = num(claudeCal.remaining5hPct);
    const rem7 = num(claudeCal.remaining7dPct);
    if (!accountId || (rem5 == null && rem7 == null)) {
      form?.elements.remaining5hPct?.focus();
      return;
    }
    if ((rem5 != null && (rem5 < 0 || rem5 > 100)) || (rem7 != null && (rem7 < 0 || rem7 > 100))) {
      (rem5 != null && (rem5 < 0 || rem5 > 100) ? form?.elements.remaining5hPct : form?.elements.remaining7dPct)?.focus();
      return;
    }
    if (form?.contains(document.activeElement)) document.activeElement.blur();
    saving = true;
    editError = false;
    render();
    try {
      const payload = { accountId, ...(rem5 != null ? { remaining5hPct: rem5 } : {}), ...(rem7 != null ? { remaining7dPct: rem7 } : {}) };
      try {
        await post("/api/claude/calibrate", payload);
      } catch {
        // Fallback to single-window observations endpoint if /api/claude/calibrate is unavailable.
        if (rem5 != null) await post("/api/claude/observations", { accountId, window: "5h", remainingPct: rem5 });
        if (rem7 != null) await post("/api/claude/observations", { accountId, window: "7d", remainingPct: rem7 });
      }
      claudeCal.remaining5hPct = "";
      claudeCal.remaining7dPct = "";
      await refresh();
    } catch { editError = true; }
    finally { saving = false; render(); }
  }
  async function claudeResetQuota(win) {
    if (saving || offline) return;
    const form = workspace.querySelector("form[data-claude-cal-form]");
    const accountId = resolveClaudeCalAccountId(form);
    if (!accountId) return;
    if (form?.contains(document.activeElement)) document.activeElement.blur();
    saving = true;
    editError = false;
    render();
    try {
      try {
        await post("/api/claude/reset-quota", { accountId, window: win });
      } catch {
        await post("/api/claude/observations", { accountId, window: win, remainingPct: 100, isReset: true });
      }
      await refresh();
    } catch { editError = true; }
    finally { saving = false; render(); }
  }
  async function claudeApplyLearned() {
    if (saving || offline || !snapshot.claude?.olsEstimate?.canApply) return;
    saving = true;
    editError = false;
    render();
    try {
      await post("/api/claude/apply-learned", {});
      await refresh();
    } catch { editError = true; }
    finally { saving = false; render(); }
  }

  function edit(action, id, obsId) {
    if (saving) return;
    const claude = cliTab() === "claude", accounts = cliAccounts(cliTab());
    if (claude && action === "claude-obs-toggle") {
      claudeObsOpen = !claudeObsOpen;
      return render();
    }
    if (claude && action === "claude-calibrate") return claudeCalibrate();
    if (claude && action === "claude-reset-5h") return claudeResetQuota("5h");
    if (claude && action === "claude-reset-7d") return claudeResetQuota("7d");
    if (claude && action === "claude-apply-learned") return claudeApplyLearned();
    if (!claude && ["limits", "observe", "delete-obs", "reset-window", "claude-calibrate", "claude-reset-5h", "claude-reset-7d", "claude-apply-learned", "claude-obs-toggle"].includes(action)) return;
    if (action === "reset-window") return resetWindow();
    editError = false;
    if (action === "switch") return saveAccount("switch", {accountId:id});
    if (action === "delete-obs") return saveAccount("delete-obs", {id:obsId});
    if (action === "confirm" && editor?.action === "delete" && editor.id === id && accounts.length > 1) {
      return saveAccount("delete", {accountId:id});
    }
    const toggles = ["add", "limits", "observe"].includes(action) && editor?.action === action && editor.id === id;
    if (action === "cancel" || toggles) editor = null;
    else {
      const account = accounts.find(a => String(a.id) === id);
      editor = {action, id, name:account?.name || ""};
      if (claude) {
        Object.assign(editor, {
          plan:account?.plan || account?.planType || "pro", limit5h:account?.limit5h ?? "", limit7d:account?.limit7d ?? "",
          warnThresholdPct:warnThreshold(account), window:"5h", remainingPct:"", resetInMinutes:"", note:""
        });
      }
    }
    render();
    const input = workspace.querySelector("form[data-edit] input");
    input?.focus({preventScroll:true});
    input?.select();
  }
  // Drafts live in the editor, so a live refresh between fields keeps every value.
  const DRAFT_FIELDS = ["name", "plan", "limit5h", "limit7d", "warnThresholdPct", "window", "remainingPct", "resetInMinutes", "note"];
  function updateDraft(input) {
    if (!editor || !DRAFT_FIELDS.includes(input.name)) return;
    editor[input.name] = input.value;
    if (input.name !== "plan" || editor.action !== "limits") return;
    // A plan brings its own default limits. Custom keeps the values already entered.
    const chosen = claudePlans().find(p => p.id === input.value);
    if (!chosen || chosen.id === "custom") return;
    for (const span of ["5h", "7d"]) {
      const value = chosen["defaultLimit" + span];
      if (value > 0) editor["limit" + span] = input.form.elements["limit" + span].value = value;
    }
  }
  function draftPayload() {
    const {action, id, plan} = editor, name = editor.name.trim();
    if (action === "limits") {
      const values = {limit5h:num(editor.limit5h), limit7d:num(editor.limit7d), warnThresholdPct:num(editor.warnThresholdPct)};
      return Object.values(values).includes(null) ? null : {accountId:id, plan, ...values};
    }
    if (action === "observe") {
      const remainingPct = num(editor.remainingPct), note = editor.note.trim();
      return remainingPct == null ? null : {accountId:id, window:editor.window, remainingPct, ...resetMinutes(), ...(note ? {note} : {})};
    }
    if (!name) return null;
    if (action !== "add") return {accountId:id, name};
    return cliTab() === "claude" && claudePlans().length ? {name, plan} : {name};
  }
  function handleClick(event) {
    if (event.target.closest(".ag-info-btn")) return;
    const el = event.target.closest("[data-action],[data-tab],[data-open],[data-expand],[data-filter]," +
      "[data-open-ag],[data-open-claude],[data-open-node],[data-expand-cross],[data-jump-cross],[data-cross-metric]");
    if (!el) return;
    const d = el.dataset;
    if (d.crossMetric && CROSS_METRICS.includes(d.crossMetric)) {
      crossMetric = d.crossMetric;
      write("tm_cross_metric", crossMetric);
      return render();
    }
    if (d.jumpCross != null) {
      event.preventDefault();
      event.stopPropagation();
      return jumpToCrossRun(d.jumpCross);
    }
    if (d.expandCross != null) {
      if (!expandedCross.delete(d.expandCross)) expandedCross.add(d.expandCross);
      return render();
    }
    if (d.openNode != null) {
      if (window.__TM_BRIDGE?.openNativeDrawer) return window.__TM_BRIDGE.openNativeDrawer(d.openProvider, d.openNode);
      return openDrawer(d.openProvider, d.openNode);
    }
    if (d.openAg != null) {
      if (window.__TM_BRIDGE?.openNativeDrawer) return window.__TM_BRIDGE.openNativeDrawer("antigravity", d.openAg);
      return openAgDrawer(d.openAg);
    }
    if (d.openClaude != null) {
      if (claudeReady() && window.__TM_BRIDGE?.openNativeDrawer) return window.__TM_BRIDGE.openNativeDrawer("claude", d.openClaude);
      return openClaudeDrawer(d.openClaude);
    }
    if (d.tab) return setTab(d.tab);
    if (d.open != null) {
      const targetProv = d.openProvider === "claude" ? "claude" : "codex";
      if ((targetProv === "codex" || claudeReady()) && window.__TM_BRIDGE?.openNativeDrawer) {
        return window.__TM_BRIDGE.openNativeDrawer(targetProv, d.open);
      }
      return openRow(d);
    }
    if (d.action === "claude-plan" || el.matches("select")) return;
    if (d.action) return edit(d.action, el.dataset.account ?? el.closest("[data-account]")?.dataset.account, d.obsId);
    if (d.filter && ["all", "running", "large"].includes(d.filter)) {
      if (active === "claude") claudeFilter = d.filter;
      else codexFilter = d.filter;
    }
    if (d.expand != null) {
      if (expanded.has(d.expand)) expanded.delete(d.expand);
      else expanded.add(d.expand);
    }
    render();
    if (d.expand != null) Array.from(workspace.querySelectorAll("[data-expand]"))
      .find(node => node.dataset.expand === d.expand)?.focus({preventScroll:true});
  }
  const openRow = d => d.openProvider === "claude" ? openClaudeDrawer(d.open) : openCodexDrawer(d.open);
  function formEvents() {
    workspace.addEventListener("submit", event => {
      event.preventDefault();
      const form = event.target;
      if (form.matches("form[data-claude-cal-form]")) {
        claudeCalibrate();
        return;
      }
      if (!editor || saving || !form.matches("form[data-edit]")) return;
      const payload = draftPayload();
      if (!payload) { form.querySelector("input").focus(); return; }
      if (form.contains(document.activeElement)) document.activeElement.blur();
      saveAccount(editor.action, payload);
    });
    workspace.addEventListener("input", event => {
      const input = event.target;
      if (input.matches(".tm-search")) {
        if (active === "claude") claudeQuery = input.value;
        else query = input.value;
        refreshSessionTable();
      } else if (input.closest("form[data-claude-cal-form]")) {
        if (["accountId", "remaining5hPct", "remaining7dPct"].includes(input.name)) {
          claudeCal[input.name] = input.value;
        }
      } else if (input.closest("form[data-edit]")) updateDraft(input);
    });
    workspace.addEventListener("change", event => {
      const input = event.target;
      if (input.matches('select[data-action="claude-plan"]')) {
        const accountId = input.dataset.accountId || input.closest("[data-account]")?.dataset.account;
        const planVal = input.value;
        if (accountId && planVal && !saving && !offline) {
          input.blur();
          saveAccount("limits", { accountId, plan: planVal });
        }
        return;
      }
      if (input.closest("form[data-claude-cal-form]") && ["accountId", "remaining5hPct", "remaining7dPct"].includes(input.name)) {
        claudeCal[input.name] = input.value;
        // The page is not rebuilt while the form has focus, so the note follows the selection here.
        const note = input.name === "accountId" && workspace.querySelector(".tm-ols-shared-note");
        if (note) note.textContent = olsSharedNote(input.value);
      }
    });
    workspace.addEventListener("keydown", event => {
      if (event.key === "Escape" && editor) {
        event.target.blur();
        edit("cancel");
      } else if (event.target.matches("tr[data-open]") && ["Enter", " "].includes(event.key)) {
        event.preventDefault();
        openRow(event.target.dataset);
      }
    });
    // A blur caused by pressing Save must not remove the button before its click.
    let pressing = false;
    workspace.addEventListener("pointerdown", () => { pressing = true; });
    window.addEventListener("pointerup", () => { pressing = false; setTimeout(flush, 0); });
    window.addEventListener("pointercancel", () => { pressing = false; flush(); });
    workspace.addEventListener("focusout", event => {
      // Moving between fields must not rebuild the form under the next one.
      const form = event.target.closest("form[data-edit],form[data-claude-cal-form]");
      if ((form && !pressing && !form.contains(event.relatedTarget)) || (!pressing && event.target.matches('select[data-action="claude-plan"]'))) {
        queueMicrotask(flush);
      }
    });
  }

  function reorder(kind, from, to, after) {
    const ids = kind === "tab" ? order.slice() : cliAccounts(cliTab()).map(a => String(a.id));
    if (!ids.includes(from) || !ids.includes(to) || from === to) return;
    ids.splice(ids.indexOf(from), 1);
    ids.splice(ids.indexOf(to) + Number(after), 0, from);
    if (kind === "tab") {
      orderTouched = true;
      order = ids;
      persistTabs();
      render();
    } else if (!saving) {
      saveAccount("reorder", {accountIds:ids});
    }
  }
  function endDrag() {
    if (!drag) return;
    drag.source.classList.remove("tm-dragging");
    drag.target?.removeAttribute("data-drop");
    drag = null;
    window.__agDndDragging = false;
    window.dispatchEvent(new CustomEvent("ag:dndend"));
    flush();
  }
  function dragEvents(root) {
    const key = el => el.dataset.tab ?? el.closest("[data-account]")?.dataset.account;
    root.addEventListener("dragstart", event => {
      const source = event.target.closest("[data-drag]");
      if (!source || (source.dataset.drag === "account" && saving) || window.__agDndDragging) {
        event.preventDefault();
        return;
      }
      const id = key(source);
      if (!id) { event.preventDefault(); return; }
      drag = {source, kind:source.dataset.drag, id};
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", drag.id);
      source.classList.add("tm-dragging");
      window.__agDndDragging = true;
      window.dispatchEvent(new CustomEvent("ag:dndstart"));
    });
    function destination(event) {
      if (!drag || !root.contains(drag.source)) return null;
      return event.target.closest(drag.kind === "tab" ? "[data-tab]" : "[data-account]");
    }
    function dropSide(target, event) {
      const box = target.getBoundingClientRect();
      const stacked = drag.kind === "account" && box.width > workspace.clientWidth / 2;
      const offset = stacked ? event.clientY - box.top - box.height / 2 : event.clientX - box.left - box.width / 2;
      // Dropping onto the center of an adjacent item should swap the pair.
      if (Math.abs(offset) < 3) return !!(drag.source.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING);
      return offset > 0;
    }
    root.addEventListener("dragover", event => {
      const target = destination(event);
      if (!target) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
      if (drag.target !== target) drag.target?.removeAttribute("data-drop");
      drag.target = target;
      if (key(target) !== drag.id) target.dataset.drop = dropSide(target, event) ? "after" : "before";
    });
    root.addEventListener("drop", event => {
      const target = destination(event);
      if (!target) return;
      event.preventDefault();
      const {kind, id} = drag;
      const to = key(target), after = dropSide(target, event);
      reorder(kind, id, to, after);
      endDrag();
    });
    root.addEventListener("dragend", endDrag);
    root.addEventListener("keydown", event => {
      if (!event.altKey || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      const el = event.target.closest("[data-drag]");
      if (!el) return;
      event.preventDefault();
      const kind = el.dataset.drag, id = key(el), forward = event.key === "ArrowRight";
      const ids = kind === "tab" ? providerState().visibleTabs : cliAccounts(cliTab()).map(a => String(a.id));
      reorder(kind, id, ids[ids.indexOf(id) + (forward ? 1 : -1)], forward);
    });
  }

  function mount() {
    document.title = "Token Monitor";
    const brand = document.querySelector(".header-badges, .brand");
    header = document.querySelector("#agThemeSwitcherHost")?.closest("header") ||
      document.querySelector("header") || brand?.closest(".topbar,.top-bar,.header,[role=banner]") ||
      (brand?.parentElement === document.body ? brand : brand?.parentElement);
    if (!header) return;
    lang = language();
    function root(tag, id, className, hostType) {
      const el = document.createElement(tag);
      el.id = id;
      el.className = className;
      el.dataset.tmRoot = "1";
      el.dataset.tmHost = hostType;
      el.setAttribute("data-i18n-skip", "1");
      return el;
    }
    bar = root("nav", "tmProviderTabBar", "tm-tabbar", "bar");
    bar.dataset.tmRegion = "tabbar";
    workspace = root("div", "tmProviderWorkspace", "tm-workspace", "workspace");
    drawer = root("div", "tmCodexDrawerHost", "tm-drawer-host", "drawer");
    drawer.hidden = true;
    sourcesModal = root("div", "tmSourcesModal", "tm-modal-host", "modal");
    sourcesModal.hidden = true;
    switchModal = root("div", "tmSwitchFix", "tm-modal-host", "modal");
    switchModal.hidden = true;
    header.after(bar, workspace);
    document.body.append(drawer, sourcesModal, switchModal);
    styles();
    skin();
    loadThemeSkin();
    layout();
    for (const el of [bar, workspace]) {
      el.addEventListener("click", handleClick);
      dragEvents(el);
    }
    formEvents();
    window.addEventListener("tm:open-sources", openSourcesModal);
    sourcesModal.addEventListener("click", sourceClick);
    sourcesModal.addEventListener("input", event => {
      const key = event.target.dataset.sourcePath;
      if (key) sourceEditor.draft[key].customPath = event.target.value;
    });
    sourcesModal.addEventListener("submit", saveSources);
    window.addEventListener("tm:open-switch-fix", openSwitchFix);
    switchModal.addEventListener("click", switchFixClick);
    switchModal.addEventListener("input", switchFixInput);
    switchModal.addEventListener("change", switchFixInput);
    switchModal.addEventListener("submit", event => { event.preventDefault(); applySwitchFix(); });
    drawer.addEventListener("click", event => {
      if (event.target === drawer || event.target.closest("[data-close]")) closeDrawer();
      else if (event.target.closest("[data-tab]")) handleClick(event);
    });
    document.addEventListener("keydown", dialogKeys, true);
    window.addEventListener("ag:dndend", flush);
    window.addEventListener("ag:langchange", () => {
      lang = language();
      barMarkup = "";
      pageMarkup = "";
      render();
      renderDetail();
      const relabel = text => text && window.AG_I18N?.t?.(text, lang) || text;
      if (sourceEditor) {
        sourceEditor.error = relabel(sourceEditor.error);
        renderSourcesModal();
      }
      if (switchFix) {
        switchFix.error = relabel(switchFix.error);
        switchFix.planError = relabel(switchFix.planError);
        renderSwitchFix();
      }
    });
    window.matchMedia?.("(prefers-color-scheme: dark)").addEventListener?.("change", skin);
    // Track theme-internal dark/light toggles (e.g. 07-macos-native data-theme="light|dark").
    if (typeof MutationObserver === "function") {
      new MutationObserver(() => skin()).observe(document.documentElement, {
        attributes: true, attributeFilter: ["data-theme"]
      });
    }
    render();
    setInterval(tick, 1000);
    if (!offline) {
      refresh();
      connect();
      window.addEventListener("pagehide", () => {
        clearTimeout(retryTimer);
        source?.close();
        source = null;
      });
      window.addEventListener("pageshow", event => {
        if (event.persisted) { refresh(); connect(); }
      });
    }
  }

  window.TM_PROVIDER_TABS = {
    __loaded:true, setTab, getActiveTab:() => active, getTabOrder:() => order.slice(),
    getThemeId:() => currentThemeId, getThemeSlug:() => currentThemeSlug,
    openCodexDrawer, openClaudeDrawer, openAgDrawer, openSessionDrawer:openDrawer, jumpToCrossRun, crossBadgeInfo, openSourcesModal, openSwitchFix, refresh,
    rerender:() => { barMarkup = ""; pageMarkup = ""; render(); }
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, {once:true});
  else mount();
})();
