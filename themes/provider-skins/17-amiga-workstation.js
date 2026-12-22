(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  // The shared renderer replaces the page on updates. Keep each window's
  // scroll position and shade latch independent of the other windows.
  const offsets = new Map();
  const shaded = new Set();
  let lastView;

  function tile(id, title, content, h) {
    const action = h.t("Daralt veya genişlet", "Shade or restore");
    return `<div class="tm-nx-window nx-window" data-nx-window="${id}">
      <div class="nx-win-inner">
        <div class="nx-titlebar">
          <button type="button" class="nx-tb-btn" aria-controls="tm-nx-${id}"
            aria-expanded="true" aria-label="${action} · ${title}" title="${action}"></button>
          <div class="nx-tb-label">[ ${title} ]</div>
        </div>
        <div class="tm-nx-body" id="tm-nx-${id}">${content}</div>
        <div class="nx-resizebar" aria-hidden="true"></div>
      </div>
    </div>`;
  }

  function setShade(win, button, closed) {
    win.classList.toggle("tm-nx-shaded", closed);
    button.setAttribute("aria-expanded", String(!closed));
  }

  window.TMProviderSkins.register("17", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map(key => `<button type="button" class="tm-tab" draggable="true"
        data-drag="tab" data-tab="${h.esc(key)}" ${active === key ? 'aria-current="page"' : ""}>
        <span class="tm-tab-label">${h.esc(h.label(key))}</span>${h.live(counts[key])}
      </button>`).join("");
    },

    overviewLayout({ counts, activeRows, hasCross }, h) {
      const gauges = tile("telemetry", h.t("Sağlayıcı Telemetrisi", "Provider Telemetry"),
        h.overviewProvidersSection(counts), h);
      const processes = tile("activity", h.t("Aktif Süreçler ve Cross Veri Yolu", "Active Processes &amp; Cross Bus"),
        `<div class="tm-nx-well">${h.overviewActiveSection(activeRows)}${hasCross ? h.overviewCrossSection() : ""}</div>`, h);
      const log = tile("recent", h.t("Son Etkinlik Günlüğü", "Recent Activity Log"),
        `<div class="tm-nx-well">${h.overviewRecentSection()}</div>`, h);
      return `${gauges}<div class="tm-nx-split">${processes}${log}</div>`;
    },

    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return (kpis ? `<div class="tm-nx-kpi-bar">${tile("summary", h.t("Telemetri Özeti", "Telemetry Summary"), kpis, h)}</div>` : "") +
        tile("accounts", h.t("Codex Hesap Yöneticisi", "Codex Account Manager"),
          h.codexAccountsSection(), h) +
        tile("processes", h.t("Codex Süreç Tablosu", "Codex Process Table"),
          h.codexSessionsSection(), h);
    },

    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return (kpis ? `<div class="tm-nx-kpi-bar">${tile("summary", h.t("Telemetri Özeti", "Telemetry Summary"), kpis, h)}</div>` : "") +
        tile("accounts", h.t("Claude Hesap Yöneticisi", "Claude Account Manager"),
          h.claudeAccountsSection(), h) +
        tile("processes", h.t("Claude Süreç Tablosu", "Claude Process Table"),
          h.claudeSessionsSection(), h);
    },

    renderMeter(value, opts, h) {
      const pct = h.clamp(value);
      const lit = Math.round(pct / 5);
      const span = opts.span ? ` data-tm-span="${h.esc(opts.span)}"` : "";
      const cells = Array.from({ length: 20 }, (_, i) => i < lit ? '<i class="on"></i>' : "<i></i>");
      return `<span class="tm-meter tm-nx-led" data-tm-part="meter" aria-hidden="true"
        data-tm-kind="${h.esc(opts.kind)}" data-tm-level="${h.esc(opts.level)}"${span}
        data-tm-pct="${Math.round(pct)}">${cells.join("")}</span>`;
    },

    renderStatus(session, running, h) {
      const text = running ? h.t("ÇALIŞIYOR", "RUNNING") : h.t("BOŞTA", "IDLE");
      return `<span class="tm-status tm-inline" data-tm-part="status"
        data-tm-state="${running ? "running" : "idle"}">${h.dot}${text}</span>`;
    },

    onRender({ active, workspace }) {
      if (lastView !== active) {
        offsets.clear();
        shaded.clear();
        lastView = active;
      }
      for (const win of workspace.querySelectorAll("[data-nx-window]")) {
        const key = win.dataset.nxWindow;
        const button = win.querySelector(".nx-tb-btn");
        const well = win.querySelector(".tm-nx-well, .tm-accounts, [data-sessions], [data-tm-region='overview-providers']");
        setShade(win, button, shaded.has(key));
        const restore = () => {
          if (well && offsets.has(key)) well.scrollTop = offsets.get(key);
        };
        if (!shaded.has(key)) restore();
        well?.addEventListener("scroll", () => {
          if (!shaded.has(key)) offsets.set(key, well.scrollTop);
        }, { passive: true });
        button.addEventListener("click", () => {
          if (!shaded.delete(key)) shaded.add(key);
          setShade(win, button, shaded.has(key));
          if (!shaded.has(key)) restore();
        });
      }
    }
  });
})();
