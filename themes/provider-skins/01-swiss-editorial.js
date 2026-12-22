/* Swiss Editorial · provider folios and quota tickets */
(() => {
  "use strict";

  const indexCode = index => String(index + 1).padStart(2, "0");

  function tabBar({ visibleTabs, active, counts }, h) {
    return visibleTabs.map((key, index) => `
      <button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab"
        ${key === active ? 'aria-current="page"' : ""}>
        <span class="tm-swiss-index" aria-hidden="true">${indexCode(index)}</span>
        <span class="tm-tab-label">${h.esc(h.label(key))}</span>${h.live(counts[key])}
      </button>`).join("");
  }

  function renderMeter(value, { kind, level, span }, h) {
    const pct = h.clamp(value);
    const lit = Math.round(pct / 5);
    return `<span class="tm-meter tm-swiss-ticks" aria-hidden="true" data-tm-part="meter"
      data-tm-kind="${h.esc(kind)}" data-tm-level="${h.esc(level)}" data-tm-pct="${Math.round(pct)}"
      ${span ? `data-tm-span="${h.esc(span)}"` : ""} style="--tm-pct:${pct}%">
      ${'<span class="on"></span>'.repeat(lit)}${"<span></span>".repeat(20 - lit)}
    </span>`;
  }

  function renderStatus(session, running, h) {
    return running
      ? `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="running">${h.dot}${h.t("ÇALIŞIYOR", "RUNNING")}</span>`
      : `<span class="tm-status tm-dim" data-tm-part="status" data-tm-state="idle">${h.t("BOŞTA", "IDLE")}</span>`;
  }

  function renderProviderCard(key, count, account, h) {
    const position = h.providerState().visibleProviders.indexOf(key);
    const roman = ["I.", "II.", "III."][position];
    return `<button type="button" class="tm-card tm-swiss-cell" data-tab="${h.esc(key)}"
      data-tm-provider="${h.esc(key)}" data-tm-part="provider-card">
      <span class="tm-flex" data-tm-part="card-head">
        <span class="tm-swiss-roman" aria-hidden="true">${roman}</span>
        <span class="tm-name tm-grow">${h.esc(h.label(key))}</span>${h.icon("arrow")}
      </span>
      <span class="tm-flex" data-tm-part="card-running">
        <strong class="tm-number tm-swiss-figure">${h.fmt(count)}</strong>
        ${count ? h.dot : ""}${h.t("Çalışan", "Running")}
      </span>
      ${key === "claude" ? (h.claudeReady() ? h.claudeCardBody(account) : h.claudeInfo()) : `
        <span class="tm-between" data-tm-part="card-account">
          <span class="tm-cut" title="${h.esc(account.name || "")}">${h.esc(account.name || "—")}</span>${h.plan(account)}
        </span>
        <span class="tm-quotas" data-tm-part="quotas">
          ${h.quota(account, "5h", key)}${h.quota(account, "7d", key)}
        </span>`}
    </button>`;
  }

  function renderAccountCard(account, index, count, meta, h) {
    const { selected, saving, editorAction, provider = "codex" } = meta;
    const claude = provider === "claude";
    const disabled = saving ? "disabled" : "";
    const code = indexCode(index);
    const planRow = claude && typeof h.claudePlanRow === "function"
      ? h.claudePlanRow(account, meta)
      : (typeof h.codexPlanRow === "function" ? h.codexPlanRow(account) : "");

    return `<article class="tm-card tm-swiss-ticket${selected ? " tm-selected" : ""}"
      ${claude ? `data-tm-provider="claude" data-tm-below-threshold="${Boolean(account.belowThreshold)}"` : `data-tm-provider="${h.esc(provider)}"`}
      data-account="${h.esc(account.id)}" data-tm-part="account-card" data-tm-selected="${selected}" data-tm-index="${index + 1}">
      <div class="tm-acc-head" data-tm-part="account-head">
        <div class="tm-acc-title-wrap">
          <button type="button" class="tm-icon tm-grip" draggable="true" data-drag="account" ${disabled}
            aria-label="${h.t("Hesabı sırala", "Reorder account")} ${code}">${h.icon("grip")}</button>
          <span class="tm-acc-idx tm-number" data-tm-part="account-index">${code}</span>
          <button type="button" class="tm-name tm-cut" data-action="update" ${disabled}
            title="${h.t("Yeniden adlandır", "Rename")}">${h.esc(account.name)}</button>
        </div>
        <div class="tm-acc-actions" data-tm-part="account-actions">
          <button type="button" class="tm-btn tm-btn-xs" data-action="update" ${disabled}
            title="${h.t("Yeniden adlandır", "Rename")}">${h.t("Ad", "Name")}</button>
          ${selected
            ? `<span class="tm-live tm-acc-active-pill" data-tm-part="active-seal">[${h.t("AKTİF", "ACTIVE")}]</span>`
            : `<button type="button" class="tm-btn tm-btn-xs" data-action="switch" ${disabled}>${h.t("Aktif Yap", "Activate")}</button>`}
          ${count > 1 ? `<button type="button" class="tm-icon tm-btn-del" data-action="delete" ${disabled}
            aria-label="${h.t("Hesabı sil", "Delete account")} ${code}">${h.icon("close")}</button>` : ""}
        </div>
      </div>
      ${editorAction === "update" ? h.accountForm() : ""}
      ${editorAction === "delete" ? `<div class="tm-acc-confirm tm-controls">
        <strong>${h.t("Hesap silinsin mi?", "Delete account?")}</strong>
        <button type="button" class="tm-btn tm-primary" data-action="confirm" ${disabled}>${h.t("Sil", "Delete")}</button>
        <button type="button" class="tm-btn" data-action="cancel">${h.t("İptal", "Cancel")}</button>
      </div>` : ""}
      ${planRow}
      <div class="tm-quotas" data-tm-part="quotas">
        ${h.quota(account, "5h", provider, true)}${h.quota(account, "7d", provider, true)}
      </div>
      ${claude && editorAction === "limits" ? h.limitsForm() : ""}
    </article>`;
  }

  // Keep the shared section headings, tooltip targets and live controls intact.
  function folio(number, section) {
    return `<div class="tm-swiss-folio" style="--tm-folio:'${number} //'">${section}</div>`;
  }

  function overviewLayout({ visibleProviders, counts, activeRows, hasCross }, h) {
    const ledger = `<section class="tm-section tm-grid" data-tm-region="overview-providers"
      data-tm-part="provider-grid" data-cols="${visibleProviders.length}">
      ${visibleProviders.map(key => h.providerCard(key, counts[key])).join("")}
    </section>`;
    return ledger
      + folio("01", h.overviewActiveSection(activeRows))
      + (hasCross ? folio("02", h.overviewCrossSection()) : "")
      + folio("03", h.overviewRecentSection());
  }

  function sessionRegister(data, h, provider) {
    const { runningOnly, query } = data;
    const activeFilter = data.filter || (runningOnly ? "running" : "all");
    const placeholder = h.t("Oturum, proje veya model ara…", "Search session, project or model…");
    return `<section class="tm-section" data-tm-region="${provider}-sessions">
      <div class="tm-section-head tm-controls" data-tm-region="${provider}-controls" data-tm-part="section-head">
        <h2 class="tm-grow">${h.t("Oturum Sicili", "Session Register")}</h2>
        <div class="tm-filter" data-tm-part="filter-group">
          <button type="button" class="tm-btn" data-filter="all" aria-pressed="${activeFilter === "all"}">${h.t("Tümü", "All")}</button>
          <button type="button" class="tm-btn" data-filter="running" aria-pressed="${activeFilter === "running"}">${h.t("Aktif", "Active")}</button>
          <button type="button" class="tm-btn" data-filter="large" aria-pressed="${activeFilter === "large"}">${h.t("Bağlam >100K", "Context >100K")}</button>
        </div>
        ${typeof h.statusLegend === "function" ? h.statusLegend() : ""}
        <input class="tm-search" type="search" aria-label="${placeholder}" placeholder="${placeholder}" value="${h.esc(query)}">
      </div>
      <div class="tm-panel data-sheet" data-sessions data-tm-region="${provider}-table" data-tm-part="sessions-panel">${h.sessionTable(provider)}</div>
    </section>`;
  }

  function codexLayout(data, h) {
    const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
    return (kpis ? folio("00", kpis) : "") + folio("01", h.codexAccountsSection()) + folio("02", sessionRegister(data, h, "codex"));
  }

  function claudeLayout(data, h) {
    if (h.claudeReady()) {
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return (kpis ? folio("00", kpis) : "") + folio("01", h.claudeAccountsSection()) + folio("02", sessionRegister(data, h, "claude"));
    }
    return folio("01", `<section class="tm-section" data-tm-region="claude-status">
      <div class="tm-section-head" data-tm-part="section-head"><h2>Claude Code</h2></div>
      <div class="tm-panel tm-stack tm-pad">${h.claudeInfo()}
        <p>${h.t("Bu dizindeki Claude Code oturumları otomatik olarak sayılır.",
          "Claude Code sessions in this folder are counted automatically.")}</p>
      </div>
    </section>`);
  }

  window.TMProviderSkins.register("01", {
    tabBar, renderMeter, renderStatus, renderProviderCard, renderAccountCard, overviewLayout, codexLayout, claudeLayout
  });
})();
