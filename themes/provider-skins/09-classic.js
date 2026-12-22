/* Token Monitor v3 · Theme 09 — Classic Dark JS Skin */
(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  window.TMProviderSkins.register("09", {
    renderStatus(session, isRunning, h) {
      const labelText = isRunning
        ? h.t("Çalışıyor", "Running")
        : h.t("Beklemede", "Idle");
      return `<span class="tm-classic-pill ${isRunning ? "is-live" : ""}" data-tm-part="status"><span class="tm-classic-dot" aria-hidden="true"></span>${h.esc(labelText)}</span>`;
    },

    renderProviderCard(key, count, account, h) {
      const a = account || h.activeAccount(key);
      const runningFlag = count > 0 ? "1" : "0";
      return `<button type="button" class="tm-card tm-panel" data-tab="${h.esc(key)}" data-tm-provider="${h.esc(key)}" data-tm-part="provider-card" data-tm-running="${runningFlag}">
        <span class="tm-between" data-tm-part="card-head">
          <strong class="tm-name">${h.esc(h.label(key))}</strong>
          <span class="tm-classic-pill ${count > 0 ? "is-live" : ""}" data-tm-part="card-running">
            <span class="tm-classic-dot" aria-hidden="true"></span>${h.esc(count)} ${h.t("çalışan", "running")}
          </span>
        </span>
        ${key === "claude" ? (h.claudeReady() ? h.claudeCardBody(a) : h.claudeInfo()) : `
          <span class="tm-between" data-tm-part="card-account">
            <span class="tm-cut" title="${h.esc(a.name)}">${h.esc(a.name || "—")}</span>
            ${h.plan(a)}
          </span>
          <span class="tm-quotas" data-tm-part="quotas">${h.quota(a, "5h", key)}${h.quota(a, "7d", key)}</span>`}
      </button>`;
    },

    // Both CLI providers share the outer quota panel with nested account cards.
    claudeLayout(data, h) {
      return h.claudeReady() ? this.codexLayout(data, h, "claude") : h.defaultClaudeView();
    },

    codexLayout(data, h, provider = "codex") {
      const claude = provider === "claude";
      const card = claude ? h.claudeAccountCard : h.accountCard;
      const accounts = data.accounts || [];
      const kpisHtml = claude
        ? (typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "")
        : (typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "");
      const olsHtml = claude && typeof h.claudeOlsSection === "function" ? h.claudeOlsSection() : "";
      const accountsShell = `<section class="tm-section tm-classic-quota-panel" data-tm-region="${provider}-accounts">
        <div class="tm-section-head tm-between tm-controls" data-tm-part="section-head">
          <h2>${claude ? h.t("Claude Hesapları", "Claude Accounts") : h.t("Codex Hesapları", "Codex Accounts")} <span class="tm-tag">${h.esc(accounts.length)}</span></h2>
          <div class="tm-controls">
            ${claude ? `<button type="button" class="tm-btn" data-action="claude-apply-learned" ${!data.claude?.olsEstimate?.canApply || data.saving ? "disabled" : ""}>${h.t("Öğrenilen Limitleri Uygula", "Apply Learned Limits")}</button>` : ""}
            <button type="button" class="tm-btn" data-action="add" ${accounts.length >= 16 || data.saving ? "disabled" : ""}>${h.icon("plus")} ${h.t("Hesap Ekle", "Add Account")}</button>
          </div>
        </div>
        ${data.editError ? `<p role="alert">${h.t("Değişiklik kaydedilemedi. Yeniden deneyin.", "Could not save changes. Try again.")}</p>` : ""}
        ${data.editor?.action === "add" ? h.accountForm() : ""}
        <div class="tm-accounts" data-tm-part="accounts-grid">${accounts.map((a, idx) => card(a, idx, accounts.length)).join("")}</div>
        ${olsHtml}
      </section>`;
      return `${kpisHtml}${accountsShell}${claude ? h.claudeSessionsSection() : h.codexSessionsSection()}`;
    }
  });
})();
