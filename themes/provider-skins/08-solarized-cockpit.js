/* Token Monitor v3 · Theme 08 — Warm Obsidian & Copper Cockpit JS Skin */
(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  window.TMProviderSkins.register("08", {
    renderStatus(session, isRunning, h) {
      return isRunning
        ? `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="running" style="color:var(--sage)">${h.dot}${h.t("Çalışıyor", "Running")}</span>`
        : `<span class="tm-status tm-dim" data-tm-part="status" data-tm-state="idle">${h.t("Boşta", "Idle")}</span>`;
    },

    overviewLayout(data, h) {
      return `${h.overviewProvidersSection(data.counts)}
      <div class="tm-cockpit-split">
        <div class="tm-cockpit-left">
          ${h.overviewActiveSection(data.activeRows)}
          ${data.hasCross ? h.overviewCrossSection() : ""}
        </div>
        <div class="tm-cockpit-right">
          ${h.overviewRecentSection()}
        </div>
      </div>`;
    },

    // Both CLI providers share the horizontal accordion deck.
    claudeLayout(data, h) {
      return h.claudeReady() ? this.codexLayout(data, h, "claude") : h.defaultClaudeView();
    },

    codexLayout(data, h, provider = "codex") {
      const claude = provider === "claude";
      const accounts = data.accounts || [];
      const activeId = data.activeAccount?.id;
      const editingId = data.editor?.id;
      const disabled = data.saving ? "disabled" : "";
      const featured = accounts.find(a => editingId && String(a.id) === String(editingId))
        || accounts.find(a => a.id === activeId)
        || accounts[0]
        || null;

      const stripHtml = accounts.map((a, idx) => {
        const id = String(a.id);
        const isSelected = a.id === activeId;
        const isFeatured = featured && a.id === featured.id;
        const q5 = h.quotaInfo(a, "5h", provider);
        const q7 = h.quotaInfo(a, "7d", provider);
        const metrics = `${h.t("5s", "5h")} ${h.pct(q5.value)} · ${h.t("7g", "7d")} ${h.pct(q7.value)}`;
        return `<div class="tm-cockpit-pill" data-account="${h.esc(id)}" data-tm-part="account-pill" data-tm-selected="${isSelected ? "true" : "false"}" data-tm-featured="${isFeatured ? "true" : "false"}" data-tm-index="${idx + 1}">
          <button type="button" class="tm-icon tm-grip" draggable="true" data-drag="account" aria-label="${h.t("Hesabı sırala", "Reorder account")}" ${disabled}>${h.icon("grip")}</button>
          <button type="button" class="tm-cockpit-pill-btn" ${isSelected ? 'data-action="update"' : 'data-action="switch"'} ${disabled} title="${h.esc(a.name)}">
            <span class="tm-cut">${h.esc(a.name)}</span>
            <span class="tm-cockpit-pill-metrics">${h.esc(metrics)}</span>
            ${isSelected ? `<span class="tm-cockpit-pill-active">${h.t("Aktif", "Active")}</span>` : ""}
          </button>
        </div>`;
      }).join("");

      let bayHtml = "";
      if (featured) {
        const fid = String(featured.id);
        const fSelected = featured.id === activeId;
        const fEditing = editingId === fid;
        const fAction = fEditing ? data.editor.action : null;
        bayHtml = `<div class="tm-cockpit-bay" data-account="${h.esc(fid)}"${claude ? ` data-tm-provider="claude" data-tm-below-threshold="${Boolean(featured.belowThreshold)}"` : ""} data-tm-part="account-card" data-tm-selected="${fSelected ? "true" : "false"}">
          <div class="tm-cockpit-bay-id">
            <div class="tm-between tm-controls tm-acc-head" data-tm-part="account-head">
              <div class="tm-acc-title-wrap">
                <span class="tm-acc-idx tm-number" data-tm-part="account-index">${String(accounts.indexOf(featured) + 1).padStart(2, "0")}</span>
                <button type="button" class="tm-cockpit-bay-name" data-action="update" ${disabled} title="${h.t("Yeniden adlandır", "Rename")}">${h.esc(featured.name)}</button>
              </div>
              <div class="tm-acc-actions" data-tm-part="account-actions">
                <button type="button" class="tm-btn tm-btn-xs" data-action="update" ${disabled} title="${h.t("Yeniden adlandır", "Rename")}">${h.t("Ad", "Name")}</button>
                ${fSelected
                  ? `<span class="tm-live tm-acc-active-pill" data-tm-part="active-seal">${h.t("Aktif", "Active")}</span>`
                  : `<button type="button" class="tm-btn tm-btn-xs tm-primary" data-action="switch" ${disabled}>${h.t("Aktif Yap", "Activate")}</button>`}
                ${accounts.length > 1 ? `<button type="button" class="tm-icon tm-btn-del" data-action="delete" aria-label="${h.t("Hesabı sil", "Delete account")}" ${disabled}>${h.icon("remove")}</button>` : ""}
              </div>
            </div>
            ${fAction === "update" ? h.accountForm() : ""}
            ${fAction === "delete" ? `<div class="tm-acc-confirm tm-controls">
              <strong>${h.t("Hesap silinsin mi?", "Delete account?")}</strong>
              <button type="button" class="tm-btn tm-primary" data-action="confirm" ${disabled}>${h.t("Sil", "Delete")}</button>
              <button type="button" class="tm-btn" data-action="cancel">${h.t("İptal", "Cancel")}</button>
            </div>` : ""}
            ${claude
              ? (typeof h.claudePlanRow === "function" ? h.claudePlanRow(featured, { editorAction: fAction, saving: data.saving }) : h.plan(featured))
              : `<div class="tm-controls">${h.plan(featured)}</div>`}
          </div>
          <div class="tm-cockpit-gauges" data-tm-part="quotas">
            <div class="tm-cockpit-gauge-card">${h.quota(featured, "5h", provider, true)}</div>
            <div class="tm-cockpit-gauge-card">${h.quota(featured, "7d", provider, true)}</div>
          </div>
          ${claude && fAction === "limits" && typeof h.limitsForm === "function" ? `<div class="tm-cockpit-limits-wrap">${h.limitsForm()}</div>` : ""}
        </div>
        <div class="tm-cockpit-bay-foot">
          <span>${h.t("Hızlı geçiş şeridinden hesap seçin veya sürükleyip sıralayın.", "Select an account from the quick-switch strip or drag to reorder.")}</span>
          ${h.accountLastSync(featured)}
        </div>`;
      } else {
        bayHtml = `<div class="tm-pad">${h.empty(claude ? h.t("Henüz Claude hesabı yok", "No Claude accounts yet") : h.t("Henüz Codex hesabı yok", "No Codex accounts yet"))}</div>`;
      }

      const kpisHtml = claude
        ? (typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "")
        : (typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "");
      const olsHtml = claude && typeof h.claudeOlsSection === "function" ? h.claudeOlsSection() : "";
      const accountsSection = `<section class="tm-section tm-cockpit-deck" data-tm-region="${provider}-accounts">
        <div class="tm-cockpit-deck-head" data-tm-part="section-head">
          <div class="tm-controls">
            <h2 class="tm-cockpit-title">${claude ? h.t("Claude Hesapları", "Claude Accounts") : h.t("Codex Hesapları", "Codex Accounts")}</h2>
            <span class="tm-tag">${h.esc(accounts.length)}</span>
          </div>
          <div class="tm-controls">
            ${claude ? `<button type="button" class="tm-btn" data-action="claude-apply-learned" ${!data.claude?.olsEstimate?.canApply || data.saving ? "disabled" : ""}>${h.t("Öğrenilen Limitleri Uygula", "Apply Learned Limits")}</button>` : ""}
            <button type="button" class="tm-btn" data-action="add" ${accounts.length >= 16 || data.saving ? "disabled" : ""}>${h.icon("plus")} ${h.t("Hesap Ekle", "Add Account")}</button>
          </div>
        </div>
        ${data.editError ? `<p class="tm-pad" role="alert">${h.t("Değişiklik kaydedilemedi. Yeniden deneyin.", "Could not save changes. Try again.")}</p>` : ""}
        ${data.editor?.action === "add" ? `<div class="tm-cockpit-addbar">${h.accountForm()}</div>` : ""}
        <div class="tm-cockpit-strip" data-tm-part="accounts-grid">${stripHtml}</div>
        ${bayHtml}
        ${olsHtml}
      </section>`;

      return `${kpisHtml}${accountsSection}${claude ? h.claudeSessionsSection() : h.codexSessionsSection()}`;
    }
  });
})();
