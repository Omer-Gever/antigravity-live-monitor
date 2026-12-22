/* Nordic Daylight — keep data, editing and navigation in the provider engine. */
(() => {
  "use strict";

  function countTag(count, h) {
    return `<span class="tm-nordic-count">${h.fmt(count)}</span>`;
  }

  function tabBar({ visibleTabs, active, counts }, h) {
    return visibleTabs.map(key => `
      <button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab"
        ${key === active ? 'aria-current="page"' : ""}>
        <span class="tm-tab-label">${h.esc(h.label(key))}</span>
        ${counts[key] ? countTag(counts[key], h) : ""}
      </button>`).join("");
  }

  function renderStatus(session, running, h) {
    return `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="${running ? "running" : "idle"}">
      ${h.dot}${running ? h.t("Çalışıyor", "Running") : h.t("Boşta", "Idle")}
    </span>`;
  }

  function renderMeter(value, options, h) {
    return h.defaultMeter(value, options);
  }

  function renderProviderCard(key, count, account, h) {
    return `<button type="button" class="tm-card" data-tm-part="provider-card"
        data-tab="${h.esc(key)}" data-tm-provider="${h.esc(key)}">
      <span class="tm-between" data-tm-part="card-head">
        <strong class="tm-name">${h.esc(h.label(key))}</strong>${h.icon("arrow")}
      </span>
      <span class="tm-inline" data-tm-part="card-running">
        <strong class="tm-number">${h.fmt(count)}</strong>
        ${count ? h.dot : ""}${h.t("çalışan", "running")}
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

  function renderCrossSection(runs, summary, h) {
    return h.defaultCrossSection();
  }

  function overviewLayout({ visibleProviders, counts, activeRows, hasCross }, h) {
    const ledger = `<section class="tm-grid tm-nordic-ledger" data-tm-region="overview-providers"
      data-tm-part="provider-grid" data-cols="${visibleProviders.length}" aria-label="${h.t("Sağlayıcılar", "Providers")}">
      ${visibleProviders.map(key => h.providerCard(key, counts[key])).join("")}
    </section>`;
    const recent = h.overviewRecentSection();
    const lower = hasCross
      ? `<div class="tm-nordic-split">${h.overviewCrossSection()}${recent}</div>`
      : recent;
    return ledger + h.overviewActiveSection(activeRows) + lower;
  }

  function renderAccountCard(account, index, count, state, h) {
    return h.defaultAccountCard(account, index, count, state?.provider);
  }

  function ribbon(account, h, provider) {
    return `<div class="tm-nordic-ribbon">
      <div class="tm-controls">
        <span class="tm-inline tm-dim">${h.dot}${h.t("Aktif hesap", "Active account")}</span>
        <strong>${h.esc(account.name || "—")}</strong>${h.plan(account)}
      </div>
      <div class="tm-nordic-mini">
        ${h.quota(account, "5h", provider)}${h.quota(account, "7d", provider)}
      </div>
    </div>`;
  }

  function accountWorkspace(data, h, provider) {
    const { accounts, activeAccount, sessions, runningOnly, query } = data;
    const activeFilter = data.filter || (runningOnly ? "running" : "all");
    const running = sessions.filter(s => h.running(s) || h.list(s.subagents).some(h.running)).length;
    const large = sessions.filter(s => (h.num(s.contextUsed) || 0) >= 100000).length;
    const kpis = provider === "claude"
      ? (typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "")
      : (typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "");
    const search = h.t("Oturum, proje veya model ara…", "Search session, project or model…");
    const filter = (key, label, count, selected) => `
      <button type="button" class="tm-btn" data-filter="${key}" aria-pressed="${selected}"
        aria-controls="tmNordicSessions">${label}${countTag(count, h)}</button>`;
    return `${kpis}${accounts.length ? ribbon(activeAccount, h, provider) : ""}
      ${provider === "claude" ? h.claudeAccountsSection() : h.codexAccountsSection()}
      <section class="tm-section" data-tm-region="${provider}-sessions">
        <div class="tm-section-head tm-controls" data-tm-region="${provider}-controls" data-tm-part="section-head">
          <h2>${h.t("Oturumlar", "Sessions")}</h2>
          <div class="tm-filter" data-tm-part="filter-group">
            ${filter("all", h.t("Tümü", "All"), sessions.length, activeFilter === "all")}
            ${filter("running", h.t("Aktif", "Active"), running, activeFilter === "running")}
            ${filter("large", h.t("Bağlam >100K", "Context >100K"), large, activeFilter === "large")}
          </div>
          ${typeof h.statusLegend === "function" ? h.statusLegend() : ""}
          <label class="tm-nordic-search">
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor"
              stroke-width="1.6" stroke-linecap="round" aria-hidden="true">
              <circle cx="7" cy="7" r="4.8"/><path d="M10.6 10.6 14 14"/>
            </svg>
            <input class="tm-search" type="search" placeholder="${search}" aria-label="${search}"
              aria-controls="tmNordicSessions" value="${h.esc(query)}">
          </label>
        </div>
        <div id="tmNordicSessions" class="tm-panel" data-sessions data-tm-region="${provider}-table"
          data-tm-part="sessions-panel">${h.sessionTable(provider)}</div>
      </section>`;
  }

  function codexLayout(data, h) {
    return accountWorkspace(data, h, "codex");
  }

  function claudeLayout(data, h) {
    if (h.claudeReady()) return accountWorkspace(data, h, "claude");
    return `<section class="tm-section tm-panel tm-claude" data-tm-region="claude-status">
      <h2>Claude Code</h2>${h.claudeInfo()}
      <p class="tm-dim">${h.t("Yalnızca bu klasördeki oturumlar sayılır. Sohbet içeriği okunmaz.",
        "Only sessions in this folder are counted. Conversation content stays unread.")}</p>
    </section>`;
  }

  function onRender({ active, workspace }) {
    if (active !== "codex" && active !== "claude") return;
    // Distinguish repeated account controls for screen readers using their localized labels.
    workspace.querySelectorAll("[data-account]").forEach(card => {
      const name = card.querySelector('[data-action="update"]')?.textContent;
      if (!name) return;
      card.querySelectorAll("button[aria-label]").forEach(button => {
        button.setAttribute("aria-label", button.getAttribute("aria-label") + " · " + name);
      });
    });
  }

  window.TMProviderSkins.register("05", {
    tabBar, overviewLayout, codexLayout, claudeLayout, renderMeter, renderStatus,
    renderProviderCard, renderAccountCard, renderCrossSection, onRender
  });
})();
