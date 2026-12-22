/* Token Monitor v3 · Theme 10 — Japanese Washi & Sumi Ink Ledger JS Skin */
(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const KANJI_NUM = ["一", "二", "三", "四"];

  window.TMProviderSkins.register("10", {
    renderStatus(session, isRunning, h) {
      return isRunning
        ? `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="running" style="color:var(--indigo)">${h.dot}${h.t("Çalışıyor", "Running")}</span>`
        : `<span class="tm-status tm-dim" data-tm-part="status" data-tm-state="idle">${h.t("Boşta", "Idle")}</span>`;
    },

    tabBar(data, h) {
      return data.visibleTabs.map((key, idx) => {
        const isActive = key === data.active;
        const count = data.counts[key] || 0;
        const mark = KANJI_NUM[idx] || String(idx + 1);
        return `<button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab" ${isActive ? 'aria-current="page"' : ""}>
          <span class="tm-tab-idx" aria-hidden="true">${h.esc(mark)}</span>
          <span>${h.esc(h.label(key))}</span>
          ${count > 0 ? `<span class="tm-tab-count">${h.esc(count)}</span>` : ""}
        </button>`;
      }).join("");
    },

    renderMeter(value, opts, h) {
      const pctVal = h.num(value) == null ? 0 : h.clamp(value);
      const level = opts?.level || (h.num(value) == null ? "none" : h.meterLevel(pctVal));
      const kind = opts?.kind || "quota";
      const totalTeeth = 24;
      const lit = Math.round((pctVal / 100) * totalTeeth);
      let teeth = "";
      for (let i = 0; i < totalTeeth; i++) {
        teeth += `<i class="tm-washi-tooth${i < lit ? " is-lit" : ""}" aria-hidden="true"></i>`;
      }
      return `<span class="tm-meter tm-washi-comb" data-tm-part="meter" data-tm-kind="${h.esc(kind)}" data-tm-level="${h.esc(level)}" data-tm-pct="${h.esc(pctVal)}" style="--tm-pct:${h.esc(pctVal)}%" aria-hidden="true">${teeth}</span>`;
    },

    renderProviderCard(key, count, account, h) {
      const a = account || h.activeAccount(key);
      return `<button type="button" class="tm-card tm-panel" data-tab="${h.esc(key)}" data-tm-provider="${h.esc(key)}" data-tm-part="provider-card">
        <span class="tm-between" data-tm-part="card-head">
          <strong class="tm-name">${h.esc(h.label(key))}</strong>
          ${count > 0
            ? `<span class="tm-hanko-seal is-mini" data-tm-part="card-running">${h.esc(count)} ${h.t("AKTİF", "LIVE")}</span>`
            : `<span class="tm-dim tm-mono" data-tm-part="card-running">0 ${h.t("çalışan", "running")}</span>`}
        </span>
        ${key === "claude" ? (h.claudeReady() ? h.claudeCardBody(a) : h.claudeInfo()) : `
          <span class="tm-between" data-tm-part="card-account">
            <span class="tm-cut" title="${h.esc(a.name)}">${h.esc(a.name || "—")}</span>
            ${h.plan(a)}
          </span>
          <span class="tm-quotas" data-tm-part="quotas">${h.quota(a, "5h", key)}${h.quota(a, "7d", key)}</span>`}
      </button>`;
    },

    renderAccountCard(account, index, count, meta, h) {
      const id = String(account.id);
      const provider = meta?.provider || "codex";
      const claude = provider === "claude";
      const selected = Boolean(meta?.selected);
      const editing = Boolean(meta?.editing);
      const disabled = meta?.saving ? "disabled" : "";
      const code = "SLIP-" + String(index + 1).padStart(2, "0");
      return `<div class="tm-washi-slip ${selected ? "tm-selected" : ""}" data-account="${h.esc(id)}"${claude ? ` data-tm-provider="claude" data-tm-below-threshold="${Boolean(account.belowThreshold)}"` : ""} data-tm-part="account-card" data-tm-selected="${selected ? "true" : "false"}" data-tm-index="${index + 1}">
        <div class="tm-washi-slip-top" data-tm-part="account-head">
          <div class="tm-grow" style="min-width:0;display:flex;flex-direction:column;gap:3px;">
            <span class="tm-washi-slip-code">${h.esc(code)}</span>
            <div class="tm-flex">
              <button type="button" class="tm-icon tm-grip" draggable="true" data-drag="account" aria-label="${h.t("Hesabı sırala", "Reorder account")}" ${disabled}>${h.icon("grip")}</button>
              <button type="button" class="tm-name tm-grow" data-action="update" ${disabled} title="${h.t("Yeniden adlandır", "Rename")}">${h.esc(account.name)}</button>
            </div>
          </div>
          <div class="tm-acc-actions" data-tm-part="account-actions">
            <button type="button" class="tm-btn tm-btn-xs" data-action="update" ${disabled} title="${h.t("Yeniden adlandır", "Rename")}">${h.t("Ad", "Name")}</button>
            ${selected ? `<span class="tm-hanko-seal" data-tm-part="active-seal">${h.t("AKTİF", "ACTIVE")}</span>` : `<button type="button" class="tm-btn tm-btn-xs" data-action="switch" ${disabled}>${h.t("Aktif Yap", "Activate")}</button>`}
            ${count > 1 ? `<button type="button" class="tm-icon tm-btn-del" data-action="delete" aria-label="${h.t("Hesabı sil", "Delete account")}" ${disabled}>${h.icon("remove")}</button>` : ""}
          </div>
        </div>
        ${editing && meta.editorAction === "update" ? h.accountForm() : ""}
        ${editing && meta.editorAction === "delete" ? `<div class="tm-acc-confirm tm-controls">
          <strong>${h.t("Hesap silinsin mi?", "Delete account?")}</strong>
          <button type="button" class="tm-btn tm-primary" data-action="confirm" ${disabled}>${h.t("Sil", "Delete")}</button>
          <button type="button" class="tm-btn" data-action="cancel">${h.t("İptal", "Cancel")}</button>
        </div>` : ""}
        ${claude
          ? (typeof h.claudePlanRow === "function" ? h.claudePlanRow(account, meta) : h.plan(account))
          : (typeof h.codexPlanRow === "function" ? h.codexPlanRow(account) : h.plan(account))}
        <div class="tm-quotas" data-tm-part="quotas">${h.quota(account, "5h", provider, true)}${h.quota(account, "7d", provider, true)}</div>
        ${claude && editing && meta.editorAction === "limits" && typeof h.limitsForm === "function" ? h.limitsForm() : ""}
      </div>`;
    },

    overviewLayout(data, h) {
      return `<div class="tm-washi-spread">
        <div class="tm-washi-wing-left">
          <div class="tm-washi-wing-bar">
            <span class="tm-washi-wing-idx">01 · ${h.t("SİCİL", "LEDGER")}</span>
            <span class="tm-washi-wing-title">${h.t("Son Etkinlik", "Recent Activity")}</span>
          </div>
          ${h.overviewRecentSection()}
        </div>
        <div class="tm-washi-wing-right">
          <div class="tm-washi-wing-bar">
            <span class="tm-washi-wing-idx">02 · ${h.t("MÜHÜR", "HANKO")}</span>
            <span class="tm-washi-wing-title">${h.t("Sağlayıcılar", "Providers")}</span>
          </div>
          ${h.overviewProvidersSection(data.counts)}
        </div>
      </div>
      ${h.overviewActiveSection(data.activeRows)}
      ${data.hasCross ? h.overviewCrossSection() : ""}`;
    }
  });
})();
