/* Token Monitor v3 · Theme 07 — Desktop System Monitor / macOS Native JS Skin */
(() => {
  "use strict";
  if (!window.TMProviderSkins) return;

  window.TMProviderSkins.register("07", {
    renderStatus(session, isRunning, h) {
      return isRunning
        ? `<span class="tm-status tm-inline" data-tm-part="status" data-tm-state="running" style="color:var(--green)">${h.dot}${h.t("Çalışıyor", "Running")}</span>`
        : `<span class="tm-status tm-dim" data-tm-part="status" data-tm-state="idle">${h.t("Boşta", "Idle")}</span>`;
    },

    tabBar(data, h) {
      const tabs = data.visibleTabs.map(key => {
        const isActive = key === data.active;
        const count = data.counts[key] || 0;
        const liveDot = count > 0 ? `<span class="tm-dot" aria-hidden="true"></span>` : "";
        const countTag = key !== "overview"
          ? `<span class="tm-tab-count">${h.esc(count)}</span>`
          : (count > 0 ? `<span class="tm-tab-count">${h.esc(count)}</span>` : "");
        return `<button type="button" class="tm-tab" data-tab="${h.esc(key)}" draggable="true" data-drag="tab" ${isActive ? 'aria-current="page"' : ""}>${liveDot}<span>${h.esc(h.label(key))}</span>${countTag}</button>`;
      }).join("");
      return `<div class="tm-macos-seg" role="tablist" aria-label="${h.t("Sağlayıcılar", "Providers")}">${tabs}</div>`;
    },

    overviewLayout(data, h) {
      const totalRunning = data.activeRows.length;
      const modeText = document.documentElement.getAttribute("data-theme") === "light"
        ? h.t("Açık Görünüm", "Light Appearance")
        : h.t("Koyu Görünüm", "Dark Appearance");
      return `<aside class="tm-macos-sidebar" aria-label="${h.t("Kaynak Listesi", "Source List")}">
        <div class="tm-macos-sb-head">
          <span>${h.t("Kaynaklar", "Sources")}</span>
          <span class="tm-mono">${h.esc(data.visibleProviders.length)}</span>
        </div>
        ${h.overviewProvidersSection(data.counts)}
        <div class="tm-macos-sb-foot">
          <span>${h.esc(modeText)}</span>
          <span class="tm-mono">${h.esc(totalRunning)} ${h.t("aktif", "active")}</span>
        </div>
      </aside>
      <div class="tm-macos-main">
        <div class="tm-macos-stage">
          ${h.overviewActiveSection(data.activeRows)}
          ${data.hasCross ? h.overviewCrossSection() : ""}
        </div>
        <div class="tm-macos-dock">
          ${h.overviewRecentSection()}
        </div>
      </div>`;
    }
  });
})();
