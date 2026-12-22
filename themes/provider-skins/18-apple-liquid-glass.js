(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const sidebarIcon = `<svg width="15" height="15" viewBox="0 0 20 20" fill="none"
    stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true">
    <rect x="1.75" y="3" width="16.5" height="14" rx="3"/>
    <path d="M8 3v14M4.5 7h1M4.5 10h1"/></svg>`;

  window.TMProviderSkins.register("18", {
    tabBar({ visibleTabs, active, counts }, h) {
      const tabs = visibleTabs.map(key => `
        <button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab"
          ${key === active ? 'aria-current="page"' : ""}>
          ${key === "overview" ? sidebarIcon : ""}
          <span class="tm-tab-label">${h.esc(h.label(key))}</span>${h.live(counts[key])}
        </button>`);
      return `<div class="tm-tahoe-segments">${tabs.join("")}</div>`;
    },

    overviewLayout({ counts, activeRows, hasCross }, h) {
      return `<div class="tm-tahoe-overview">
        <aside class="tm-tahoe-sidebar">
          ${h.overviewProvidersSection(counts)}
          ${h.overviewRecentSection()}
        </aside>
        <div class="tm-tahoe-content">
          ${h.overviewActiveSection(activeRows)}
          ${hasCross ? h.overviewCrossSection() : ""}
        </div>
      </div>`;
    },

    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return `<div class="tm-tahoe-codex${kpis ? " tm-has-kpis" : ""}">
        ${kpis}
        ${h.codexAccountsSection()}
        ${h.codexSessionsSection()}
      </div>`;
    },

    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return `<div class="tm-tahoe-codex${kpis ? " tm-has-kpis" : ""}">
        ${kpis}
        ${h.claudeAccountsSection()}
        ${h.claudeSessionsSection()}
      </div>`;
    },

    renderStatus(session, isRunning, h) {
      const label = isRunning ? h.t("Çalışıyor", "Running") : h.t("Boşta", "Idle");
      return `<span class="tm-inline tm-status" data-tm-part="status"
        data-tm-state="${isRunning ? "running" : "idle"}">${h.dot}${label}</span>`;
    }
  });
})();
