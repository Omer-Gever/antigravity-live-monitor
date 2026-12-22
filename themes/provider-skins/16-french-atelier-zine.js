(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const roman = ["I", "II", "III", "IV"];

  function folio(cabinet, ledger) {
    return `<div class="tm-conservatory"><div class="tm-folio-inner">${cabinet}</div></div>
      <div class="tm-horizon" aria-hidden="true"></div>
      <div class="tm-linen"><div class="tm-folio-inner tm-linen-inner">${ledger}</div></div>`;
  }

  window.TMProviderSkins.register("16", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map((key, i) => `
        <button type="button" class="tm-tab" draggable="true" data-drag="tab" data-tab="${key}"
          ${key === active ? 'aria-current="page"' : ""}>
          <em class="tm-roman">${roman[i]}.</em>
          <span class="tm-tab-label">${h.label(key)}</span>${h.live(counts[key])}
        </button>`).join("");
    },
    overviewLayout(data, h) {
      const plates = h.overviewActiveSection(data.activeRows)
        + (data.hasCross ? h.overviewCrossSection() : "")
        + h.overviewRecentSection();
      return folio(h.overviewProvidersSection(data.counts), plates);
    },
    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return folio(kpis + h.codexAccountsSection(), h.codexSessionsSection());
    },
    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return folio(kpis + h.claudeAccountsSection(), h.claudeSessionsSection());
    },
    renderMeter(value, opts, h) {
      return h.defaultMeter(value, opts).replace('class="tm-meter"', 'class="tm-meter tm-atelier-burette"');
    },
    renderStatus(session, isRunning, h) {
      const text = isRunning ? h.t("Çalışıyor", "Running") : h.t("Boşta", "Idle");
      return `<span class="tm-status" data-tm-part="status" data-tm-state="${isRunning ? "running" : "idle"}">${text}</span>`;
    },
    renderAccountCard(account, index, count, meta, h) {
      const lot = String(index + 1).padStart(2, "0");
      return h.defaultAccountCard(account, index, count, meta?.provider).replace(
        'data-tm-part="account-card"', `data-tm-part="account-card" data-lot="LOT ${lot}"`);
    },
    onRender({ workspace }) {
      // Number the displayed provider lots in reading order, including after reordering.
      workspace.querySelectorAll('[data-tm-part="provider-card"]').forEach((card, i) => {
        card.dataset.lot = "LOT " + (roman[i] || (i + 1));
      });
      const plates = {
        "overview-active": "I", "overview-cross": "II", "overview-recent": "III",
        "codex-sessions": "II", "claude-sessions": "II"
      };
      workspace.querySelectorAll(".tm-linen .tm-section-head").forEach(head => {
        const key = head.parentElement?.dataset?.tmRegion;
        if (plates[key]) head.dataset.plate = "Planche " + plates[key];
      });
      // Match Antigravity 16-french-atelier-zine: place calibration apothecary above the bottle-label deck.
      const accSection = workspace.querySelector('[data-tm-region="claude-accounts"]');
      const calBar = accSection?.querySelector('[data-tm-region="claude-ols"]');
      const accGrid = accSection?.querySelector('[data-tm-part="accounts-grid"]');
      if (accSection && calBar && accGrid && calBar.compareDocumentPosition(accGrid) & Node.DOCUMENT_POSITION_PRECEDING) {
        accSection.insertBefore(calBar, accGrid);
      }
      // Number KPI specimen cells with Roman prefixes (I.–IV.) like Antigravity's .specimen-strip.
      workspace.querySelectorAll('[data-tm-part="kpi-card"] .tm-kpi-label').forEach((lbl, i) => {
        lbl.dataset.roman = (roman[i] || (i + 1)) + ".";
      });
      workspace.querySelector("[data-sessions]")?.classList.add("folio-table");
    }
  });
})();
