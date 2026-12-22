(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  window.TMProviderSkins.register("14", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map((key, i) => `<button type="button" class="tm-tab" draggable="true"
        data-drag="tab" data-tab="${h.esc(key)}"${active === key ? ' aria-current="page"' : ""}>
        <span class="tm-eink-chapter" aria-hidden="true">${String(i + 1).padStart(2, "0")}</span>
        <span class="tm-tab-label">${h.esc(h.label(key))}</span>${h.live(counts[key])}
      </button>`).join("");
    },

    overviewLayout({ counts, activeRows, hasCross }, h) {
      return `${h.overviewProvidersSection(counts)}
        <div class="tm-eink-spread">
          <div class="tm-eink-leaf">
            ${h.overviewActiveSection(activeRows)}
            ${hasCross ? h.overviewCrossSection() : ""}
          </div>
          ${h.overviewRecentSection()}
        </div>`;
    },

    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return `${kpis}${h.codexAccountsSection()}
        <div class="tm-eink-sheet" data-search-label="${h.t("ARA", "SEARCH")}">
          ${h.codexSessionsSection()}
        </div>`;
    },

    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return `${kpis}${h.claudeAccountsSection()}
        <div class="tm-eink-sheet" data-search-label="${h.t("ARA", "SEARCH")}">
          ${h.claudeSessionsSection()}
        </div>`;
    },

    renderMeter(value, opts, h) {
      const p = h.clamp(value);
      const filled = Math.round(p / 10);
      const span = opts.span ? ` data-tm-span="${h.esc(opts.span)}"` : "";
      return `<span class="tm-meter tm-eink-bat" aria-hidden="true" data-tm-part="meter"
        data-tm-kind="${h.esc(opts.kind)}" data-tm-level="${h.esc(opts.level)}"
        data-tm-pct="${Math.round(p)}"${span}>
        ${'<i class="tm-eink-filled"></i>'.repeat(filled)}${"<i></i>".repeat(10 - filled)}
      </span>`;
    },

    renderStatus(session, isRunning, h) {
      return `<span class="tm-status" data-tm-part="status"
        data-tm-state="${isRunning ? "running" : "idle"}">${isRunning ? h.t("[ÇALIŞIYOR]", "[RUN]") : h.t("[BOŞTA]", "[IDLE]")}</span>`;
    },

    onRender({ workspace, active }) {
      if (active !== "codex" && active !== "claude") return;
      const sheet = workspace.querySelector(".tm-eink-sheet");
      if (!sheet) return;
      sheet.querySelector("[data-sessions]")?.classList.add("eink-ledger");
      const input = sheet.querySelector(".tm-search");
      if (input && !input.id) {
        const label = document.createElement("label");
        label.className = "tm-eink-search";
        label.textContent = sheet.dataset.searchLabel;
        label.htmlFor = input.id = "tmEinkSearch";
        input.before(label);
      }
    }
  });
})();
