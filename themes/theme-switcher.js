(function () {
  "use strict";

  if (window.__AG_THEME_SWITCHER_LOADED__) return;
  window.__AG_THEME_SWITCHER_LOADED__ = true;

  var THEMES = [
    {
      id: "01-swiss-editorial",
      num: "01",
      key: "1",
      shortLabel: "01 İsviçre",
      label: "İsviçre Editoryal (Kağıt)",
      swatches: ["#F6F4EF", "#C83E2B"]
    },
    {
      id: "02-linear-graphite",
      num: "02",
      key: "2",
      shortLabel: "02 Grafit",
      label: "Grafit Mühendislik",
      swatches: ["#0D0D0E", "#2EA043"]
    },
    {
      id: "03-bloomberg-terminal",
      num: "03",
      key: "3",
      shortLabel: "03 Terminal",
      label: "Borsa & Telemetri Terminali",
      swatches: ["#050505", "#FF9F1C"]
    },
    {
      id: "04-teenage-engineering",
      num: "04",
      key: "4",
      shortLabel: "04 Endüstriyel",
      label: "Endüstriyel Donanım (TE)",
      swatches: ["#E4E2DD", "#FF4F00"]
    },
    {
      id: "05-nordic-daylight",
      num: "05",
      key: "5",
      shortLabel: "05 İskandinav",
      label: "İskandinav Gün Işığı",
      swatches: ["#FAFAFA", "#1D4ED8"]
    },
    {
      id: "06-brutalist-mono",
      num: "06",
      key: "6",
      shortLabel: "06 Brutalist",
      label: "Brutalist Teknik Katalog",
      swatches: ["#F2EFE9", "#FFE600"]
    },
    {
      id: "07-macos-native",
      num: "07",
      key: "7",
      shortLabel: "07 Masaüstü",
      label: "Masaüstü Sistem Monitörü",
      swatches: ["#1E1E1E", "#0A84FF"]
    },
    {
      id: "08-solarized-cockpit",
      num: "08",
      key: "8",
      shortLabel: "08 Obsidyen",
      label: "Sıcak Obsidyen & Bakır",
      swatches: ["#161412", "#D97742"]
    },
    {
      id: "09-classic",
      num: "09",
      key: "9",
      shortLabel: "09 Klasik",
      label: "Klasik Koyu (Orijinal)",
      swatches: ["#0F172A", "#10B981"]
    },
    {
      id: "10-japanese-washi",
      num: "10",
      key: null,
      shortLabel: "10 Washi",
      label: "Japon Washi & Hanko",
      swatches: ["#F3EFE6", "#B8332A"]
    },
    {
      id: "11-nasa-apollo-fido",
      num: "11",
      key: null,
      shortLabel: "11 Apollo",
      label: "1969 Apollo FIDO Konsolu",
      swatches: ["#0A100D", "#D2F5E3"]
    },
    {
      id: "12-tufte-sparkline",
      num: "12",
      key: null,
      shortLabel: "12 Tufte",
      label: "Edward Tufte Monografi",
      swatches: ["#FCFBF8", "#9E1B1B"]
    },
    {
      id: "13-bauhaus-atelier",
      num: "13",
      key: null,
      shortLabel: "13 Bauhaus",
      label: "1926 Dessau Bauhaus",
      swatches: ["#EFECE4", "#C92A2A"]
    },
    {
      id: "14-eink-carta",
      num: "14",
      key: null,
      shortLabel: "14 E-Ink",
      label: "E-Ink Carta 1300",
      swatches: ["#ECEAE2", "#191918"]
    },
    {
      id: "15-scada-isometric",
      num: "15",
      key: null,
      shortLabel: "15 SCADA",
      label: "Endüstriyel SCADA HMI",
      swatches: ["#2B2E33", "#4DA3FF"]
    },
    {
      id: "16-french-atelier-zine",
      num: "16",
      key: null,
      shortLabel: "16 Atölye",
      label: "Paris Mimarlık Atölyesi",
      swatches: ["#111C18", "#9C8253"]
    },
    {
      id: "17-amiga-workstation",
      num: "17",
      key: null,
      shortLabel: "17 NeXTSTEP",
      label: "1991 NeXTSTEP İş İstasyonu",
      swatches: ["#AEAEAE", "#007F66"]
    }
  ];

  var SKINS = {
    "01-swiss-editorial": {
      bg: "#FFFFFF",
      hover: "#EFECE4",
      menuBg: "#FAF8F4",
      fg: "#141413",
      muted: "#6B6860",
      border: "1px solid #141413",
      menuBorder: "1px solid #141413",
      accent: "#C83E2B",
      activeBg: "#EFECE4",
      radius: "0px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "02-linear-graphite": {
      bg: "#141416",
      hover: "#1E1E22",
      menuBg: "#141416",
      fg: "#EDEDEF",
      muted: "#8A8A93",
      border: "1px solid #26262A",
      menuBorder: "1px solid #2E2E34",
      accent: "#2EA043",
      activeBg: "#1F1F24",
      radius: "3px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "03-bloomberg-terminal": {
      bg: "#080908",
      hover: "#141714",
      menuBg: "#0A0B0A",
      fg: "#FF9F1C",
      muted: "#8B948B",
      border: "1px solid #2A2E2A",
      menuBorder: "1px solid #FF9F1C",
      accent: "#33D17A",
      activeBg: "#161A16",
      radius: "0px",
      shadow: "none",
      mono: true,
      upper: true
    },
    "04-teenage-engineering": {
      bg: "#F7F6F2",
      hover: "#EAE8E1",
      menuBg: "#F7F6F2",
      fg: "#181818",
      muted: "#66635B",
      border: "1px solid #181818",
      menuBorder: "1px solid #181818",
      accent: "#FF4F00",
      activeBg: "#E8E5DC",
      radius: "2px",
      shadow: "0 2px 0 #181818",
      mono: false,
      upper: true
    },
    "05-nordic-daylight": {
      bg: "#FFFFFF",
      hover: "#F3F4F6",
      menuBg: "#FFFFFF",
      fg: "#111827",
      muted: "#6B7280",
      border: "1px solid #D1D5DB",
      menuBorder: "1px solid #D1D5DB",
      accent: "#1D4ED8",
      activeBg: "#EFF6FF",
      radius: "4px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "06-brutalist-mono": {
      bg: "#F2EFE9",
      hover: "#FFE600",
      menuBg: "#F2EFE9",
      fg: "#0A0A0A",
      muted: "#4A4843",
      border: "2px solid #0A0A0A",
      menuBorder: "2px solid #0A0A0A",
      accent: "#0A0A0A",
      activeBg: "#FFE600",
      radius: "0px",
      shadow: "3px 3px 0 #0A0A0A",
      mono: true,
      upper: true
    },
    "07-macos-native": {
      bg: "rgba(128, 128, 128, 0.14)",
      hover: "rgba(128, 128, 128, 0.24)",
      menuBg: "#252526",
      fg: "inherit",
      muted: "#9CA3AF",
      border: "1px solid rgba(128, 128, 128, 0.34)",
      menuBorder: "1px solid #3F3F46",
      accent: "#0A84FF",
      activeBg: "rgba(10, 132, 255, 0.18)",
      radius: "4px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "08-solarized-cockpit": {
      bg: "#1F1C19",
      hover: "#2A2521",
      menuBg: "#1F1C19",
      fg: "#EDE6DC",
      muted: "#9E9386",
      border: "1px solid #3A332C",
      menuBorder: "1px solid #4A4037",
      accent: "#D97742",
      activeBg: "#2C2520",
      radius: "3px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "09-classic": {
      bg: "#161F30",
      hover: "#1E293B",
      menuBg: "#131B2A",
      fg: "#E5E7EB",
      muted: "#94A3B8",
      border: "1px solid #2A374E",
      menuBorder: "1px solid #334155",
      accent: "#10B981",
      activeBg: "#1E293B",
      radius: "5px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "10-japanese-washi": {
      bg: "#FAF8F3",
      hover: "#EBE5D8",
      menuBg: "#FAF8F3",
      fg: "#1C1B19",
      muted: "#6B665D",
      border: "1px solid #C8C2B6",
      menuBorder: "1px solid #1C1B19",
      accent: "#B8332A",
      activeBg: "#EFEAE0",
      radius: "0px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "11-nasa-apollo-fido": {
      bg: "#0A100D",
      hover: "#14221B",
      menuBg: "#0A100D",
      fg: "#D2F5E3",
      muted: "#6FA38A",
      border: "1px solid #2B4A3B",
      menuBorder: "1px solid #D2F5E3",
      accent: "#E5B842",
      activeBg: "#14241C",
      radius: "0px",
      shadow: "none",
      mono: true,
      upper: true
    },
    "12-tufte-sparkline": {
      bg: "#FCFBF8",
      hover: "#F1EFE8",
      menuBg: "#FCFBF8",
      fg: "#111111",
      muted: "#555555",
      border: "1px solid #CCCCCC",
      menuBorder: "1px solid #111111",
      accent: "#9E1B1B",
      activeBg: "#F1EFE8",
      radius: "0px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "13-bauhaus-atelier": {
      bg: "#F7F5EE",
      hover: "#E6E1D5",
      menuBg: "#F7F5EE",
      fg: "#121212",
      muted: "#52504A",
      border: "2px solid #121212",
      menuBorder: "2px solid #121212",
      accent: "#C92A2A",
      activeBg: "#E6E1D5",
      radius: "0px",
      shadow: "none",
      mono: false,
      upper: true
    },
    "14-eink-carta": {
      bg: "#ECEAE2",
      hover: "#DFDCD2",
      menuBg: "#ECEAE2",
      fg: "#191918",
      muted: "#5C5A55",
      border: "1px solid #191918",
      menuBorder: "2px solid #191918",
      accent: "#191918",
      activeBg: "#DFDCD2",
      radius: "0px",
      shadow: "none",
      mono: true,
      upper: true
    },
    "15-scada-isometric": {
      bg: "#34383E",
      hover: "#3F444C",
      menuBg: "#2B2E33",
      fg: "#E6E8EB",
      muted: "#9BA1A8",
      border: "1px solid #4A4F57",
      menuBorder: "1px solid #5B616B",
      accent: "#4DA3FF",
      activeBg: "#222529",
      radius: "2px",
      shadow: "none",
      mono: true,
      upper: true
    },
    "16-french-atelier-zine": {
      bg: "#16241F",
      hover: "#1F312B",
      menuBg: "#111C18",
      fg: "#F4F0E8",
      muted: "#A6B5AA",
      border: "1px solid #9C8253",
      menuBorder: "1px solid #9C8253",
      accent: "#9C8253",
      activeBg: "#1C2E28",
      radius: "0px",
      shadow: "none",
      mono: false,
      upper: false
    },
    "17-amiga-workstation": {
      bg: "#CCCCCC",
      hover: "#DCDCDC",
      menuBg: "#CCCCCC",
      fg: "#111111",
      muted: "#444444",
      border: "1px solid #555555",
      menuBorder: "2px solid #222222",
      accent: "#007F66",
      activeBg: "#B6B6B6",
      radius: "0px",
      shadow: "inset 1px 1px 0 #FFFFFF, inset -1px -1px 0 #555555",
      mono: true,
      upper: false
    }
  };

  var currentScriptEl = document.currentScript;

  function detectCurrentThemeId() {
    if (currentScriptEl) {
      var attr = currentScriptEl.getAttribute("data-theme-id");
      if (attr && SKINS[attr]) return attr;
    }
    var tagged = document.querySelector("script[data-theme-id]");
    if (tagged) {
      var tAttr = tagged.getAttribute("data-theme-id");
      if (tAttr && SKINS[tAttr]) return tAttr;
    }
    var qsMatch = /[?&]theme=([a-z0-9-]+)/i.exec(window.location.search || "");
    if (qsMatch && SKINS[qsMatch[1].toLowerCase()]) {
      return qsMatch[1].toLowerCase();
    }
    var path = (window.location.pathname || "").toLowerCase();
    for (var i = 0; i < THEMES.length; i++) {
      if (path.indexOf(THEMES[i].id) !== -1) {
        return THEMES[i].id;
      }
    }
    return "02-linear-graphite";
  }

  function findTheme(id) {
    for (var i = 0; i < THEMES.length; i++) {
      if (THEMES[i].id === id) return THEMES[i];
    }
    return THEMES[1];
  }

  function isBodyLight() {
    try {
      var bg = window.getComputedStyle(document.body).backgroundColor || "";
      var m = bg.match(/(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/);
      if (!m) return false;
      var lum = (0.299 * Number(m[1]) + 0.587 * Number(m[2]) + 0.114 * Number(m[3])) / 255;
      return lum > 0.6;
    } catch (_e) {
      return false;
    }
  }

  function isInThemesSubdir() {
    var p = (window.location.pathname || "").replace(/\\/g, "/").toLowerCase();
    return p.indexOf("/themes/") !== -1;
  }

  function resolveGalleryUrl(folderName) {
    if (window.location.protocol === "file:") {
      return isInThemesSubdir()
        ? "../" + folderName + "/index.html"
        : "./" + folderName + "/index.html";
    }
    return "/" + folderName;
  }

  function persistAndNavigate(targetId) {
    try {
      window.localStorage.setItem("ag_ui_theme", targetId);
    } catch (_e) {}

    try {
      document.cookie =
        "ag_theme=" +
        encodeURIComponent(targetId) +
        "; path=/; max-age=31536000; SameSite=Lax";
    } catch (_e2) {}

    if (window.location.protocol === "file:") {
      var rel = isInThemesSubdir()
        ? "./" + targetId + ".html"
        : "./themes/" + targetId + ".html";
      window.location.href = rel;
      return;
    }

    var navigated = false;
    function goNow() {
      if (navigated) return;
      navigated = true;
      var p = window.location.pathname || "/";
      if (p.indexOf("/themes/") === 0) {
        window.location.href = "/themes/" + targetId + ".html";
      } else {
        window.location.href = "/";
      }
    }

    var timer = window.setTimeout(goNow, 650);
    try {
      window
        .fetch("/api/ui/theme", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ theme: targetId }),
          keepalive: true
        })
        .then(function () {
          window.clearTimeout(timer);
          goNow();
        })
        .catch(function () {
          window.clearTimeout(timer);
          goNow();
        });
    } catch (_err) {
      window.clearTimeout(timer);
      goNow();
    }
  }

  function injectStyles() {
    if (document.getElementById("agThemeSwitcherStyles")) return;
    var st = document.createElement("style");
    st.id = "agThemeSwitcherStyles";
    st.textContent = [
      ".ag-ts-host{display:inline-flex;align-items:center;position:relative;vertical-align:middle;flex-shrink:0;}",
      ".ag-ts-btn{appearance:none;display:inline-flex;align-items:center;gap:6px;height:26px;padding:0 9px;cursor:pointer;white-space:nowrap;font-size:11.5px;font-weight:600;line-height:1;letter-spacing:0.01em;text-decoration:none;user-select:none;}",
      ".ag-ts-swatch{display:inline-flex;width:11px;height:11px;border:1px solid rgba(128,128,128,0.45);overflow:hidden;flex:0 0 auto;}",
      ".ag-ts-swatch i{flex:1 1 50%;height:100%;display:block;}",
      ".ag-ts-caret{width:9px;height:9px;flex:0 0 auto;opacity:0.8;}",
      ".ag-ts-menu{position:fixed;z-index:2147483000;width:296px;max-height:min(78vh,540px);overflow-y:auto;padding:5px;display:none;flex-direction:column;gap:2px;font-size:12px;line-height:1.3;}",
      ".ag-ts-menu.is-open{display:flex;}",
      ".ag-ts-head{display:flex;align-items:center;justify-content:space-between;padding:4px 7px 6px;font-size:10px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;border-bottom:1px solid rgba(128,128,128,0.22);margin-bottom:2px;}",
      ".ag-ts-item{appearance:none;border:0;background:transparent;color:inherit;display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:6px 7px;text-align:left;cursor:pointer;font-family:inherit;font-size:12px;}",
      ".ag-ts-item-left{display:flex;align-items:center;gap:7px;min-width:0;overflow:hidden;}",
      ".ag-ts-num{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:10.5px;font-weight:700;font-variant-numeric:tabular-nums;opacity:0.75;flex:0 0 auto;}",
      ".ag-ts-lbl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500;}",
      ".ag-ts-item.is-active .ag-ts-lbl{font-weight:700;}",
      ".ag-ts-kbd{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:10px;opacity:0.65;flex:0 0 auto;}",
      ".ag-ts-foot{display:flex;flex-direction:column;gap:4px;margin-top:4px;padding-top:6px;border-top:1px solid rgba(128,128,128,0.22);}",
      ".ag-ts-autostart{appearance:none;border:0;background:transparent;color:inherit;display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;padding:6px 7px;text-align:left;cursor:pointer;font-family:inherit;font-size:11.5px;}",
      ".ag-ts-autostart[disabled]{opacity:0.5;cursor:not-allowed;}",
      ".ag-ts-as-text{display:flex;flex-direction:column;gap:1px;min-width:0;}",
      ".ag-ts-as-title{font-weight:600;line-height:1.25;}",
      ".ag-ts-as-sub{font-size:10px;opacity:0.68;line-height:1.2;}",
      ".ag-ts-switch{position:relative;width:30px;height:16px;border-radius:999px;background:rgba(128,128,128,0.35);flex:0 0 auto;transition:background 140ms ease;}",
      ".ag-ts-switch-thumb{position:absolute;top:2px;left:2px;width:12px;height:12px;border-radius:999px;background:#FFFFFF;box-shadow:0 1px 2px rgba(0,0,0,0.35);transition:transform 140ms ease;}",
      ".ag-ts-autostart[aria-checked='true'] .ag-ts-switch-thumb{transform:translateX(14px);}",
      ".ag-ts-link{flex:1 1 0;display:inline-flex;align-items:center;justify-content:center;height:25px;padding:0 6px;font-size:11px;font-weight:600;text-decoration:none;color:inherit;border:1px solid rgba(128,128,128,0.3);}"
    ].join("\n");
    document.head.appendChild(st);
  }

  function applySkinToElements(themeId, btn, menu) {
    var s = SKINS[themeId] || SKINS["02-linear-graphite"];
    var fontStack = s.mono
      ? 'ui-monospace, SFMono-Regular, "Cascadia Mono", Consolas, monospace'
      : '-apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif';

    var menuBg = s.menuBg;
    var menuFg = s.fg === "inherit" ? "#E5E5E7" : s.fg;
    var menuBorder = s.menuBorder;
    if (themeId === "07-macos-native" && isBodyLight()) {
      menuBg = "#FFFFFF";
      menuFg = "#1D1D1F";
      menuBorder = "1px solid #D1D1D6";
    }

    btn.style.background = s.bg;
    btn.style.color = s.fg;
    btn.style.border = s.border;
    btn.style.borderRadius = s.radius;
    btn.style.boxShadow = s.shadow;
    btn.style.fontFamily = fontStack;
    btn.style.textTransform = s.upper ? "uppercase" : "none";

    menu.style.background = menuBg;
    menu.style.color = menuFg;
    menu.style.border = menuBorder;
    menu.style.borderRadius = s.radius;
    menu.style.boxShadow = s.shadow;
    menu.style.fontFamily = fontStack;

    menu._skinConfig = {
      hover: themeId === "07-macos-native" && isBodyLight() ? "#F2F2F7" : s.hover,
      activeBg: themeId === "07-macos-native" && isBodyLight() ? "#E5F0FF" : s.activeBg,
      accent: s.accent,
      muted: s.muted,
      radius: s.radius
    };
  }

  function ensureAppHeadLinks() {
    if (window.location.protocol !== "http:" && window.location.protocol !== "https:") return;
    var head = document.head;
    if (!head) return;
    if (!head.querySelector('link[rel="manifest"]')) {
      var mf = document.createElement("link");
      mf.rel = "manifest";
      mf.href = "/manifest.json";
      head.appendChild(mf);
    }
    var iconEl = head.querySelector('link[rel="icon"]');
    if (!iconEl) {
      iconEl = document.createElement("link");
      iconEl.rel = "icon";
      iconEl.type = "image/svg+xml";
      iconEl.href = "/favicon.svg";
      head.appendChild(iconEl);
    }
  }

  function mount() {
    injectStyles();
    ensureAppHeadLinks();

    var currentId = detectCurrentThemeId();
    var currentTheme = findTheme(currentId);

    var host = document.createElement("div");
    host.className = "ag-ts-host";
    host.id = "agThemeSwitcherHost";

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ag-ts-btn";
    btn.id = "agThemeSwitcherBtn";
    btn.setAttribute("aria-haspopup", "listbox");
    btn.setAttribute("aria-expanded", "false");
    btn.title = "Arayüz görünümünü değiştir (Alt+1..9)";

    var sw = document.createElement("span");
    sw.className = "ag-ts-swatch";
    var sw1 = document.createElement("i");
    sw1.style.background = currentTheme.swatches[0];
    var sw2 = document.createElement("i");
    sw2.style.background = currentTheme.swatches[1];
    sw.appendChild(sw1);
    sw.appendChild(sw2);

    var txt = document.createElement("span");
    txt.textContent = "Görünüm: " + currentTheme.shortLabel;

    var caret = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    caret.setAttribute("viewBox", "0 0 10 10");
    caret.setAttribute("class", "ag-ts-caret");
    caret.setAttribute("aria-hidden", "true");
    var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "M2 3.5L5 6.8L8 3.5");
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "1.5");
    caret.appendChild(path);

    btn.appendChild(sw);
    btn.appendChild(txt);
    btn.appendChild(caret);
    host.appendChild(btn);

    var menu = document.createElement("div");
    menu.className = "ag-ts-menu";
    menu.id = "agThemeSwitcherMenu";
    menu.setAttribute("role", "listbox");

    var head = document.createElement("div");
    head.className = "ag-ts-head";
    var hLeft = document.createElement("span");
    hLeft.textContent = "Arayüz Görünümü (" + THEMES.length + " Tema)";
    var hRight = document.createElement("span");
    hRight.textContent = "Alt+1..9";
    head.appendChild(hLeft);
    head.appendChild(hRight);
    menu.appendChild(head);

    THEMES.forEach(function (t) {
      var item = document.createElement("button");
      item.type = "button";
      item.className = "ag-ts-item" + (t.id === currentId ? " is-active" : "");
      item.setAttribute("role", "option");
      item.setAttribute("aria-selected", t.id === currentId ? "true" : "false");

      var left = document.createElement("span");
      left.className = "ag-ts-item-left";

      var num = document.createElement("span");
      num.className = "ag-ts-num";
      num.textContent = t.num;

      var chip = document.createElement("span");
      chip.className = "ag-ts-swatch";
      var c1 = document.createElement("i");
      c1.style.background = t.swatches[0];
      var c2 = document.createElement("i");
      c2.style.background = t.swatches[1];
      chip.appendChild(c1);
      chip.appendChild(c2);

      var lbl = document.createElement("span");
      lbl.className = "ag-ts-lbl";
      lbl.textContent = t.label;

      left.appendChild(num);
      left.appendChild(chip);
      left.appendChild(lbl);

      var kbd = document.createElement("span");
      kbd.className = "ag-ts-kbd";
      kbd.textContent = t.id === currentId ? "AKTİF" : (t.key ? "Alt+" + t.key : "");

      item.appendChild(left);
      item.appendChild(kbd);

      item.addEventListener("mouseenter", function () {
        var cfg = menu._skinConfig;
        if (cfg && t.id !== currentId) {
          item.style.background = cfg.hover;
        }
      });
      item.addEventListener("mouseleave", function () {
        var cfg = menu._skinConfig;
        item.style.background = t.id === currentId && cfg ? cfg.activeBg : "transparent";
      });
      item.addEventListener("click", function () {
        closeMenu();
        if (t.id === currentId && window.location.search.indexOf("theme=") === -1) {
          return;
        }
        persistAndNavigate(t.id);
      });

      menu.appendChild(item);
    });

    // Autostart toggle footer (persisted in accounts.json, default ON)
    var foot = document.createElement("div");
    foot.className = "ag-ts-foot";

    var asBtn = document.createElement("button");
    asBtn.type = "button";
    asBtn.id = "agAutostartToggle";
    asBtn.className = "ag-ts-autostart";
    asBtn.setAttribute("role", "switch");
    asBtn.setAttribute("aria-checked", "true");

    var asText = document.createElement("span");
    asText.className = "ag-ts-as-text";
    var asTitle = document.createElement("span");
    asTitle.className = "ag-ts-as-title";
    asTitle.textContent = "Otomatik Başlat";
    var asSub = document.createElement("span");
    asSub.className = "ag-ts-as-sub";
    asSub.textContent = "Sistem açılışında açık";
    asText.appendChild(asTitle);
    asText.appendChild(asSub);

    var asSwitch = document.createElement("span");
    asSwitch.className = "ag-ts-switch";
    var asThumb = document.createElement("span");
    asThumb.className = "ag-ts-switch-thumb";
    asSwitch.appendChild(asThumb);

    asBtn.appendChild(asText);
    asBtn.appendChild(asSwitch);
    foot.appendChild(asBtn);
    menu.appendChild(foot);

    var autoStartState = true;
    var autoStartBusy = false;
    var isHttpMode =
      window.location.protocol === "http:" || window.location.protocol === "https:";

    function renderAutostartUi(errMsg) {
      asBtn.setAttribute("aria-checked", autoStartState ? "true" : "false");
      var cfg = menu._skinConfig || SKINS[currentId] || SKINS["02-linear-graphite"];
      asSwitch.style.background = autoStartState ? cfg.accent : "rgba(128,128,128,0.35)";
      if (!isHttpMode) {
        asBtn.disabled = true;
        asSub.textContent = "Yerel sunucu gerekir";
      } else if (errMsg) {
        asBtn.disabled = false;
        asSub.textContent = errMsg;
      } else if (autoStartBusy) {
        asBtn.disabled = true;
        asSub.textContent = "Kaydediliyor…";
      } else {
        asBtn.disabled = false;
        asSub.textContent = autoStartState
          ? "Sistem açılışında açık"
          : "Sistem açılışında kapalı";
      }
    }

    function fetchAutostartStatus() {
      if (!isHttpMode) {
        renderAutostartUi();
        return;
      }
      fetch("/api/settings/autostart", { cache: "no-store" })
        .then(function (r) {
          return r.ok ? r.json() : null;
        })
        .then(function (d) {
          if (d && typeof d.enabled === "boolean") {
            autoStartState = d.enabled;
            renderAutostartUi();
          }
        })
        .catch(function () {});
    }

    asBtn.addEventListener("mouseenter", function () {
      var cfg = menu._skinConfig;
      if (cfg && !asBtn.disabled) asBtn.style.background = cfg.hover;
    });
    asBtn.addEventListener("mouseleave", function () {
      asBtn.style.background = "transparent";
    });
    asBtn.addEventListener("click", function () {
      if (!isHttpMode || autoStartBusy) return;
      var next = !autoStartState;
      autoStartBusy = true;
      renderAutostartUi();
      fetch("/api/settings/autostart", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: next })
      })
        .then(function (r) {
          return r.json().then(function (d) {
            return { ok: r.ok, data: d };
          });
        })
        .then(function (res) {
          autoStartBusy = false;
          if (res.data && typeof res.data.enabled === "boolean") {
            autoStartState = res.data.enabled;
          } else if (res.ok) {
            autoStartState = next;
          }
          renderAutostartUi(res.ok ? "" : (res.data && res.data.error) || "Kaydedilemedi");
        })
        .catch(function () {
          autoStartBusy = false;
          renderAutostartUi("Bağlantı hatası");
        });
    });

    fetchAutostartStatus();

    // Mount in DOM preserving existing IDs
    var oldBack =
      document.getElementById("backToDrafts") ||
      document.querySelector('a[href="/drafts"], a[href="/drafts-v2"], header a[href="./index.html"], .top-bar a[href="./index.html"], .bezel-right a[href="./index.html"], .desk-right a[href="./index.html"]');

    if (oldBack && oldBack.parentNode) {
      oldBack.parentNode.insertBefore(host, oldBack);
      oldBack.style.display = "none";
    } else {
      var badges =
        document.querySelector(".header-badges") ||
        document.querySelector("header") ||
        document.body;
      if (badges.firstChild) {
        badges.insertBefore(host, badges.firstChild);
      } else {
        badges.appendChild(host);
      }
    }

    document.body.appendChild(menu);

    function syncMenuSkin() {
      applySkinToElements(currentId, btn, menu);
      var cfg = menu._skinConfig;
      head.style.color = cfg.muted;
      var items = menu.querySelectorAll(".ag-ts-item");
      for (var i = 0; i < items.length; i++) {
        var isCur = THEMES[i] && THEMES[i].id === currentId;
        items[i].style.borderRadius = cfg.radius;
        items[i].style.background = isCur ? cfg.activeBg : "transparent";
        items[i].style.borderLeft = isCur ? "2px solid " + cfg.accent : "2px solid transparent";
      }
      asBtn.style.borderRadius = cfg.radius;
      renderAutostartUi();
    }

    function positionMenu() {
      var rect = btn.getBoundingClientRect();
      var menuWidth = 296;
      var left = rect.left;
      if (left + menuWidth > window.innerWidth - 8) {
        left = Math.max(8, window.innerWidth - menuWidth - 8);
      }
      var top = rect.bottom + 5;
      menu.style.left = Math.round(left) + "px";
      menu.style.top = Math.round(top) + "px";
    }

    var isOpen = false;
    function openMenu() {
      syncMenuSkin();
      fetchAutostartStatus();
      menu.classList.add("is-open");
      btn.setAttribute("aria-expanded", "true");
      isOpen = true;
      positionMenu();
    }

    function closeMenu() {
      if (!isOpen) return;
      menu.classList.remove("is-open");
      btn.setAttribute("aria-expanded", "false");
      isOpen = false;
    }

    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      if (isOpen) {
        closeMenu();
      } else {
        openMenu();
      }
    });

    btn.addEventListener("mouseenter", function () {
      var s = SKINS[currentId] || SKINS["02-linear-graphite"];
      btn.style.background = s.hover;
    });

    btn.addEventListener("mouseleave", function () {
      var s = SKINS[currentId] || SKINS["02-linear-graphite"];
      btn.style.background = s.bg;
    });

    menu.addEventListener("click", function (e) {
      e.stopPropagation();
    });

    document.addEventListener("click", function () {
      closeMenu();
    });

    window.addEventListener("resize", function () {
      if (isOpen) positionMenu();
    });

    window.addEventListener(
      "scroll",
      function () {
        if (isOpen) positionMenu();
      },
      true
    );

    window.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && isOpen) {
        e.preventDefault();
        closeMenu();
        return;
      }
      if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
        var digit = null;
        if (e.code && /^Digit[1-9]$/.test(e.code)) {
          digit = parseInt(e.code.slice(5), 10);
        } else if (e.key && /^[1-9]$/.test(e.key)) {
          digit = parseInt(e.key, 10);
        }
        if (digit && THEMES[digit - 1]) {
          e.preventDefault();
          persistAndNavigate(THEMES[digit - 1].id);
        }
      }
    });

    syncMenuSkin();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
