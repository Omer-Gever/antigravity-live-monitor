(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  const tags = { overview: "SYS-00", antigravity: "TR-01", codex: "TR-02", claude: "TR-03" };
  const codes = { antigravity: "AG", codex: "CDX", claude: "CLD" };
  const feeder = i => "Q" + String(i + 1).padStart(2, "0");

  // The two rails continue across adjoining SVG cells. Keep the switchgear at
  // native pixel size while letting the distance between feeders vary.
  function breaker(action, label, code, reading, closed) {
    return `<svg class="tm-breaker" width="100%" height="102">
      <g class="tm-contact" role="button" tabindex="0" ${action} aria-label="${label}" data-closed="${closed}">
        <title>${label}</title>
        <rect width="100%" height="100%" fill="transparent"/>
        <line class="tm-supply" y1="9" x2="100%" y2="9"/>
        <line class="tm-return" y1="93" x2="100%" y2="93"/>
        <g class="tm-switchgear">
          <path class="tm-supply" d="M0 9V21"/>
          <path class="tm-conductor" d="M0 21${closed ? "V39" : "L-12 36"} M0 39V93"/>
          ${closed ? '<rect x="-3" y="27" width="6" height="6" fill="currentColor"/>' : ""}
          <circle cy="9" r="3.5" class="tm-supply"/>
          <circle cy="21" r="2.5"/><circle cy="39" r="2.5"/>
          <circle cy="93" r="3.5" fill="currentColor"/>
          <rect class="tm-readout" x="-45" y="47" width="90" height="35"/>
        </g>
        <text class="tm-breaker-code" x="50%" y="61" text-anchor="middle">${code}</text>
        <text class="tm-breaker-reading" x="50%" y="75" text-anchor="middle">${reading}</text>
      </g>
    </svg>`;
  }

  // On a shared account the estimated remainder is an upper bound. An exact 0% from Claude is still a fact.
  function remaining(account, provider, h) {
    const q = h.quotaInfo(account, "5h", provider), left = h.num(q.value);
    const estimated = provider === "antigravity" || (provider === "claude" && !(q.source === "exact" && left === 0));
    return { left, bound: left != null && account?.sharedAccountEffective === true && estimated ? "≤" : "" };
  }

  // "overview" draws one breaker per provider. "codex" and "claude" draw one per account.
  function bus(data, h, mode = "overview") {
    const accountBus = mode === "codex" || mode === "claude";
    const nodes = accountBus ? data.accounts.map((a, i) => {
      const selected = a.id === data.activeAccount.id;
      const state = selected ? h.t("KAPALI", "CLOSED") : h.t("AÇIK", "OPEN");
      const action = `data-action="switch" data-account="${h.esc(a.id)}" aria-pressed="${selected}" aria-disabled="${data.saving}"`;
      // Claude feeders also read the 5h remainder. Whole numbers fit the fixed 90px plate.
      const { left, bound } = mode === "claude" ? remaining(a, "claude", h) : { left: null };
      const reading = left == null ? state : `${state} ${bound}${h.pct(Math.round(left))}`;
      return breaker(action, h.esc(`${feeder(i)} · ${a.name} · ${reading}`), feeder(i), reading, selected);
    }) : data.visibleProviders.map(key => {
      const count = data.counts[key] || 0;
      const { left, bound } = key === "claude" && !h.claudeReady() ? { left: null, bound: "" }
        : remaining(data.activeAccounts[key], key, h);
      const label = `${h.label(key)} · ${bound}${h.pct(left)} · ${count} ${h.t("çalışan", "running")}`;
      return breaker(`data-tab="${key}"`, h.esc(label), tags[key] + " " + codes[key],
        `${bound}${h.pct(left)} / ${count}`, count > 0);
    });
    if (!nodes.length) return "";
    const source = { codex: "CODEX BUS", claude: "CLAUDE BUS" }[mode] || "HOST TELEMETRY";
    const legend = mode === "claude" ? h.t("Şalterle hesap seç / 5s kalan", "Select account with breaker / 5h remaining")
      : accountBus ? h.t("Şalterle hesap seç", "Select account with breaker")
      : h.t("5s kalan / Çalışan oturum", "5h remaining / Running sessions");
    const rows = [];
    // Split large cabinets evenly so the last feeder never sits alone.
    const size = Math.ceil(nodes.length / Math.ceil(nodes.length / 7));
    for (let i = 0; i < nodes.length; i += size) {
      rows.push(`<div class="tm-bus-bank">
        <svg class="tm-bus-label" width="108" height="102" aria-hidden="true">
          <path class="tm-supply" d="M108 9H12V37"/>
          <path class="tm-return" d="M108 93H12V65"/>
          <circle cx="12" cy="45" r="8"/><circle cx="12" cy="57" r="8"/>
          <text x="24" y="25">BARA-100</text><text x="24" y="84">BARA-200</text>
        </svg>
        <div class="tm-bus-nodes">${nodes.slice(i, i + size).join("")}</div>
      </div>`);
    }
    return `<div class="tm-mimic" role="group" aria-label="${source}">
      <div class="tm-between tm-controls"><strong>${source}</strong><span>${legend}</span></div>
      ${rows.join("")}</div>`;
  }

  function breakerKey(event) {
    if (!["Enter", " "].includes(event.key) || !event.target.matches(".tm-contact")) return;
    event.preventDefault();
    if (!event.repeat && event.target.getAttribute("aria-disabled") !== "true") {
      event.target.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    }
  }

  window.TMProviderSkins.register("15", {
    tabBar({ visibleTabs, active, counts }, h) {
      return visibleTabs.map(key => `<button type="button" class="tm-tab" draggable="true" data-drag="tab"
        data-tab="${key}" ${key === active ? 'aria-current="page"' : ""}>
        <span class="tm-station">[${tags[key]}]</span><span class="tm-tab-label">${h.label(key)}</span>${h.live(counts[key])}
      </button>`).join("");
    },
    overviewLayout(data, h) {
      return `${bus(data, h, "overview")}
        ${h.overviewProvidersSection(data.counts)}
        <div class="tm-hmi-split">
          <div>${h.overviewActiveSection(data.activeRows)}${data.hasCross ? h.overviewCrossSection() : ""}</div>
          ${h.overviewRecentSection()}
        </div>`;
    },
    codexLayout(data, h) {
      const kpis = typeof h.codexKpiSection === "function" ? h.codexKpiSection() : "";
      return bus(data, h, "codex") + kpis + h.codexAccountsSection() + h.codexSessionsSection();
    },
    claudeLayout(data, h) {
      if (!h.claudeReady()) return h.defaultClaudeView();
      const kpis = typeof h.claudeKpiSection === "function" ? h.claudeKpiSection() : "";
      return bus(data, h, "claude") + kpis + h.claudeAccountsSection() + h.claudeSessionsSection();
    },
    renderMeter(value, opts, h) {
      // Snap the fill to complete blocks, retaining the measured percentage.
      const p = h.clamp(value);
      const blocks = Math.round(p / 10);
      return `<span class="tm-meter tm-process" data-tm-part="meter" data-tm-kind="${h.esc(opts.kind)}"
        data-tm-level="${h.esc(opts.level)}" data-tm-pct="${p}"${opts.span ? ` data-tm-span="${h.esc(opts.span)}"` : ""}>
        <span style="width:${blocks * 10}%"></span></span>`;
    },
    renderStatus(session, isRunning, h) {
      return `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="${isRunning ? "running" : "idle"}">
        ${isRunning ? h.dot + h.t("AKTİF", "RUN") : h.t("BOŞTA", "IDLE")}</span>`;
    },
    renderAccountCard(account, index, count, meta, h) {
      // Keep the shared editor, drag handle and confirmation controls intact.
      return h.defaultAccountCard(account, index, count, meta?.provider).replace(
        'data-tm-part="account-head"', `data-tm-part="account-head" data-bay="${feeder(index)}"`);
    },
    onRender({ workspace }) {
      workspace.addEventListener("keydown", breakerKey);
      workspace.querySelector(".tm-accounts")?.classList.add("feeder-grid");
      // The panel survives live search, which replaces the table itself.
      workspace.querySelector("[data-sessions]")?.classList.add("isa-grid");
      workspace.querySelectorAll('[data-tm-part="provider-card"]').forEach(card => {
        card.dataset.bay = "TR-" + codes[card.dataset.tab];
      });
    }
  });
})();
