(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const chapter = { overview: "I", antigravity: "II", codex: "III", claude: "IV" };
  const sectionNumber = n => `<span class="sec-num">§ ${n}.</span>`;
  const note = (index, body) => `<div class="sidenote"><sup class="sidenote-num">${index}</sup>${body}</div>`;

  function monograph(main, margin, h) {
    return `<div class="tufte-grid tm-monograph">
      <main class="main-prose">${main}</main>
      <aside class="margin-column" aria-label="${h.t("Kenar notları", "Sidenotes")}">${margin}</aside>
    </div>`;
  }

  // Only replace the heading text. Counters, data-param, form and table hooks stay intact.
  function section(html, n, title) {
    return html.replace(/(<h2\b[^>]*>)[^<]*/, (_, start) => `${start}${sectionNumber(n)} ${title} `);
  }

  function recentNotes(data, h) {
    const { visibleProviders, recentByProvider, hasCross, crossSummary, crossRuns } = data;
    const recent = visibleProviders.map((key, i) => note(i + 1, `
      <div data-tm-provider="${key}" data-tm-part="recent-provider">
        <h3>${h.label(key)}</h3>
        ${recentByProvider[key].map(s => h.sessionButton(key, s, true)).join("") ||
          h.empty(h.t("Henüz oturum yok", "No sessions yet"))}
      </div>`)).join("");
    let split = "";
    if (hasCross) {
      const sum = field => crossRuns.reduce((n, run) => n + (h.num(run[field]) ?? 0), 0);
      const cdx = h.num(crossSummary.codexTokens) ?? sum("codexTokens");
      const cld = h.num(crossSummary.claudeTokens) ?? sum("claudeTokens");
      const total = h.num(crossSummary.combinedTokens) ?? (cdx + cld + sum("antigravityTokens"));
      const share = (known, tokens) => h.num(known) ?? (total > 0 ? 100 * tokens / total : null);
      const cdxShare = share(crossSummary.overallCodexSharePct, cdx);
      const cldShare = share(crossSummary.overallClaudeSharePct, cld) ?? 0;
      split = note(visibleProviders.length + 1, `<h3 data-param="cross_split">${h.t("Ortak çalışmalarda token payı", "Token share across joint runs")}</h3>
        <span class="tm-number">${cdxShare == null ? "—" : h.splitText(100 - cdxShare - cldShare, cdxShare, cldShare)}</span>`);
    }
    return `<section class="tm-section" data-tm-region="overview-recent">
      <div class="tm-section-head" data-tm-part="section-head"><h2>${h.t("Son etkinlik", "Recent activity")}</h2></div>
      <div data-tm-part="recent-grid" data-cols="${visibleProviders.length}">${recent}</div>
    </section>${split}`;
  }

  // The first three notes read the same for either ledger. Provider notes follow them.
  function ledgerNotes({ accounts, sessions }, active, rollup, h) {
    const running = sessions.filter(h.running).length;
    return [
      note(1, `<h3>${h.t("Aktif hesap", "Active account")}</h3>
        <p>${h.esc(active?.name || "—")} · <span class="tm-number">${active ? 1 : 0} / ${h.fmt(accounts.length)}</span></p>`),
      note(2, `<h3 data-param="col_status">${h.t("Çalışan oturumlar", "Running sessions")}</h3>
        <p class="tm-number">${h.fmt(running)} / ${h.fmt(sessions.length)}</p>`),
      note(3, `<h3 data-param="${rollup}">${h.t("Kümülatif token", "Cumulative tokens")}</h3>
        <p class="tm-equation">Σ = ${h.t("ana oturum + tüm alt ajanlar", "parent session + all subagents")}</p>
        <p>${h.t("Alt satırlar toplama dahildir.", "The total already includes the child rows.")}</p>`)
    ].join("");
  }

  const ledgerAccount = data => data.accounts.find(a => a.id === data.activeAccount.id);

  function codexNotes(data, h) {
    const active = ledgerAccount(data), sync = active && h.accountLastSync(active);
    return ledgerNotes(data, active, "col_sigma_rollup", h) +
      note(4, `<h3>${h.t("Yerel kayıtlar", "Local records")}</h3>
        <p>${h.t("Kota değerleri diskteki son JSONL kaydından okunur.", "Quota readings come from the latest local JSONL record.")}</p>
        ${sync || h.t("Henüz kota kaydı yok.", "No quota record yet.")}`);
  }

  function claudeNotes(data, h) {
    const active = ledgerAccount(data);
    const threshold = h.pct(h.num(active?.warnThresholdPct) ?? 15);
    return ledgerNotes(data, active, "claude_subagents", h) +
      note(4, `<h3 data-param="claude_quota_warn">${h.t("Uyarı eşiği", "Warning threshold")}</h3>
        <p class="tm-equation">${h.t("kalan", "remaining")} ≤ <span class="tm-number">${threshold}</span></p>
        <p>${h.t("Kalan kota bu sınıra inince düşük kota uyarısı gösterilir.", "A low-quota warning is shown once the remaining quota reaches this limit.")}</p>`) +
      note(5, `<h3 data-param="claude_calibration">${h.t("Yerel kalibrasyon", "Local calibration")}</h3>
        <p>${h.t("Kalan yüzde yerel token bütçesinden tahmin edilir. Bir gözlem girdiyseniz hesap ona göre düzeltilir.",
          "The remaining share is estimated from the local token budget and corrected by any observation you enter.")}</p>`);
  }

  window.TMProviderSkins.register("12", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map(key => `<button type="button" class="tm-tab" draggable="true" data-drag="tab"
        data-tab="${key}" ${key === active ? 'aria-current="page"' : ""}>
        <span>§ ${chapter[key]}.</span><span class="tm-tab-label">${h.label(key)}</span>${h.live(counts[key])}
      </button>`).join("");
    },

    overviewLayout(data, h) {
      const abstract = `<div class="tm-abstract">
        <div class="tm-section-head" data-tm-part="section-head">
          <h2 data-param="provider_overview">${sectionNumber(1)} ${h.t("Sağlayıcıların nicel özeti", "Provider quantitative abstract")}</h2>
        </div>${h.overviewProvidersSection(data.counts)}</div>`;
      const active = section(h.overviewActiveSection(data.activeRows), 2, h.t("Aktif oturumlar", "Active sessions"));
      const cross = data.hasCross ? section(h.overviewCrossSection(), 3, h.t("Sağlayıcılar arası dağılım", "Cross-provider attribution")) : "";
      return monograph(abstract + active + cross, recentNotes(data, h), h);
    },

    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      const kpiHtml = kpis ? section(kpis, 1, h.t("Özet göstergeler", "Summary figures")) : "";
      const n = kpis ? 2 : 1;
      const accounts = section(h.codexAccountsSection(), n, h.t("Codex hesapları", "Codex accounts"));
      const sessions = section(h.codexSessionsSection(), n + 1, h.t("Oturum sicili", "Session ledger"));
      return monograph(kpiHtml + accounts + sessions, codexNotes(data, h), h);
    },

    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      const kpiHtml = kpis ? section(kpis, 1, h.t("Özet göstergeler", "Summary figures")) : "";
      const n = kpis ? 2 : 1;
      const accounts = section(h.claudeAccountsSection(), n, h.t("Claude hesapları", "Claude accounts"));
      const sessions = section(h.claudeSessionsSection(), n + 1, h.t("Oturum sicili", "Session ledger"));
      return monograph(kpiHtml + accounts + sessions, claudeNotes(data, h), h);
    },

    renderMeter(value, opts, h) {
      const p = h.clamp(value);
      const point = h.num(value) == null ? "" : `
        <line x1="0" x2="${p}%" y1="7" y2="7" stroke="var(--ink)" stroke-width="2.5"/>
        <circle cx="${p}%" cy="7" r="2.5" fill="currentColor"/>`;
      return `<span class="tm-meter tm-range" data-tm-part="meter" data-tm-pct="${p}"
        data-tm-kind="${h.esc(opts.kind)}" data-tm-level="${h.esc(opts.level)}"
        ${opts.span ? `data-tm-span="${h.esc(opts.span)}"` : ""} aria-hidden="true">
        <svg width="100%" height="14">
          <g stroke="var(--hairline)" stroke-width="1" shape-rendering="crispEdges">
            <line x2="100%" y1="7" y2="7"/>
            <line x1="0" x2="0" y1="3" y2="11"/>
            <line x1="50%" x2="50%" y1="4" y2="10"/>
            <line x1="100%" x2="100%" y1="3" y2="11"/>
          </g>${point}
        </svg></span>`;
    },

    renderStatus(session, isRunning, h) {
      return `<span class="tm-status" data-tm-part="status" data-tm-state="${isRunning ? "running" : "idle"}">
        ${isRunning ? h.t("Çalışıyor", "Running") : h.t("Boşta", "Idle")}</span>`;
    },

    renderAccountCard(a, index, count, meta, h) {
      const { selected, saving, editorAction, provider = "codex" } = meta;
      const claude = provider === "claude";
      const disabled = saving ? "disabled" : "";
      const roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][index] || String(index + 1);
      const action = (name, label, cls = "") => `<button type="button" class="tm-btn tm-btn-xs${cls}" data-action="${name}" ${disabled}>${label}</button>`;
      const planRow = claude
        ? (typeof h.claudePlanRow === "function" ? h.claudePlanRow(a, meta) : h.plan(a))
        : (typeof h.codexPlanRow === "function" ? h.codexPlanRow(a) : h.plan(a));
      return `<div class="tm-account-line acc-item${selected ? " tm-selected" : ""}" data-account="${h.esc(a.id)}"
        data-tm-selected="${selected}" data-tm-index="${index + 1}" data-tm-part="account-card"${
          claude ? ` data-tm-provider="claude" data-tm-below-threshold="${!!a.belowThreshold}"` : ""}>
        <div class="tm-acc-head acc-name-cell" data-tm-part="account-head">
          <div class="tm-acc-title-wrap">
            <button class="tm-grip roman-idx" draggable="true" data-drag="account" aria-label="${h.t("Hesabı sırala", "Reorder account")}" ${disabled}>
              ${h.icon("grip")}${roman}.</button>
            <button class="tm-name acc-title tm-cut" data-action="update" title="${h.t("Yeniden adlandır", "Rename")}" ${disabled}>${h.esc(a.name)}</button>
          </div>
          <div class="tm-acc-actions" data-tm-part="account-actions">
            ${action("update", h.t("Ad", "Ren"))}
            ${selected ? `<em class="tm-acc-active-pill" data-tm-part="active-seal">${h.t("Aktif", "Active")}</em>` : action("switch", h.t("Aktif Yap", "Use"))}
            ${count > 1 ? action("delete", "×", " tm-btn-del") : ""}
          </div>
        </div>
        ${editorAction === "update" ? h.accountForm() : ""}
        ${editorAction === "delete" ? `<div class="tm-controls"><strong>${h.t("Silinsin mi?", "Delete?")}</strong>
          ${action("confirm", h.t("Sil", "Delete"))}${action("cancel", h.t("İptal", "Cancel"))}</div>` : ""}
        ${planRow}
        <div class="tm-quotas" data-tm-part="quotas">${h.quota(a, "5h", provider, true)}${h.quota(a, "7d", provider, true)}</div>
        ${claude ? h.claudeAccountControls(a, meta) : ""}
      </div>`;
    },

    onRender({ workspace }) {
      workspace.querySelector(".tm-accounts")?.classList.add("booktabs-top", "booktabs-bottom");
      workspace.querySelector(".tm-sessions")?.classList.add("booktabs");
    }
  });
})();
