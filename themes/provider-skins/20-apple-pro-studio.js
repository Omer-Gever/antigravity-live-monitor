(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  // Live snapshots replace the workspace. Preserve each instrument's own scroll offset.
  const offsets = new Map();
  const panes = [".tm-pro-traces", ".tm-pro-inspector", ".tm-accounts", "[data-sessions]"];

  window.TMProviderSkins.register("20", {
    tabBar({ visibleTabs, active, counts }, h) {
      const tabs = visibleTabs.map(key => `
        <button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab"
          ${key === active ? 'aria-current="page"' : ""}>
          <span class="tm-tab-label">${h.esc(h.label(key))}</span>${key === "overview" ? "" : h.live(counts[key])}
        </button>`);
      return `<div class="tm-pro-seg">${tabs.join("")}</div>
        <div class="tm-pro-readout" data-param="kpi_active_sessions">
          ${h.dot}<span>${h.t("Çalışan", "Running")}</span><strong>${h.fmt(counts.overview)}</strong>
        </div>`;
    },

    overviewLayout({ counts, activeRows, hasCross }, h) {
      return `${h.overviewProvidersSection(counts)}
        <div class="tm-pro-split">
          <div class="tm-pro-traces">
            ${h.overviewActiveSection(activeRows)}
            ${hasCross ? h.overviewCrossSection() : ""}
          </div>
          <aside class="tm-pro-inspector">${h.overviewRecentSection()}</aside>
        </div>`;
    },

    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return `${kpis}<div class="tm-pro-rack-wrap tm-pro-rack-solo">${h.codexAccountsSection()}</div>${h.codexSessionsSection()}`;
    },

    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return `${kpis}<div class="tm-pro-rack-wrap tm-pro-rack-cal">${h.claudeAccountsSection()}<div class="tm-pro-cal-bay" data-tm-cal-slot></div></div>${h.claudeSessionsSection()}`;
    },

    renderMeter(value, { kind, level, span }, h) {
      const pct = h.clamp(value);
      const lit = Math.round(16 * pct / 100);
      const windowAttr = span ? ` data-tm-span="${h.esc(span)}"` : "";
      return `<span class="tm-meter tm-pro-led" data-tm-part="meter" data-tm-kind="${h.esc(kind)}"
        data-tm-level="${h.esc(level)}"${windowAttr} data-tm-pct="${Math.round(pct)}" aria-hidden="true">
        ${'<i class="lit"></i>'.repeat(lit)}${"<i></i>".repeat(16 - lit)}</span>`;
    },

    renderStatus(session, isRunning, h) {
      const label = isRunning ? h.t("Çalışıyor", "Running") : h.t("Boşta", "Idle");
      return `<span class="tm-inline tm-status" data-tm-part="status"
        data-tm-state="${isRunning ? "running" : "idle"}">${h.dot}${label}</span>`;
    },

    onRender({ workspace }) {
      // Match Antigravity 20-apple-pro-studio.html: dock Calibration & OLS bay to the right of the channel rack (338px).
      const calSlot = workspace.querySelector("[data-tm-cal-slot]");
      const calBar = workspace.querySelector('[data-tm-region="claude-ols"]');
      if (calSlot && calBar && calBar.parentElement !== calSlot) {
        calSlot.replaceChildren(calBar);
      } else if (calSlot && !calBar) {
        calSlot.remove();
        workspace.querySelector(".tm-pro-rack-wrap")?.classList.remove("tm-pro-rack-cal");
      }

      for (const selector of panes) {
        const pane = workspace.querySelector(selector);
        if (!pane) continue;
        pane.scrollTop = offsets.get(selector) || 0;
        pane.addEventListener("scroll", () => offsets.set(selector, pane.scrollTop), { passive: true });
      }

      // The search handler replaces only the table, without calling onRender again.
      const panel = workspace.querySelector("[data-sessions]");
      if (!panel) return;
      const styleTrace = () => panel.querySelector(".tm-sessions")?.classList.add("trace-table");
      styleTrace();
      workspace.querySelector(".tm-search")?.addEventListener("input", () => {
        panel.scrollTop = 0;
        offsets.delete("[data-sessions]");
        queueMicrotask(styleTrace);
      });
    }
  });
})();
