/* Token Monitor · 03 / Bloomberg Telemetry Terminal */
(() => {
  "use strict";

  // Keep key legends attached to their providers across drag reorders and hidden tabs.
  const keys = { overview: "F1", antigravity: "F2", codex: "F3", claude: "F4" };

  function tabBar({ visibleTabs, active, counts, lang }, h) {
    return visibleTabs.map(key => {
      const count = counts[key] || 0;
      const current = key === active ? ' aria-current="page"' : "";
      const running = count ? `<span class="term-count" aria-label="${h.fmt(count)} ${h.t("çalışan", "running")}">${h.fmt(count)}</span>` : "";
      return `<button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab"${current}>
        <span class="term-key" aria-hidden="true">[${keys[key]}]</span>
        <span class="tm-tab-label" lang="${h.esc(lang)}">${h.esc(h.label(key))}</span>
        <span class="term-led" data-lit="${count > 0}" aria-hidden="true"></span>${running}
      </button>`;
    }).join("");
  }

  function renderMeter(value, { kind, level, span }, h) {
    const pct = h.clamp(value);
    // The context column gets a shorter scale to leave room for both brackets.
    const size = kind === "context" ? 8 : 12;
    const filled = Math.round(size * pct / 100);
    const windowAttr = span ? ` data-tm-span="${h.esc(span)}"` : "";
    return `<span class="tm-meter term-ascii" data-tm-part="meter" data-tm-kind="${h.esc(kind)}" data-tm-level="${h.esc(level)}"${windowAttr} data-tm-pct="${Math.round(pct)}" style="--tm-pct:${pct}%" aria-hidden="true">[<span class="term-ascii-on">${"█".repeat(filled)}</span><span class="term-ascii-off">${"-".repeat(size - filled)}</span>]</span>`;
  }

  function renderStatus(session, running, h) {
    return `<span class="tm-status" data-tm-part="status" data-tm-state="${running ? "running" : "idle"}">
      <span class="term-led" data-lit="${running}" aria-hidden="true"></span>${running ? h.t("ÇALIŞIYOR", "RUN") : h.t("BOŞTA", "IDLE")}</span>`;
  }

  function overviewLayout({ counts, activeRows, hasCross }, h) {
    return `${h.overviewProvidersSection(counts)}
      <div class="term-split">
        <div class="term-desk">
          ${h.overviewActiveSection(activeRows)}
          ${hasCross ? h.overviewCrossSection() : ""}
        </div>
        ${h.overviewRecentSection()}
      </div>`;
  }

  function onRender({ active, workspace }) {
    if (active !== "codex" && active !== "claude") return;
    const input = workspace.querySelector('input.tm-search[type="search"]');
    if (!input || input.previousElementSibling?.classList.contains("term-prompt")) return;

    // Insert a sibling so neither the live search field nor its selection is moved.
    const label = document.createElement("label");
    input.id ||= "tm03Search";
    label.htmlFor = input.id;
    label.className = "term-prompt";
    label.textContent = input.closest("[lang]")?.lang === "tr" ? "ARA >" : "SEARCH >";
    input.before(label);
  }

  window.TMProviderSkins.register("03", {
    tabBar, renderMeter, renderStatus, overviewLayout, onRender
  });
})();
