(function () {
  "use strict";

  const VERSION = "2.0.0";

  if (window.AccountDnd && window.AccountDnd.__version === VERSION) {
    return;
  }

  const DEFAULT_ITEM_SELECTOR = "[data-account-id]";
  const DEFAULT_ID_ATTR = "data-account-id";
  const DEFAULT_THRESHOLD = 3;
  const FLIP_DURATION_MS = 155;
  const FLIP_EASING = "cubic-bezier(0.2, 0.8, 0.2, 1)";
  const COMMIT_TIMEOUT_MS = 5000;

  const CORE_IGNORE_SELECTOR = [
    "button",
    "input",
    "select",
    "textarea",
    "a",
    "label",
    "option",
    '[contenteditable="true"]',
    '[contenteditable=""]',
    '[contenteditable]:not([contenteditable="false"])',
    ".ag-info-btn",
    "[data-no-drag]",
    "[data-dnd-ignore]"
  ].join(", ");

  const HINTS = {
    tr: "Sürükleyip sırala",
    en: "Drag to reorder"
  };

  const instances = new WeakMap();
  const attachedInstances = new Set();
  const globalDragEndListeners = new Set();
  const flipAnimations = new WeakMap();
  const tagRecords = new WeakMap();
  const endingInstances = new Set();

  let activeDrag = null;
  let pendingCommits = 0;
  let keyboardOperation = false;
  let flushingEnds = false;
  let suppressedClick = null;

  window.__agDndDragging = false;

  // ---------------------------------------------------------------------------
  // General helpers
  // ---------------------------------------------------------------------------

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function arraysEqual(a, b) {
    return (
      a.length === b.length &&
      a.every((value, index) => value === b[index])
    );
  }

  function sameMembers(a, b) {
    if (a.length !== b.length) return false;

    const set = new Set(a);

    return (
      set.size === a.length &&
      new Set(b).size === b.length &&
      b.every((id) => set.has(id))
    );
  }

  function validIds(ids) {
    return (
      ids.length > 0 &&
      ids.every(Boolean) &&
      new Set(ids).size === ids.length
    );
  }

  function now() {
    return window.performance && typeof performance.now === "function"
      ? performance.now()
      : Date.now();
  }

  function safeCall(fn, arg) {
    if (typeof fn !== "function") return;

    try {
      const result = fn(arg);

      if (result && typeof result.then === "function") {
        Promise.resolve(result).catch(function (error) {
          console.error("[AccountDnd]", error);
        });
      }
    } catch (error) {
      console.error("[AccountDnd]", error);
    }
  }

  function dispatch(name, detail) {
    try {
      window.dispatchEvent(new CustomEvent(name, { detail: detail }));
    } catch (error) {
      console.error("[AccountDnd]", error);
    }
  }

  function important(el, property, value) {
    el.style.setProperty(property, value, "important");
  }

  function translate(dx, dy) {
    return "translate3d(" + dx + "px, " + dy + "px, 0)";
  }

  function rectOf(el) {
    const r = el.getBoundingClientRect();

    return {
      left: r.left,
      top: r.top,
      right: r.right,
      bottom: r.bottom,
      width: r.width,
      height: r.height
    };
  }

  function getLanguage() {
    let lang = null;

    try {
      if (
        window.AG_I18N &&
        typeof window.AG_I18N.getLang === "function"
      ) {
        lang = window.AG_I18N.getLang();
      }
    } catch (_) {}

    if (!lang) {
      try {
        lang = window.localStorage.getItem("ag_lang");
      } catch (_) {}
    }

    lang = lang || document.documentElement.lang || "tr";

    return /^en/i.test(String(lang)) ? "en" : "tr";
  }

  function detectReducedOrEink() {
    try {
      if (
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
      ) {
        return true;
      }
    } catch (_) {}

    const locationText = (
      window.location.pathname + window.location.search
    ).toLowerCase();

    if (
      locationText.indexOf("14-eink-carta") !== -1 ||
      /[?&]theme=14(?:&|$)/.test(locationText)
    ) {
      return true;
    }

    const themeScript = document.querySelector("script[data-theme-id]");

    if (
      themeScript &&
      themeScript.getAttribute("data-theme-id") === "14-eink-carta"
    ) {
      return true;
    }

    return Boolean(
      (document.body &&
        document.body.classList.contains("theme-eink")) ||
      /CARTA\s*1300/i.test(document.title)
    );
  }

  function instantMode(inst) {
    return inst.options.instant || detectReducedOrEink();
  }

  function validSelector(value, fallback) {
    if (typeof value !== "string" || !value.trim()) return fallback;

    const selector = value.trim();

    try {
      document.documentElement.matches(selector);
      return selector;
    } catch (_) {
      return fallback;
    }
  }

  function normalizeOptions(options) {
    const opts =
      options && typeof options === "object" ? options : {};

    const extraIgnore = validSelector(opts.ignoreSelector, "");

    return {
      itemSelector: validSelector(
        opts.itemSelector,
        DEFAULT_ITEM_SELECTOR
      ),

      idAttr:
        typeof opts.idAttr === "string" &&
        /^[^\s"'<>/=]+$/.test(opts.idAttr.trim())
          ? opts.idAttr.trim()
          : DEFAULT_ID_ATTR,

      ignoreSelector: extraIgnore
        ? CORE_IGNORE_SELECTOR + ", " + extraIgnore
        : CORE_IGNORE_SELECTOR,

      handleSelector: validSelector(opts.handleSelector, null),

      threshold:
        typeof opts.threshold === "number" &&
        Number.isFinite(opts.threshold)
          ? clamp(opts.threshold, 1, 12)
          : DEFAULT_THRESHOLD,

      instant: opts.instant === true,

      onReorder:
        typeof opts.onReorder === "function" ? opts.onReorder : null,

      onDragStart:
        typeof opts.onDragStart === "function"
          ? opts.onDragStart
          : null,

      onDragEnd:
        typeof opts.onDragEnd === "function" ? opts.onDragEnd : null
    };
  }

  // ---------------------------------------------------------------------------
  // Shared CSS
  // ---------------------------------------------------------------------------

  function injectStyles() {
    const id = "agAccountDndStyles";
    let style = document.getElementById(id);

    if (style && style.getAttribute("data-version") === VERSION) {
      return;
    }

    if (!style) {
      style = document.createElement("style");
      style.id = id;
      (document.head || document.documentElement).appendChild(style);
    }

    style.setAttribute("data-version", VERSION);

    style.textContent = `
      [data-ag-dnd-container="1"] > [data-account-id],
      [data-ag-dnd-item="1"] {
        cursor: grab;
      }

      [data-ag-dnd-item="1"]:not([data-ag-dnd-has-handle="1"]),
      [data-ag-dnd-handle="1"] {
        touch-action: none;
      }

      [data-ag-dnd-handle="1"] {
        cursor: grab;
      }

      [data-ag-dnd-item="1"] :is(${CORE_IGNORE_SELECTOR}) {
        touch-action: auto;
      }

      [data-ag-dnd-item="1"] :is(
        button, a, select, label, .ag-info-btn
      ) {
        cursor: pointer;
      }

      [data-ag-dnd-item="1"] :is(
        input, textarea, [contenteditable]:not([contenteditable="false"])
      ) {
        cursor: text;
      }

      [data-ag-dnd-item="1"]:focus:not(:focus-visible) {
        outline: none;
      }

      [data-ag-dnd-container="1"].ag-dnd-active {
        overflow-anchor: none;
      }

      [data-ag-dnd-container="1"].ag-dnd-active
      [data-ag-dnd-item="1"] {
        transition: none !important;
        animation: none !important;
      }

      .ag-dnd-host {
        position: fixed !important;
        inset: 0 !important;
        display: block !important;
        width: 100vw !important;
        height: 100vh !important;
        max-width: none !important;
        max-height: none !important;
        margin: 0 !important;
        padding: 0 !important;
        border: 0 !important;
        background: transparent !important;
        overflow: visible !important;
        pointer-events: none !important;
        z-index: 2147483646 !important;
        transform: none !important;
        filter: none !important;
        contain: none !important;
        animation: none !important;
        transition: none !important;
      }

      .ag-dnd-host::backdrop {
        background: transparent !important;
        pointer-events: none !important;
      }

      .ag-dnd-dragging {
        position: fixed !important;
        cursor: grabbing !important;
        pointer-events: none !important;
        user-select: none !important;
        -webkit-user-select: none !important;
        transition: none !important;
        animation: none !important;
        will-change: transform !important;
        transform-origin: 0 0 !important;
        z-index: 2147483647 !important;
        opacity: 0.96;
        box-shadow: 0 12px 28px rgba(0, 0, 0, 0.24);
        outline: 1px solid currentColor;
        outline-offset: -1px;
      }

      .ag-dnd-dragging *,
      .ag-dnd-placeholder * {
        pointer-events: none !important;
        transition: none !important;
        animation: none !important;
      }

      .ag-dnd-placeholder {
        pointer-events: none !important;
        user-select: none !important;
        -webkit-user-select: none !important;
        opacity: 0.22 !important;
        outline: 1px dashed currentColor !important;
        outline-offset: -2px !important;
        transition: none !important;
        animation: none !important;
        transform: none !important;
        translate: none !important;
        will-change: auto !important;
      }

      .ag-dnd-restoring {
        transition: none !important;
        animation: none !important;
      }

      html.ag-dnd-is-dragging,
      html.ag-dnd-is-dragging * {
        cursor: grabbing !important;
        user-select: none !important;
        -webkit-user-select: none !important;
      }

      @media (prefers-reduced-motion: reduce) {
        .ag-dnd-dragging,
        .ag-dnd-placeholder {
          transition: none !important;
          animation: none !important;
        }
      }
    `;
  }

  // ---------------------------------------------------------------------------
  // Item discovery and localized accessibility attributes
  // ---------------------------------------------------------------------------

  function itemId(item, inst) {
    return item
      ? (item.getAttribute(inst.options.idAttr) || "").trim()
      : "";
  }

  function getItems(inst) {
    const container = inst.container;

    const nodes = Array.from(
      container.querySelectorAll(inst.options.itemSelector)
    ).filter(function (el) {
      if (
        el.hasAttribute("data-ag-dnd-placeholder") ||
        el.closest("[data-ag-dnd-placeholder]")
      ) {
        return false;
      }

      const owner = el.closest('[data-ag-dnd-container="1"]');

      return !owner || owner === container;
    });

    const direct = nodes.filter(function (el) {
      return el.parentElement === container;
    });

    if (direct.length) return direct;

    return nodes.filter(function (el) {
      const parentItem = el.parentElement
        ? el.parentElement.closest(inst.options.itemSelector)
        : null;

      return !parentItem || !container.contains(parentItem);
    });
  }

  function getOrderedIds(inst) {
    return getItems(inst).map(function (el) {
      return itemId(el, inst);
    });
  }

  function rememberAttribute(record, el, name) {
    if (!record.original.has(name)) {
      record.original.set(name, el.getAttribute(name));
    }
  }

  function setManagedAttribute(record, el, name, value) {
    rememberAttribute(record, el, name);

    if (el.getAttribute(name) !== value) {
      el.setAttribute(name, value);
    }

    record.written.set(name, value);
  }

  function restoreTag(el) {
    const record = tagRecords.get(el);

    if (!record) return;

    record.original.forEach(function (original, name) {
      if (el.getAttribute(name) !== record.written.get(name)) return;

      if (original === null) {
        el.removeAttribute(name);
      } else {
        el.setAttribute(name, original);
      }
    });

    tagRecords.delete(el);
  }

  function tagElement(el, kind, hint, hasHandle) {
    let record = tagRecords.get(el);

    if (!record) {
      record = {
        original: new Map(),
        written: new Map(),
        lastTitle: null
      };

      tagRecords.set(el, record);
    }

    setManagedAttribute(
      record,
      el,
      kind === "item"
        ? "data-ag-dnd-item"
        : "data-ag-dnd-handle",
      "1"
    );

    if (kind === "item") {
      setManagedAttribute(
        record,
        el,
        "data-ag-dnd-has-handle",
        hasHandle ? "1" : "0"
      );

      if (!el.hasAttribute("tabindex")) {
        setManagedAttribute(record, el, "tabindex", "0");
      }
    }

    setManagedAttribute(record, el, "aria-roledescription", hint);
    setManagedAttribute(record, el, "data-ag-dnd-hint", hint);

    const currentTitle = el.getAttribute("title");

    const ownsTitle =
      el.getAttribute("data-ag-dnd-title") === "1" &&
      (
        currentTitle === record.lastTitle ||
        currentTitle === HINTS.tr ||
        currentTitle === HINTS.en
      );

    if (!currentTitle || ownsTitle) {
      setManagedAttribute(record, el, "title", hint);
      setManagedAttribute(record, el, "data-ag-dnd-title", "1");
      record.lastTitle = hint;
    } else if (el.getAttribute("data-ag-dnd-title") === "1") {
      el.removeAttribute("data-ag-dnd-title");
      record.lastTitle = null;
    }
  }

  function tagItems(inst) {
    if (inst.detached) return;

    if (
      activeDrag &&
      activeDrag.inst === inst &&
      activeDrag.started
    ) {
      inst.refreshPending = true;
      return;
    }

    const hint = HINTS[getLanguage()];
    const current = new Set();
    const handleSelector = inst.options.handleSelector;

    getItems(inst).forEach(function (item) {
      current.add(item);
      tagElement(item, "item", hint, Boolean(handleSelector));

      if (!handleSelector) return;

      const handles = Array.from(
        item.querySelectorAll(handleSelector)
      );

      if (item.matches(handleSelector)) {
        handles.unshift(item);
      }

      handles.forEach(function (handle) {
        current.add(handle);
        tagElement(handle, "handle", hint, false);
      });
    });

    inst.tagged.forEach(function (el) {
      if (!current.has(el)) restoreTag(el);
    });

    inst.tagged = current;
    inst.refreshPending = false;
  }

  function refreshAll() {
    attachedInstances.forEach(function (inst) {
      tagItems(inst);
    });

    if (activeDrag && activeDrag.started) {
      const d = activeDrag;
      const hint = HINTS[getLanguage()];

      tagElement(
        d.item,
        "item",
        hint,
        Boolean(d.inst.options.handleSelector)
      );
    }
  }

  window.addEventListener("ag:langchange", refreshAll);

  window.addEventListener("storage", function (event) {
    if (event.key === "ag_lang" || event.key === null) {
      refreshAll();
    }
  });

  // ---------------------------------------------------------------------------
  // FLIP animation
  //
  // Web Animations avoids mutating sibling inline transitions and transforms.
  // All visual "first" rects are read together. Animations are then cancelled
  // before reading the true resting layout.
  // ---------------------------------------------------------------------------

  function clearFlip(el) {
    const animation = flipAnimations.get(el);

    if (!animation) return;

    flipAnimations.delete(el);

    try {
      animation.cancel();
    } catch (_) {}
  }

  function clearFlips(elements) {
    elements.forEach(clearFlip);
  }

  function readRects(elements) {
    const rects = new Map();

    elements.forEach(function (el) {
      if (el && el.isConnected) {
        rects.set(el, rectOf(el));
      }
    });

    return rects;
  }

  function runFlip(elements, first, last, instant) {
    if (instant || !first || !last) return;

    elements.forEach(function (el) {
      const a = first.get(el);
      const b = last.get(el);

      if (!a || !b || typeof el.animate !== "function") return;

      const dx = a.left - b.left;
      const dy = a.top - b.top;

      if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return;

      clearFlip(el);

      let animation;

      try {
        animation = el.animate(
          [
            { transform: translate(dx, dy) },
            { transform: translate(0, 0) }
          ],
          {
            duration: FLIP_DURATION_MS,
            easing: FLIP_EASING,
            fill: "none"
          }
        );
      } catch (_) {
        return;
      }

      flipAnimations.set(el, animation);

      function cleanup() {
        if (flipAnimations.get(el) === animation) {
          flipAnimations.delete(el);
        }
      }

      animation.onfinish = cleanup;
      animation.oncancel = cleanup;
    });
  }

  function animateMutation(elements, mutate, instant) {
    const first = instant ? null : readRects(elements);

    clearFlips(elements);
    mutate();

    if (!instant) {
      const last = readRects(elements);
      runFlip(elements, first, last, false);
    }
  }

  // ---------------------------------------------------------------------------
  // Placeholder and floating card
  // ---------------------------------------------------------------------------

  function saveInlineStyles(el) {
    return el.getAttribute("style");
  }

  function restoreInlineStyles(el, saved) {
    if (saved === null) {
      el.removeAttribute("style");
    } else {
      el.setAttribute("style", saved);
    }
  }

  function createPlaceholder(item, inst) {
    // Keeping the original classes and content preserves intrinsic flex sizes,
    // responsive widths, varying pill widths and wrapped row heights.
    const ph = item.cloneNode(true);

    ph.classList.remove("ag-dnd-dragging", "ag-dnd-restoring");
    ph.classList.add("ag-dnd-placeholder");

    ph.setAttribute("data-ag-dnd-placeholder", "1");
    ph.setAttribute("aria-hidden", "true");
    ph.setAttribute("inert", "");

    ph.removeAttribute("id");
    ph.removeAttribute(inst.options.idAttr);
    ph.removeAttribute("tabindex");
    ph.removeAttribute("data-ag-dnd-item");
    ph.removeAttribute("data-ag-dnd-handle");
    ph.removeAttribute("data-ag-dnd-title");
    ph.removeAttribute("data-ag-dnd-hint");
    ph.removeAttribute("title");

    ph.querySelectorAll("[id]").forEach(function (el) {
      el.removeAttribute("id");
    });

    ph.querySelectorAll(
      "input, select, textarea, button, [tabindex], a"
    ).forEach(function (el) {
      el.setAttribute("tabindex", "-1");
      el.removeAttribute("name");
      el.removeAttribute("autofocus");
    });

    return ph;
  }

  function readInheritedAppearance(item) {
    const computed = window.getComputedStyle(item);
    const result = [];

    const inherited = [
      "color",
      "font-family",
      "font-size",
      "font-style",
      "font-weight",
      "font-variant",
      "font-feature-settings",
      "font-variant-numeric",
      "line-height",
      "letter-spacing",
      "text-align",
      "text-transform",
      "direction",
      "writing-mode",
      "color-scheme"
    ];

    inherited.forEach(function (name) {
      result.push([name, computed.getPropertyValue(name)]);
    });

    // Theme-local CSS variables may otherwise disappear when a card is
    // temporarily moved out of a transformed or clipped sidebar.
    for (let i = 0; i < computed.length; i++) {
      const name = computed[i];

      if (name.indexOf("--") === 0) {
        result.push([name, computed.getPropertyValue(name)]);
      }
    }

    return result;
  }

  function createFloatingHost(appearance) {
    const host = document.createElement("div");

    host.className = "ag-dnd-host";
    host.setAttribute("aria-hidden", "true");
    host.setAttribute("inert", "");

    appearance.forEach(function (entry) {
      if (entry[1]) {
        host.style.setProperty(entry[0], entry[1]);
      }
    });

    const supportsPopover =
      typeof host.showPopover === "function";

    if (supportsPopover) {
      host.setAttribute("popover", "manual");
    }

    (document.body || document.documentElement).appendChild(host);

    if (supportsPopover) {
      try {
        host.showPopover();
      } catch (_) {
        host.removeAttribute("popover");
      }
    }

    return host;
  }

  function removeFloatingHost(host) {
    if (!host) return;

    if (typeof host.hidePopover === "function") {
      try {
        host.hidePopover();
      } catch (_) {}
    }

    host.remove();
  }

  function positionFloatingItem(d) {
    const item = d.item;
    const rect = d.startRect;

    item.classList.add("ag-dnd-dragging");

    important(item, "position", "fixed");
    important(item, "inset", "auto");
    important(item, "left", rect.left + "px");
    important(item, "top", rect.top + "px");
    important(item, "width", rect.width + "px");
    important(item, "height", rect.height + "px");
    important(item, "min-width", "0");
    important(item, "max-width", "none");
    important(item, "min-height", "0");
    important(item, "max-height", "none");
    important(item, "margin", "0");
    important(item, "box-sizing", "border-box");
    important(item, "pointer-events", "none");
    important(item, "transition", "none");
    important(item, "animation", "none");
    important(item, "will-change", "transform");
    important(item, "transform-origin", "0 0");
    important(item, "translate", "none");
    important(item, "rotate", "none");
    important(item, "scale", "none");

    // Zero-delay initial movement. Do not wait for requestAnimationFrame.
    important(
      item,
      "transform",
      translate(d.x - d.x0, d.y - d.y0)
    );
  }

  function restoreFloatingItem(d) {
    const item = d.item;

    item.classList.remove("ag-dnd-dragging");
    item.classList.add("ag-dnd-restoring");

    restoreInlineStyles(item, d.savedStyles);

    // A single drop-time layout flush prevents a theme's transition: all
    // rule from interpolating between fixed positioning and normal flow.
    if (item.isConnected) {
      void item.offsetWidth;
    }

    item.classList.remove("ag-dnd-restoring");
  }

  // ---------------------------------------------------------------------------
  // Cached scroll geometry
  // ---------------------------------------------------------------------------

  function readScrollPosition(port) {
    if (port.isWindow) {
      return {
        x: window.scrollX || 0,
        y: window.scrollY || 0
      };
    }

    return {
      x: port.el.scrollLeft,
      y: port.el.scrollTop
    };
  }

  function collectScrollPorts(d) {
    const ports = [];
    let el = d.parent;
    let fixedAncestor = false;

    const root =
      document.scrollingElement || document.documentElement;

    while (
      el &&
      el !== document.body &&
      el !== document.documentElement
    ) {
      const style = window.getComputedStyle(el);

      const scrollX =
        /auto|scroll|overlay|hidden/.test(style.overflowX);

      const scrollY =
        /auto|scroll|overlay|hidden/.test(style.overflowY);

      if (scrollX || scrollY) {
        const rect = rectOf(el);

        const scaleX =
          el.offsetWidth > 0 ? rect.width / el.offsetWidth : 1;

        const scaleY =
          el.offsetHeight > 0 ? rect.height / el.offsetHeight : 1;

        ports.push({
          el: el,
          isWindow: false,
          canAutoY: /auto|scroll|overlay/.test(style.overflowY),
          scaleX: scaleX || 1,
          scaleY: scaleY || 1,
          left: rect.left + el.clientLeft * (scaleX || 1),
          top: rect.top + el.clientTop * (scaleY || 1),
          right:
            rect.left +
            (el.clientLeft + el.clientWidth) * (scaleX || 1),
          bottom:
            rect.top +
            (el.clientTop + el.clientHeight) * (scaleY || 1),
          x: el.scrollLeft,
          y: el.scrollTop,
          maxY: Math.max(0, el.scrollHeight - el.clientHeight)
        });
      }

      if (style.position === "fixed") {
        fixedAncestor = true;
        break;
      }

      el = el.parentElement;
    }

    if (!fixedAncestor) {
      ports.push({
        el: window,
        isWindow: true,
        canAutoY: true,
        scaleX: 1,
        scaleY: 1,
        left: 0,
        top: 0,
        right: window.innerWidth,
        bottom: window.innerHeight,
        x: window.scrollX || 0,
        y: window.scrollY || 0,
        maxY: Math.max(0, root.scrollHeight - window.innerHeight)
      });
    }

    d.ports = ports;
    d.viewportWidth = window.innerWidth;
    d.viewportHeight = window.innerHeight;
  }

  function updateScrollOffsets(d) {
    let changed = false;

    for (let i = 0; i < d.ports.length; i++) {
      const port = d.ports[i];
      const position = readScrollPosition(port);

      const dx = (position.x - port.x) * port.scaleX;
      const dy = (position.y - port.y) * port.scaleY;

      if (!dx && !dy) continue;

      port.x = position.x;
      port.y = position.y;

      d.scrollX += dx;
      d.scrollY += dy;

      // An outer scroller also moves all its inner scrollports.
      for (let j = 0; j < i; j++) {
        const inner = d.ports[j];

        inner.left -= dx;
        inner.right -= dx;
        inner.top -= dy;
        inner.bottom -= dy;
      }

      changed = true;
    }

    return changed;
  }

  function onScroll(event) {
    const d = activeDrag;

    if (!d || !d.started || d.finishing) return;

    const target = event.target;

    const relevant = d.ports.some(function (port) {
      return port.isWindow
        ? target === document ||
            target === window ||
            target === document.documentElement ||
            target === document.scrollingElement
        : target === port.el;
    });

    if (!relevant) return;

    if (updateScrollOffsets(d)) {
      scheduleFrame(d);
    }
  }

  function onResize() {
    const d = activeDrag;

    if (!d || !d.started || d.finishing) return;

    d.layoutDirty = true;
    d.lock = null;

    scheduleFrame(d);
  }

  function autoScroll(d, timestamp) {
    if (!d.ports.length) return false;

    const elapsed = d.lastAutoTime
      ? clamp(timestamp - d.lastAutoTime, 8, 34)
      : 16.67;

    d.lastAutoTime = timestamp;

    for (let i = 0; i < d.ports.length; i++) {
      const port = d.ports[i];

      if (!port.canAutoY || port.maxY <= 0) continue;

      let top = Math.max(0, port.top);
      let bottom = Math.min(d.viewportHeight, port.bottom);
      let left = Math.max(0, port.left);
      let right = Math.min(d.viewportWidth, port.right);

      for (let j = i + 1; j < d.ports.length; j++) {
        const outer = d.ports[j];

        top = Math.max(top, outer.top);
        bottom = Math.min(bottom, outer.bottom);
        left = Math.max(left, outer.left);
        right = Math.min(right, outer.right);
      }

      if (bottom - top < 30 || right <= left) continue;

      if (d.x < left - 32 || d.x > right + 32) continue;

      const edge = clamp((bottom - top) * 0.15, 24, 52);

      let direction = 0;
      let strength = 0;

      if (d.y < top + edge && d.y >= top - 48) {
        direction = -1;
        strength = clamp((top + edge - d.y) / edge, 0, 1);
      } else if (d.y > bottom - edge && d.y <= bottom + 48) {
        direction = 1;
        strength = clamp((d.y - bottom + edge) / edge, 0, 1);
      }

      if (!direction || strength <= 0) continue;

      if (direction < 0 && port.y <= 0) continue;
      if (direction > 0 && port.y >= port.maxY - 0.5) continue;

      const distance =
        direction *
        Math.max(1, (2 + 12 * strength * strength) * elapsed / 16.67);

      const nextY = clamp(
        port.y + distance / port.scaleY,
        0,
        port.maxY
      );

      if (Math.abs(nextY - port.y) < 0.1) continue;

      if (port.isWindow) {
        try {
          window.scrollTo({
            left: port.x,
            top: nextY,
            behavior: "instant"
          });
        } catch (_) {
          window.scrollTo(port.x, nextY);
        }
      } else {
        port.el.scrollTop = nextY;
      }

      // Actual movement is accounted for by the captured scroll event.
      // No layout rectangle is read here.
      return true;
    }

    return false;
  }

  // ---------------------------------------------------------------------------
  // Resting slot cache and layout classification
  // ---------------------------------------------------------------------------

  function buildRows(slots) {
    const ordered = slots.slice().sort(function (a, b) {
      return a.top - b.top || a.left - b.left;
    });

    const rows = [];

    ordered.forEach(function (slot) {
      let best = null;
      let bestOverlap = 0;

      for (const row of rows) {
        const overlap =
          Math.min(row.bottom, slot.bottom) -
          Math.max(row.top, slot.top);

        const minimumHeight = Math.min(
          row.bottom - row.top,
          slot.h
        );

        const ratio =
          minimumHeight > 0 ? overlap / minimumHeight : 0;

        if (ratio >= 0.45 && ratio > bestOverlap) {
          best = row;
          bestOverlap = ratio;
        }
      }

      if (!best) {
        best = {
          top: slot.top,
          bottom: slot.bottom,
          cells: []
        };

        rows.push(best);
      }

      best.cells.push(slot);
      best.top = Math.min(best.top, slot.top);
      best.bottom = Math.max(best.bottom, slot.bottom);
    });

    rows.sort(function (a, b) {
      return a.top - b.top;
    });

    rows.forEach(function (row, rowIndex) {
      row.y = (row.top + row.bottom) / 2;
      row.h = row.bottom - row.top;

      row.cells.sort(function (a, b) {
        return a.x - b.x;
      });

      row.cells.forEach(function (slot, columnIndex) {
        slot.row = rowIndex;
        slot.col = columnIndex;
      });
    });

    return rows;
  }

  function measureRestingSlots(d) {
    // Called only on activation, a real slot move or layout invalidation.
    // All active FLIP effects must already have been cancelled.
    const last = readRects(d.order);
    const slots = [];

    for (let i = 0; i < d.order.length; i++) {
      const el = d.order[i];
      const r = last.get(el);

      if (!r || r.width <= 0 || r.height <= 0) continue;

      slots.push({
        el: el,
        index: i,
        left: r.left + d.scrollX,
        right: r.right + d.scrollX,
        top: r.top + d.scrollY,
        bottom: r.bottom + d.scrollY,
        x: r.left + r.width / 2 + d.scrollX,
        y: r.top + r.height / 2 + d.scrollY,
        w: r.width,
        h: r.height,
        row: 0,
        col: 0
      });
    }

    const rows = buildRows(slots);

    d.slots = slots;
    d.rows = rows;

    d.home = slots.find(function (slot) {
      return slot.el === d.placeholder;
    }) || null;

    if (rows.length <= 1) {
      d.mode = "row";
    } else if (
      rows.every(function (row) {
        return row.cells.length === 1;
      })
    ) {
      d.mode = "column";
    } else {
      d.mode = "grid";
    }

    collectScrollPorts(d);

    d.layoutDirty = false;

    return last;
  }

  function refreshLayout(d) {
    if (!dragDomIsValid(d)) return false;

    updateScrollOffsets(d);
    clearFlips(d.order);

    measureRestingSlots(d);

    return Boolean(d.home && d.slots.length >= 2);
  }

  // ---------------------------------------------------------------------------
  // Pure geometry hit testing
  //
  // All coordinates are in the same scroll-adjusted coordinate system.
  // No DOM query, style read or rectangle read occurs in this section.
  // ---------------------------------------------------------------------------

  function computeTargetInsertion(d) {
    const rows = d.rows;
    const home = d.home;
    const lock = d.lock;

    if (!home || d.slots.length < 2) return null;

    const x = d.cx + d.x - d.x0 + d.scrollX;
    const y = d.cy + d.y - d.y0 + d.scrollY;

    const movedX = lock ? x - lock.x : 0;
    const movedY = lock ? y - lock.y : 0;

    function allowed(axis, direction) {
      if (!lock) return true;

      const distance = axis === "x" ? movedX : movedY;

      // Direction reversal requires a little more travel.
      // There is deliberately no wall-clock lock.
      const reversing =
        axis === lock.axis && direction !== lock.dir;

      return direction * distance >= (reversing ? 9 : 3);
    }

    function along(list, current, axis, size, value) {
      const direction = Math.sign(value - list[current][axis]);

      if (!direction || !allowed(axis, direction)) {
        return current;
      }

      let index = current;
      let previousCenter = list[current][axis];

      for (
        let j = current + direction;
        j >= 0 && j < list.length;
        j += direction
      ) {
        const candidate = list[j];

        // Predict where the dragged item's center would rest after a swap.
        // This compensates for unequal neighboring widths or heights.
        const nextCenter =
          candidate[axis] +
          direction * (candidate[size] - list[current][size]) / 2;

        const gap = Math.abs(nextCenter - previousCenter);

        const margin = Math.min(5, gap * 0.12);

        const boundary = (previousCenter + nextCenter) / 2;

        if (direction * (value - boundary) < margin) {
          break;
        }

        index = j;
        previousCenter = nextCenter;
      }

      return index;
    }

    let rowIndex = home.row;
    let target = home;
    let axis = "x";

    if (d.mode === "column") {
      rowIndex = along(rows, home.row, "y", "h", y);
    } else if (d.mode === "grid") {
      const direction = Math.sign(y - rows[home.row].y);

      if (direction && allowed("y", direction)) {
        while (rows[rowIndex + direction]) {
          const currentRow = rows[rowIndex];
          const nextRow = rows[rowIndex + direction];

          const boundary = (currentRow.y + nextRow.y) / 2;

          const margin = Math.min(
            5,
            Math.abs(nextRow.y - currentRow.y) * 0.12
          );

          if (direction * (y - boundary) < margin) {
            break;
          }

          rowIndex += direction;
        }
      }
    }

    const cells = rows[rowIndex].cells;

    if (rowIndex !== home.row) {
      axis = "y";

      // Nearest actual center also handles centered, incomplete flex rows.
      target = cells.reduce(function (best, candidate) {
        return Math.abs(candidate.x - x) < Math.abs(best.x - x)
          ? candidate
          : best;
      });
    } else {
      const column = along(cells, home.col, "x", "w", x);
      target = cells[column];
    }

    if (!target || target === home) return null;

    const direction = Math.sign(
      axis === "x"
        ? target.x - home.x
        : rowIndex - home.row
    );

    return {
      target: target,
      lock: {
        x: x,
        y: y,
        axis: axis,
        dir: direction
      }
    };
  }

  function applyPlaceholderMove(d, hit) {
    if (!hit || !dragDomIsValid(d)) return false;

    const from = d.order.indexOf(d.placeholder);
    const to = d.order.indexOf(hit.target.el);

    if (from < 0 || to < 0 || from === to) return false;

    const siblings = d.order.filter(function (el) {
      return el !== d.placeholder;
    });

    // Read the current visual positions before cancelling old animations.
    const first = d.instant ? null : readRects(siblings);

    clearFlips(siblings);

    const reference =
      from < to
        ? hit.target.el.nextSibling
        : hit.target.el;

    d.parent.insertBefore(d.placeholder, reference || null);
    if (d.guard) d.guard.takeRecords();

    d.order.splice(from, 1);
    d.order.splice(to, 0, d.placeholder);

    d.lock = hit.lock;

    // Cache true resting slots BEFORE starting the next FLIP animation.
    const last = measureRestingSlots(d);

    if (!d.home) {
      finishDrag(d, true);
      return false;
    }

    runFlip(siblings, first, last, d.instant);

    return true;
  }

  // ---------------------------------------------------------------------------
  // Commit lifecycle and SSE synchronization
  // ---------------------------------------------------------------------------

  function isDragging() {
    return Boolean(window.__agDndDragging);
  }

  function beginOperation(inst, id, element, initialIds) {
    if (!inst.batch) {
      inst.batch = {
        first: initialIds.slice(),
        confirmed: initialIds.slice(),
        requested: initialIds.slice(),
        accepted: false,
        failed: false,
        cancelled: false,
        reverted: false,
        instant: instantMode(inst),
        focusId: null
      };
    }

    endingInstances.add(inst);
    window.__agDndDragging = true;

    const detail = {
      id: id,
      container: inst.container,
      element: element
    };

    dispatch("ag:dndstart", detail);
    safeCall(inst.options.onDragStart, detail);
  }

  function emitDragEnd(inst, info) {
    dispatch("ag:dndend", info);

    safeCall(inst.options.onDragEnd, info);

    Array.from(globalDragEndListeners).forEach(function (callback) {
      safeCall(callback, info);
    });
  }

  function restoreDomOrder(inst, ids, instant) {
    if (inst.detached || !inst.container.isConnected) return false;

    const items = getItems(inst);

    if (!items.length || items.length !== ids.length) return false;

    const currentIds = items.map(function (item) {
      return itemId(item, inst);
    });

    if (!sameMembers(currentIds, ids)) return false;
    if (arraysEqual(currentIds, ids)) return true;

    const parent = items[0].parentElement;

    if (
      !parent ||
      !items.every(function (item) {
        return item.parentElement === parent;
      })
    ) {
      return false;
    }

    const byId = new Map();

    items.forEach(function (item) {
      byId.set(itemId(item, inst), item);
    });

    animateMutation(
      items,
      function () {
        // Preserve non-account children and their original positions.
        const markers = items.map(function (item) {
          const marker = document.createComment("ag-dnd-slot");
          parent.insertBefore(marker, item);
          return marker;
        });

        ids.forEach(function (id, index) {
          parent.insertBefore(byId.get(id), markers[index]);
        });

        markers.forEach(function (marker) {
          marker.remove();
        });
      },
      instant
    );

    return true;
  }

  function flushEndEvents() {
    if (
      flushingEnds ||
      pendingCommits > 0 ||
      keyboardOperation ||
      (activeDrag && activeDrag.started)
    ) {
      return;
    }

    flushingEnds = true;

    const completed = [];

    try {
      Array.from(endingInstances).forEach(function (inst) {
        const batch = inst.batch;

        if (!batch) {
          endingInstances.delete(inst);
          return;
        }

        if (batch.failed && !inst.detached) {
          const current = getOrderedIds(inst);

          // Do not revive stale DOM after a third-party replacement.
          if (arraysEqual(current, batch.requested)) {
            restoreDomOrder(inst, batch.confirmed, batch.instant);
          }
        }

        if (!inst.detached) {
          tagItems(inst);
        }

        let finalIds = batch.confirmed.slice();

        if (!inst.detached && inst.container.isConnected) {
          const current = getOrderedIds(inst);

          if (validIds(current)) {
            finalIds = current;
          }
        }

        const info = {
          changed:
            batch.accepted &&
            !arraysEqual(batch.first, batch.confirmed),

          orderedIds: finalIds.slice(),

          reverted: Boolean(batch.failed || batch.reverted),

          cancelled: Boolean(batch.cancelled),

          container: inst.container
        };

        completed.push({
          inst: inst,
          info: info,
          focusId: batch.focusId
        });

        inst.batch = null;
        endingInstances.delete(inst);
      });

      // Everything is settled before any theme is allowed to flush SSE.
      window.__agDndDragging = false;

      completed.forEach(function (entry) {
        emitDragEnd(entry.inst, entry.info);

        if (
          entry.focusId &&
          !entry.inst.detached &&
          (
            document.activeElement === document.body ||
            !document.activeElement
          )
        ) {
          const item = getItems(entry.inst).find(function (el) {
            return itemId(el, entry.inst) === entry.focusId;
          });

          if (item && typeof item.focus === "function") {
            try {
              item.focus({ preventScroll: true });
            } catch (_) {
              item.focus();
            }
          }
        }
      });
    } finally {
      flushingEnds = false;

      if (
        endingInstances.size &&
        pendingCommits === 0 &&
        !keyboardOperation &&
        !(activeDrag && activeDrag.started)
      ) {
        flushEndEvents();
      }
    }
  }

  function defaultPostReorder(orderedIds, signal) {
    if (
      window.location.protocol !== "http:" &&
      window.location.protocol !== "https:"
    ) {
      return Promise.resolve(true);
    }

    return window.fetch("/api/accounts/reorder", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        accountIds: orderedIds
      }),
      signal: signal
    }).then(function (response) {
      return Boolean(response && response.ok);
    });
  }

  function failedResult(result) {
    return (
      result === false ||
      Boolean(
        result &&
        typeof result === "object" &&
        result.ok === false
      )
    );
  }

  function executeCommit(handler, ids) {
    const controller =
      typeof AbortController === "function"
        ? new AbortController()
        : null;

    return new Promise(function (resolve) {
      let settled = false;

      function settle(success) {
        if (settled) return;

        settled = true;
        window.clearTimeout(timer);
        resolve(success);
      }

      const timer = window.setTimeout(function () {
        if (controller) {
          try {
            controller.abort();
          } catch (_) {}
        }

        settle(false);
      }, COMMIT_TIMEOUT_MS);

      let result;

      try {
        result = handler
          ? handler(ids.slice())
          : defaultPostReorder(
              ids.slice(),
              controller ? controller.signal : undefined
            );
      } catch (_) {
        settle(false);
        return;
      }

      Promise.resolve(result).then(
        function (value) {
          settle(!failedResult(value));
        },
        function () {
          settle(false);
        }
      );
    });
  }

  function commitReorder(inst, orderedIds) {
    const batch = inst.batch;

    if (!batch) return;

    const ids = orderedIds.slice();
    const handler = inst.options.onReorder;
    const sequence = ++inst.commitSeq;

    batch.requested = ids.slice();
    batch.failed = false;
    batch.reverted = false;
    batch.cancelled = false;

    pendingCommits++;
    window.__agDndDragging = true;

    async function runOne() {
      let success = false;

      try {
        // Coalesce rapid consecutive reorders: if a newer commit is already
        // queued behind an earlier slow request, skip obsolete intermediate commits.
        if (sequence < inst.commitSeq) {
          return;
        }

        success = await executeCommit(handler, ids);

        // Preserve the last confirmed server order even if a newer
        // optimistic order has already been submitted.
        if (success) {
          batch.confirmed = ids.slice();
          batch.accepted = true;
        }

        // Only the latest commit may request a DOM rollback.
        if (sequence === inst.commitSeq) {
          batch.failed = !success;
          batch.reverted = !success;
        }
      } finally {
        pendingCommits = Math.max(0, pendingCommits - 1);

        flushEndEvents();
      }
    }

    inst.commitChain = inst.commitChain.then(runOne, runOne);
  }

  // ---------------------------------------------------------------------------
  // Pointer capture, native selection and click suppression
  // ---------------------------------------------------------------------------

  function acquireCapture(d, el) {
    if (!el || typeof el.setPointerCapture !== "function") {
      return false;
    }

    try {
      el.setPointerCapture(d.pointerId);
      d.capture = el;
      return true;
    } catch (_) {
      return false;
    }
  }

  function releaseCapture(d) {
    const el = d.capture;

    d.capture = null;

    if (!el || typeof el.releasePointerCapture !== "function") {
      return;
    }

    try {
      if (
        !el.hasPointerCapture ||
        el.hasPointerCapture(d.pointerId)
      ) {
        el.releasePointerCapture(d.pointerId);
      }
    } catch (_) {}
  }

  function onLostPointerCapture(event) {
    const d = activeDrag;

    if (
      !d ||
      d.finishing ||
      event.pointerId !== d.pointerId
    ) {
      return;
    }

    // A previous capture target may emit lostpointercapture when
    // activation transfers capture to the stable container.
    if (event.target !== d.capture) return;

    if (!d.started) {
      d.capture = null;

      // A pre-threshold SSE replacement can detach the original target.
      // Keep window listeners alive so activation can resolve by account ID.
      if (!d.item.isConnected) return;

      if (event.buttons === 0) {
        finishDrag(d, true);
      }

      return;
    }

    finishDrag(d, true);
  }

  function onSelectStart(event) {
    const d = activeDrag;

    if (!d || d.finishing) return;

    if (
      d.started ||
      event.target === d.item ||
      d.item.contains(event.target)
    ) {
      event.preventDefault();
    }
  }

  function clearSelection() {
    try {
      const selection = window.getSelection();

      if (selection && !selection.isCollapsed) {
        selection.removeAllRanges();
      }
    } catch (_) {}
  }

  function suppressDragClick(d) {
    suppressedClick = {
      pointerId: d.pointerId,
      x: d.x,
      y: d.y,
      time: now()
    };
  }

  function onClickCapture(event) {
    const blocked = suppressedClick;

    if (!blocked || event.detail === 0) return;

    if (now() - blocked.time > 750) {
      suppressedClick = null;
      return;
    }

    if (
      typeof event.pointerId === "number" &&
      event.pointerId > 0 &&
      event.pointerId !== blocked.pointerId
    ) {
      return;
    }

    if (
      Math.hypot(
        event.clientX - blocked.x,
        event.clientY - blocked.y
      ) > 18
    ) {
      return;
    }

    suppressedClick = null;

    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();
  }

  window.addEventListener(
    "pointerdown",
    function () {
      // A new physical click must never be swallowed by the previous drag.
      suppressedClick = null;
    },
    true
  );

  window.addEventListener("click", onClickCapture, true);

  function targetItem(inst, target, requireHandle) {
    if (!target || target.nodeType !== 1) return null;

    const item = target.closest(inst.options.itemSelector);

    if (!item || !inst.container.contains(item)) return null;

    if (item.closest("[data-ag-dnd-placeholder]")) return null;

    const owner = item.closest('[data-ag-dnd-container="1"]');

    if (owner !== inst.container) return null;

    const ignored = target.closest(inst.options.ignoreSelector);

    if (ignored && item.contains(ignored)) return null;

    if (requireHandle && inst.options.handleSelector) {
      const handle = target.closest(inst.options.handleSelector);

      if (!handle || !item.contains(handle)) return null;
    }

    return item;
  }

  function onNativeDragStart(inst, event) {
    const item = targetItem(inst, event.target, false);

    if (item) {
      event.preventDefault();
    }
  }

  // ---------------------------------------------------------------------------
  // Active drag DOM protection
  // ---------------------------------------------------------------------------

  function dragDomIsValid(d) {
    return Boolean(
      d &&
      d.started &&
      !d.inst.detached &&
      d.inst.container.isConnected &&
      d.parent &&
      d.parent.isConnected &&
      d.inst.container.contains(d.parent) &&
      d.placeholder &&
      d.placeholder.parentElement === d.parent &&
      d.host &&
      d.host.isConnected &&
      d.item.parentElement === d.host &&
      d.order.every(function (el) {
        return el.parentElement === d.parent;
      })
    );
  }

  function observeActiveDrag(d) {
    if (typeof MutationObserver !== "function") return;

    const observer = new MutationObserver(function () {
      if (
        activeDrag !== d ||
        !d.started ||
        d.finishing
      ) {
        return;
      }

      if (!dragDomIsValid(d)) {
        finishDrag(d, true);
        return;
      }

      // Detect externally inserted account cards without measuring layout.
      const actual = getItems(d.inst);

      const expected = d.order.filter(function (el) {
        return el !== d.placeholder;
      });

      if (
        actual.length !== expected.length ||
        actual.some(function (el, index) {
          return el !== expected[index];
        })
      ) {
        finishDrag(d, true);
      }
    });

    observer.observe(d.parent, {
      childList: true
    });

    observer.observe(d.host, {
      childList: true
    });

    // Watch direct ancestor removal without observing the entire document
    // subtree or reacting to unrelated SSE text updates.
    let ancestor = d.parent.parentElement;

    while (ancestor) {
      observer.observe(ancestor, {
        childList: true
      });

      ancestor = ancestor.parentElement;
    }

    d.guard = observer;
  }

  // ---------------------------------------------------------------------------
  // Drag activation and frame processing
  // ---------------------------------------------------------------------------

  function scheduleFrame(d) {
    if (
      activeDrag !== d ||
      !d.started ||
      d.finishing ||
      d.rafId !== null
    ) {
      return;
    }

    d.rafId = window.requestAnimationFrame(function (timestamp) {
      processDragFrame(d, timestamp);
    });
  }

  function cancelFrame(d) {
    if (d.rafId !== null) {
      window.cancelAnimationFrame(d.rafId);
      d.rafId = null;
    }
  }

  function processDragFrame(d, timestamp) {
    d.rafId = null;

    if (
      activeDrag !== d ||
      !d.started ||
      d.finishing
    ) {
      return;
    }

    if (!dragDomIsValid(d)) {
      finishDrag(d, true);
      return;
    }

    if (d.layoutDirty && !refreshLayout(d)) {
      finishDrag(d, true);
      return;
    }

    // Normal pointer frames reach this point using cached geometry only.
    const hit = computeTargetInsertion(d);

    if (hit) {
      applyPlaceholderMove(d, hit);

      if (activeDrag !== d || d.finishing) return;
    }

    const dx = d.x - d.x0;
    const dy = d.y - d.y0;

    if (dx !== d.renderedX || dy !== d.renderedY) {
      important(d.item, "transform", translate(dx, dy));

      d.renderedX = dx;
      d.renderedY = dy;
    }

    d.lastHitX = d.x;
    d.lastHitY = d.y;
    d.lastHitScrollX = d.scrollX;
    d.lastHitScrollY = d.scrollY;

    if (autoScroll(d, timestamp)) {
      scheduleFrame(d);
    } else {
      d.lastAutoTime = 0;
    }
  }

  function activateDrag(d) {
    const inst = d.inst;

    if (
      activeDrag !== d ||
      inst.detached ||
      !inst.container.isConnected
    ) {
      finishDrag(d, true);
      return false;
    }

    const items = getItems(inst);

    // An SSE innerHTML replacement may have invalidated the original item.
    let item = d.item;

    if (
      !item.isConnected ||
      !inst.container.contains(item) ||
      itemId(item, inst) !== d.itemId ||
      !items.includes(item)
    ) {
      item = items.find(function (el) {
        return itemId(el, inst) === d.itemId;
      });
    }

    if (!item || items.length < 2) {
      finishDrag(d, true);
      return false;
    }

    const parent = item.parentElement;

    if (
      !parent ||
      !items.every(function (el) {
        return el.parentElement === parent;
      })
    ) {
      finishDrag(d, true);
      return false;
    }

    const ids = items.map(function (el) {
      return itemId(el, inst);
    });

    if (!validIds(ids)) {
      finishDrag(d, true);
      return false;
    }

    const visualRect = rectOf(item);

    if (visualRect.width <= 0 || visualRect.height <= 0) {
      finishDrag(d, true);
      return false;
    }

    const appearance = readInheritedAppearance(item);

    clearSelection();

    // Capture on the stable container before moving the original node.
    acquireCapture(d, inst.container);

    clearFlips(items);

    d.item = item;
    d.parent = parent;
    d.initialOrder = items.slice();
    d.initialIds = ids.slice();
    d.initialIndex = items.indexOf(item);

    d.startRect = visualRect;
    d.cx = visualRect.left + visualRect.width / 2;
    d.cy = visualRect.top + visualRect.height / 2;

    d.savedStyles = saveInlineStyles(item);
    d.instant = instantMode(inst);

    d.order = items.slice();
    d.placeholder = createPlaceholder(item, inst);
    d.order[d.initialIndex] = d.placeholder;

    d.marker = document.createComment("ag-dnd-origin");

    d.started = true;

    // Set the global flag before any DOM mutation or theme callback.
    window.__agDndDragging = true;

    try {
      inst.container.classList.add("ag-dnd-active");

      document.documentElement.classList.add(
        "ag-dnd-is-dragging"
      );

      parent.insertBefore(d.marker, item);
      parent.replaceChild(d.placeholder, item);

      d.host = createFloatingHost(appearance);
      d.host.appendChild(item);

      positionFloatingItem(d);

      d.renderedX = d.x - d.x0;
      d.renderedY = d.y - d.y0;

      measureRestingSlots(d);

      if (!d.home || d.slots.length < 2) {
        finishDrag(d, true);
        return false;
      }

      observeActiveDrag(d);

      beginOperation(inst, d.itemId, item, ids);

      if (activeDrag !== d || !dragDomIsValid(d)) {
        if (activeDrag === d) finishDrag(d, true);
        return false;
      }

      scheduleFrame(d);

      return true;
    } catch (error) {
      console.error("[AccountDnd] Drag activation failed", error);

      finishDrag(d, true);
      return false;
    }
  }

  // ---------------------------------------------------------------------------
  // Drop and cancellation
  // ---------------------------------------------------------------------------

  function finishDrag(d, cancelled) {
    if (!d || activeDrag !== d || d.finishing) return;

    d.finishing = true;

    cancelFrame(d);
    removeWindowListeners();

    if (d.guard) {
      d.guard.disconnect();
      d.guard = null;
    }

    releaseCapture(d);

    if (!d.started) {
      activeDrag = null;
      flushEndEvents();
      return;
    }

    const inst = d.inst;
    const item = d.item;
    const parent = d.parent;
    const placeholder = d.placeholder;

    const validBeforeDrop = dragDomIsValid(d);

    cancelled = Boolean(cancelled || !validBeforeDrop);

    let restored = false;
    let finalIds = d.initialIds.slice();

    try {
      if (
        placeholder &&
        placeholder.parentElement === parent &&
        parent &&
        parent.isConnected &&
        inst.container.contains(parent)
      ) {
        if (
          cancelled &&
          d.marker &&
          d.marker.parentNode === parent
        ) {
          parent.insertBefore(item, d.marker.nextSibling);
          placeholder.remove();
        } else {
          parent.replaceChild(item, placeholder);
        }

        restored = true;
      } else if (
        parent &&
        parent.isConnected &&
        inst.container.contains(parent)
      ) {
        // Preserve an externally rendered replacement, if one exists.
        const replacement = getItems(inst).find(function (el) {
          return itemId(el, inst) === d.itemId;
        });

        if (
          !replacement &&
          d.marker &&
          d.marker.parentNode === parent
        ) {
          parent.insertBefore(item, d.marker.nextSibling);
          restored = true;
        }
      }

      if (placeholder && placeholder.parentNode) {
        placeholder.remove();
      }

      if (d.marker && d.marker.parentNode) {
        d.marker.remove();
      }

      if (restored) {
        restoreFloatingItem(d);
      } else {
        item.classList.remove("ag-dnd-dragging");
        restoreInlineStyles(item, d.savedStyles);
      }

      if (restored && !inst.detached) {
        finalIds = getOrderedIds(inst);

        if (!sameMembers(finalIds, d.initialIds)) {
          cancelled = true;
        }
      }
    } catch (error) {
      cancelled = true;

      console.error("[AccountDnd] Drop cleanup failed", error);

      try {
        if (
          item.parentElement === d.host &&
          placeholder &&
          placeholder.parentNode === parent
        ) {
          parent.replaceChild(item, placeholder);
          restored = true;
        }

        item.classList.remove("ag-dnd-dragging");
        restoreInlineStyles(item, d.savedStyles);
      } catch (_) {}
    } finally {
      if (placeholder && placeholder.parentNode) {
        placeholder.remove();
      }

      if (d.marker && d.marker.parentNode) {
        d.marker.remove();
      }

      removeFloatingHost(d.host);

      inst.container.classList.remove("ag-dnd-active");

      document.documentElement.classList.remove(
        "ag-dnd-is-dragging"
      );

      activeDrag = null;

      suppressDragClick(d);
    }

    if (!inst.detached) {
      tagItems(inst);
    }

    const batch = inst.batch;

    if (!batch) {
      // Activation failed before a public drag-start event was emitted.
      if (!pendingCommits && !endingInstances.size) {
        window.__agDndDragging = false;
      }

      flushEndEvents();
      return;
    }

    if (cancelled || !restored) {
      batch.cancelled = true;
      batch.reverted = true;

      flushEndEvents();
      return;
    }

    if (!arraysEqual(d.initialIds, finalIds)) {
      commitReorder(inst, finalIds);
    } else {
      flushEndEvents();
    }
  }

  // ---------------------------------------------------------------------------
  // Pointer event handlers
  // ---------------------------------------------------------------------------

  function onWindowPointerMove(event) {
    const d = activeDrag;

    if (
      !d ||
      d.finishing ||
      event.pointerId !== d.pointerId
    ) {
      return;
    }

    if (event.pointerType === "mouse" && event.buttons === 0) {
      finishDrag(d, true);
      return;
    }

    d.x = event.clientX;
    d.y = event.clientY;

    if (!d.started) {
      const dx = d.x - d.x0;
      const dy = d.y - d.y0;

      if (dx * dx + dy * dy < d.threshold * d.threshold) {
        return;
      }

      if (!activateDrag(d)) return;
    }

    if (event.cancelable) {
      event.preventDefault();
    }

    scheduleFrame(d);
  }

  function onWindowPointerUp(event) {
    const d = activeDrag;

    if (
      !d ||
      d.finishing ||
      event.pointerId !== d.pointerId
    ) {
      return;
    }

    d.x = event.clientX;
    d.y = event.clientY;

    if (d.started) {
      cancelFrame(d);

      if (!dragDomIsValid(d)) {
        finishDrag(d, true);
        return;
      }

      updateScrollOffsets(d);

      if (d.layoutDirty && !refreshLayout(d)) {
        finishDrag(d, true);
        return;
      }

      // A pointerup may arrive before the scheduled animation frame.
      // Resolve its final geometry synchronously without another visual write.
      const needsFinalHit =
        d.lastHitX !== d.x ||
        d.lastHitY !== d.y ||
        d.lastHitScrollX !== d.scrollX ||
        d.lastHitScrollY !== d.scrollY;

      if (needsFinalHit) {
        const hit = computeTargetInsertion(d);

        if (hit) applyPlaceholderMove(d, hit);
      }
    }

    if (activeDrag === d) {
      finishDrag(d, false);
    }
  }

  function onWindowPointerCancel(event) {
    const d = activeDrag;

    if (d && event.pointerId === d.pointerId) {
      finishDrag(d, true);
    }
  }

  function onWindowKeyDown(event) {
    const d = activeDrag;

    if (!d || event.key !== "Escape") return;

    if (d.started) {
      event.preventDefault();
      event.stopPropagation();
    }

    finishDrag(d, true);
  }

  function onWindowBlur() {
    if (activeDrag) {
      finishDrag(activeDrag, true);
    }
  }

  function onVisibilityChange() {
    if (document.hidden && activeDrag) {
      finishDrag(activeDrag, true);
    }
  }

  function addWindowListeners() {
    window.addEventListener("pointermove", onWindowPointerMove, {
      capture: true,
      passive: false
    });

    window.addEventListener(
      "pointerup",
      onWindowPointerUp,
      true
    );

    window.addEventListener(
      "pointercancel",
      onWindowPointerCancel,
      true
    );

    window.addEventListener(
      "lostpointercapture",
      onLostPointerCapture,
      true
    );

    window.addEventListener("keydown", onWindowKeyDown, true);
    window.addEventListener("blur", onWindowBlur);

    window.addEventListener("resize", onResize, {
      passive: true
    });

    window.addEventListener("scroll", onScroll, {
      capture: true,
      passive: true
    });

    document.addEventListener("selectstart", onSelectStart, true);

    document.addEventListener(
      "visibilitychange",
      onVisibilityChange
    );
  }

  function removeWindowListeners() {
    window.removeEventListener(
      "pointermove",
      onWindowPointerMove,
      true
    );

    window.removeEventListener(
      "pointerup",
      onWindowPointerUp,
      true
    );

    window.removeEventListener(
      "pointercancel",
      onWindowPointerCancel,
      true
    );

    window.removeEventListener(
      "lostpointercapture",
      onLostPointerCapture,
      true
    );

    window.removeEventListener("keydown", onWindowKeyDown, true);
    window.removeEventListener("blur", onWindowBlur);
    window.removeEventListener("resize", onResize);
    window.removeEventListener("scroll", onScroll, true);

    document.removeEventListener(
      "selectstart",
      onSelectStart,
      true
    );

    document.removeEventListener(
      "visibilitychange",
      onVisibilityChange
    );
  }

  function handleContainerPointerDown(inst, event) {
    if (activeDrag || keyboardOperation || inst.detached) return;

    if (event.defaultPrevented) return;
    if (event.isPrimary === false) return;
    if (event.button !== 0) return;

    const item = targetItem(inst, event.target, true);

    if (!item) return;

    const id = itemId(item, inst);

    if (!id) return;

    // Avoid starting a gesture when there is no possible destination.
    if (getItems(inst).length < 2) return;

    const d = {
      inst: inst,
      item: item,
      itemId: id,
      pointerId: event.pointerId,
      pointerType: event.pointerType,

      threshold: inst.options.threshold,

      started: false,
      finishing: false,
      capture: null,

      x0: event.clientX,
      y0: event.clientY,
      x: event.clientX,
      y: event.clientY,

      cx: 0,
      cy: 0,

      renderedX: 0,
      renderedY: 0,

      parent: null,
      host: null,
      marker: null,
      placeholder: null,

      initialOrder: [],
      initialIds: [],
      initialIndex: -1,

      order: [],
      slots: [],
      rows: [],
      home: null,
      mode: "row",

      startRect: null,
      savedStyles: null,

      instant: false,
      layoutDirty: false,

      scrollX: 0,
      scrollY: 0,
      ports: [],

      viewportWidth: 0,
      viewportHeight: 0,
      lastAutoTime: 0,

      lock: null,
      guard: null,
      rafId: null,

      lastHitX: null,
      lastHitY: null,
      lastHitScrollX: null,
      lastHitScrollY: null
    };

    activeDrag = d;

    addWindowListeners();

    // Capture the original target first so a normal, sub-threshold click
    // still reaches rename spans and theme 08's focusable pill content.
    acquireCapture(d, event.target);

    // Intentionally do not preventDefault on pointerdown.
  }

  // ---------------------------------------------------------------------------
  // Keyboard reordering
  // ---------------------------------------------------------------------------

  function handleContainerKeyDown(inst, event) {
    if (
      activeDrag ||
      keyboardOperation ||
      inst.detached ||
      event.defaultPrevented ||
      !event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey
    ) {
      return;
    }

    let direction = 0;

    if (
      event.key === "ArrowLeft" ||
      event.key === "ArrowUp"
    ) {
      direction = -1;
    } else if (
      event.key === "ArrowRight" ||
      event.key === "ArrowDown"
    ) {
      direction = 1;
    } else {
      return;
    }

    const rawTarget = event.target;
    if (!rawTarget || rawTarget.nodeType !== 1) return;
    if (rawTarget.closest('input, textarea, select, [contenteditable="true"], [contenteditable=""], [contenteditable]:not([contenteditable="false"])')) return;
    const item = rawTarget.closest(inst.options.itemSelector);
    if (!item || !inst.container.contains(item) || item.closest("[data-ag-dnd-placeholder]")) return;
    if (item.closest('[data-ag-dnd-container="1"]') !== inst.container) return;

    const parent = item.parentElement;
    const items = getItems(inst);

    if (
      !parent ||
      items.length < 2 ||
      !items.every(function (el) {
        return el.parentElement === parent;
      })
    ) {
      return;
    }

    const index = items.indexOf(item);
    const nextIndex = index + direction;

    if (
      index < 0 ||
      nextIndex < 0 ||
      nextIndex >= items.length
    ) {
      return;
    }

    const initialIds = items.map(function (el) {
      return itemId(el, inst);
    });

    if (!validIds(initialIds)) return;

    event.preventDefault();
    event.stopPropagation();

    const id = itemId(item, inst);
    const instant = instantMode(inst);

    keyboardOperation = true;

    try {
      beginOperation(inst, id, item, initialIds);

      if (
        inst.detached ||
        !item.isConnected ||
        item.parentElement !== parent
      ) {
        if (inst.batch) {
          inst.batch.cancelled = true;
          inst.batch.reverted = true;
        }

        return;
      }

      animateMutation(
        items,
        function () {
          if (direction < 0) {
            parent.insertBefore(item, items[nextIndex]);
          } else {
            parent.insertBefore(
              item,
              items[nextIndex].nextSibling
            );
          }
        },
        instant
      );

      const target = event.target;

      if (target && typeof target.focus === "function") {
        try {
          target.focus({ preventScroll: true });
        } catch (_) {
          target.focus();
        }
      }

      const finalIds = getOrderedIds(inst);

      if (
        sameMembers(initialIds, finalIds) &&
        !arraysEqual(initialIds, finalIds)
      ) {
        inst.batch.focusId = id;
        commitReorder(inst, finalIds);
      }
    } catch (error) {
      console.error("[AccountDnd] Keyboard reorder failed", error);

      if (inst.batch) {
        inst.batch.cancelled = true;
        inst.batch.reverted = true;
      }

      restoreDomOrder(inst, initialIds, instant);
    } finally {
      keyboardOperation = false;
      flushEndEvents();
    }
  }

  // ---------------------------------------------------------------------------
  // Container lifecycle
  // ---------------------------------------------------------------------------

  function attach(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) return null;

    injectStyles();

    const normalized = normalizeOptions(options);
    const existing = instances.get(containerEl);

    if (existing) {
      existing.options = normalized;
      tagItems(existing);

      return existing.api;
    }

    const inst = {
      container: containerEl,
      options: normalized,

      detached: false,
      refreshPending: false,

      tagged: new Set(),
      observer: null,

      commitSeq: 0,
      commitChain: Promise.resolve(),
      batch: null,

      previousContainerTag:
        containerEl.getAttribute("data-ag-dnd-container"),

      onPointerDown: null,
      onKeyDown: null,
      onDragStartNative: null,

      api: null
    };

    inst.onPointerDown = function (event) {
      handleContainerPointerDown(inst, event);
    };

    inst.onKeyDown = function (event) {
      handleContainerKeyDown(inst, event);
    };

    inst.onDragStartNative = function (event) {
      onNativeDragStart(inst, event);
    };

    containerEl.setAttribute("data-ag-dnd-container", "1");

    containerEl.addEventListener(
      "pointerdown",
      inst.onPointerDown
    );

    containerEl.addEventListener(
      "keydown",
      inst.onKeyDown
    );

    containerEl.addEventListener(
      "dragstart",
      inst.onDragStartNative,
      true
    );

    inst.api = {
      detach: function () {
        detach(containerEl);
      },

      refresh: function () {
        tagItems(inst);
      }
    };

    instances.set(containerEl, inst);
    attachedInstances.add(inst);

    tagItems(inst);

    if (typeof MutationObserver === "function") {
      inst.observer = new MutationObserver(function (records) {
        if (inst.detached) return;

        if (
          activeDrag &&
          activeDrag.inst === inst &&
          activeDrag.started
        ) {
          inst.refreshPending = true;
          return;
        }

        const changed = records.some(function (record) {
          return (
            record.addedNodes.length > 0 ||
            record.removedNodes.length > 0
          );
        });

        if (changed) {
          tagItems(inst);
        }
      });

      inst.observer.observe(containerEl, {
        childList: true,
        subtree: true
      });
    }

    return inst.api;
  }

  function detach(containerEl) {
    if (!containerEl) return;

    const inst = instances.get(containerEl);

    if (!inst) return;

    if (inst.observer) {
      inst.observer.disconnect();
      inst.observer = null;
    }

    if (activeDrag && activeDrag.inst === inst) {
      finishDrag(activeDrag, true);
    }

    inst.detached = true;

    containerEl.removeEventListener(
      "pointerdown",
      inst.onPointerDown
    );

    containerEl.removeEventListener(
      "keydown",
      inst.onKeyDown
    );

    containerEl.removeEventListener(
      "dragstart",
      inst.onDragStartNative,
      true
    );

    inst.tagged.forEach(function (el) {
      clearFlip(el);
      restoreTag(el);
    });

    inst.tagged.clear();

    containerEl.classList.remove("ag-dnd-active");

    if (inst.previousContainerTag === null) {
      containerEl.removeAttribute("data-ag-dnd-container");
    } else {
      containerEl.setAttribute(
        "data-ag-dnd-container",
        inst.previousContainerTag
      );
    }

    instances.delete(containerEl);
    attachedInstances.delete(inst);

    flushEndEvents();
  }

  function onDragEnd(callback) {
    if (typeof callback !== "function") {
      return function () {};
    }

    globalDragEndListeners.add(callback);

    return function unsubscribe() {
      globalDragEndListeners.delete(callback);
    };
  }

  // ---------------------------------------------------------------------------
  // Public API
  // ---------------------------------------------------------------------------

  window.AccountDnd = {
    __version: "2.0.0",
    attach: attach,
    detach: detach,
    isDragging: isDragging,
    onDragEnd: onDragEnd,
    refreshAll: refreshAll
  };
})();
