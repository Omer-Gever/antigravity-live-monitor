/* TP-04 / Local telemetry unit */
(() => {
  "use strict";

  const screw = '<span class="screw" aria-hidden="true"></span>';
  const channels = { overview: "00", antigravity: "01", codex: "02", claude: "03" };

  function bay(number, title, region, content, controls = "", param = "") {
    const metric = param ? ` data-param="${param}"` : "";
    const toolbar = /^(codex|claude)-sessions$/.test(region)
      ? ` data-tm-region="${region.replace("sessions", "controls")}"` : "";
    return `<section class="tm-te-bay tm-section" data-tm-region="${region}">
      <div class="tm-section-head" data-tm-part="section-head"${toolbar}>
        ${screw}<h2 class="tm-te-stamp"${metric}>MOD-0${number} // ${title}</h2>
        ${controls}${screw}
      </div>
      ${content}
    </section>`;
  }

  function tabBar({ visibleTabs, active, counts, lang }, h) {
    return visibleTabs.map(key => `<button type="button" class="tm-tab" data-tab="${h.esc(key)}"
      draggable="true" data-drag="tab"${key === active ? ' aria-current="page"' : ""}>
      <span class="tm-te-channel" aria-hidden="true">${channels[key]}</span>
      <span class="tm-tab-label" lang="${h.esc(lang)}">${h.esc(h.label(key))}</span>${h.live(counts[key])}
    </button>`).join("");
  }

  function renderMeter(value, { kind, level, span }, h) {
    const pct = h.clamp(value);
    const lit = Math.round(pct / 5);
    const windowAttr = span ? ` data-tm-span="${h.esc(span)}"` : "";
    return `<span class="tm-meter tm-te-lcd" data-tm-part="meter" data-tm-kind="${h.esc(kind)}"
      data-tm-level="${h.esc(level)}"${windowAttr} data-tm-pct="${Math.round(pct)}"
      style="--tm-pct:${pct}%" aria-hidden="true">${'<span class="on"></span>'.repeat(lit)}${"<span></span>".repeat(20 - lit)}</span>`;
  }

  function renderStatus(session, running, h) {
    return `<span class="tm-status" data-tm-part="status" data-tm-state="${running ? "running" : "idle"}">
      ${h.dot}${running ? h.t("ÇALIŞIYOR", "RUNNING") : h.t("BOŞTA", "IDLE")}
    </span>`;
  }

  function renderProviderCard(key, count, account, h) {
    const name = h.esc(account.name || "—");
    const details = key === "claude" ? (h.claudeReady() ? h.claudeCardBody(account) : h.claudeInfo()) : `
      <span class="tm-between" data-tm-part="card-account">
        <span class="tm-wrap" title="${name}">${name}</span>${h.plan(account)}
      </span>
      <span class="tm-quotas" data-tm-part="quotas">
        ${h.quota(account, "5h", key)}${h.quota(account, "7d", key)}
      </span>`;
    return `<button type="button" class="tm-card tm-panel" data-tm-part="provider-card"
      data-tab="${h.esc(key)}" data-tm-provider="${h.esc(key)}">
      <span class="tm-between" data-tm-part="card-head">
        <span class="tm-te-channel">CH-${channels[key]}</span>
        <strong class="tm-name">${h.esc(h.label(key))}</strong>${screw}
      </span>
      <span class="tm-inline" data-tm-part="card-running" data-lit="${count > 0}">
        ${h.dot}<strong class="tm-number">${h.fmt(count)}</strong>${h.t("çalışan", "running")}${h.icon("arrow")}
      </span>${details}
    </button>`;
  }

  function renderCrossSection(runs, summary, h) {
    const running = h.num(summary.runningRuns) ?? runs.filter(h.running).length;
    const total = h.num(summary.combinedTokens) || 0;
    const cdx = h.num(summary.overallCodexSharePct) ?? (total ? 100 * (h.num(summary.codexTokens) || 0) / total : 0);
    const cld = h.num(summary.overallClaudeSharePct) ?? (total ? 100 * (h.num(summary.claudeTokens) || 0) / total : 0);
    const controls = `<span class="tm-tag">${h.esc(h.crossLabel(runs))} · ${h.esc(summary.totalRuns ?? runs.length)}</span>${h.live(running)}
      ${total ? `<span class="tm-tag" data-param="cross_split">${h.splitText(100 - cdx - cld, cdx, cld)}</span>` : ""}`;
    return bay(3, h.t("ÇAPRAZ BAĞLANTI", "CROSS LINK"), "overview-cross",
      `<div class="tm-panel" data-tm-part="cross-list">${runs.map(h.crossItem).join("")}</div>`,
      controls, "cross_runs");
  }

  function overviewLayout({ visibleProviders, counts, activeRows, hasCross, recentByProvider }, h) {
    const providers = visibleProviders.map(key => h.providerCard(key, counts[key])).join("");
    const active = activeRows.map(({ key, s }) => h.sessionButton(key, s, false)).join("");
    const log = visibleProviders.map(key => `<div class="tm-panel" data-tm-provider="${h.esc(key)}" data-tm-part="recent-provider">
      <h3>CH-${channels[key]} // ${h.esc(h.label(key))}</h3>
      ${recentByProvider[key].map(s => h.sessionButton(key, s, true)).join("") ||
        h.empty(h.t("Henüz oturum yok", "No sessions yet"))}
    </div>`).join("");
    return bay(1, h.t("SAĞLAYICILAR", "PROVIDERS"), "overview-providers",
      `<div class="tm-grid" data-tm-part="provider-grid" data-cols="${visibleProviders.length}">${providers}</div>`) +
      bay(2, h.t("CANLI HAT", "LIVE BUS"), "overview-active",
        `<div class="tm-panel" data-tm-part="active-list">${active ||
          h.empty(h.t("Şu an çalışan oturum yok", "No sessions currently running"))}</div>`,
        h.live(activeRows.length), "provider_overview") +
      `<div class="tm-te-deck">
        ${hasCross ? h.crossSection() : ""}
        ${bay(4, h.t("SON ETKİNLİK", "TAPE LOG"), "overview-recent",
          `<div class="tm-stack" data-tm-part="recent-grid" data-cols="${visibleProviders.length}">${log}</div>`)}
      </div>`;
  }

  function renderAccountCard(account, index, count, state, h) {
    // Keep all editing, confirmation and countdown states in the shared renderer.
    return h.defaultAccountCard(account, index, count, state?.provider);
  }

  function cartridgeDeck(data, h, provider) {
    const { claude, accounts, editor, saving, editError, runningOnly, query } = data;
    const activeFilter = data.filter || (runningOnly ? "running" : "all");
    const isClaude = provider === "claude";
    const kpisHtml = isClaude
      ? (typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "")
      : (typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "");
    const kpiBay = kpisHtml ? bay(0, h.t("TELEMETRİ", "TELEMETRY"), `${provider}-kpis-bay`, kpisHtml) : "";
    const card = isClaude ? h.claudeAccountCard : h.accountCard;
    const bankTitle = isClaude ? h.t("CLAUDE KARTUŞ BANKASI", "CLAUDE CARTRIDGE BANK") : h.t("KARTUŞ BANKASI", "CARTRIDGE BANK");
    const bankControls = `<span class="tm-tag">${accounts.length} / 16</span>
      ${isClaude ? `<button type="button" class="tm-btn" data-action="claude-apply-learned"${!claude?.olsEstimate?.canApply || saving ? " disabled" : ""}>${h.t("Öğrenilen Limitleri Uygula", "Apply Learned Limits")}</button>` : ""}
      <button type="button" class="tm-btn" data-action="add"${saving || accounts.length >= 16 ? " disabled" : ""}>
        ${h.icon("plus")}${h.t("Hesap Ekle", "Add Account")}
      </button>`;
    const olsHtml = isClaude && typeof h.claudeOlsSection === "function" ? h.claudeOlsSection() : "";
    const bank = `${editError ? `<p role="alert">${h.t("Değişiklik kaydedilemedi. Yeniden deneyin.", "Could not save changes. Try again.")}</p>` : ""}
      ${editor?.action === "add" ? h.accountForm() : ""}
      <div class="tm-accounts" data-tm-part="accounts-grid">
        ${accounts.map((a, i) => card(a, i, accounts.length)).join("")}
      </div>${olsHtml}`;
    const search = h.t("Oturum, proje veya model ara…", "Search session, project or model…");
    const controls = `<div class="tm-filter" data-tm-part="filter-group">
        <button type="button" class="tm-btn" data-filter="all" aria-pressed="${activeFilter === "all"}">${h.t("Tümü", "All")}</button>
        <button type="button" class="tm-btn" data-filter="running" aria-pressed="${activeFilter === "running"}">${h.t("Aktif", "Active")}</button>
        <button type="button" class="tm-btn" data-filter="large" aria-pressed="${activeFilter === "large"}">${h.t("Bağlam >100K", "Context >100K")}</button>
      </div>
      ${typeof h.statusLegend === "function" ? h.statusLegend() : ""}
      <input class="tm-search" type="search" placeholder="${search}" aria-label="${search}" value="${h.esc(query)}">`;
    return kpiBay + bay(1, bankTitle, `${provider}-accounts`, bank, bankControls) +
      bay(2, h.t("TELEMETRİ BANDI", "TELEMETRY TAPE"), `${provider}-sessions`,
        `<div class="tm-panel" data-sessions data-tm-region="${provider}-table" data-tm-part="sessions-panel">${h.sessionTable(provider)}</div>`,
        controls);
  }

  function codexLayout(data, h) {
    return cartridgeDeck(data, h, "codex");
  }

  function claudeLayout(data, h) {
    if (h.claudeReady()) return cartridgeDeck(data, h, "claude");
    return bay(1, "CLAUDE CODE", "claude-status", `<div class="tm-panel tm-stack tm-claude">
      ${h.claudeInfo()}
      <p>${h.t("Claude Code oturumları bu dizinden otomatik olarak okunur. İzleme işlemi LLM tokenı tüketmez.",
        "Claude Code sessions are detected automatically in this directory. Monitoring consumes zero LLM tokens.")}</p>
    </div>`);
  }

  function onRender({ workspace, active }) {
    if (active !== "codex" && active !== "claude") return;
    workspace.querySelector(".tm-sessions")?.classList.add("hw-table");
  }

  window.TMProviderSkins.register("04", {
    tabBar, overviewLayout, codexLayout, claudeLayout, renderMeter, renderStatus,
    renderProviderCard, renderAccountCard, renderCrossSection, onRender
  });
})();
