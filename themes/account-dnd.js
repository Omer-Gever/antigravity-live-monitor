(function () {
  "use strict";

  if (window.AccountDnd && window.AccountDnd.__version === "1.0.0") {
    return;
  }

  var DEFAULT_ITEM_SELECTOR = "[data-account-id]";
  var DEFAULT_ID_ATTR = "data-account-id";
  var DEFAULT_IGNORE_SELECTOR =
    "button, input, select, textarea, a, label, option, [contenteditable], [data-dnd-ignore]";
  var DEFAULT_THRESHOLD = 5;
  var FLIP_DURATION_MS = 180;
  var FLIP_EASING = "cubic-bezier(0.2, 0.8, 0.2, 1)";

  var instances = new WeakMap();
  var globalDragEndListeners = new Set();
  var activeDrag = null;
  var stylesInjected = false;
  var clickSuppressTimer = null;
  var clickSuppressHandler = null;
  var flipCleanupMap = new WeakMap();

  function detectReducedOrEink() {
    try {
      if (
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
      ) {
        return true;
      }
    } catch (_e) {}

    try {
      var path = (window.location.pathname || "").toLowerCase();
      var search = (window.location.search || "").toLowerCase();
      if (path.indexOf("14-eink-carta") !== -1 || search.indexOf("14-eink-carta") !== -1) {
        return true;
      }
      var tsScript = document.querySelector("script[data-theme-id]");
      if (tsScript) {
        var tid = (tsScript.getAttribute("data-theme-id") || "").toLowerCase();
        if (tid === "14-eink-carta") return true;
      }
      if (document.body && document.body.classList && document.body.classList.contains("theme-eink")) {
        return true;
      }
      if ((document.title || "").indexOf("CARTA 1300") !== -1) {
        return true;
      }
    } catch (_e2) {}

    return false;
  }

  function injectStyles() {
    if (stylesInjected || document.getElementById("agAccountDndStyles")) {
      stylesInjected = true;
      return;
    }
    var head = document.head || document.documentElement;
    if (!head) return;
    var st = document.createElement("style");
    st.id = "agAccountDndStyles";
    st.textContent = [
      "[data-ag-dnd-item='1'] { cursor: grab; }",
      "[data-ag-dnd-item='1'] button, [data-ag-dnd-item='1'] a, [data-ag-dnd-item='1'] select { cursor: pointer; }",
      "[data-ag-dnd-item='1'] input, [data-ag-dnd-item='1'] textarea, [data-ag-dnd-item='1'] [contenteditable] { cursor: text; }",
      "[data-ag-dnd-handle='1'] { cursor: grab; touch-action: none; }",
      ".ag-dnd-dragging {",
      "  cursor: grabbing !important;",
      "  opacity: 0.94;",
      "  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.28);",
      "  outline: 1.5px solid currentColor;",
      "  outline-offset: -1px;",
      "  z-index: 2147482000 !important;",
      "  pointer-events: none !important;",
      "  user-select: none !important;",
      "  -webkit-user-select: none !important;",
      "  will-change: transform;",
      "}",
      ".ag-dnd-placeholder {",
      "  border: 1.5px dashed currentColor;",
      "  opacity: 0.28;",
      "  background: transparent;",
      "  pointer-events: none;",
      "  box-sizing: border-box;",
      "  visibility: visible;",
      "}",
      "html.ag-dnd-is-dragging, html.ag-dnd-is-dragging * {",
      "  cursor: grabbing !important;",
      "  user-select: none !important;",
      "  -webkit-user-select: none !important;",
      "}"
    ].join("\n");
    head.appendChild(st);
    stylesInjected = true;
  }

  function normalizeOptions(options) {
    var opts = options && typeof options === "object" ? options : {};
    var threshold =
      typeof opts.threshold === "number" && opts.threshold >= 0
        ? opts.threshold
        : DEFAULT_THRESHOLD;
    return {
      itemSelector:
        typeof opts.itemSelector === "string" && opts.itemSelector.trim()
          ? opts.itemSelector.trim()
          : DEFAULT_ITEM_SELECTOR,
      idAttr:
        typeof opts.idAttr === "string" && opts.idAttr.trim()
          ? opts.idAttr.trim()
          : DEFAULT_ID_ATTR,
      ignoreSelector:
        typeof opts.ignoreSelector === "string"
          ? opts.ignoreSelector
          : DEFAULT_IGNORE_SELECTOR,
      handleSelector:
        typeof opts.handleSelector === "string" && opts.handleSelector.trim()
          ? opts.handleSelector.trim()
          : null,
      threshold: threshold,
      instant: typeof opts.instant === "boolean" ? opts.instant : detectReducedOrEink(),
      onReorder: typeof opts.onReorder === "function" ? opts.onReorder : null,
      onDragStart: typeof opts.onDragStart === "function" ? opts.onDragStart : null,
      onDragEnd: typeof opts.onDragEnd === "function" ? opts.onDragEnd : null
    };
  }

  function getItems(inst) {
    var container = inst.container;
    var sel = inst.options.itemSelector;
    var nodes;
    try {
      nodes = container.querySelectorAll(sel);
    } catch (_e) {
      return [];
    }
    var out = [];
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (!el || el.nodeType !== 1) continue;
      if (el.getAttribute("data-ag-dnd-placeholder") === "1") continue;
      // Only include items whose direct/nearest tracked container is this container
      if (el.parentElement === container) {
        out.push(el);
      }
    }
    // Fallback if items are wrapped inside a single inner wrapper (rare)
    if (out.length === 0 && nodes.length > 0) {
      for (var j = 0; j < nodes.length; j++) {
        var el2 = nodes[j];
        if (el2 && el2.nodeType === 1 && el2.getAttribute("data-ag-dnd-placeholder") !== "1") {
          out.push(el2);
        }
      }
    }
    return out;
  }

  function getItemId(el, idAttr) {
    if (!el || !el.getAttribute) return "";
    return (el.getAttribute(idAttr) || "").trim();
  }

  function getOrderedIds(inst) {
    var items = getItems(inst);
    var idAttr = inst.options.idAttr;
    var ids = [];
    for (var i = 0; i < items.length; i++) {
      var id = getItemId(items[i], idAttr);
      if (id) ids.push(id);
    }
    return ids;
  }

  function tagItems(inst) {
    var items = getItems(inst);
    var handleSel = inst.options.handleSelector;
    for (var i = 0; i < items.length; i++) {
      var item = items[i];
      if (item.getAttribute("data-ag-dnd-item") !== "1") {
        item.setAttribute("data-ag-dnd-item", "1");
      }
      if (handleSel) {
        try {
          var handles = item.querySelectorAll(handleSel);
          for (var h = 0; h < handles.length; h++) {
            handles[h].setAttribute("data-ag-dnd-handle", "1");
          }
        } catch (_e) {}
      }
    }
  }

  function suppressNextClick() {
    if (clickSuppressHandler) {
      window.removeEventListener("click", clickSuppressHandler, true);
      clickSuppressHandler = null;
    }
    if (clickSuppressTimer) {
      window.clearTimeout(clickSuppressTimer);
      clickSuppressTimer = null;
    }
    clickSuppressHandler = function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      if (ev.stopImmediatePropagation) ev.stopImmediatePropagation();
      window.removeEventListener("click", clickSuppressHandler, true);
      clickSuppressHandler = null;
      if (clickSuppressTimer) {
        window.clearTimeout(clickSuppressTimer);
        clickSuppressTimer = null;
      }
    };
    window.addEventListener("click", clickSuppressHandler, true);
    clickSuppressTimer = window.setTimeout(function () {
      if (clickSuppressHandler) {
        window.removeEventListener("click", clickSuppressHandler, true);
        clickSuppressHandler = null;
      }
      clickSuppressTimer = null;
    }, 120);
  }

  function clearFlipOnElement(el) {
    var prev = flipCleanupMap.get(el);
    if (prev) {
      prev();
      flipCleanupMap.delete(el);
    }
  }

  function runFlip(container, elements, firstRects, instant) {
    if (instant || !elements.length) return;

    // Clear any in-flight FLIP transforms so lastRects reflect true final layout
    for (var i = 0; i < elements.length; i++) {
      clearFlipOnElement(elements[i]);
    }

    var animated = [];
    for (var j = 0; j < elements.length; j++) {
      var el = elements[j];
      var first = firstRects.get(el);
      if (!first) continue;
      var last = el.getBoundingClientRect();
      var dx = first.left - last.left;
      var dy = first.top - last.top;
      if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) continue;

      var prevTransform = el.style.transform;
      var prevTransition = el.style.transition;
      el.style.transition = "none";
      el.style.transform = "translate3d(" + dx.toFixed(2) + "px, " + dy.toFixed(2) + "px, 0)";
      animated.push({
        el: el,
        prevTransform: prevTransform,
        prevTransition: prevTransition
      });
    }

    if (!animated.length) return;

    // Single batched layout flush
    void container.offsetHeight;

    for (var k = 0; k < animated.length; k++) {
      (function (entry) {
        var el = entry.el;
        var cleaned = false;
        var timer = null;

        function cleanup() {
          if (cleaned) return;
          cleaned = true;
          el.removeEventListener("transitionend", onEnd);
          if (timer) window.clearTimeout(timer);
          el.style.transition = entry.prevTransition;
          el.style.transform = entry.prevTransform;
          if (flipCleanupMap.get(el) === cleanup) {
            flipCleanupMap.delete(el);
          }
        }

        function onEnd(ev) {
          if (ev.target === el && ev.propertyName === "transform") {
            cleanup();
          }
        }

        flipCleanupMap.set(el, cleanup);
        el.addEventListener("transitionend", onEnd);
        timer = window.setTimeout(cleanup, FLIP_DURATION_MS + 60);

        el.style.transition = "transform " + FLIP_DURATION_MS + "ms " + FLIP_EASING;
        el.style.transform = "translate3d(0, 0, 0)";
      })(animated[k]);
    }
  }

  function arraysEqual(a, b) {
    if (a.length !== b.length) return false;
    for (var i = 0; i < a.length; i++) {
      if (a[i] !== b[i]) return false;
    }
    return true;
  }

  function createPlaceholder(el, rect) {
    var tag = el.tagName === "LI" ? "li" : "div";
    var ph = document.createElement(tag);
    var cs = window.getComputedStyle(el);
    var parentCs = el.parentElement ? window.getComputedStyle(el.parentElement) : null;
    var isColFlex = Boolean(
      parentCs &&
      parentCs.display &&
      parentCs.display.indexOf("flex") !== -1 &&
      (parentCs.flexDirection === "column" || parentCs.flexDirection === "column-reverse")
    );
    ph.className = "ag-dnd-placeholder";
    ph.setAttribute("aria-hidden", "true");
    ph.setAttribute("data-ag-dnd-placeholder", "1");
    ph.style.boxSizing = "border-box";
    ph.style.width = rect.width + "px";
    ph.style.height = rect.height + "px";
    ph.style.minWidth = rect.width + "px";
    ph.style.maxWidth = rect.width + "px";
    ph.style.minHeight = rect.height + "px";
    ph.style.maxHeight = rect.height + "px";
    ph.style.marginTop = cs.marginTop;
    ph.style.marginRight = cs.marginRight;
    ph.style.marginBottom = cs.marginBottom;
    ph.style.marginLeft = cs.marginLeft;
    ph.style.flexGrow = "0";
    ph.style.flexShrink = "0";
    ph.style.flexBasis = isColFlex ? (rect.height + "px") : (rect.width + "px");
    ph.style.alignSelf = cs.alignSelf;
    ph.style.borderRadius = cs.borderRadius;
    if (cs.gridColumn && cs.gridColumn !== "auto / auto" && cs.gridColumn !== "auto") {
      ph.style.gridColumn = cs.gridColumn;
    }
    if (cs.gridRow && cs.gridRow !== "auto / auto" && cs.gridRow !== "auto") {
      ph.style.gridRow = cs.gridRow;
    }
    return ph;
  }

  var SAVED_STYLE_PROPS = [
    "position",
    "left",
    "top",
    "width",
    "height",
    "marginTop",
    "marginRight",
    "marginBottom",
    "marginLeft",
    "transform",
    "transition",
    "zIndex",
    "pointerEvents",
    "boxSizing",
    "willChange",
    "opacity"
  ];

  function saveInlineStyles(el) {
    var saved = {};
    for (var i = 0; i < SAVED_STYLE_PROPS.length; i++) {
      var prop = SAVED_STYLE_PROPS[i];
      saved[prop] = el.style[prop];
    }
    return saved;
  }

  function restoreInlineStyles(el, saved) {
    if (!saved) return;
    for (var i = 0; i < SAVED_STYLE_PROPS.length; i++) {
      var prop = SAVED_STYLE_PROPS[i];
      el.style[prop] = saved[prop];
    }
  }

  function defaultPostReorder(orderedIds) {
    if (window.location.protocol !== "http:" && window.location.protocol !== "https:") {
      return Promise.resolve(true);
    }
    return window
      .fetch("/api/accounts/reorder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ accountIds: orderedIds })
      })
      .then(function (resp) {
        return Boolean(resp && resp.ok);
      });
  }

  function isFailedCommitResult(val) {
    if (val === false) return true;
    if (val && typeof val === "object") {
      if (typeof val.ok === "boolean" && !val.ok) return true;
    }
    return false;
  }

  function restoreDomOrder(parent, orderedEls, anchorNode, instant) {
    if (!parent || !orderedEls || !orderedEls.length) return;
    var firstRects = new Map();
    if (!instant) {
      for (var i = 0; i < orderedEls.length; i++) {
        if (orderedEls[i].parentNode === parent) {
          firstRects.set(orderedEls[i], orderedEls[i].getBoundingClientRect());
        }
      }
    }
    var ref = anchorNode && anchorNode.parentNode === parent ? anchorNode : null;
    for (var j = 0; j < orderedEls.length; j++) {
      var el = orderedEls[j];
      if (el && el.parentNode === parent) {
        parent.insertBefore(el, ref);
      }
    }
    if (!instant) {
      runFlip(parent, orderedEls, firstRects, false);
    }
  }

  function emitDragEnd(inst, info) {
    if (inst && inst.options && inst.options.onDragEnd) {
      try {
        inst.options.onDragEnd(info);
      } catch (_e) {}
    }
    globalDragEndListeners.forEach(function (cb) {
      try {
        cb(info);
      } catch (_e2) {}
    });
  }

  function commitReorder(inst, parent, initialOrder, initialIds, orderedIds, anchorNode, instant, onSettled) {
    var handler = inst.options.onReorder || defaultPostReorder;
    inst.commitSeq = (inst.commitSeq || 0) + 1;
    var mySeq = inst.commitSeq;
    var prevChain = inst.commitChain || Promise.resolve();

    function runOne() {
      var settled = false;
      function finish(info) {
        if (settled) return;
        settled = true;
        if (onSettled) onSettled(info);
        // Only emit onDragEnd when this is still the latest commit (prevents stale overwrite)
        if (mySeq === inst.commitSeq) {
          emitDragEnd(inst, info);
        }
      }

      var result;
      try {
        result = handler(orderedIds.slice());
      } catch (_err) {
        if (mySeq === inst.commitSeq) {
          restoreDomOrder(parent, initialOrder, anchorNode, instant);
        }
        finish({ changed: false, orderedIds: initialIds.slice(), reverted: true });
        return Promise.resolve();
      }

      if (result && typeof result.then === "function") {
        return result.then(
          function (val) {
            if (isFailedCommitResult(val)) {
              if (mySeq === inst.commitSeq) {
                restoreDomOrder(parent, initialOrder, anchorNode, instant);
              }
              finish({ changed: false, orderedIds: initialIds.slice(), reverted: true });
            } else {
              finish({ changed: true, orderedIds: orderedIds.slice(), reverted: false });
            }
          },
          function () {
            if (mySeq === inst.commitSeq) {
              restoreDomOrder(parent, initialOrder, anchorNode, instant);
            }
            finish({ changed: false, orderedIds: initialIds.slice(), reverted: true });
          }
        );
      }

      if (isFailedCommitResult(result)) {
        if (mySeq === inst.commitSeq) {
          restoreDomOrder(parent, initialOrder, anchorNode, instant);
        }
        finish({ changed: false, orderedIds: initialIds.slice(), reverted: true });
      } else {
        finish({ changed: true, orderedIds: orderedIds.slice(), reverted: false });
      }
      return Promise.resolve();
    }

    inst.commitChain = prevChain.then(runOne, runOne);
  }

  /**
   * 2D + 1D slot hit-testing with row grouping (handles centered orphan rows cleanly).
   * Returns { parent, beforeNode } or null if placeholder should remain in place.
   */
  function computeTargetInsertion(drag, px, py) {
    var parent = drag.parent;
    var placeholder = drag.placeholder;
    var draggedEl = drag.item;

    var phRect = placeholder.getBoundingClientRect();
    // If pointer is inside placeholder's current box, stay put (eliminates oscillation)
    if (
      px >= phRect.left &&
      px <= phRect.right &&
      py >= phRect.top &&
      py <= phRect.bottom
    ) {
      return null;
    }

    var allItems = getItems(drag.inst);
    var slots = [];
    var siblings = [];
    var children = parent.children;
    var itemSet = new Set(allItems);

    for (var i = 0; i < children.length; i++) {
      var ch = children[i];
      if (ch === draggedEl) continue;
      if (ch === placeholder) {
        slots.push({ el: placeholder, isPlaceholder: true, rect: phRect });
      } else if (itemSet.has(ch)) {
        var r = ch.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) continue;
        slots.push({ el: ch, isPlaceholder: false, rect: r });
        siblings.push(ch);
      }
    }

    if (siblings.length === 0) return null;

    var phSlotIndex = -1;
    var minLeft = Infinity;
    var maxLeft = -Infinity;
    var minHeight = Infinity;
    for (var s = 0; s < slots.length; s++) {
      if (slots[s].isPlaceholder) phSlotIndex = s;
      if (slots[s].rect.left < minLeft) minLeft = slots[s].rect.left;
      if (slots[s].rect.left > maxLeft) maxLeft = slots[s].rect.left;
      if (slots[s].rect.height > 0 && slots[s].rect.height < minHeight) {
        minHeight = slots[s].rect.height;
      }
    }
    if (phSlotIndex === -1) return null;

    var isMultiColumn = maxLeft - minLeft > 24;

    // Helper: construct { beforeNode } for inserting before or after a sibling slot
    function insertBeforeEl(el) {
      return { beforeNode: el };
    }
    function insertAfterEl(el) {
      return { beforeNode: el.nextSibling };
    }

    if (!isMultiColumn) {
      // 1D vertical stack (e.g. sidebar rail)
      for (var v = 0; v < slots.length; v++) {
        var sl = slots[v];
        if (sl.isPlaceholder) continue;
        var vr = sl.rect;
        var ratio = phSlotIndex > v ? 0.65 : 0.35;
        if (py <= vr.top + vr.height * ratio) {
          return insertBeforeEl(sl.el);
        }
      }
      // Below all items -> after last sibling
      return insertAfterEl(siblings[siblings.length - 1]);
    }

    // 2D multi-row or horizontal layout: group slots into visual rows
    var rowTol = Math.max(20, (minHeight === Infinity ? 60 : minHeight) * 0.55);
    var rows = [];
    for (var k = 0; k < slots.length; k++) {
      var entry = slots[k];
      var cy = entry.rect.top + entry.rect.height * 0.5;
      var placed = false;
      for (var ri = 0; ri < rows.length; ri++) {
        if (Math.abs(cy - rows[ri].centerY) <= rowTol) {
          rows[ri].items.push({ slot: entry, slotIndex: k });
          rows[ri].top = Math.min(rows[ri].top, entry.rect.top);
          rows[ri].bottom = Math.max(rows[ri].bottom, entry.rect.bottom);
          rows[ri].centerY = (rows[ri].top + rows[ri].bottom) * 0.5;
          placed = true;
          break;
        }
      }
      if (!placed) {
        rows.push({
          top: entry.rect.top,
          bottom: entry.rect.bottom,
          centerY: cy,
          items: [{ slot: entry, slotIndex: k }]
        });
      }
    }

    rows.sort(function (a, b) {
      return a.top - b.top;
    });

    // Pick target row based on py
    var targetRow = rows[0];
    if (py <= rows[0].top) {
      targetRow = rows[0];
    } else if (py >= rows[rows.length - 1].bottom) {
      targetRow = rows[rows.length - 1];
    } else {
      var bestRowDist = Infinity;
      for (var rIdx = 0; rIdx < rows.length; rIdx++) {
        var row = rows[rIdx];
        if (py >= row.top && py <= row.bottom) {
          targetRow = row;
          break;
        }
        var dist = Math.abs(py - row.centerY);
        if (dist < bestRowDist) {
          bestRowDist = dist;
          targetRow = row;
        }
      }
    }

    // Sort items within targetRow left-to-right
    var rowEntries = targetRow.items.slice().sort(function (a, b) {
      return a.slot.rect.left - b.slot.rect.left;
    });

    var rowSiblings = [];
    for (var rs = 0; rs < rowEntries.length; rs++) {
      if (!rowEntries[rs].slot.isPlaceholder) {
        rowSiblings.push(rowEntries[rs]);
      }
    }
    if (rowSiblings.length === 0) {
      // Only placeholder is in this row -> nothing to swap with in this row
      return null;
    }

    // Pointer in empty left margin of a centered row -> before first sibling in row
    if (px < rowSiblings[0].slot.rect.left) {
      return insertBeforeEl(rowSiblings[0].slot.el);
    }
    // Pointer in empty right margin of a centered row -> after last sibling in row
    var lastRowSib = rowSiblings[rowSiblings.length - 1];
    if (px > lastRowSib.slot.rect.right) {
      return insertAfterEl(lastRowSib.slot.el);
    }

    // Scan left-to-right across the target row
    for (var m = 0; m < rowEntries.length; m++) {
      var re = rowEntries[m];
      if (re.slot.isPlaceholder) continue;
      var rr = re.slot.rect;
      // Direction-aware threshold so dropping onto center of an earlier card inserts BEFORE it,
      // and dropping onto center of a later card inserts AFTER it.
      var hRatio = phSlotIndex > re.slotIndex ? 0.65 : 0.35;
      if (px <= rr.left + rr.width * hRatio) {
        return insertBeforeEl(re.slot.el);
      }
    }

    return insertAfterEl(lastRowSib.slot.el);
  }

  function applyPlaceholderMove(drag, beforeNode, px, py) {
    var parent = drag.parent;
    var placeholder = drag.placeholder;
    var draggedEl = drag.item;

    // Normalize: if beforeNode is draggedEl (position: fixed), skip past it
    if (beforeNode === draggedEl) {
      beforeNode = draggedEl.nextSibling;
    }
    // No-op if placeholder is already at that exact slot
    if (beforeNode === placeholder || placeholder.nextSibling === beforeNode) {
      return false;
    }

    // Prevent unequal-sized card flip-flop at identical/near-identical pointer coordinates
    var now = window.performance ? window.performance.now() : Date.now();
    var movedSinceSwap = Math.hypot(px - drag.lastSwapX, py - drag.lastSwapY);
    if (movedSinceSwap < 6 && drag.lastSwapAt > 0) {
      return false;
    }
    if (
      drag.prevPlaceholderNext === beforeNode &&
      movedSinceSwap < 14 &&
      now - drag.lastSwapAt < 220
    ) {
      return false;
    }

    var items = getItems(drag.inst);
    var siblings = [];
    var firstRects = new Map();
    for (var i = 0; i < items.length; i++) {
      var el = items[i];
      if (el === draggedEl || el.parentNode !== parent) continue;
      siblings.push(el);
      firstRects.set(el, el.getBoundingClientRect());
    }

    drag.prevPlaceholderNext = placeholder.nextSibling === draggedEl ? draggedEl.nextSibling : placeholder.nextSibling;
    parent.insertBefore(placeholder, beforeNode || null);
    drag.lastBeforeNode = beforeNode;
    drag.lastSwapX = px;
    drag.lastSwapY = py;
    drag.lastSwapAt = now;

    runFlip(parent, siblings, firstRects, drag.instant);
    return true;
  }

  function activateDrag(drag) {
    var item = drag.item;
    var inst = drag.inst;
    var parent = item.parentElement;
    if (!parent) {
      cleanupPending(drag);
      return;
    }

    var allItems = getItems(inst);
    var initialOrder = [];
    var initialIds = [];
    var idAttr = inst.options.idAttr;
    for (var i = 0; i < allItems.length; i++) {
      if (allItems[i].parentElement === parent) {
        initialOrder.push(allItems[i]);
        initialIds.push(getItemId(allItems[i], idAttr));
      }
    }
    if (initialOrder.length < 2) {
      cleanupPending(drag);
      return;
    }

    var lastInitial = initialOrder[initialOrder.length - 1];
    drag.parent = parent;
    drag.initialOrder = initialOrder;
    drag.initialIds = initialIds;
    drag.anchorNode = lastInitial ? lastInitial.nextSibling : null;
    drag.started = true;
    drag.instant = inst.options.instant;

    // Clear any in-flight FLIP transform on the dragged card before measuring
    clearFlipOnElement(item);

    var rect = item.getBoundingClientRect();
    drag.startRect = rect;
    drag.savedStyles = saveInlineStyles(item);

    var placeholder = createPlaceholder(item, rect);
    drag.placeholder = placeholder;
    parent.insertBefore(placeholder, item);

    // Float real node in fixed positioning while keeping it in parent so scoped CSS rules match
    item.style.position = "fixed";
    item.style.left = rect.left + "px";
    item.style.top = rect.top + "px";
    item.style.width = rect.width + "px";
    item.style.height = rect.height + "px";
    item.style.marginTop = "0";
    item.style.marginRight = "0";
    item.style.marginBottom = "0";
    item.style.marginLeft = "0";
    item.style.boxSizing = "border-box";
    item.style.transition = "none";
    item.style.transform = "translate3d(0, 0, 0)";
    item.classList.add("ag-dnd-dragging");

    // Compensate for any ancestor transform/filter/contain fixed containing block
    var fixedRect = item.getBoundingClientRect();
    var offX = fixedRect.left - rect.left;
    var offY = fixedRect.top - rect.top;
    if (Math.abs(offX) > 0.5 || Math.abs(offY) > 0.5) {
      item.style.left = (rect.left - offX) + "px";
      item.style.top = (rect.top - offY) + "px";
    }

    inst.container.classList.add("ag-dnd-active");
    document.documentElement.classList.add("ag-dnd-is-dragging");

    try {
      if (inst.container.setPointerCapture) {
        inst.container.setPointerCapture(drag.pointerId);
        drag.captured = true;
      }
    } catch (_e) {}

    if (inst.options.onDragStart) {
      try {
        inst.options.onDragStart({
          id: getItemId(item, idAttr),
          element: item
        });
      } catch (_e2) {}
    }
  }

  function removeWindowListeners() {
    window.removeEventListener("pointermove", onWindowPointerMove, true);
    window.removeEventListener("pointerup", onWindowPointerUp, true);
    window.removeEventListener("pointercancel", onWindowPointerCancel, true);
    window.removeEventListener("keydown", onWindowKeyDown, true);
    window.removeEventListener("blur", onWindowBlur);
  }

  function cleanupPending(drag) {
    if (!drag) return;
    if (drag.rafId) {
      window.cancelAnimationFrame(drag.rafId);
      drag.rafId = null;
    }
    removeWindowListeners();
    if (activeDrag === drag) {
      activeDrag = null;
    }
  }

  function finishDrag(drag, cancelled) {
    if (!drag) return;
    if (drag.rafId) {
      window.cancelAnimationFrame(drag.rafId);
      drag.rafId = null;
    }
    removeWindowListeners();

    if (!drag.started) {
      if (activeDrag === drag) activeDrag = null;
      return;
    }

    var inst = drag.inst;
    var item = drag.item;
    var parent = drag.parent;
    var placeholder = drag.placeholder;

    if (drag.captured && inst.container.releasePointerCapture) {
      try {
        inst.container.releasePointerCapture(drag.pointerId);
      } catch (_e) {}
    }

    item.classList.remove("ag-dnd-dragging");
    restoreInlineStyles(item, drag.savedStyles);
    inst.container.classList.remove("ag-dnd-active");
    document.documentElement.classList.remove("ag-dnd-is-dragging");

    if (placeholder && placeholder.parentNode === parent) {
      parent.insertBefore(item, placeholder);
      parent.removeChild(placeholder);
    } else if (placeholder && placeholder.parentNode) {
      placeholder.parentNode.removeChild(placeholder);
    }

    if (activeDrag === drag) {
      activeDrag = null;
    }

    suppressNextClick();

    if (cancelled) {
      restoreDomOrder(parent, drag.initialOrder, drag.anchorNode, drag.instant);
      emitDragEnd(inst, {
        changed: false,
        orderedIds: drag.initialIds.slice(),
        reverted: true
      });
      return;
    }

    var finalIds = getOrderedIds(inst);
    var changed = !arraysEqual(drag.initialIds, finalIds);

    if (!changed) {
      emitDragEnd(inst, {
        changed: false,
        orderedIds: finalIds,
        reverted: false
      });
      return;
    }

    // Optimistic UI: DOM stays in new order while onReorder runs;
    // revert cleanly only if onReorder fails or returns false.
    commitReorder(
      inst,
      parent,
      drag.initialOrder,
      drag.initialIds,
      finalIds,
      drag.anchorNode,
      drag.instant,
      null
    );
  }

  function processDragFrame() {
    var drag = activeDrag;
    if (!drag || !drag.started) return;
    drag.rafId = null;

    var dx = drag.lastX - drag.startX;
    var dy = drag.lastY - drag.startY;
    drag.item.style.transform =
      "translate3d(" + dx.toFixed(1) + "px, " + dy.toFixed(1) + "px, 0)";

    var target = computeTargetInsertion(drag, drag.lastX, drag.lastY);
    drag.lastHitX = drag.lastX;
    drag.lastHitY = drag.lastY;
    if (target) {
      applyPlaceholderMove(drag, target.beforeNode, drag.lastX, drag.lastY);
    }
  }

  function onWindowPointerMove(e) {
    var drag = activeDrag;
    if (!drag || e.pointerId !== drag.pointerId) return;

    drag.lastX = e.clientX;
    drag.lastY = e.clientY;

    if (!drag.started) {
      var dist = Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY);
      if (dist < drag.threshold) return;
      activateDrag(drag);
      if (!drag.started) return;
    }

    if (e.cancelable) {
      e.preventDefault();
    }

    if (!drag.rafId) {
      drag.rafId = window.requestAnimationFrame(processDragFrame);
    }
  }

  function onWindowPointerUp(e) {
    var drag = activeDrag;
    if (!drag || e.pointerId !== drag.pointerId) return;
    if (drag.started) {
      // Only re-evaluate hit-test on drop if pointer actually moved since last evaluated frame
      var moved =
        drag.lastHitX === null ||
        Math.hypot(e.clientX - drag.lastHitX, e.clientY - drag.lastHitY) >= 2;
      drag.lastX = e.clientX;
      drag.lastY = e.clientY;
      if (drag.rafId) {
        window.cancelAnimationFrame(drag.rafId);
        drag.rafId = null;
      }
      if (moved) {
        var target = computeTargetInsertion(drag, drag.lastX, drag.lastY);
        drag.lastHitX = drag.lastX;
        drag.lastHitY = drag.lastY;
        if (target) {
          applyPlaceholderMove(drag, target.beforeNode, drag.lastX, drag.lastY);
        }
      }
    }
    finishDrag(drag, false);
  }

  function onWindowPointerCancel(e) {
    var drag = activeDrag;
    if (!drag || e.pointerId !== drag.pointerId) return;
    finishDrag(drag, true);
  }

  function onWindowKeyDown(e) {
    var drag = activeDrag;
    if (!drag) return;
    if (e.key === "Escape") {
      e.preventDefault();
      finishDrag(drag, true);
    }
  }

  function onWindowBlur() {
    if (activeDrag) {
      finishDrag(activeDrag, true);
    }
  }

  function handleContainerPointerDown(inst, e) {
    if (activeDrag) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    if (!e.isPrimary) return;

    var target = e.target;
    if (!target || target.nodeType !== 1) return;

    var item = target.closest(inst.options.itemSelector);
    if (!item || !inst.container.contains(item)) return;

    var handleEl = null;
    if (inst.options.handleSelector) {
      handleEl = target.closest(inst.options.handleSelector);
      if (!handleEl || !item.contains(handleEl)) return;
    }

    if (inst.options.ignoreSelector) {
      var ignored = target.closest(inst.options.ignoreSelector);
      if (ignored && item.contains(ignored)) {
        // Allow drag only if explicit handle is nested inside or equal to ignored element
        if (!handleEl || !ignored.contains(handleEl)) {
          return;
        }
      }
    }

    activeDrag = {
      inst: inst,
      item: item,
      parent: null,
      pointerId: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      lastX: e.clientX,
      lastY: e.clientY,
      threshold: inst.options.threshold,
      started: false,
      captured: false,
      instant: inst.options.instant,
      placeholder: null,
      savedStyles: null,
      startRect: null,
      initialOrder: null,
      initialIds: null,
      anchorNode: null,
      lastBeforeNode: undefined,
      prevPlaceholderNext: undefined,
      lastSwapX: -1e9,
      lastSwapY: -1e9,
      lastSwapAt: 0,
      lastHitX: null,
      lastHitY: null,
      rafId: null
    };

    window.addEventListener("pointermove", onWindowPointerMove, true);
    window.addEventListener("pointerup", onWindowPointerUp, true);
    window.addEventListener("pointercancel", onWindowPointerCancel, true);
    window.addEventListener("keydown", onWindowKeyDown, true);
    window.addEventListener("blur", onWindowBlur);
  }

  function handleContainerKeyDown(inst, e) {
    if (activeDrag || !e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    var dir = 0;
    if (e.key === "ArrowLeft" || e.key === "ArrowUp") dir = -1;
    else if (e.key === "ArrowRight" || e.key === "ArrowDown") dir = 1;
    else return;

    var target = e.target;
    if (!target || target.nodeType !== 1) return;
    if (target.closest("input, textarea, select, [contenteditable]")) return;

    var item = target.closest(inst.options.itemSelector);
    if (!item || !inst.container.contains(item)) return;
    var parent = item.parentElement;
    if (!parent) return;

    var allItems = getItems(inst).filter(function (el) {
      return el.parentElement === parent;
    });
    var idx = allItems.indexOf(item);
    var nextIdx = idx + dir;
    if (idx === -1 || nextIdx < 0 || nextIdx >= allItems.length) return;

    e.preventDefault();

    var initialOrder = allItems.slice();
    var idAttr = inst.options.idAttr;
    var initialIds = initialOrder.map(function (el) {
      return getItemId(el, idAttr);
    });
    var lastInitial = initialOrder[initialOrder.length - 1];
    var anchorNode = lastInitial ? lastInitial.nextSibling : null;

    var firstRects = new Map();
    if (!inst.options.instant) {
      for (var i = 0; i < allItems.length; i++) {
        firstRects.set(allItems[i], allItems[i].getBoundingClientRect());
      }
    }

    if (dir < 0) {
      parent.insertBefore(item, allItems[nextIdx]);
    } else {
      parent.insertBefore(item, allItems[nextIdx].nextSibling);
    }

    runFlip(parent, allItems, firstRects, inst.options.instant);
    if (target.focus) {
      try {
        target.focus({ preventScroll: true });
      } catch (_e) {}
    }

    var finalIds = getOrderedIds(inst);
    if (!arraysEqual(initialIds, finalIds)) {
      commitReorder(
        inst,
        parent,
        initialOrder,
        initialIds,
        finalIds,
        anchorNode,
        inst.options.instant,
        null
      );
    }
  }

  function attach(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) return null;
    injectStyles();

    var normalized = normalizeOptions(options);
    var existing = instances.get(containerEl);
    if (existing) {
      existing.options = normalized;
      tagItems(existing);
      return existing.api;
    }

    var inst = {
      container: containerEl,
      options: normalized,
      onPointerDown: null,
      onKeyDown: null,
      api: null
    };

    inst.onPointerDown = function (e) {
      handleContainerPointerDown(inst, e);
    };
    inst.onKeyDown = function (e) {
      handleContainerKeyDown(inst, e);
    };

    containerEl.addEventListener("pointerdown", inst.onPointerDown);
    containerEl.addEventListener("keydown", inst.onKeyDown);

    inst.api = {
      detach: function () {
        detach(containerEl);
      },
      refresh: function () {
        tagItems(inst);
      }
    };

    instances.set(containerEl, inst);
    tagItems(inst);
    return inst.api;
  }

  function detach(containerEl) {
    if (!containerEl) return;
    var inst = instances.get(containerEl);
    if (!inst) return;
    if (activeDrag && activeDrag.inst === inst) {
      finishDrag(activeDrag, true);
    }
    containerEl.removeEventListener("pointerdown", inst.onPointerDown);
    containerEl.removeEventListener("keydown", inst.onKeyDown);
    instances.delete(containerEl);
  }

  function isDragging() {
    return Boolean(activeDrag && activeDrag.started);
  }

  function onDragEnd(cb) {
    if (typeof cb !== "function") {
      return function () {};
    }
    globalDragEndListeners.add(cb);
    return function () {
      globalDragEndListeners.delete(cb);
    };
  }

  window.AccountDnd = {
    __version: "1.0.0",
    attach: attach,
    detach: detach,
    isDragging: isDragging,
    onDragEnd: onDragEnd
  };
})();
