(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const bus = { overview: "01", antigravity: "02", codex: "03", claude: "04" };
  const channel = n => "CH-" + String(n).padStart(2, "0");
  const corners = ["tl", "tr", "bl", "br"].map(c =>
    `<span class="xhair ${c}" aria-hidden="true">+</span>`).join("");
  const frame = body => `<div class="fido-frame tm-bay">${corners}${body}</div>`;

  // Keep the renderer's controls, counters and tooltip attributes around each bay title.
  function bay(section, code, title) {
    return frame(section.replace(/(<h2\b[^>]*>)[^<]*/, (_, start) =>
      `${start}<span class="bay-code">${code}</span> ${title} `));
  }

  // The two quota traces face each other across a shared scale. Context uses the upper one.
  function scale(lower) {
    let marks = "";
    for (let i = 0; i <= 100; i += 5) {
      const major = i % 25 === 0, length = major ? 6 : 3;
      marks += `<line x1="${i}%" x2="${i}%" y1="${lower ? 7 : 10}" y2="${lower ? 7 - length : 10 + length}"
        stroke="var(${major ? "--frame-bright" : "--frame-dim"})"/>`;
      if (!lower && major) {
        const x = i === 0 ? "1" : i === 100 ? "99%" : `${i}%`;
        const anchor = i === 0 ? "start" : i === 100 ? "end" : "middle";
        marks += `<text x="${x}" y="26" text-anchor="${anchor}">${i}</text>`;
      }
    }
    return marks;
  }
  const upperScale = scale(false), lowerScale = scale(true);

  window.TMProviderSkins.register("11", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map(key => `<button type="button" class="tm-tab" data-tab="${key}"
        draggable="true" data-drag="tab" ${active === key ? 'aria-current="page"' : ""}>
        <span class="tm-bus">BUS-${bus[key]}</span><span class="tm-tab-label">${h.label(key)}</span>${h.live(counts[key])}
      </button>`).join("");
    },

    overviewLayout({ counts, activeRows, hasCross }, h) {
      const registers = frame(`<div class="tm-section-head" data-tm-part="section-head">
        <h2 data-param="provider_overview"><span class="bay-code">DSKY</span>
        ${h.t("Sağlayıcı yazmaçları", "Provider registers")}</h2></div>${h.overviewProvidersSection(counts)}`);
      const monitor = bay(h.overviewActiveSection(activeRows), "RT", h.t("Canlı telemetri", "Live telemetry"));
      const cross = hasCross ? bay(h.overviewCrossSection(), "LINK", h.t("Yörünge bağlantısı", "Trajectory link")) : "";
      return `<div class="deck-telemetry-grid tm-deck">${registers}${monitor}</div>
        ${cross}${bay(h.overviewRecentSection(), "LOG", h.t("Görev günlüğü", "Mission log"))}`;
    },

    codexLayout({ accounts }, h) {
      const range = (accounts.length > 1 ? "CH-01.." : "") + channel(accounts.length);
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return (kpis ? bay(kpis, "SUM", h.t("Telemetri özeti", "Telemetry summary")) : "") +
        bay(h.codexAccountsSection(), range + " //", h.t("Codex kanalları", "Codex channels")) +
        bay(h.codexSessionsSection(), "CDX", h.t("Vektör telemetri günlüğü", "Vector telemetry log"));
    },

    claudeLayout({ accounts }, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const range = (accounts.length > 1 ? "CH-01.." : "") + channel(accounts.length);
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return (kpis ? bay(kpis, "SUM", h.t("Telemetri özeti", "Telemetry summary")) : "") +
        bay(h.claudeAccountsSection(), range + " //", h.t("Claude kanalları", "Claude channels")) +
        bay(h.claudeSessionsSection(), "CLD", h.t("Vektör telemetri günlüğü", "Vector telemetry log"));
    },

    renderMeter(value, opts, h) {
      const lower = opts.span === "7d", p = h.clamp(value), y = lower ? 12 : 5;
      const trace = h.num(value) == null ? "" : `
        <line x1="0" x2="${p}%" y1="${y}" y2="${y}" stroke="currentColor" stroke-width="3"/>
        <svg x="${p}%" y="${y}" width="1" height="1" overflow="visible">
          <path d="M0 -4L4 0 0 4 -4 0Z" fill="currentColor"/></svg>`;
      return `<span class="tm-meter tm-reticle" data-tm-part="meter" data-tm-pct="${p}"
        data-tm-kind="${h.esc(opts.kind)}" data-tm-level="${h.esc(opts.level)}"
        ${opts.span ? `data-tm-span="${h.esc(opts.span)}"` : ""} aria-hidden="true">
        <svg width="100%" height="${lower ? 18 : 29}">
          <line x1="0" x2="100%" y1="${y}" y2="${y}" stroke="var(--reticle)" stroke-width="4"/>
          ${lower ? lowerScale : upperScale}<g class="tm-trace">${trace}</g>
        </svg></span>`;
    },

    renderStatus(session, isRunning, h) {
      return `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="${isRunning ? "running" : "idle"}">
        ${h.dot}${isRunning ? h.t("ÇALIŞIYOR", "RUNNING") : h.t("BOŞTA", "IDLE")}</span>`;
    },

    renderAccountCard(a, index, count, meta, h) {
      const { selected, saving, editorAction, provider = "codex" } = meta;
      const claude = provider === "claude";
      const disabled = saving ? "disabled" : "";
      const latch = selected ? `<span class="tm-live tm-acc-active-pill" data-tm-part="active-seal">[${h.t("KİLİTLİ", "LATCHED")}]</span>` :
        `<button class="tm-btn tm-btn-xs" data-action="switch" ${disabled}>[${h.t("KİLİTLE", "LATCH")}]</button>`;
      const planRow = claude
        ? (typeof h.claudePlanRow === "function" ? h.claudePlanRow(a, meta) : h.plan(a))
        : (typeof h.codexPlanRow === "function" ? h.codexPlanRow(a) : h.plan(a));
      return `<div class="tm-card channel-module${selected ? " latched tm-selected" : ""}"
        data-account="${h.esc(a.id)}" data-tm-part="account-card" data-tm-index="${index + 1}" data-tm-selected="${selected}"${
          claude ? ` data-tm-provider="claude" data-tm-below-threshold="${!!a.belowThreshold}"` : ""}>
        <div class="tm-acc-head ch-top" data-tm-part="account-head">
          <div class="tm-acc-title-wrap">
            <button class="tm-grip" draggable="true" data-drag="account" aria-label="${h.t("Hesabı sırala", "Reorder account")}" ${disabled}>
              ${h.icon("grip")}<span class="tm-acc-idx" data-tm-part="account-index">${channel(index + 1)}</span></button>
            <button class="tm-name tm-cut" data-action="update" title="${h.t("Yeniden adlandır", "Rename")}" ${disabled}>${h.esc(a.name)}</button>
          </div>
          <div class="tm-acc-actions" data-tm-part="account-actions">
            <button class="tm-btn tm-btn-xs" data-action="update" title="${h.t("Yeniden adlandır", "Rename")}" ${disabled}>${h.t("AD", "REN")}</button>
            ${latch}
            ${count > 1 ? `<button class="tm-icon tm-btn-del" data-action="delete" aria-label="${h.t("Hesabı sil", "Delete account")}" ${disabled}>${h.icon("remove")}</button>` : ""}
          </div>
        </div>
        ${editorAction === "update" ? h.accountForm() : ""}
        ${editorAction === "delete" ? `<div class="tm-between tm-controls ch-strip-alert abort"><strong>${h.t("Hesap silinsin mi?", "Delete account?")}</strong>
          <button class="tm-btn tm-btn-xs" data-action="confirm" ${disabled}>${h.t("Sil", "Delete")}</button>
          <button class="tm-btn tm-btn-xs" data-action="cancel">${h.t("İptal", "Cancel")}</button></div>` : ""}
        ${planRow}
        <div class="tm-quotas reticle-gauge-box" data-tm-part="quotas">${h.quota(a, "5h", provider, true)}${h.quota(a, "7d", provider, true)}</div>
        ${claude ? h.claudeAccountControls(a, meta) : ""}
      </div>`;
    },

    onRender({ workspace }) {
      workspace.querySelector(".tm-sessions")?.classList.add("fido-log-table");
    }
  });
})();
