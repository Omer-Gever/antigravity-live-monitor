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

  // The provider whose snapshot is painted in the theme's DOM. During a switch it trails activeProvider
  // until the theme is handed the matching snapshot, so headings and card details never describe the other
  // provider. A theme with a paused stream keeps its old cards, and this value, until it resumes.
  let renderedProvider = activeProvider;
  const isSwitching = () => renderedProvider !== activeProvider;
  function syncSwitchingFlag() {
    const data = document.documentElement.dataset;
    if (isSwitching()) data.tmProviderSwitching = "true";
    else delete data.tmProviderSwitching;
  }

  const nativeFetch = window.fetch.bind(window);
  const NativeEventSource = window.EventSource;
  let lastRange = "7d";
  let switchSeq = 0;
  let lastSnapshotPromise = Promise.resolve(null);

  // Snapshots of the active provider by range: the newest one, and whether a new listener should get it.
  const snapshotCache = new Map();
  // Newest serverEpoch accepted for each provider and range. Survives provider switches.
  const acceptedEpochs = new Map();
  // No request stays in flight this long, so an older epoch after that means the server clock was set back.
  const REORDER_MS = 60000;
  const MAX_REFETCH = 8;
  const snapshotKey = (provider, range) => provider + "|" + range;
  // Last snapshot of every provider and range. Unlike snapshotCache it survives a switch, so a tab that was
  // open before (or preloaded) is painted at once while its fresh snapshot is on the way.
  const lastSeen = new Map();
  // Keeps counting when the wall clock is wrong or changes.
  const nowMono = () => typeof performance !== "undefined" && typeof performance.now === "function" ? performance.now() : Date.now();

  // Read from each snapshot: provider names, the providers on screen and the cross-run data of each row.
  let providerMeta = {};
  let tabProviders = VALID_PROVIDERS;
  let visibleProviders = [];
  let crossById = new Map();
  let capturedText = null;
  let codexAccounts = new Map();
  let renderedAccounts = new Map();
  let lastLearning = null;
  let accountSwitch = null;
  let serverEpoch = 0;
  let serverEpochAt = 0;

  const isKnownProvider = id => tabProviders.includes(id) || Object.hasOwn(providerMeta, id);

  // Checks a snapshot that arrived for the active provider and remembers it when it is the newest one.
  // Status: "other" for another provider's data, "stale" when a newer snapshot was already accepted, else "ok".
  function acceptSnapshot(text, range, replay = false) {
    let snap = null;
    if (typeof text === "string" && text) {
      try { snap = JSON.parse(text); } catch { /* Non-JSON payload passes through. */ }
    }
    if (!snap || typeof snap !== "object") return { status: "ok", snap: null };
    if (snap.activeProvider && snap.activeProvider !== activeProvider) return { status: "other", snap };

    const key = snapshotKey(activeProvider, range), at = nowMono();
    const epoch = Number(snap.serverEpoch) > 0 ? Number(snap.serverEpoch) : 0;
    const accepted = acceptedEpochs.get(key);
    if (epoch && accepted && epoch < accepted.epoch && at - accepted.at < REORDER_MS) return { status: "stale", snap };
    if (epoch && epoch !== accepted?.epoch) acceptedEpochs.set(key, { epoch, at });
    if (epoch > serverEpoch || (epoch && at - serverEpochAt >= REORDER_MS)) {
      serverEpoch = epoch;
      serverEpochAt = at;
    }
    if (Array.isArray(snap.conversations)) {
      snapshotCache.set(key, { text, snap, replay: replay || !!snapshotCache.get(key)?.replay });
      if (snap.activeProvider) lastSeen.set(key, { text, snap });
    }
    return { status: "ok", snap };
  }

  // Call only when the theme is handed this accepted snapshot; it paints it in the same task.
  function captureSnapshot(text, snap) {
    if (text === capturedText || !snap || !Array.isArray(snap.conversations)) return;
    capturedText = text;
    const meta = snap.providerMeta || {};
    providerMeta = Array.isArray(meta) ? Object.fromEntries(meta.filter(m => m?.id).map(m => [m.id, m])) : meta;
    tabProviders = [...new Set([...VALID_PROVIDERS, ...Object.keys(snap.providers?.items || {})])];
    visibleProviders = Array.isArray(snap.providers?.visibleProviders) ? snap.providers.visibleProviders : [];
    crossById = new Map();
    for (const conv of snap.conversations) {
      for (const node of [conv, ...(Array.isArray(conv?.children) ? conv.children : [])]) {
        if (node?.id && (node.crossRun || node.crossLink)) {
          crossById.set(String(node.id), { run: node.crossRun, link: node.crossLink });
        }
      }
    }
    const accounts = Array.isArray(snap.windowUsage?.accounts) ? snap.windowUsage.accounts : [];
    renderedAccounts = new Map(accounts.map(a => [String(a?.id), a]));
    codexAccounts = activeProvider === "codex" ? renderedAccounts : new Map();
    lastLearning = snap.windowUsage?.learning || null;
    // Only Antigravity depends on switches that the user records by hand.
    accountSwitch = activeProvider === "antigravity" ? snap.accountSwitch || null : null;
    renderedProvider = activeProvider;
    syncSwitchingFlag();
    schedulePolish();
    schedulePreload();
  }

  // Loads the tabs that were not opened yet, one by one while the page is idle, so their first click is instant too.
  let preloadScheduled = false;
  function schedulePreload() {
    if (preloadScheduled || typeof window.requestIdleCallback !== "function") return;
    preloadScheduled = true;
    setTimeout(() => window.requestIdleCallback(async () => {
      for (const provider of visibleProviders.filter(id => VALID_PROVIDERS.includes(id))) {
        const range = lastRange, key = snapshotKey(provider, range);
        if (provider === activeProvider || lastSeen.has(key)) continue;
        try {
          const res = await nativeFetch(`/api/snapshot?range=${encodeURIComponent(range)}&provider=${encodeURIComponent(provider)}`,
            { cache: "no-store", headers: { "X-TM-Provider": provider } });
          const text = res.ok ? await res.text() : "";
          const snap = text ? JSON.parse(text) : null;
          if (snap?.activeProvider === provider && Array.isArray(snap.conversations) && !lastSeen.has(key)) {
            lastSeen.set(key, { text, snap });
          }
        } catch { /* The tab loads on its first click instead. */ }
      }
    }), 1200);
  }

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

    const isImplicitSnapshot = !explicitProvider && urlObj.pathname === "/api/snapshot";

    let promise;
    if (typeof Request !== "undefined" && input instanceof Request) {
      const req = new Request(rewrittenUrl, input);
      promise = nativeFetch(req, nextInit);
    } else {
      promise = nativeFetch(rewrittenUrl, nextInit);
    }

    return isImplicitSnapshot ? currentSnapshotResponse(promise, urlObj, nextInit) : promise;
  };

  function snapshotResponse(text) {
    if (typeof Response === "function") {
      return new Response(text, { status: 200, headers: { "Content-Type": "application/json; charset=utf-8" } });
    }
    return { ok: true, status: 200, text: async () => text, json: async () => JSON.parse(text), clone: () => snapshotResponse(text) };
  }

  // Resolves to a snapshot of the provider that is active when the response is handed over. The tab may change
  // again during any request, and a slow response may be older than what the live stream already delivered.
  async function currentSnapshotResponse(promise, urlObj, init) {
    const range = urlObj.searchParams.get("range") || "7d";
    for (let attempt = 0; ; attempt++) {
      const seq = switchSeq, provider = activeProvider;
      const isCurrent = () => seq === switchSeq && provider === activeProvider;
      const res = await promise;
      if (isCurrent() && !res.ok) return res;
      const text = isCurrent() ? await (typeof res.clone === "function" ? res.clone() : res).text() : null;
      if (isCurrent()) {
        const { status, snap } = acceptSnapshot(text, range);
        const newest = status === "ok" ? { text, snap }
          : status === "stale" ? snapshotCache.get(snapshotKey(provider, range)) : null;
        if (newest) {
          // A live stream reports its own deliveries. Without one, the theme paints this response.
          if (!hasLiveListener()) captureSnapshot(newest.text, newest.snap);
          return status === "ok" && typeof res.clone === "function" ? res : snapshotResponse(newest.text);
        }
      }
      if (attempt >= MAX_REFETCH) {
        const cached = snapshotCache.get(snapshotKey(activeProvider, range));
        if (cached) return snapshotResponse(cached.text);
        throw new Error("No snapshot available for the active provider");
      }
      const headers = new Headers(init.headers);
      headers.set("X-TM-Provider", activeProvider);
      promise = nativeFetch(withProviderParam(urlObj, activeProvider), { ...init, headers, cache: "no-store" });
    }
  }

  // Track active theme EventSource instances so setProvider() can push instant snapshots and swap streams.
  const activeStreams = new Set();
  const hasLiveListener = () => Array.from(activeStreams).some(stream => stream.hasListener());

  function createProxyEventSource(rawUrl, config) {
    const parsed = parseRelativeUrl(rawUrl);
    const isEvents = parsed && parsed.pathname === "/api/events";
    const isExplicitProvider = !!(parsed && parsed.searchParams.has("provider"));
    if (!isEvents || isExplicitProvider || typeof NativeEventSource !== "function") {
      return new NativeEventSource(rawUrl, config);
    }

    updateLastRange(parsed);
    const range = parsed.searchParams.get("range") || "7d";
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
        return deliver(ev, fn);
      };
    }

    function deliver(ev, fn) {
      const { status, snap } = acceptSnapshot(ev?.data, range);
      if (status !== "ok") return;
      captureSnapshot(ev?.data, snap);
      return fn.call(proxy, ev);
    }

    // A provider switch may have fetched a snapshot before this listener attached.
    function replayTo(type, fn, isAttached) {
      const key = snapshotKey(activeProvider, range), seqAtAttach = switchSeq;
      if (!snapshotCache.get(key)?.replay) return;
      queueMicrotask(() => {
        const cached = snapshotCache.get(key);
        if (closed || seqAtAttach !== switchSeq || !cached || !isAttached()) return;
        captureSnapshot(cached.text, cached.snap);
        try { fn.call(proxy, new MessageEvent(type, { data: cached.text })); } catch { /* ignore */ }
      });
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
            ? (ev => { if (!closed && gen === realGen) deliver(ev, onmessageHandler); })
            : null;
        }
        if (onmessageHandler) replayTo("message", fn, () => onmessageHandler === fn);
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
        if (type === "snapshot" || type === "message") replayTo(type, fn, () => map.has(fn));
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
      if (onmessageHandler) es.onmessage = ev => { if (!closed && gen === realGen) deliver(ev, onmessageHandler); };
      if (onerrorHandler) es.onerror = ev => { if (!closed && gen === realGen) onerrorHandler.call(proxy, ev); };
      for (const [type, map] of listeners.entries()) {
        for (const [fn, entry] of map.entries()) {
          const wrapped = wrapListener(type, fn, gen);
          entry.wrapped = wrapped;
          es.addEventListener(type, wrapped, entry.opts);
        }
      }
    }

    const hasListener = () => !closed && !!(listeners.get("snapshot")?.size || listeners.get("message")?.size || onmessageHandler);

    // Hands an accepted snapshot to the theme. Does nothing when nobody listens.
    function emitSnapshot(jsonText, snap) {
      if (!hasListener()) return;
      captureSnapshot(jsonText, snap);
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
      range,
      hasListener,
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
    const name = names[provider] || providerMeta[provider]?.displayName || provider || "Antigravity";
    return getLang() === "en" ? `${name} Accounts` : `${name} Hesapları`;
  }

  function refreshHeadings() {
    const text = providerTitleText(renderedProvider);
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

  function ensureStyle(id, css) {
    if (document.getElementById(id) || !document.head) return;
    const style = document.createElement("style");
    style.id = id;
    style.textContent = css;
    document.head.appendChild(style);
  }

  const FRESH_SECONDS = 900;
  const EXTERNAL_SECONDS = 1800;

  const SHARING_MODES = ["auto", "shared", "single"];
  const sharedModeOf = account => SHARING_MODES.includes(account?.sharedMode) ? account.sharedMode : "auto";

  // Age, clock time and duration of a record written at `at` (epoch seconds).
  function describeAge(at, en, options) {
    const now = (options.now ?? Date.now()) / 1000;
    const reference = Number(options.serverEpoch ?? serverEpoch) || 0;
    // Unchanged snapshots are not sent again, so the server's clock is carried forward from its last reading.
    const elapsed = options.elapsedSeconds ?? (reference === serverEpoch ? (nowMono() - serverEpochAt) / 1000 : 0);
    const serverNow = reference > 0 ? reference + Math.max(0, Number(elapsed) || 0) : 0;
    // A browser clock behind the server would understate the age or hold it at zero.
    const age = Math.max(0, Math.floor(Math.max(now, serverNow) - at));

    const locale = en ? "en-US" : "tr-TR";
    const date = new Date(at * 1000);
    const time = date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    const sameDay = date.toDateString() === new Date(now * 1000).toDateString();
    const clock = sameDay ? time : `${date.toLocaleDateString(locale, { day: "2-digit", month: "short" })} ${time}`;

    const minutes = Math.floor(age / 60), hours = Math.floor(minutes / 60), days = Math.floor(hours / 24);
    const [d, h, m] = en ? ["d", "h", "m"] : ["g", "s", "dk"];
    const duration = days ? `${days}${d} ${hours % 24}${h}` : hours ? `${hours}${h} ${minutes % 60}${m}` : `${minutes}${m}`;
    const stale = age >= FRESH_SECONDS;
    return { age, stale, when: clock + (stale ? (en ? ` (${duration} ago)` : ` (${duration} önce)`) : "") };
  }

  // Age and wording of an account's latest local quota record. Another device is only mentioned when the
  // server found a quota jump that no local session explains, and never for accounts marked as single-user.
  function codexFreshness(account, options = {}) {
    const mode = sharedModeOf(account);
    const rawExt = account?.externalUsageDetected === true;
    const effective = typeof account?.sharedAccountEffective === "boolean" ? account.sharedAccountEffective
      : mode === "shared" ? true : mode === "single" ? false : rawExt;
    const forcedShared = mode === "shared";
    const jumpCount = Number(account?.externalJumpCount || 0);
    const en = (options.lang || getLang()) === "en";
    const at = Date.parse(account?.lastUpdatedAt || "") / 1000;
    const sharedLabel = en ? "Shared account" : "Paylaşımlı hesap";
    const sharedTitle = en
      ? "Marked as shared account. Offline local logs only include this device's sessions."
      : "Paylaşımlı hesap olarak işaretli. Çevrimdışı yerel kayıtlar yalnızca bu cihazdaki oturumları içerir.";
    if (!Number.isFinite(at) || at <= 0) {
      return forcedShared ? { age: 0, stale: false, external: false, shared: true, showOnCard: true, state: "shared",
        text: sharedLabel, title: sharedTitle } : null;
    }
    const { age, stale, when } = describeAge(at, en, options);
    const external = effective && mode !== "single" && rawExt && age >= EXTERNAL_SECONDS;
    // The server treats the account as shared although nobody marked it, so say so without raising an alarm.
    const autoShared = account.sharedAccountEffective === true && mode === "auto" && rawExt && !external;

    let text = `${en ? "Last seen:" : "Son kayıt:"} ${when}`;
    if (forcedShared) text = `${sharedLabel} · ${text}`;
    else if (autoShared) text = `${en ? "Shared (auto)" : "Paylaşımlı (oto)"} · ${text}`;
    if (external) text += en ? " · External device activity detected" : " · Diğer cihaz etkinliği algılandı";

    let title = en ? "Latest local quota record (offline JSONL)" : "En son yerel kota kaydı (çevrimdışı JSONL)";
    if (external) {
      title = en ? "The quota changed while no local session was running. Local offline logs only include this device's sessions and update on the next local session."
        : "Kota, yerel oturum çalışmazken değişti. Çevrimdışı yerel kayıtlar yalnızca bu cihazdaki oturumları içerir ve bir sonraki yerel oturumda güncellenir.";
    } else if (forcedShared) title = sharedTitle;
    else if (autoShared) {
      title = en ? "Detected automatically as a shared account. If only you use it, choose Single in Settings."
        : "Otomatik algılama bu hesabı paylaşımlı sayıyor. Yalnızca siz kullanıyorsanız Ayarlar'dan Tek Kişi'yi seçin.";
    }
    if ((external || forcedShared || autoShared) && jumpCount > 0) title += en ? ` (${jumpCount} jumps)` : ` (${jumpCount} sıçrama)`;

    return { age, stale, external, shared: forcedShared, showOnCard: stale || forcedShared || autoShared,
      state: external ? "external" : forcedShared ? "shared" : stale ? "stale" : "fresh", text, title };
  }

  // Antigravity and Claude estimate the quota from local tokens. On a shared account that is only an upper bound.
  function sharedAccountLine(account, provider, options = {}) {
    if (!account || account.sharedAccountEffective !== true) return null;
    const en = (options.lang || getLang()) === "en";
    let at = Date.parse(account.lastSyncAt || "") / 1000;
    if (!(at > 0)) {
      at = Math.max(0, ...[account.lastObservation5h, account.lastObservation7d]
        .map(o => o && !o.isReset ? Number(o.at) || 0 : 0));
    }
    let text = en ? "Shared · Upper bound" : "Paylaşımlı · Üst sınır";
    if (at > 0) text += ` · ${en ? "Synced:" : "Eşitleme:"} ${describeAge(at, en, options).when}`;

    let title = en
      ? "The displayed % is an upper bound (≤) based only on this device's local offline tokens. This account is excluded from OLS learning."
      : "Gösterilen %, yalnızca bu cihazdaki çevrimdışı yerel tokenlara dayanan bir üst sınırdır (≤). Bu hesap OLS öğrenmesine dahil edilmez.";
    const detected = account.externalUsageDetected === true;
    if (detected) {
      const reason = {
        zero_token_drop: en ? "quota dropped without local tokens" : "yerel token olmadan kota düştü",
        early_429: en ? "limit reached earlier than local usage explains (429)" : "yerel kullanımın açıkladığından erken limite ulaşıldı (429)"
      }[account.externalReason];
      const count = Number(account.externalJumpCount || 0);
      const detail = [reason, count > 0 && (en ? `${count} events` : `${count} olay`)].filter(Boolean).join(" · ");
      title += (en ? " External usage detected" : " Dış kullanım algılandı") + (detail ? `: ${detail}.` : ".");
    }
    return { state: sharedModeOf(account) !== "shared" && detected ? "external" : "shared", text, title, shared: true, showOnCard: true };
  }

  // width:0 with min-width:100% fills the card without widening it, also in the pill row of theme 08.
  // Hints about Gemini turns say nothing about Codex and Claude. In theme 06 the hint shares its row with a button.
  const CARD_CSS = `html:is([data-tm-active-provider="codex"],[data-tm-active-provider="claude"]) [data-tm-only="antigravity"]{display:none!important}
[data-tm-only="antigravity"] + #toggleAddAccBtn{margin-left:auto}
.tm-codex-freshness.tm-native-freshness{display:block;box-sizing:border-box;flex:0 0 auto;width:0;min-width:100%;
margin:0;font-size:10.5px;line-height:1.4;font-variant-numeric:tabular-nums;text-align:start;white-space:normal;overflow-wrap:anywhere;opacity:.8}
.acc-pill-strip:has(> :is(.tm-native-freshness,.tm-native-switch)){flex-wrap:wrap}
.tm-native-switch{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 8px;box-sizing:border-box;flex:0 0 auto;width:0;min-width:100%;
margin:0;font-size:10.5px;line-height:1.4;font-variant-numeric:tabular-nums;text-align:start;cursor:default}
.tm-native-switch > span{opacity:.8}
.tm-native-switch > button:not(#_){all:unset;box-sizing:border-box;padding:4px 0;font:inherit;color:inherit;text-decoration:underline;
text-underline-offset:2px;cursor:pointer}
.tm-native-switch > button:not(#_):hover{text-decoration-thickness:2px}
.tm-native-switch > button:not(#_):focus-visible{outline:2px solid currentColor;outline-offset:2px}
.tm-native-freshness[data-tm-state="external"]{color:color-mix(in srgb,currentColor 55%,#d98a00);opacity:1}
.tm-native-freshness[data-tm-state="shared"]{color:color-mix(in srgb,currentColor 75%,#d98a00);opacity:.9}
.tm-shared-cal-note{display:block;box-sizing:border-box;flex:0 1 auto;min-width:0;margin:2px 0 0;font-size:10.5px;line-height:1.4;
font-variant-numeric:tabular-nums;text-align:start;white-space:normal;overflow-wrap:anywhere;opacity:.9;
color:color-mix(in srgb,currentColor 75%,#d98a00)}
html[data-tm-theme="14"] .tm-native-freshness[data-tm-state="external"], html[data-tm-theme="14"] .tm-native-freshness[data-tm-state="shared"], html[data-tm-theme="14"] .tm-shared-cal-note{color:inherit}
.tm-native-bound{white-space:nowrap}
[data-tm-upper-bound="1"] .meter-line{grid-template-columns:36px 72px 60px minmax(0,1fr)}
[data-tm-upper-bound="1"] .eink-meter-row{grid-template-columns:30px 148px 66px minmax(0,1fr)}
[data-tm-upper-bound="1"] .isa-bar-row{grid-template-columns:22px 76px 60px minmax(0,1fr)}
[data-tm-upper-bound="1"] .burette-line{grid-template-columns:52px 1fr 52px}
[data-tm-upper-bound="1"] .nx-led-row{grid-template-columns:22px 1fr 48px}
[data-tm-upper-bound="1"] .led-meter-row{grid-template-columns:34px 1fr 46px}
html[data-tm-provider-switching="true"] [data-account-id]:not(#tmProviderWorkspace *){opacity:.6;pointer-events:none}`;

  const BOUND = "≤ ";
  const PCT = "(?:%\\s?\\d+(?:[.,]\\d+)?|\\d+(?:[.,]\\d+)?\\s?%)";
  const BOUND_SKIP = ".tm-native-freshness,select,option,input,button,script,style";
  // The element holding the account name in themes 01 to 20. A name may look like a percentage.
  const ACCOUNT_NAMES = ".ticket-name,.acc-mod-name,.acc-name-btn,.cart-name,.acc-title,.acc-name-label,.sb-acc-name,.strip-name," +
    ".bay-acc-title,.acc-name-text,.slip-name,.ch-name,.plate-name,.acc-title-text,.bay-name,.bl-name,.nx-acc-title,.acc-name," +
    ".account-name,[data-account-name],[data-act=rename],[data-act=start-rename],[data-bay-act=start-rename]";

  function boundTextNodes(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    let node;
    while ((node = walker.nextNode())) {
      const parent = node.parentElement;
      if (node.nodeValue && !parent?.closest(BOUND_SKIP) && !parent?.closest(ACCOUNT_NAMES)) nodes.push(node);
    }
    return nodes;
  }

  // Finds window labels ("5s", "5 Saatlik", "7d", "Haftalık") and percentages. A countdown such as "5s 12dk" is no label.
  const WINDOW_OR_PCT = new RegExp([
    "(?<five>(?<![\\p{L}\\d.,])5\\s?-?\\s?(?:s|h|saat\\p{L}*|hours?)(?![\\p{L}\\d])(?!\\s*\\d+\\s*(?:dk|m)))",
    "(?<seven>(?<![\\p{L}\\d.,])7\\s?-?\\s?(?:g|d|gün\\p{L}*|days?)(?![\\p{L}\\d])(?!\\s*\\d+\\s*[sh])|haftal\\p{L}*|weekly)",
    `(?<pct>${PCT})`
  ].join("|"), "giu");

  function windowOfAttributes(el) {
    const d = el.dataset || {};
    const names = [d.tmSpan, d.span, d.window, d.param, el.id, typeof el.className === "string" ? el.className : ""].join(" ");
    const five = /(?:^|\D)5[hs](?![a-z0-9])/i.test(names), seven = /(?:^|\D)7[dg](?![a-z0-9])/i.test(names);
    return five === seven ? "" : five ? "5h" : "7d";
  }

  // The quota window ("5h" or "7d") of every percentage in each text node: from the text before it in the node,
  // the elements around it, the row label in front of it, or else its position on the card.
  function percentWindows(root, nodes) {
    let rowLabel = "", seen = 0;
    return nodes.map(node => {
      const windows = [];
      let inline = "";
      for (const { groups } of node.nodeValue.matchAll(WINDOW_OR_PCT)) {
        if (!groups.pct) {
          inline = groups.five ? "5h" : "7d";
          continue;
        }
        let span = inline;
        for (let el = node.parentElement; !span && el && el !== root; el = el.parentElement) span = windowOfAttributes(el);
        windows.push(span || rowLabel || (seen === 0 ? "5h" : "7d"));
        seen++;
        inline = rowLabel = ""; // A label belongs to the first percentage after it.
      }
      if (inline) rowLabel = inline;
      return windows;
    });
  }

  // Marks the percentages of a shared account as an upper bound. Pass null to remove the marks again.
  function syncUpperBound(root, account) {
    if (typeof document.createTreeWalker !== "function") return;
    if (!account) {
      if (root.dataset.tmUpperBound !== "1") return;
      for (const node of boundTextNodes(root)) {
        if (node.nodeValue === BOUND) {
          node.parentElement.classList.remove("tm-native-bound");
          node.remove();
        } else {
          const plain = node.nodeValue.replace(new RegExp(`≤ (?=${PCT})`, "g"), "");
          if (plain !== node.nodeValue) node.nodeValue = plain;
        }
      }
      delete root.dataset.tmUpperBound;
      return;
    }
    // An exact 0% from the provider is a fact, not an estimate. Each window has its own source.
    const isExactZero = span => {
      const left = account["last" + span]?.remainPct ?? account[`remaining${span}Pct`];
      return renderedProvider === "claude" && account["quotaSource" + span] === "exact" && left != null && Number(left) === 0;
    };
    const exactZero = { "5h": isExactZero("5h"), "7d": isExactZero("7d") };
    const isZero = pct => parseFloat(pct.replace(/[%\s]/g, "").replace(",", ".")) === 0;
    const nodes = boundTextNodes(root), windows = percentWindows(root, nodes);
    for (const [i, node] of nodes.entries()) {
      const value = node.nodeValue;
      const keepsPlain = (pct, index) => exactZero[windows[i][index]] && isZero(pct);
      const lead = value.match(/^\s*/)[0].length;
      const first = value.slice(lead).match(new RegExp("^" + PCT))?.[0];
      if (first) {
        // A separate text node leaves the original text intact, so i18n.js can still translate it.
        const prev = node.previousSibling;
        const marked = prev?.nodeType === 3 && prev.nodeValue.endsWith(BOUND);
        if (!marked && !keepsPlain(first, 0)) {
          node.parentElement.classList.add("tm-native-bound");
          node.parentElement.insertBefore(document.createTextNode(BOUND), node);
        } else if (marked && keepsPlain(first, 0) && prev.nodeValue === BOUND) prev.remove();
      }
      let index = 0;
      const next = value.replace(new RegExp(`(≤\\s*)?(${PCT})`, "g"), (match, mark, pct, offset) => {
        const plain = keepsPlain(pct, index++);
        if (first && offset === lead) return match;
        return plain ? pct : mark ? match : BOUND + pct;
      });
      if (next !== value) node.nodeValue = next;
    }
    if (root.dataset.tmUpperBound !== "1") root.dataset.tmUpperBound = "1";
  }

  // Adds a freshness or sharing line to the native account cards when there is something worth telling.
  function renderAccountFreshness() {
    if (!document.body || window.__agDndDragging) return;
    const lines = new Set(document.querySelectorAll(".tm-native-freshness"));
    const isCodex = renderedProvider === "codex";
    const boundAccount = id => {
      const account = isCodex ? null : renderedAccounts.get(String(id));
      return account?.sharedAccountEffective === true ? account : null;
    };
    for (const card of document.querySelectorAll("[data-account-id]")) {
      if (card.closest("#tmProviderWorkspace")) continue;
      const shared = boundAccount(card.dataset.accountId);
      syncUpperBound(card, shared);
      const info = isCodex ? codexFreshness(codexAccounts.get(card.dataset.accountId)) : sharedAccountLine(shared, renderedProvider);
      if (!info?.showOnCard) continue;
      // Themes 06 and 13 keep the card padding on an inner element.
      const host = card.querySelector(".acc-inner, .plate-body") || card;
      let line = host.querySelector(".tm-native-freshness");
      if (line) lines.delete(line);
      else {
        line = document.createElement("div");
        line.className = "tm-codex-freshness tm-native-freshness";
        line.setAttribute("data-i18n-skip", "1");
        host.appendChild(line);
      }
      if (line.textContent !== info.text) line.textContent = info.text;
      if (line.title !== info.title) line.title = info.title;
      if (line.dataset.tmState !== info.state) line.dataset.tmState = info.state;
    }
    for (const line of lines) line.remove();
    // Theme 08 shows the focused account's gauges in a bay outside its card.
    const gauges = document.querySelector("#featuredBay .bay-gauges");
    if (gauges) syncUpperBound(gauges, boundAccount(document.getElementById("bayPlanSel")?.dataset.acc));
  }

  // Tells on the active Antigravity card since when it counts, with a way to correct a late or forgotten switch.
  function renderSwitchLine() {
    if (!document.body || window.__agDndDragging) return;
    const lines = new Set(document.querySelectorAll(".tm-native-switch"));
    const shown = accountSwitch?.at > 0 && accountSwitch.accountCount > 1 && renderedProvider === "antigravity";
    for (const card of shown ? document.querySelectorAll("[data-account-id]") : []) {
      if (card.dataset.accountId !== String(accountSwitch.accountId) || card.closest("#tmProviderWorkspace")) continue;
      const en = getLang() === "en", at = new Date(accountSwitch.at * 1000);
      const today = at.toDateString() === new Date().toDateString();
      const time = at.toLocaleString(en ? "en-US" : "tr-TR", { ...(today ? {} : { day: "numeric", month: "short" }),
        hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
      const host = card.querySelector(".acc-inner, .plate-body") || card;
      let line = host.querySelector(".tm-native-switch");
      if (line) lines.delete(line);
      else {
        line = document.createElement("div");
        line.className = "tm-native-switch";
        line.setAttribute("data-i18n-skip", "1");
        line.setAttribute("data-no-drag", "1");
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.tmSwitchFix = "1";
        // The card must not take this as a click on itself.
        button.addEventListener("click", event => {
          event.stopPropagation();
          window.dispatchEvent(new CustomEvent("tm:open-switch-fix"));
        });
        line.append(document.createElement("span"), button);
        host.appendChild(line);
      }
      const [text, button] = line.children;
      const label = (en ? "Active since " : "Son geçiş ") + time, action = en ? "Correct" : "Düzelt";
      const hint = en ? "Changed the account at another time? Correct the recorded switch." : "Hesabı başka bir saatte mi değiştirdin? Kayıtlı geçişi düzelt.";
      if (text.textContent !== label) text.textContent = label;
      if (button.textContent !== action) button.textContent = action;
      if (button.title !== hint) button.title = hint;
    }
    for (const line of lines) line.remove();
  }

  // Tells next to the native calibration bar that shared accounts do not feed the learning engine.
  function renderCalibrationSharedNote() {
    const [note, ...extra] = document.querySelectorAll(".tm-shared-cal-note");
    for (const el of extra) el.remove();
    const select = document.getElementById("syncAccSelect");
    const status = document.getElementById("modelStatusText");
    const container = status ? status.parentElement : select?.closest?.("div, section, form");
    const anyShared = renderedProvider !== "codex" &&
      ([...renderedAccounts.values()].some(a => a?.sharedAccountEffective === true) || Number(lastLearning?.excludedSharedCount) > 0);
    if (!anyShared || !container) {
      note?.remove();
      return;
    }
    const en = getLang() === "en";
    const text = select && renderedAccounts.get(select.value)?.sharedAccountEffective === true
      ? (en ? "Shared account — excluded from OLS learning" : "Bu hesap paylaşımlı — OLS öğrenmesine dahil edilmez")
      : (en ? "Shared accounts are excluded from OLS learning" : "Paylaşımlı hesaplar OLS öğrenmesine dahil edilmez");
    let el = note;
    if (!el) {
      el = document.createElement("div");
      el.className = "tm-shared-cal-note";
      el.setAttribute("data-i18n-skip", "1");
    }
    if (el.textContent !== text) el.textContent = text;
    if (el.parentElement !== container) {
      if (status) status.after(el);
      else container.appendChild(el);
    }
  }
  document.addEventListener("change", event => {
    if (event.target?.id === "syncAccSelect" && !isSwitching()) renderCalibrationSharedNote();
  });

  function polishCodexDom() {
    refreshHeadings();
    // Until the new snapshot is painted the cards still belong to the previous provider.
    if (!document.body || isSwitching()) return;
    renderAccountFreshness();
    renderSwitchLine();
    renderCalibrationSharedNote();

    const isCodex = renderedProvider === "codex";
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

  const CROSS_ROWS = ["toggle-expand", "toggle-group", "open-drawer", "open-sheet", "inspect-id", "row-id"]
    .map(name => `tr[data-${name}]`).join(",");
  // The line that holds the title in each theme. The line below it has room for the badge.
  const TITLE_LINES = ".conv-heading,.t-title,.chat-line-1,.chat-head-line,.chat-name-row,.proc-name-line,.chat-heading," +
    ".chat-title,.conv-title-line,.mission-title,.conv-name-row,.conv-headline,.proc-title,.title-flex,.proc-title-row," +
    ".session-main,.proc-line";
  // Colour and typeface come from the theme's own secondary line.
  const CROSS_CSS = `.tm-native-cross.tm-native-cross{all:unset;box-sizing:border-box;display:inline-block;flex:none;max-width:70%;
margin-inline-end:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom;font-weight:600;line-height:1.25;
border-bottom:1px dotted currentColor;cursor:pointer}
.tm-native-cross.tm-native-cross:hover{border-bottom-style:solid}
.tm-native-cross.tm-native-cross:focus-visible{outline:1px solid currentColor;outline-offset:-1px}`;

  function decorateCrossRows() {
    const describe = window.TM_PROVIDER_TABS?.crossBadgeInfo;
    if (!document.body || typeof describe !== "function" || window.__agDndDragging) return;
    const show = visibleProviders.length >= 2;
    const seen = new Set();
    for (const row of document.querySelectorAll(CROSS_ROWS)) {
      if (row.closest("#tmProviderWorkspace")) continue;
      const d = row.dataset;
      const id = d.toggleExpand || d.toggleGroup || d.openDrawer || d.openSheet || d.inspectId || d.rowId;
      // An expanded conversation repeats its id in a second row; only the first one gets a badge.
      const cross = show && !seen.has(id) ? crossById.get(id) : null;
      seen.add(id);
      const info = cross ? describe(cross.run, cross.link) : null;
      const sig = info ? JSON.stringify(info) : "";
      const old = row.querySelector(".tm-native-cross");
      if ((old?.dataset.tmSig || "") === sig) continue;
      old?.remove();
      const line = info && row.querySelector(TITLE_LINES);
      if (!line) continue;
      ensureStyle("tmNativeCrossCss", CROSS_CSS);
      const badge = document.createElement("button");
      badge.type = "button";
      badge.className = "tm-native-cross";
      badge.dataset.tmSig = sig;
      badge.dataset.tmCross = info.crossId;
      badge.title = info.title;
      badge.textContent = info.text;
      if (line.nextElementSibling) line.nextElementSibling.prepend(badge);
      else line.after(badge);
    }
  }

  // Capture phase, so the row underneath does not expand or open its drawer as well.
  document.addEventListener("click", event => {
    const badge = event.target?.closest?.(".tm-native-cross");
    if (!badge) return;
    event.preventDefault();
    event.stopPropagation();
    window.TM_PROVIDER_TABS?.jumpToCrossRun(badge.dataset.tmCross);
  }, true);
  document.addEventListener("keydown", event => {
    if ((event.key === "Enter" || event.key === " ") && event.target?.closest?.(".tm-native-cross")) event.stopPropagation();
  }, true);

  let polishScheduled = false;
  function schedulePolish() {
    if (polishScheduled) return;
    polishScheduled = true;
    queueMicrotask(() => {
      polishScheduled = false;
      polishCodexDom();
      decorateCrossRows();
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
    const range = streamArr.length ? streamArr[streamArr.length - 1].range : (lastRange || "7d");
    const snapUrl = `/api/snapshot?range=${encodeURIComponent(range)}&provider=${encodeURIComponent(provider)}`;
    const req = nativeFetch(snapUrl, {
      cache: "no-store",
      headers: { "X-TM-Provider": provider }
    })
      .then(res => (res.ok ? res.text() : null))
      .then(text => {
        if (!text || seq !== switchSeq || provider !== activeProvider) return null;
        // With a paused stream this only fills the cache, so the page keeps describing the cards it shows.
        const { status, snap } = acceptSnapshot(text, range, true);
        if (status === "other") return null;
        if (status === "ok") {
          for (const stream of Array.from(activeStreams)) {
            if (stream.range === range) stream.emitSnapshot(text, snap);
          }
        }
        schedulePolish();
        if (shouldSyncDocked && !isSwitching()) syncDockedInspector(seq, provider);
        return status === "ok" ? snap : null;
      })
      .catch(() => null);
    lastSnapshotPromise = req;
    return req;
  }

  function paintLastSeen(provider) {
    for (const stream of Array.from(activeStreams)) {
      const held = lastSeen.get(snapshotKey(provider, stream.range));
      if (held) stream.emitSnapshot(held.text, held.snap);
    }
  }

  function setProvider(provider) {
    const next = isKnownProvider(provider) ? provider : "antigravity";
    const changed = next !== activeProvider;
    capturedText = null;
    const seq = ++switchSeq;
    activeProvider = next;
    snapshotCache.clear();
    document.documentElement.dataset.tmActiveProvider = next;
    // The heading stays on renderedProvider until the theme is handed the new provider's data.
    syncSwitchingFlag();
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
    if (changed) paintLastSeen(next);
    // Rows painted now can be clicked before the fresh snapshot arrives, so a docked inspector follows this
    // paint and not the later one, which would replace the user's choice.
    const painted = changed && !isSwitching();
    if (painted) syncDockedInspector(seq, next);
    const promise = pushSnapshotForProvider(next, seq, changed && !painted);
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
    // Without a native tab there are no rows to click, so the shared drawer shows the session.
    if (provider && !tabProviders.includes(provider) && window.TM_PROVIDER_TABS?.openSessionDrawer) {
      window.TM_PROVIDER_TABS.openSessionDrawer(provider, convId);
      return true;
    }
    const target = tabProviders.includes(provider) ? provider : activeProvider;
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
    ensureStyle("tmNativeCardCss", CARD_CSS);
    // The record keeps ageing while no new snapshot arrives.
    setInterval(() => {
      if (isSwitching()) return;
      renderAccountFreshness();
      renderSwitchLine();
    }, 30000);
    schedulePolish();
  }

  window.addEventListener("ag:langchange", schedulePolish);
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", startObserver, { once: true });
  } else {
    startObserver();
  }

  // While the page scrolls, every table row that passes under a resting pointer would start its hover style and
  // repaint. Rows ignore the pointer until the scroll ends or the pointer really moves.
  let scrollTimer = 0;
  function endScroll() {
    clearTimeout(scrollTimer);
    scrollTimer = 0;
    document.documentElement.classList.remove("tm-scrolling");
  }
  document.addEventListener("scroll", () => {
    if (window.__agDndDragging) return;
    if (scrollTimer) clearTimeout(scrollTimer);
    else {
      ensureStyle("tmScrollCss", ".tm-scrolling tbody{pointer-events:none}");
      document.documentElement.classList.add("tm-scrolling");
    }
    scrollTimer = setTimeout(endScroll, 100);
  }, { capture: true, passive: true });
  // A press right after scrolling still lands on the table instead of the row. Hand its click to the row.
  let pressedRowPart = null;
  document.addEventListener("pointerdown", event => {
    pressedRowPart = null;
    if (!scrollTimer) return;
    endScroll();
    const part = document.elementFromPoint(event.clientX, event.clientY);
    if (part !== event.target && part?.closest("tbody")) pressedRowPart = part;
  }, { capture: true, passive: true });
  document.addEventListener("click", event => {
    const part = pressedRowPart;
    if (!part || !event.isTrusted) return;
    pressedRowPart = null;
    if (!part.isConnected || event.target === part || !event.target.contains(part)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    part.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, view: window, clientX: event.clientX, clientY: event.clientY }));
  }, true);
  // Chrome also sends mouse moves without movement when the content moves under the pointer.
  document.addEventListener("mousemove", event => {
    if (scrollTimer && (event.movementX || event.movementY)) endScroll();
  }, { capture: true, passive: true });

  // Themes render to HTML strings. These helpers apply only what changed, so a live update does not rebuild
  // (and lay out again) thousands of nodes while the user scrolls.
  const listHtml = new WeakMap(), rowSource = new WeakMap();

  // True when el still shows html. A changed field or an inline rename box counts as a difference.
  function unchanged(el, html) {
    const fields = () => el.querySelectorAll("input,select,textarea");
    const known = listHtml.get(el);
    const same = known?.html === html && el.childElementCount > 0 && known.fields === fields().length &&
      Array.from(el.querySelectorAll("select")).every(sel => {
        const initial = Array.from(sel.options).findIndex(option => option.defaultSelected);
        return sel.selectedIndex === Math.max(0, initial);
      });
    if (!same) {
      // The caller writes html right after this call.
      const entry = { html, fields: -1 };
      listHtml.set(el, entry);
      queueMicrotask(() => { entry.fields = fields().length; });
    }
    return same;
  }

  function patchRows(tbody, html) {
    const template = document.createElement("template");
    template.innerHTML = html;
    const next = Array.from(template.content.children);
    const describeRow = row => ({
      html: row.outerHTML,
      key: Array.from(row.attributes).filter(a => a.name.startsWith("data-") && a.value.length > 7).map(a => a.name + "=" + a.value).join("|"),
      attrs: Array.from(row.attributes, a => [a.name, a.value]),
      cells: Array.from(row.children, cell => cell.outerHTML)
    });
    const byHtml = new Map(), byKey = new Map();
    const push = (map, key, row) => { if (map.has(key)) map.get(key).push(row); else map.set(key, [row]); };
    for (const row of Array.from(tbody.children)) {
      const source = rowSource.get(row);
      // Rows written by anyone else are replaced.
      if (!source) { row.remove(); continue; }
      push(byHtml, source.html, row);
      if (source.key) push(byKey, source.key, row);
    }
    const sources = next.map(describeRow), used = new Set();
    const take = (map, key) => {
      const row = map.get(key)?.find(candidate => !used.has(candidate));
      if (row) used.add(row);
      return row;
    };
    const rows = sources.map(source => take(byHtml, source.html));
    sources.forEach((source, i) => {
      if (rows[i]) return;
      const row = source.key ? take(byKey, source.key) : null;
      const old = row && rowSource.get(row);
      if (!row || old.cells.length !== source.cells.length || row.children.length !== source.cells.length) {
        rows[i] = next[i];
      } else {
        for (const [name] of old.attrs) if (!source.attrs.some(a => a[0] === name)) row.removeAttribute(name);
        for (const [name, value] of source.attrs) if (row.getAttribute(name) !== value) row.setAttribute(name, value);
        const fresh = Array.from(next[i].children);
        source.cells.forEach((cell, n) => { if (cell !== old.cells[n]) row.children[n].replaceWith(fresh[n]); });
        rows[i] = row;
      }
      rowSource.set(rows[i], source);
    });
    const keep = new Set(rows);
    for (const row of Array.from(tbody.children)) if (!keep.has(row)) row.remove();
    let at = tbody.firstElementChild;
    for (const row of rows) {
      if (row === at) at = at.nextElementSibling;
      else tbody.insertBefore(row, at);
    }
    for (const node of Array.from(tbody.childNodes)) if (node.nodeType === 3) node.remove();
  }

  window.TM_DOM = { unchanged, patchRows };

  window.__TM_BRIDGE = {
    __loaded: true,
    getProvider: () => activeProvider,
    getRenderedProvider: () => renderedProvider,
    isSwitching,
    codexFreshness,
    sharedAccountLine,
    refreshSnapshot: () => {
      // A paused theme has no stream to push into. Its own refresh button loads one snapshot, as its account actions do.
      if (!hasLiveListener()) document.getElementById("refreshBtn")?.click();
      return pushSnapshotForProvider(activeProvider, switchSeq, false);
    },
    setProvider,
    openNativeDrawer,
    refreshHeadings,
    polishCodexDom,
    decorateCrossRows
  };
})();
