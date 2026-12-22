(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const tabShapes = { overview: "bars", antigravity: "circle", codex: "square", claude: "triangle" };
  const shapes = {
    bars: '<path d="M0 1h14v3H0zm0 5h10v3H0zm0 5h6v3H0z"/>',
    circle: '<circle cx="7" cy="7" r="6.5"/>',
    square: '<rect x="1" y="1" width="12" height="12"/>',
    triangle: '<path d="M7 0 14 13H0Z"/>'
  };
  function glyph(key) {
    return `<svg class="tm-bauhaus-glyph" width="14" height="14" viewBox="0 0 14 14"
      aria-hidden="true" fill="currentColor">${shapes[key]}</svg>`;
  }

  function band(number, label, body) {
    return `<div class="tm-bauhaus-band">
      <div class="tm-bauhaus-spine" aria-hidden="true">
        <span>${number}</span><b>${label}</b>
      </div>
      ${body}
    </div>`;
  }

  window.TMProviderSkins.register("13", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map(key => `<button type="button" class="tm-tab" draggable="true"
        data-drag="tab" data-tab="${h.esc(key)}"${active === key ? ' aria-current="page"' : ""}>
        ${glyph(tabShapes[key])}<span class="tm-tab-label">${h.esc(h.label(key))}</span>${h.live(counts[key])}
      </button>`).join("");
    },

    overviewLayout({ counts, activeRows, hasCross }, h) {
      return [
        band("01", h.t("SAĞLAYICI", "PROVIDERS"), h.overviewProvidersSection(counts)),
        band("02", h.t("AKTİF", "ACTIVE"), h.overviewActiveSection(activeRows)),
        hasCross ? band("03", "CROSS", h.overviewCrossSection()) : "",
        band("04", h.t("AKIŞ", "FEED"), h.overviewRecentSection())
      ].join("");
    },

    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      if (kpis) {
        return band("01", h.t("ÖZET", "SUMMARY"), kpis) +
          band("02", h.t("KOTA", "QUOTA"), h.codexAccountsSection()) +
          band("03", h.t("OTURUMLAR", "SESSIONS"), h.codexSessionsSection());
      }
      return band("01", h.t("KOTA", "QUOTA"), h.codexAccountsSection()) +
        band("02", h.t("TELEMETRİ", "TELEMETRY"), h.codexSessionsSection());
    },

    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      if (kpis) {
        return band("01", h.t("ÖZET", "SUMMARY"), kpis) +
          band("02", h.t("KOTALAR", "QUOTAS"), h.claudeAccountsSection()) +
          band("03", h.t("OTURUMLAR", "SESSIONS"), h.claudeSessionsSection());
      }
      return band("01", h.t("KOTA", "QUOTA"), h.claudeAccountsSection()) +
        band("02", h.t("TELEMETRİ", "TELEMETRY"), h.claudeSessionsSection());
    },

    renderMeter(value, opts, h) {
      // Exact 5-segment Bauhaus tick bar matching themes/13-bauhaus-atelier.html (.geo-bar-frame)
      // Keep the shared fill span so the countdown can update it on expiry.
      const p = h.clamp(value);
      const span = opts.span ? ` data-tm-span="${h.esc(opts.span)}"` : "";
      const ticks = '<i class="geo-tick" style="left:20%"></i><i class="geo-tick" style="left:40%"></i><i class="geo-tick" style="left:60%"></i><i class="geo-tick" style="left:80%"></i>';
      return `<span class="tm-meter geo-bar-frame" data-tm-part="meter" data-tm-kind="${h.esc(opts.kind)}"
        data-tm-level="${h.esc(opts.level)}"${span} data-tm-pct="${Math.round(p)}" aria-hidden="true">
        <span class="geo-bar-fill" style="width:${p}%"></span>${ticks}</span>`;
    },

    renderStatus(session, isRunning, h) {
      return `<span class="tm-status tm-inline" data-tm-part="status"
        data-tm-state="${isRunning ? "running" : "idle"}">
        ${glyph(isRunning ? "circle" : "square")}${isRunning ? h.t("ÇALIŞIYOR", "RUNNING") : h.t("BOŞTA", "IDLE")}
      </span>`;
    },

    onRender({ workspace, active }) {
      if (active === "overview") {
        for (const mark of workspace.querySelectorAll('[data-tm-part="provider-abbr"]')) {
          if (!mark.querySelector("svg")) mark.insertAdjacentHTML("afterbegin", glyph("circle"));
        }
      } else if (active === "codex" || active === "claude") {
        // Search replaces the table contents inside this persistent panel.
        workspace.querySelector("[data-sessions]")?.classList.add("bauhaus-table");
      }
    }
  });
})();
