(() => {
  "use strict";

  function tabBar({ visibleTabs, active, counts }, h) {
    return visibleTabs.map((key, index) => `
      <button type="button" class="tm-tab" draggable="true" data-drag="tab"
        data-tab="${h.esc(key)}" aria-keyshortcuts="${index + 1}"${key === active ? ' aria-current="page"' : ""}>
        <kbd class="tm-kbd" aria-hidden="true">${index + 1}</kbd>
        <span class="tm-tab-label">${h.esc(h.label(key))}</span>${h.live(counts[key])}
      </button>`).join("");
  }

  function overviewLayout({ counts, activeRows, visibleProviders, hasCross }, h) {
    return `
      <aside class="tm-graphite-rail">
        <div class="tm-section-head">
          <h2>${h.t("Sağlayıcılar", "Providers")} <span class="tm-tag">${visibleProviders.length}</span></h2>
        </div>
        ${h.overviewProvidersSection(counts)}
      </aside>
      <div class="tm-graphite-main">
        ${h.overviewActiveSection(activeRows)}
        ${hasCross ? h.overviewCrossSection() : ""}
        ${h.overviewRecentSection()}
      </div>`;
  }

  // The shared meter hook passes enriched options separately from the helpers.
  function renderMeter(value, { kind, level, span }, h) {
    const pct = h.clamp(value);
    const windowAttr = span ? ` data-tm-span="${h.esc(span)}"` : "";
    return `<span class="tm-meter" data-tm-part="meter" data-tm-kind="${h.esc(kind)}"
      data-tm-level="${h.esc(level)}"${windowAttr} data-tm-pct="${Math.round(pct)}"
      style="--tm-pct:${pct}%"><span></span></span>`;
  }

  function onRender({ workspace }) {
    workspace.querySelectorAll(".tm-card").forEach(card => card.classList.add("acc-mod"));
    const input = workspace.querySelector("input.tm-search");
    if (!input || input.closest(".tm-graphite-search")) return;

    const box = document.createElement("span");
    box.className = "tm-graphite-search";
    const hint = document.createElement("kbd");
    hint.className = "tm-kbd";
    hint.setAttribute("aria-hidden", "true");
    hint.textContent = "/";
    input.setAttribute("aria-keyshortcuts", "/");
    input.before(box);
    box.append(input, hint);
  }

  function renderStatus(session, isRunning, h) {
    return isRunning
      ? `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="running" style="color:var(--green)">${h.dot}${h.t("ÇALIŞIYOR", "RUNNING")}</span>`
      : `<span class="tm-status tm-dim" data-tm-part="status" data-tm-state="idle">${h.t("BOŞTA", "IDLE")}</span>`;
  }

  window.TMProviderSkins.register("02", { tabBar, overviewLayout, renderMeter, renderStatus, onRender });

  // Resolve shortcuts from the live bar so reordering or hiding tabs also updates their keys.
  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.isComposing || event.repeat || event.altKey ||
        event.ctrlKey || event.metaKey || !/^[1-4/]$/.test(event.key) ||
        event.target.isContentEditable || event.target.closest("input, textarea, select") ||
        window.__agDndDragging || document.querySelector(
          '[data-tm-host="modal"]:not([hidden]), [data-tm-host="drawer"]:not([hidden]), #drawerBackdrop.open'
        )) return;

    const bar = document.querySelector('[data-tm-theme="02"][data-tm-host="bar"]');
    if (!bar) return;
    if (event.key === "/") {
      if (!(bar.dataset.tmActiveTab === "codex" || bar.dataset.tmActiveTab === "claude")) return;
      const input = document.querySelector('[data-tm-host="workspace"] .tm-search');
      if (!input) return;
      event.preventDefault();
      input.focus();
    } else if (!bar.hidden) {
      const tab = bar.querySelector(`button.tm-tab[aria-keyshortcuts="${event.key}"]`);
      if (!tab) return;
      event.preventDefault();
      tab.click();
    }
  }, true);
})();
