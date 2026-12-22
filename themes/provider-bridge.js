/* Token Monitor · Synchronous provider projection bridge for native themes (01..20). */
(() => {
  "use strict";
  if (window.__TM_BRIDGE && window.__TM_BRIDGE.__loaded) return;

  const VALID_PROVIDERS = ["antigravity", "codex", "claude"];
  const MULTIPLEX_PATHS = [
    "/api/snapshot",
    "/api/conversation/",
    "/api/accounts/",
    "/api/quota/",
    "/api/observations/"
  ];
  const EXCLUDE_PREFIXES = ["/api/codex/", "/api/claude/", "/api/ui/", "/api/providers/", "/api/settings/"];

  function readStorage(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  }
  function getLang() {
    const raw = window.AG_I18N?.getLang?.() || readStorage("ag_lang") || document.documentElement.lang || "tr";
    return /^en\b/i.test(raw) ? "en" : "tr";
  }

  let activeProvider = "antigravity";
  const savedTab = readStorage("tm_active_tab");
  if (savedTab === "codex" || savedTab === "claude") activeProvider = savedTab;

  document.documentElement.dataset.tmActiveProvider = activeProvider;

  const nativeFetch = window.fetch.bind(window);
  const NativeEventSource = window.EventSource;
  let lastRange = "7d";
  let switchSeq = 0;
  let lastSnapshotPromise = Promise.resolve(null);
  let lastSnapshotText = null;
  let lastSnapshotProvider = null;

  function parseRelativeUrl(input) {
    try {
      const raw = typeof input === "string" ? input : (input && typeof input.url === "string" ? input.url : "");
      if (!raw) return null;
      const u = new URL(raw, window.location.origin);
      if (u.origin !== window.location.origin) return null;
      return u;
    } catch {
      return null;
    }
  }

  function shouldMultiplex(urlObj) {
    if (!urlObj) return false;
    const p = urlObj.pathname;
    if (EXCLUDE_PREFIXES.some(prefix => p.startsWith(prefix))) return false;
    return MULTIPLEX_PATHS.some(prefix => p === prefix || p.startsWith(prefix));
  }

  function withProviderParam(urlObj, provider) {
    const next = new URL(urlObj.toString());
    if (!next.searchParams.has("provider")) {
      next.searchParams.set("provider", provider);
    }
    return next.pathname + next.search + next.hash;
  }

  function updateLastRange(urlObj) {
    const r = urlObj?.searchParams?.get("range");
    if (r) lastRange = r;
  }

  // Wrap window.fetch to multiplex relative theme API calls onto activeProvider.
  window.fetch = function bridgedFetch(input, init) {
    const urlObj = parseRelativeUrl(input);
    if (!shouldMultiplex(urlObj)) return nativeFetch(input, init);

    updateLastRange(urlObj);
    const explicitProvider = urlObj.searchParams.get("provider");
    const targetProvider = explicitProvider || activeProvider;
    const rewrittenUrl = withProviderParam(urlObj, targetProvider);

    const nextInit = init ? { ...init } : {};
    const headers = new Headers(
      nextInit.headers || (typeof Request !== "undefined" && input instanceof Request ? input.headers : undefined)
    );
    if (!headers.has("X-TM-Provider")) {
      headers.set("X-TM-Provider", targetProvider);
    }
    nextInit.headers = headers;

    const reqSeq = switchSeq;
    const isImplicitSnapshot = !explicitProvider && urlObj.pathname === "/api/snapshot";

    let promise;
    if (typeof Request !== "undefined" && input instanceof Request) {
      const req = new Request(rewrittenUrl, input);
      promise = nativeFetch(req, nextInit);
    } else {
      promise = nativeFetch(rewrittenUrl, nextInit);
    }

    if (!isImplicitSnapshot) return promise;

    // Guard against a late /api/snapshot response from a previous provider overwriting the newly active tab.
    return promise.then(res => {
      if (reqSeq !== switchSeq || targetProvider !== activeProvider) {
        const currentUrl = withProviderParam(urlObj, activeProvider);
        const retryHeaders = new Headers(nextInit.headers);
        retryHeaders.set("X-TM-Provider", activeProvider);
        return nativeFetch(currentUrl, { ...nextInit, headers: retryHeaders, cache: "no-store" });
      }
      return res;
    });
  };

  function payloadMatchesActive(rawData) {
    if (typeof rawData !== "string" || !rawData) return true;
    try {
      const parsed = JSON.parse(rawData);
      if (parsed && parsed.activeProvider && parsed.activeProvider !== activeProvider) {
        return false;
      }
    } catch { /* Non-JSON payload passes through. */ }
    return true;
  }

  // Track active theme EventSource instances so setProvider() can push instant snapshots and swap streams.
  const activeStreams = new Set();

  function createProxyEventSource(rawUrl, config) {
    const parsed = parseRelativeUrl(rawUrl);
    const isEvents = parsed && parsed.pathname === "/api/events";
    const isExplicitProvider = !!(parsed && parsed.searchParams.has("provider"));
    if (!isEvents || isExplicitProvider || typeof NativeEventSource !== "function") {
      return new NativeEventSource(rawUrl, config);
    }

    updateLastRange(parsed);
    // listeners: Map<eventType, Map<originalFn, { wrapped, opts }>>
    const listeners = new Map();
    let real = null;
    let realGen = 0;
    let closed = false;
    let onopenHandler = null;
    let onmessageHandler = null;
    let onerrorHandler = null;

    function wrapListener(type, fn, boundGen) {
      if (type !== "snapshot" && type !== "message") {
        return function guardedOther(ev) {
          if (closed || boundGen !== realGen) return;
          return fn.call(proxy, ev);
        };
      }
      return function guardedSnapshot(ev) {
        if (closed || boundGen !== realGen) return;
        if (!payloadMatchesActive(ev?.data)) return;
        return fn.call(proxy, ev);
      };
    }

    const proxy = {
      CONNECTING: 0,
      OPEN: 1,
      CLOSED: 2,
      get readyState() { return closed ? 2 : (real ? real.readyState : 0); },
      get url() { return real ? real.url : rawUrl; },
      get withCredentials() { return real ? real.withCredentials : !!(config && config.withCredentials); },
      get onopen() { return onopenHandler; },
      set onopen(fn) {
        onopenHandler = typeof fn === "function" ? fn : null;
        if (real) {
          const gen = realGen;
          real.onopen = onopenHandler ? (ev => { if (!closed && gen === realGen) onopenHandler.call(proxy, ev); }) : null;
        }
      },
      get onmessage() { return onmessageHandler; },
      set onmessage(fn) {
        onmessageHandler = typeof fn === "function" ? fn : null;
        if (real) {
          const gen = realGen;
          real.onmessage = onmessageHandler
            ? (ev => { if (!closed && gen === realGen && payloadMatchesActive(ev?.data)) onmessageHandler.call(proxy, ev); })
            : null;
        }
      },
      get onerror() { return onerrorHandler; },
      set onerror(fn) {
        onerrorHandler = typeof fn === "function" ? fn : null;
        if (real) {
          const gen = realGen;
          real.onerror = onerrorHandler ? (ev => { if (!closed && gen === realGen) onerrorHandler.call(proxy, ev); }) : null;
        }
      },
      addEventListener(type, fn, opts) {
        if (typeof fn !== "function") return;
        let map = listeners.get(type);
        if (!map) {
          map = new Map();
          listeners.set(type, map);
        }
        const wrapped = wrapListener(type, fn, realGen);
        map.set(fn, { wrapped, opts });
        if (real) real.addEventListener(type, wrapped, opts);
        // If a provider switch already fetched a fresh snapshot before this listener attached, replay it immediately.
        if ((type === "snapshot" || type === "message") && lastSnapshotText && lastSnapshotProvider === activeProvider) {
          const snapText = lastSnapshotText;
          const seqAtAttach = switchSeq;
          queueMicrotask(() => {
            if (closed || seqAtAttach !== switchSeq || !payloadMatchesActive(snapText)) return;
            try { fn.call(proxy, new MessageEvent(type, { data: snapText })); } catch { /* ignore */ }
          });
        }
      },
      removeEventListener(type, fn, opts) {
        const map = listeners.get(type);
        if (!map) return;
        const entry = map.get(fn);
        map.delete(fn);
        if (real && entry) real.removeEventListener(type, entry.wrapped, opts ?? entry.opts);
      },
      dispatchEvent(ev) {
        return real ? real.dispatchEvent(ev) : false;
      },
      close() {
        closed = true;
        realGen++;
        activeStreams.delete(streamRecord);
        if (real) {
          try { real.close(); } catch { /* ignore */ }
          real = null;
        }
      }
    };

    function bindReal(provider) {
      if (closed) return;
      realGen++;
      const gen = realGen;
      if (real) {
        const prev = real;
        real = null;
        try { prev.onopen = prev.onmessage = prev.onerror = null; prev.close(); } catch { /* ignore */ }
      }
      const nextUrl = withProviderParam(parsed, provider);
      const es = config !== undefined ? new NativeEventSource(nextUrl, config) : new NativeEventSource(nextUrl);
      real = es;
      if (onopenHandler) es.onopen = ev => { if (!closed && gen === realGen) onopenHandler.call(proxy, ev); };
      if (onmessageHandler) es.onmessage = ev => { if (!closed && gen === realGen && payloadMatchesActive(ev?.data)) onmessageHandler.call(proxy, ev); };
      if (onerrorHandler) es.onerror = ev => { if (!closed && gen === realGen) onerrorHandler.call(proxy, ev); };
      for (const [type, map] of listeners.entries()) {
        for (const [fn, entry] of map.entries()) {
          const wrapped = wrapListener(type, fn, gen);
          entry.wrapped = wrapped;
          es.addEventListener(type, wrapped, entry.opts);
        }
      }
    }

    function emitSnapshot(jsonText) {
      if (closed || !payloadMatchesActive(jsonText)) return;
      const snapEvent = new MessageEvent("snapshot", { data: jsonText });
      const msgEvent = new MessageEvent("message", { data: jsonText });
      const snapListeners = listeners.get("snapshot");
      if (snapListeners && snapListeners.size > 0) {
        for (const fn of Array.from(snapListeners.keys())) {
          try { fn.call(proxy, snapEvent); } catch { /* ignore */ }
        }
      }
      const msgListeners = listeners.get("message");
      if (msgListeners && msgListeners.size > 0) {
        for (const fn of Array.from(msgListeners.keys())) {
          try { fn.call(proxy, msgEvent); } catch { /* ignore */ }
        }
      }
      if (typeof onmessageHandler === "function") {
        try { onmessageHandler.call(proxy, msgEvent); } catch { /* ignore */ }
      }
    }

    const streamRecord = {
      proxy,
      getRange: () => parsed.searchParams.get("range") || lastRange || "7d",
      reconnect: bindReal,
      emitSnapshot
    };

    activeStreams.add(streamRecord);
    bindReal(activeProvider);
    return proxy;
  }

  if (typeof NativeEventSource === "function") {
    function BridgedEventSource(url, config) {
      return createProxyEventSource(url, config);
    }
    BridgedEventSource.CONNECTING = 0;
    BridgedEventSource.OPEN = 1;
    BridgedEventSource.CLOSED = 2;
    BridgedEventSource.prototype = NativeEventSource.prototype;
    window.EventSource = BridgedEventSource;
  }

  function providerTitleText(provider) {
    const names = { antigravity: "Antigravity", codex: "Codex", claude: "Claude" };
    const name = names[provider] || "Antigravity";
    return getLang() === "en" ? `${name} Accounts` : `${name} Hesapları`;
  }

  function refreshHeadings() {
    const text = providerTitleText(activeProvider);
    const nodes = document.querySelectorAll("[data-tm-accounts-title]");
    for (const el of nodes) {
      if (el.children.length === 0) {
        if (el.textContent !== text) el.textContent = text;
      } else {
        // Update only the leading/non-empty text node so child count spans stay intact.
        let updated = false;
        for (const node of el.childNodes) {
          if (node.nodeType === 3 && node.nodeValue.trim()) {
            const leading = node.nodeValue.match(/^\s*/)[0];
            const trailing = node.nodeValue.match(/\s*$/)[0];
            const nextVal = leading + text + (trailing || " ");
            if (node.nodeValue !== nextVal) node.nodeValue = nextVal;
            updated = true;
            break;
          }
        }
        if (!updated) {
          el.insertBefore(document.createTextNode(text + " "), el.firstChild);
        }
      }
    }
  }

  function isInThemeAccountContainer(node) {
    if (!node || !node.closest) return false;
    return !!(
      node.closest("#accountsGrid, #accountsContainer, #accountsList, #accGrid, #accountRack, #channelRack, .accounts-grid, .account-grid, .acc-matrix, .hanko-slips-grid, .account-items, .account-cards, .bay-grid, .channel-rack-pane, .account-strip") &&
      !node.closest("#tmProviderWorkspace, #tmProviderTabBar")
    );
  }

  function polishCodexDom() {
    refreshHeadings();
    if (!document.body) return;

    const isCodex = activeProvider === "codex";
    // Manage plan <select> disabled state cleanly when switching between Codex and AG/Claude.
    const planSelects = document.querySelectorAll(
      '#accountsGrid select, #accountsContainer select, #accountsList select, #accGrid select, #accountRack select, #channelRack select, .accounts-grid select, .account-grid select, .acc-matrix select, .hanko-slips-grid select, .account-items select, .account-cards select, .bay-grid select, .channel-rack-pane select'
    );
    for (const sel of planSelects) {
      if (sel.closest("#tmProviderWorkspace")) continue;
      if (isCodex) {
        if (!sel.disabled) {
          sel.disabled = true;
          sel.dataset.tmCodexDisabled = "1";
        }
      } else if (sel.dataset.tmCodexDisabled === "1") {
        sel.disabled = false;
        delete sel.dataset.tmCodexDisabled;
      }
    }

    if (!isCodex) return;

    // Clear duplicated .plan-cap-lbl text when it mirrors the card's disabled plan <select> text.
    const capLabels = document.querySelectorAll(".plan-cap-lbl");
    for (const lbl of capLabels) {
      if (lbl.closest("#tmProviderWorkspace")) continue;
      const card = lbl.closest(".account-card, .acc-card, [data-account-id], [data-acc-id]") || lbl.parentElement?.parentElement;
      const sel = card?.querySelector("select");
      const selText = sel?.selectedOptions?.[0]?.textContent?.trim().toLowerCase() || "";
      const lblText = lbl.textContent.trim().toLowerCase();
      if (selText && lblText && lblText === selText) {
        lbl.textContent = "";
      }
    }

    // Clean any " / 0" or "5s: 0 · 7g: 0" token cap artifacts rendered by themes for Codex accounts.
    const roots = document.querySelectorAll(
      "#accountsGrid, #accountsContainer, #accountsList, #accGrid, #accountRack, #channelRack, .accounts-grid, .account-grid, .acc-matrix, .hanko-slips-grid, .account-items, .account-cards, .bay-grid, .channel-rack-pane"
    );
    for (const root of roots) {
      if (root.closest("#tmProviderWorkspace")) continue;
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      let node;
      while ((node = walker.nextNode())) {
        const val = node.nodeValue;
        if (!val) continue;
        if (/\/\s*0(?:\b|(?=\s|$|\)))/.test(val)) {
          const cleaned = val.replace(/\s*\/\s*0(?=\s|$|\)|\b)/g, " token");
          if (cleaned !== val) node.nodeValue = cleaned;
        } else if (/^\s*(?:0\s*\/\s*5[sh]|5[sh]\s*:\s*0\s*[·•|/]\s*7[gd]\s*:\s*0|0\s*[·•|/]\s*0)\s*$/i.test(val)) {
          const parent = node.parentElement;
          if (parent && parent.children.length === 0) {
            parent.style.display = "none";
            parent.dataset.tmCodexHidden = "1";
          } else {
            node.nodeValue = "";
          }
        }
      }
    }
  }

  let polishScheduled = false;
  function schedulePolish() {
    if (polishScheduled) return;
    polishScheduled = true;
    queueMicrotask(() => {
      polishScheduled = false;
      polishCodexDom();
    });
  }

  function closeNativeDrawers() {
    // Only click a close trigger if its overlay/sheet/drawer is visibly open.
    const openSelectors = [
      ["#drawerBackdrop.open, #drawerBackdrop.is-open, #drawer.open, #drawer.is-open, #readingSheet.open, #readingSheet.is-open, #inspectorFaceplate.open, #inspectorFaceplate.is-open", "#drawerClose"],
      ["#sheetOverlay.open, #sheetOverlay.is-open, #sheetScrim.open, #sheetScrim.is-open", "#sheetCloseBtn"],
      ["#inspectorBackdrop.open, #inspectorDrawer.open, #inspectorPane.open", "#inspectorClose, #drawerClose"],
      ["#winInspector.open:not(.closed)", "#closeInspectorBtn"]
    ];
    for (const [openSel, closeSel] of openSelectors) {
      if (document.querySelector(openSel)) {
        const btn = document.querySelector(closeSel);
        if (btn) {
          try { btn.click(); } catch { /* ignore */ }
        }
      }
    }
  }

  function syncDockedInspector(seq, expectedProvider) {
    setTimeout(() => {
      if (seq !== switchSeq || expectedProvider !== activeProvider) return;
      const docked = document.querySelector("#inspectorPane, #detailPane, #winInspector, .inspector-pane, .inspector-dock");
      if (!docked || docked.offsetParent === null || docked.classList.contains("closed")) return;
      const firstRow = document.querySelector(
        "tbody tr[data-open-drawer], tbody tr[data-open-sheet], tbody tr[data-inspect-id], tbody tr[data-conv-id], tbody tr[data-id], tbody tr[data-row-id]"
      );
      if (!firstRow || firstRow.closest("#tmProviderWorkspace")) return;
      // Avoid toggling expand-only parent rows into collapsed state if a direct inspectable row exists.
      const rowId = firstRow.dataset.openDrawer || firstRow.dataset.openSheet || firstRow.dataset.inspectId ||
        firstRow.dataset.convId || firstRow.dataset.id || firstRow.dataset.rowId;
      if (rowId && (firstRow.dataset.hasKids === "1" || firstRow.dataset.toggleExpand || firstRow.dataset.toggleGroup)) {
        clickNativeRow(rowId);
      } else {
        firstRow.click();
      }
    }, 80);
  }

  function pushSnapshotForProvider(provider, seq, shouldSyncDocked = false) {
    const streamArr = Array.from(activeStreams);
    const range = streamArr.length ? streamArr[streamArr.length - 1].getRange() : (lastRange || "7d");
    const snapUrl = `/api/snapshot?range=${encodeURIComponent(range)}&provider=${encodeURIComponent(provider)}`;
    const req = nativeFetch(snapUrl, {
      cache: "no-store",
      headers: { "X-TM-Provider": provider }
    })
      .then(res => (res.ok ? res.text() : null))
      .then(text => {
        if (!text || seq !== switchSeq || provider !== activeProvider) return null;
        if (!payloadMatchesActive(text)) return null;
        lastSnapshotText = text;
        lastSnapshotProvider = provider;
        for (const stream of Array.from(activeStreams)) {
          stream.emitSnapshot(text);
        }
        schedulePolish();
        if (shouldSyncDocked) syncDockedInspector(seq, provider);
        try { return JSON.parse(text); } catch { return null; }
      })
      .catch(() => null);
    lastSnapshotPromise = req;
    return req;
  }

  function setProvider(provider) {
    const next = VALID_PROVIDERS.includes(provider) ? provider : "antigravity";
    const changed = next !== activeProvider;
    const seq = ++switchSeq;
    activeProvider = next;
    lastSnapshotText = null;
    lastSnapshotProvider = null;
    document.documentElement.dataset.tmActiveProvider = next;
    refreshHeadings();
    if (changed) {
      closeNativeDrawers();
      try { window.scrollTo(0, 0); } catch { /* ignore */ }
    }
    for (const stream of Array.from(activeStreams)) {
      stream.reconnect(next);
    }
    try {
      window.dispatchEvent(new CustomEvent("tm:provider-changed", { detail: { provider: next, seq } }));
    } catch { /* ignore */ }
    const promise = pushSnapshotForProvider(next, seq, changed);
    schedulePolish();
    return promise;
  }

  function clickNativeRow(convId) {
    const id = String(convId);
    const escapeAttr = v => (typeof CSS !== "undefined" && CSS.escape ? CSS.escape(v) : v.replace(/["\\]/g, "\\$&"));
    const selId = escapeAttr(id);

    // Direct inspect / open-drawer / open-sheet attributes
    const directSelectors = [
      `[data-open-drawer="${selId}"]`,
      `[data-open-sheet="${selId}"]`,
      `[data-inspect-id="${selId}"]`,
      `[data-conv-id="${selId}"]`,
      `[data-id="${selId}"]`,
      `tr[data-row-id="${selId}"]`
    ];
    for (const sel of directSelectors) {
      const row = document.querySelector(sel);
      if (row && !row.closest("#tmProviderWorkspace")) {
        if (row.dataset.hasKids === "1" || row.dataset.toggleExpand === id || row.dataset.toggleGroup === id) {
          row.click();
          const selfRow = document.querySelector(
            `[data-open-drawer="${selId}"],[data-open-sheet="${selId}"],[data-inspect-id="${selId}"]`
          );
          if (selfRow && selfRow !== row) {
            selfRow.click();
            return true;
          }
        }
        row.click();
        return true;
      }
    }

    // If parent row is collapsed under data-toggle-expand or data-toggle-group, expand then click self row.
    const expandRow = document.querySelector(
      `[data-toggle-expand="${selId}"],[data-toggle-group="${selId}"]`
    );
    if (expandRow && !expandRow.closest("#tmProviderWorkspace")) {
      expandRow.click();
      const child = document.querySelector(
        `[data-open-drawer="${selId}"],[data-open-sheet="${selId}"],[data-inspect-id="${selId}"]`
      );
      if (child) {
        child.click();
        return true;
      }
    }
    return false;
  }

  async function openNativeDrawer(provider, convId) {
    const target = VALID_PROVIDERS.includes(provider) ? provider : activeProvider;
    if (window.TM_PROVIDER_TABS && typeof window.TM_PROVIDER_TABS.setTab === "function") {
      window.TM_PROVIDER_TABS.setTab(target);
    } else {
      await setProvider(target);
    }
    try { await lastSnapshotPromise; } catch { /* ignore */ }
    if (!convId) return false;

    const tryOpen = () => {
      if (clickNativeRow(convId)) return true;
      if (typeof window.openDrawer === "function") {
        try { window.openDrawer(String(convId)); return true; } catch { /* ignore */ }
      }
      return false;
    };

    if (tryOpen()) return true;
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    if (tryOpen()) return true;
    await new Promise(r => setTimeout(r, 180));
    return tryOpen();
  }

  function startObserver() {
    if (!document.body || typeof MutationObserver !== "function") return;
    const obs = new MutationObserver(mutations => {
      for (const m of mutations) {
        const target = m.target && m.target.nodeType === 1 ? m.target : m.target?.parentElement;
        if (target && target.closest && target.closest("#tmProviderWorkspace")) continue;
        schedulePolish();
        break;
      }
    });
    obs.observe(document.body, { childList: true, subtree: true });
    schedulePolish();
  }

  window.addEventListener("ag:langchange", schedulePolish);
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", startObserver, { once: true });
  } else {
    startObserver();
  }

  window.__TM_BRIDGE = {
    __loaded: true,
    getProvider: () => activeProvider,
    setProvider,
    openNativeDrawer,
    refreshHeadings,
    polishCodexDom
  };
})();
