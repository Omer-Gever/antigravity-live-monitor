/* Theme 06 · Technical catalog. The shared renderer owns all live state. */
(() => {
  "use strict";

  const serial = n => String(n).padStart(2, "0");

  function banner(h, number, title, extra = "", param = "") {
    return `<div class="tm-section-head bp-bar" data-tm-part="section-head">
      <h2><span class="bp-stamp">${h.t("BÖLÜM", "SECTION")} ${serial(number)}</span>
        <span aria-hidden="true">//</span>
        <span${param ? ` data-param="${param}"` : ""}>${title}</span></h2>
      ${extra}
    </div>`;
  }

  function tabBar({ visibleTabs, active, counts }, h) {
    return visibleTabs.map((key, i) => {
      const name = key === "overview" ? h.t("GENEL BAKIŞ", "OVERVIEW") : h.label(key).toUpperCase();
      return `<button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true"
        data-drag="tab"${active === key ? ' aria-current="page"' : ""}>
        <span aria-hidden="true">${serial(i + 1)} //</span>
        <span class="tm-tab-label">${h.esc(name)}</span>${h.live(counts[key])}
      </button>`;
    }).join("");
  }

  function renderProviderCard(key, count, account, h) {
    const provider = h.esc(key);
    return `<button type="button" class="tm-card tm-panel" data-tab="${provider}"
      data-tm-part="provider-card" data-tm-provider="${provider}" data-tm-state="${count ? "running" : "idle"}">
      <span class="tm-between" data-tm-part="card-head">
        <strong class="tm-name" lang="en">${h.esc(h.label(key))}</strong>
        <span class="tm-inline" data-tm-part="card-running">
          <strong class="bp-figure">${h.fmt(count)}</strong> ${h.t("Çalışan", "Running")} ${h.icon("arrow")}
        </span>
      </span>
      ${key === "claude" ? (h.claudeReady() ? h.claudeCardBody(account) : `<span class="bp-directory">${h.claudeInfo()}</span>`) : `
        <span class="tm-between" data-tm-part="card-account">
          <strong>${h.esc(account.name || "—")}</strong>${h.plan(account)}
        </span>
        <span class="tm-quotas" data-tm-part="quotas">
          ${h.quota(account, "5h", key)}${h.quota(account, "7d", key)}
        </span>`}
    </button>`;
  }

  function overviewLayout({ counts, visibleProviders, activeRows, recentByProvider, hasCross }, h) {
    const active = activeRows.map(({ key, s }) => h.sessionButton(key, s, false)).join("");
    const recent = visibleProviders.map(key => `<div class="tm-panel" data-tm-provider="${h.esc(key)}"
      data-tm-part="recent-provider">
      <h3 lang="en">${h.esc(h.label(key))}</h3>
      ${recentByProvider[key].map(s => h.sessionButton(key, s, true)).join("") ||
        h.empty(h.t("Henüz oturum yok", "No sessions yet"))}
    </div>`).join("");

    return `<section class="tm-section" data-tm-region="overview-providers">
      ${banner(h, 1, h.t("SAĞLAYICI MATRİSİ", "PROVIDER MATRIX"))}
      <div class="tm-grid" data-tm-part="provider-grid" data-cols="${visibleProviders.length}">
        ${visibleProviders.map(key => h.providerCard(key, counts[key])).join("")}
      </div>
    </section>
    <div class="bp-split">
      <section class="tm-section" data-tm-region="overview-active">
        ${banner(h, 2, h.t("ŞU AN ÇALIŞANLAR", "ACTIVE NOW"), h.live(activeRows.length), "provider_overview")}
        <div class="tm-panel" data-tm-part="active-list">
          ${active || h.empty(h.t("Şu an çalışan oturum yok", "No sessions currently running"))}
        </div>
      </section>
      <section class="tm-section" data-tm-region="overview-recent">
        ${banner(h, 3, h.t("SON ETKİNLİK", "RECENT ACTIVITY"))}
        <div data-tm-part="recent-grid" data-cols="${visibleProviders.length}">${recent}</div>
      </section>
    </div>
    ${hasCross ? h.crossSection() : ""}`;
  }

  function renderCrossSection(runs, summary, h) {
    const running = h.num(summary.runningRuns) ?? runs.filter(h.running).length;
    const total = h.num(summary.combinedTokens) || 0;
    const cdx = h.num(summary.overallCodexSharePct) ?? (total ? 100 * (h.num(summary.codexTokens) || 0) / total : 0);
    const cld = h.num(summary.overallClaudeSharePct) ?? (total ? 100 * (h.num(summary.claudeTokens) || 0) / total : 0);
    const stats = `<span class="tm-tag">${h.esc(h.crossLabel(runs))} / ${h.esc(summary.totalRuns ?? runs.length)}</span>
      ${h.live(running)}
      ${total > 0 ? `<span class="tm-tag" data-param="cross_split">${h.splitText(100 - cdx - cld, cdx, cld)}</span>` : ""}`;
    return `<section class="tm-section" data-tm-region="overview-cross">
      ${banner(h, 4, h.t("CROSS ÇALIŞMALAR", "CROSS-PROVIDER RUNS"), stats, "cross_runs")}
      <div class="tm-panel" data-tm-part="cross-list">${runs.map(h.crossItem).join("")}</div>
    </section>`;
  }

  function accountSheets(data, h, provider) {
    const { claude, accounts, editor, saving, editError, runningOnly, query } = data;
    const activeFilter = data.filter || (runningOnly ? "running" : "all");
    const isClaude = provider === "claude";
    const kpisHtml = isClaude
      ? (typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "")
      : (typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "");
    const kpiSection = kpisHtml ? `<section class="tm-section" data-tm-region="${provider}-kpis-wrap">
      ${banner(h, 0, h.t("TELEMETRİ ÖZETİ", "TELEMETRY SUMMARY"))}
      ${kpisHtml}
    </section>` : "";
    const olsHtml = isClaude && typeof h.claudeOlsSection === "function" ? h.claudeOlsSection() : "";
    const card = isClaude ? h.claudeAccountCard : h.accountCard;
    const accountsTitle = isClaude ? h.t("CLAUDE HESAPLARI", "CLAUDE ACCOUNTS") : h.t("CODEX HESAPLARI", "CODEX ACCOUNTS");
    const add = `<span class="tm-tag">${accounts.length} / 16</span>
      ${isClaude ? `<button type="button" class="tm-btn" data-action="claude-apply-learned"${!claude?.olsEstimate?.canApply || saving ? " disabled" : ""}>${h.t("ÖĞRENİLEN LİMİTLERİ UYGULA", "APPLY LEARNED LIMITS")}</button>` : ""}
      <button type="button" class="tm-btn" data-action="add"${accounts.length >= 16 || saving ? " disabled" : ""}>
        ${h.icon("plus")} ${h.t("HESAP EKLE", "ADD ACCOUNT")}
      </button>`;
    const search = h.t("Oturum, proje veya model ara…", "Search session, project or model…");
    return `${kpiSection}<section class="tm-section" data-tm-region="${provider}-accounts">
      ${banner(h, 1, accountsTitle, add)}
      ${editError ? `<p role="alert">${h.t("Değişiklik kaydedilemedi. Yeniden deneyin.", "Could not save changes. Try again.")}</p>` : ""}
      ${editor?.action === "add" ? h.accountForm() : ""}
      <div class="tm-accounts" data-tm-part="accounts-grid">
        ${accounts.map((a, i) => card(a, i, accounts.length)).join("")}
      </div>
      ${olsHtml}
    </section>
    <section class="tm-section" data-tm-region="${provider}-sessions">
      ${banner(h, 2, h.t("OTURUM PAFTASI", "SESSION SHEET"))}
      <div class="tm-controls" data-tm-region="${provider}-controls">
        <div class="tm-filter" data-tm-part="filter-group">
          <button type="button" class="tm-btn" data-filter="all" aria-pressed="${activeFilter === "all"}">${h.t("Tümü", "All")}</button>
          <button type="button" class="tm-btn" data-filter="running" aria-pressed="${activeFilter === "running"}">${h.t("Çalışanlar", "Running")}</button>
          <button type="button" class="tm-btn" data-filter="large" aria-pressed="${activeFilter === "large"}">${h.t("Bağlam >100K", "Context >100K")}</button>
        </div>
        ${typeof h.statusLegend === "function" ? h.statusLegend() : ""}
        <div class="bp-cmd-search">
          <input class="tm-search" type="search" placeholder="${search}" aria-label="${search}" value="${h.esc(query)}">
        </div>
      </div>
      <div class="tm-panel bp-table" data-sessions data-tm-region="${provider}-table" data-tm-part="sessions-panel">
        ${h.sessionTable(provider)}
      </div>
    </section>`;
  }

  function codexLayout(data, h) {
    return accountSheets(data, h, "codex");
  }

  function claudeLayout(data, h) {
    if (h.claudeReady()) return accountSheets(data, h, "claude");
    return `<section class="tm-section" data-tm-region="claude-status">
      ${banner(h, 1, h.t("CLAUDE CODE // PROJE DİZİNİ", "CLAUDE CODE // PROJECT DIRECTORY"))}
      <div class="bp-directory">${h.claudeInfo()}
        <p>${h.t("Bu dizinde yalnızca proje klasörleri ve oturum sayısı izlenir.",
          "Only project folders and the session count are monitored in this directory.")}</p>
      </div>
    </section>`;
  }

  function renderMeter(value, opts, h) {
    // Preserve the direct fill span that the shared countdown updates at reset.
    return h.defaultMeter(value, opts);
  }

  function renderStatus(session, running, h) {
    return `<span class="tm-status" data-tm-part="status" data-tm-state="${running ? "running" : "idle"}">
      ${running ? h.t("ÇALIŞIYOR", "RUNNING") : h.t("BOŞTA", "IDLE")}
    </span>`;
  }

  function renderAccountCard(account, index, count, state, h) {
    // Keep the editor, confirmations and drag handle tied to the shared account state.
    return h.defaultAccountCard(account, index, count, state?.provider);
  }

  function onRender({ active, workspace }) {
    if (active !== "codex" && active !== "claude") return;
    for (const card of workspace.querySelectorAll("[data-account]")) {
      const head = card.querySelector('[data-tm-part="account-head"]');
      head?.setAttribute("data-slot", serial(card.dataset.tmIndex));
    }
  }

  window.TMProviderSkins.register("06", {
    tabBar, overviewLayout, codexLayout, claudeLayout, renderMeter, renderStatus,
    renderProviderCard, renderAccountCard, renderCrossSection, onRender
  });
})();
