"""Regression tests for the shared front-end engines and the SCADA theme.

Each test runs the shipped JavaScript inside a Node `vm` context with a small DOM. No browser, server or
temporary file is involved, and all account names and identifiers are made up.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
THEMES_DIR = PROJECT_DIR / "themes"
NODE = shutil.which("node")
DONE = "SCENARIO_OK"

# A DOM with capture/bubble event phases, an HTML parser and the selectors the engines use.
DOM_JS = r"""
"use strict";
const fs = require("fs"), vm = require("vm"), path = require("path"), assert = require("assert");
const THEMES = process.env.TM_THEMES_DIR;

class DomEvent {
  constructor(type, init = {}) {
    Object.assign(this, { type, bubbles: false, defaultPrevented: false, stopped: false, target: null }, init);
  }
  preventDefault() { this.defaultPrevented = true; }
  stopPropagation() { this.stopped = true; }
}

class Target {
  constructor() { this.listeners = []; }
  addEventListener(type, fn, options) {
    const capture = options === true || !!options?.capture;
    if (typeof fn !== "function" || this.listeners.some(l => l.type === type && l.fn === fn && l.capture === capture)) return;
    this.listeners.push({ type, fn, capture, once: !!options?.once });
  }
  removeEventListener(type, fn, options) {
    const capture = options === true || !!options?.capture;
    this.listeners = this.listeners.filter(l => !(l.type === type && l.fn === fn && l.capture === capture));
  }
  dispatchEvent(event) {
    event.target ??= this;
    const path = [];
    for (let node = this; node; node = node.parentNode || node.defaultView) path.push(node);
    const run = (node, wanted) => {
      if (event.stopped) return;
      for (const l of node.listeners.filter(l => l.type === event.type && wanted(l))) {
        if (l.once) node.listeners = node.listeners.filter(other => other !== l);
        l.fn.call(node, event);
      }
    };
    for (const node of path.slice(1).reverse()) run(node, l => l.capture);
    run(this, () => true);
    if (event.bubbles) for (const node of path.slice(1)) run(node, l => !l.capture);
    return !event.defaultPrevented;
  }
}

function splitTop(text, separator) {
  const parts = [""];
  let depth = 0, quote = "";
  for (const ch of text) {
    if (quote) quote = ch === quote ? "" : quote;
    else if (ch === '"' || ch === "'") quote = ch;
    else if (ch === "(" || ch === "[") depth++;
    else if (ch === ")" || ch === "]") depth--;
    if (!depth && !quote && separator.test(ch)) parts.push("");
    else parts[parts.length - 1] += ch;
  }
  return parts.map(p => p.trim()).filter(Boolean);
}
const SIMPLE = /^(?:(\*|[a-z][\w-]*)|#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]|:(not|is)\(|:([a-z-]+))/i;
function matchCompound(el, compound, scope) {
  for (let rest = compound; rest;) {
    const m = SIMPLE.exec(rest);
    if (!m) throw new Error("Unsupported selector: " + compound);
    let [used, tag, id, cls, attr, v1, v2, v3, fn, pseudo] = m, ok;
    if (fn) {
      let end = used.length;
      for (let depth = 1; depth; end++) {
        if (end >= rest.length) throw new Error("Unbalanced selector: " + compound);
        depth += rest[end] === "(" ? 1 : rest[end] === ")" ? -1 : 0;
      }
      ok = matchList(el, rest.slice(used.length, end - 1), scope) === (fn === "is");
      used = rest.slice(0, end);
    } else if (tag) ok = tag === "*" || tag.toUpperCase() === el.tagName;
    else if (id) ok = el.id === id;
    else if (cls) ok = el.classList.contains(cls);
    else if (attr) ok = el.hasAttribute(attr) && (v1 ?? v2 ?? v3 ?? el.getAttribute(attr)) === el.getAttribute(attr);
    else if (pseudo === "focus") ok = el.ownerDocument.activeElement === el;
    else if (pseudo === "enabled") ok = !el.disabled;
    else if (pseudo === "scope") ok = el === scope;
    else throw new Error("Unsupported selector: " + compound);
    if (!ok) return false;
    rest = rest.slice(used.length);
  }
  return true;
}
function matchTokens(el, tokens, scope) {
  if (!matchCompound(el, tokens.at(-1), scope)) return false;
  if (tokens.length === 1) return true;
  const child = tokens.at(-2) === ">", rest = tokens.slice(0, child ? -2 : -1);
  for (let up = el.parentElement; up; up = up.parentElement) {
    if (matchTokens(up, rest, scope)) return true;
    if (child) return false;
  }
  return false;
}
const parsedSelectors = new Map();
function matchList(el, selector, scope) {
  if (!parsedSelectors.has(selector)) {
    parsedSelectors.set(selector, splitTop(selector, /,/).map(part => splitTop(part, /\s/)));
  }
  return parsedSelectors.get(selector).some(tokens => matchTokens(el, tokens, scope));
}

class DomNode extends Target {
  constructor(nodeType, ownerDocument) { super(); Object.assign(this, { nodeType, ownerDocument, parentNode: null }); }
  get parentElement() { return this.parentNode?.nodeType === 1 ? this.parentNode : null; }
  get isConnected() { let n = this; while (n.parentNode) n = n.parentNode; return n.nodeType === 9; }
  sibling(step, kind) {
    const all = this.parentNode ? this.parentNode[kind] : [];
    return all[all.indexOf(this) + step] || null;
  }
  get previousSibling() { return this.sibling(-1, "childNodes"); }
  get nextSibling() { return this.sibling(1, "childNodes"); }
  get nextElementSibling() { return this.sibling(1, "children"); }
  get previousElementSibling() { return this.sibling(-1, "children"); }
  remove() {
    if (!this.parentNode) return;
    this.parentNode.childNodes = this.parentNode.childNodes.filter(n => n !== this);
    this.parentNode = null;
  }
  after(...nodes) { const next = this.nextSibling; for (const n of nodes) this.parentNode.insertBefore(n, next); }
  before(...nodes) { for (const n of nodes) this.parentNode.insertBefore(n, this); }
}
class DomText extends DomNode {
  constructor(value, doc) { super(3, doc); this.nodeValue = String(value); }
  get textContent() { return this.nodeValue; }
}

const kebab = key => "data-" + key.replace(/[A-Z]/g, ch => "-" + ch.toLowerCase());
const reflect = (cls, name, attr = name) => Object.defineProperty(cls.prototype, name, {
  get() { return this.getAttribute(attr) ?? ""; }, set(value) { this.setAttribute(attr, value); }
});
const reflectFlag = (cls, name) => Object.defineProperty(cls.prototype, name, {
  get() { return this.hasAttribute(name); },
  set(value) { if (value) this.setAttribute(name, ""); else this.removeAttribute(name); }
});

class DomElement extends DomNode {
  constructor(tag, doc) {
    super(1, doc);
    this.tagName = tag.toUpperCase();
    this.attrs = new Map();
    this.childNodes = [];
    this.scrollTop = 0;
    this.offsetParent = null;
    this.style = { setProperty(k, v) { this[k] = v; }, getPropertyValue(k) { return this[k] || ""; } };
    this.dataset = new Proxy({}, {
      get: (_, key) => typeof key === "string" ? this.getAttribute(kebab(key)) ?? undefined : undefined,
      set: (_, key, value) => { this.setAttribute(kebab(key), value); return true; },
      has: (_, key) => this.hasAttribute(kebab(key)),
      deleteProperty: (_, key) => { this.removeAttribute(kebab(key)); return true; }
    });
    const names = () => this.className.split(/\s+/).filter(Boolean);
    this.classList = {
      contains: name => names().includes(name),
      add: (...list) => { this.className = [...new Set([...names(), ...list])].join(" "); },
      remove: (...list) => { this.className = names().filter(n => !list.includes(n)).join(" "); },
      toggle: (name, on = !names().includes(name)) => { this.classList[on ? "add" : "remove"](name); return on; }
    };
  }
  getAttribute(name) { return this.attrs.has(name) ? this.attrs.get(name) : null; }
  setAttribute(name, value) { this.attrs.set(name, String(value)); }
  removeAttribute(name) { this.attrs.delete(name); }
  hasAttribute(name) { return this.attrs.has(name); }
  get children() { return this.childNodes.filter(n => n.nodeType === 1); }
  get firstChild() { return this.childNodes[0] || null; }
  get value() { return this.typed ?? this.getAttribute("value") ?? ""; }
  set value(value) { this.typed = String(value); }
  get textContent() { return this.childNodes.map(n => n.textContent).join(""); }
  set textContent(value) { this.replaceChildren(...(value === "" ? [] : [String(value)])); }
  set innerHTML(html) { this.replaceChildren(); parseHtml(html, this); }
  insertBefore(node, reference) {
    node.remove();
    const at = reference ? this.childNodes.indexOf(reference) : -1;
    this.childNodes.splice(at < 0 ? this.childNodes.length : at, 0, node);
    node.parentNode = this;
    return node;
  }
  appendChild(node) { return this.insertBefore(node, null); }
  append(...nodes) {
    for (const n of nodes) this.appendChild(typeof n === "string" ? new DomText(n, this.ownerDocument) : n);
  }
  prepend(...nodes) { const first = this.firstChild; for (const n of nodes) this.insertBefore(n, first); }
  replaceChildren(...nodes) {
    for (const n of this.childNodes) n.parentNode = null;
    this.childNodes = [];
    this.append(...nodes);
  }
  contains(node) { for (let n = node; n; n = n.parentNode) if (n === this) return true; return false; }
  matches(selector) { return matchList(this, selector, this); }
  closest(selector) { for (let n = this; n; n = n.parentElement) if (n.matches(selector)) return n; return null; }
  querySelectorAll(selector) {
    const found = [];
    const visit = node => { for (const c of node.children) { if (matchList(c, selector, this)) found.push(c); visit(c); } };
    visit(this);
    return found;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  getBoundingClientRect() { return { top: 100, left: 100, right: 120, bottom: 120, width: 20, height: 20 }; }
  scrollIntoView() {}
  focus() {
    const focusable = /^(BUTTON|INPUT|SELECT|TEXTAREA|A)$/.test(this.tagName) || this.hasAttribute("tabindex");
    if (focusable && !this.disabled && this.isConnected) this.ownerDocument.focused = this;
  }
  blur() { if (this.ownerDocument.focused === this) this.ownerDocument.focused = null; }
  click() {
    if (this.disabled) return;
    const proceed = this.dispatchEvent(new DomEvent("click", { bubbles: true }));
    const form = this.tagName === "BUTTON" && (this.getAttribute("type") || "submit") === "submit" && this.closest("form");
    if (proceed && form) form.dispatchEvent(new DomEvent("submit", { bubbles: true }));
  }
}
reflect(DomElement, "id");
reflect(DomElement, "title");
reflect(DomElement, "className", "class");
reflect(DomElement, "lang");
reflectFlag(DomElement, "hidden");
reflectFlag(DomElement, "disabled");

const ENTITIES = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'" };
const decode = text => text.replace(/&(?:amp|lt|gt|quot|#39);/g, entity => ENTITIES[entity]);
const VOID = new Set(["INPUT", "BR", "IMG", "LINK", "META", "HR"]);
function parseHtml(html, root) {
  const doc = root.ownerDocument, stack = [root];
  const read = re => { re.lastIndex = at; const m = re.exec(html); if (m) at = re.lastIndex; return m; };
  let at = 0;
  while (at < html.length) {
    const parent = stack.at(-1);
    if (html[at] !== "<") {
      const next = html.indexOf("<", at), end = next < 0 ? html.length : next;
      parent.appendChild(new DomText(decode(html.slice(at, end)), doc));
      at = end;
    } else if (html.startsWith("<!--", at)) at = html.indexOf("-->", at) + 3;
    else if (html[at + 1] === "/") {
      const [, name] = read(/<\/([\w-]+)\s*>/y);
      assert.equal(name.toUpperCase(), parent.tagName, "Mismatched closing tag near: " + html.slice(at - 80, at));
      stack.pop();
    } else {
      const tag = read(/<([a-z][\w-]*)/iy);
      if (!tag) throw new Error("Invalid markup near: " + html.slice(at, at + 80));
      const el = new DomElement(tag[1], doc);
      let end;
      while (!(end = read(/\s*(\/?)>/y))) {
        const attr = read(/\s*([^\s=>\/"']+)(?:=(?:"([^"]*)"|'([^']*)'|([^\s>"']+)))?/y);
        if (!attr) throw new Error("Invalid attribute near: " + html.slice(at, at + 80));
        el.setAttribute(attr[1], decode(attr[2] ?? attr[3] ?? attr[4] ?? ""));
      }
      parent.appendChild(el);
      if (!end[1] && !VOID.has(el.tagName)) stack.push(el);
    }
  }
  assert.equal(stack.length, 1, "Unclosed element: " + stack.at(-1).tagName);
}

class DomDocument extends DomNode {
  constructor(defaultView) {
    super(9, null);
    Object.assign(this, { defaultView, readyState: "complete", title: "", cookie: "", currentScript: null, focused: null });
    this.documentElement = this.createElement("html");
    this.documentElement.parentNode = this;
    this.head = this.documentElement.appendChild(this.createElement("head"));
    this.body = this.documentElement.appendChild(this.createElement("body"));
  }
  get activeElement() { return this.focused?.isConnected ? this.focused : this.body; }
  createElement(tag) { return new DomElement(tag, this); }
  createTextNode(text) { return new DomText(text, this); }
  querySelectorAll(selector) {
    const root = this.documentElement;
    return [...(root.matches(selector) ? [root] : []), ...root.querySelectorAll(selector)];
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  getElementById(id) { return this.querySelector("#" + id); }
  getElementsByTagName(tag) { return this.querySelectorAll(tag); }
  createTreeWalker(root, what, filter) {
    const found = [];
    const visit = node => {
      for (const c of node.childNodes) {
        const verdict = what & (c.nodeType === 1 ? 1 : 4) ? filter?.acceptNode(c) ?? 1 : 3;
        if (verdict === 1) found.push(c);
        if (verdict !== 2 && c.nodeType === 1) visit(c);
      }
    };
    visit(root);
    return { nextNode: () => found.shift() || null };
  }
}
"""

# A page with controllable clocks, requests and streams, and the fixtures shared by the scenarios.
PAGE_JS = r"""
const START = Date.parse("2026-01-15T12:00:00Z"), NOW = START / 1000;
const ALL = ["antigravity", "codex", "claude"];
const ago = seconds => new Date(START - seconds * 1000).toISOString();
const flush = async () => { for (let i = 0; i < 12; i++) await new Promise(resolve => setImmediate(resolve)); };

function createPage({ html = "", lang = "tr", storage = {}, protocol = "http:" } = {}) {
  const win = new Target(), document = new DomDocument(win);
  document.documentElement.lang = lang;
  document.body.innerHTML = html;
  const clock = { wall: START, mono: 5000 }, requests = [], streams = [];
  const store = new Map(Object.entries({ ag_lang: lang, ...storage }));
  class FakeEventSource {
    constructor(url) { Object.assign(this, { url: String(url), readyState: 1, handlers: [] }); streams.push(this); }
    addEventListener(type, fn) { this.handlers.push([type, fn]); }
    removeEventListener(type, fn) { this.handlers = this.handlers.filter(h => h[0] !== type || h[1] !== fn); }
    close() { this.readyState = 2; }
    send(snapshot) {
      for (const [type, fn] of this.handlers.slice()) if (type === "snapshot") fn({ type, data: JSON.stringify(snapshot) });
    }
  }
  const style = { color: "", backgroundColor: "", fontFamily: "", display: "block", getPropertyValue: () => "" };
  const window = {
    document, URL, URLSearchParams, Headers, Request, Response, AbortController, AbortSignal, queueMicrotask,
    setTimeout, clearTimeout, setInterval: () => 0, clearInterval() {}, requestAnimationFrame: fn => setImmediate(fn),
    performance: { now: () => clock.mono }, EventSource: FakeEventSource,
    Event: DomEvent, MessageEvent: DomEvent, CustomEvent: DomEvent, MouseEvent: DomEvent,
    MutationObserver: class { observe() {} disconnect() {} },
    NodeFilter: { SHOW_ELEMENT: 1, SHOW_TEXT: 4, FILTER_ACCEPT: 1, FILTER_REJECT: 2, FILTER_SKIP: 3 },
    CSS: { supports: () => false, escape: String }, getComputedStyle: () => style, matchMedia: () => ({ matches: false }),
    location: { origin: "http://127.0.0.1", protocol, pathname: "/", search: "" }, innerWidth: 1440, innerHeight: 900,
    localStorage: { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)) },
    fetch: (url, init = {}) => new Promise((resolve, reject) => requests.push({ url: String(url), init, resolve, reject })),
    addEventListener: win.addEventListener.bind(win), removeEventListener: win.removeEventListener.bind(win),
    dispatchEvent: win.dispatchEvent.bind(win), scrollTo() {}
  };
  window.window = window;
  vm.createContext(window);
  vm.runInContext("clock => { Date.now = () => clock.wall; }", window)(clock);
  const page = {
    window, document, clock, requests, streams,
    run: (code, filename) => vm.runInContext(code, window, { filename }),
    load: file => page.run(fs.readFileSync(path.join(THEMES, file), "utf8"), file),
    $: selector => document.querySelector(selector),
    $$: selector => document.querySelectorAll(selector),
    advance(seconds) { clock.wall += seconds * 1000; clock.mono += seconds * 1000; },
    respond(request, body, status = 200) {
      request.answered = true;
      request.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
    },
    pending: part => requests.filter(r => !r.answered && r.url.includes(part)),
    key(key, target = document.activeElement) {
      const event = new DomEvent("keydown", { key, bubbles: true });
      target.dispatchEvent(event);
      return event;
    },
    fragment(markup) { const el = document.createElement("div"); el.innerHTML = markup; return el; }
  };
  return page;
}

// --- Native theme side: a page with a heading and account cards, driven like the shipped themes. ---
const nativeSnapshot = (provider, epoch, accounts = [{ id: provider + "-1" }]) => ({
  activeProvider: provider, serverEpoch: epoch, conversations: [],
  providers: { items: {}, visibleProviders: ALL }, windowUsage: { accounts, learning: {} }
});
const plainCard = a => `<div data-account-id="${a.id}"><span class="acc-name">${a.name || a.id}</span></div>`;
function nativePage({ provider = "antigravity", card = plainCard, lang = "tr" } = {}) {
  const page = createPage({
    lang, storage: { tm_active_tab: provider },
    html: `<h2 data-tm-accounts-title>${provider} heading</h2><div id="accountsGrid"></div>`
  });
  page.load("provider-bridge.js");
  let stream = null;
  const theme = page.theme = {
    painted: [],
    paint(snapshot) {
      theme.painted.push(snapshot.activeProvider + "@" + snapshot.serverEpoch);
      page.$("#accountsGrid").innerHTML = snapshot.windowUsage.accounts.map(card).join("");
    },
    pause: () => stream.close(),
    resume(range = "7d") {
      stream = new page.window.EventSource("/api/events?range=" + range);
      stream.addEventListener("snapshot", event => theme.paint(JSON.parse(event.data)));
    },
    async fetchOnce(range = "7d") {
      const res = await page.window.fetch("/api/snapshot?range=" + range, { cache: "no-store" });
      theme.paint(await res.json());
    }
  };
  page.bridge = page.window.__TM_BRIDGE;
  page.switching = () => page.document.documentElement.dataset.tmProviderSwitching;
  page.heading = () => page.$("[data-tm-accounts-title]").textContent;
  page.liveStream = () => page.streams.at(-1);
  return page;
}

// --- Shared views: provider-tabs.js on top of the bridge, optionally with a real skin. ---
const tabSnapshot = (extra = {}) => ({
  activeProvider: "antigravity", serverEpoch: NOW, conversations: [],
  providers: { visibleProviders: ALL, visibleTabs: ["overview", ...ALL], items: {} },
  windowUsage: { activeAccountId: "acc-1", learning: {}, accounts: [agAccount()] },
  codex: { conversations: [], activeAccountId: "codex-1", accounts: [codexAccount()] },
  claude: { available: true, conversations: [], activeAccountId: "claude-1", accounts: [claudeAccount()] },
  ...extra
});
const agAccount = extra => ({ id: "acc-1", name: "Alpha", last5h: { remainPct: 75 }, last7d: { remainPct: 60 }, ...extra });
const codexAccount = extra => ({ id: "codex-1", name: "Beta", remaining5hPct: 80, remaining7dPct: 70, ...extra });
const claudeAccount = extra => ({ id: "claude-1", name: "Gamma", quotaSource5h: "calibrated", quotaSource7d: "calibrated",
  remaining5hPct: 75, remaining7dPct: 60, ...extra });

function tabsPage({ snapshot, skin = "", lang = "en", protocol, tooltips = false } = {}) {
  const id = skin.slice(0, 2) || "02";
  const page = createPage({
    lang, protocol, storage: { ag_ui_theme: id },
    html: `<header><div class="brand">Monitor</div><button type="button" id="tmSourcesBtn">Sources</button></header><main></main>`
  });
  if (protocol !== "file:") page.load("provider-bridge.js");
  if (tooltips) page.load("param-tooltips.js");
  page.load("provider-tabs.js");
  if (skin) page.load(`provider-skins/${skin}.js`);
  // Skins receive the projected data and the helper bag, so an overview hook gives access to both.
  const skins = page.window.TMProviderSkins;
  page.skin = skins.get(id) || {};
  skins.register(id, { ...page.skin, onRender: undefined, overviewLayout(data, h) {
    Object.assign(page, { data, h });
    return "<p>captured</p>";
  } });
  page.tabs = page.window.TM_PROVIDER_TABS;
  page.receive = data => page.streams.find(s => s.url.includes("limit=60")).send(data);
  if (snapshot) page.receive(snapshot);
  return page;
}

const SETTINGS = "/api/settings/providers";
const settingsItems = () => ({
  antigravity: { detected: true, customPath: "", visibility: "auto", accounts: [
    { id: "acc-1", name: "Alpha", sharedMode: "auto" }, { id: "acc-2", name: "Delta", sharedMode: "auto" }] },
  codex: { detected: true, customPath: "~/custom", visibility: "show", accounts: [{ id: "codex-1", name: "Beta", sharedMode: "auto" }] },
  claude: { detected: true, customPath: "", visibility: "auto", accounts: [{ id: "claude-1", name: "Gamma", sharedMode: "single" }] }
});
async function openSettings(page) {
  page.$("#tmSourcesBtn").focus();
  page.tabs.openSourcesModal();
  await flush();
  page.respond(page.pending(SETTINGS)[0], { ok: true, providers: { items: settingsItems() } });
  await flush();
  assert.ok(page.$("[data-save-sources]"), "the settings dialog is open");
}
const modalOpen = page => !page.$("#tmSourcesModal").hidden;
const settingsPosts = page => page.requests.filter(r => r.url === SETTINGS && r.init.method === "POST");
const press = (page, selector) => { const el = page.$(selector); assert.ok(el, selector); el.focus(); el.click(); };

function main(scenario) {
  scenario().then(() => { fs.writeSync(1, "SCENARIO_OK\n"); process.exit(0); },
    error => { fs.writeSync(2, String(error?.stack || error)); process.exit(1); });
}
"""


@unittest.skipUnless(NODE, "node is not installed")
class UiScenarioCase(unittest.TestCase):
    def run_js(self, scenario: str) -> None:
        proc = subprocess.run(
            [NODE, "-"],
            input=f"{DOM_JS}\n{PAGE_JS}\nmain(async () => {{\n{scenario}\n}});\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "TM_THEMES_DIR": str(THEMES_DIR)},
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        # Node also exits with 0 when a promise never settles.
        self.assertIn(DONE, proc.stdout, "the scenario stopped before its end")


class ProviderBridgeTests(UiScenarioCase):
    def test_h08_paused_stream_keeps_describing_the_painted_provider(self) -> None:
        self.run_js(r"""
          const page = nativePage({ provider: "claude" }), { theme, bridge } = page;
          theme.resume();
          page.liveStream().send(nativeSnapshot("claude", 100));
          await flush();
          assert.equal(page.heading(), "Claude Hesapları");

          theme.pause();
          bridge.setProvider("codex");
          assert.match(page.requests.at(-1).url, /provider=codex/);
          page.respond(page.requests.at(-1), nativeSnapshot("codex", 101));
          await flush();
          assert.equal(bridge.getProvider(), "codex");
          assert.equal(bridge.getRenderedProvider(), "claude");
          assert.equal(page.heading(), "Claude Hesapları");
          assert.equal(page.switching(), "true");
          assert.deepEqual(theme.painted, ["claude@100"]);

          theme.resume();
          await flush();
          assert.deepEqual(theme.painted, ["claude@100", "codex@101"]);
          assert.equal(bridge.getRenderedProvider(), "codex");
          assert.equal(page.heading(), "Codex Hesapları");
          assert.equal(page.switching(), undefined);
        """)

    def test_h08_manual_refresh_while_paused_completes_the_switch(self) -> None:
        self.run_js(r"""
          const page = nativePage({ provider: "claude" }), { theme, bridge } = page;
          theme.resume();
          page.liveStream().send(nativeSnapshot("claude", 100));
          theme.pause();
          bridge.setProvider("codex");
          page.respond(page.requests.at(-1), nativeSnapshot("codex", 101));
          await flush();
          const done = theme.fetchOnce();
          page.respond(page.requests.at(-1), nativeSnapshot("codex", 102));
          await done;
          await flush();
          assert.equal(theme.painted.at(-1), "codex@102");
          assert.equal(bridge.getRenderedProvider(), "codex");
          assert.equal(page.heading(), "Codex Hesapları");
        """)

    def test_h09_late_response_never_replaces_a_newer_stream_snapshot(self) -> None:
        self.run_js(r"""
          const page = nativePage(), { theme } = page;
          theme.resume();
          page.liveStream().send(nativeSnapshot("antigravity", 100));
          const done = theme.fetchOnce();
          page.liveStream().send(nativeSnapshot("antigravity", 110));
          page.respond(page.requests.at(-1), nativeSnapshot("antigravity", 105));
          await done;
          assert.deepEqual(theme.painted, ["antigravity@100", "antigravity@110", "antigravity@110"]);

          page.liveStream().send(nativeSnapshot("antigravity", 108));
          assert.equal(theme.painted.length, 3, "an older stream event is dropped as well");

          // After a minute an older time can only mean that the server clock was set back.
          page.advance(61);
          page.liveStream().send(nativeSnapshot("antigravity", 50));
          assert.equal(theme.painted.at(-1), "antigravity@50");
        """)

    def test_h09_snapshots_are_only_replayed_to_streams_of_the_same_range(self) -> None:
        self.run_js(r"""
          const page = nativePage(), { theme, bridge } = page;
          theme.resume("24h");
          page.liveStream().send(nativeSnapshot("antigravity", 100));
          bridge.setProvider("codex");
          assert.match(page.requests.at(-1).url, /range=24h/);
          page.respond(page.requests.at(-1), nativeSnapshot("codex", 101));
          await flush();
          assert.deepEqual(theme.painted, ["antigravity@100", "codex@101"]);

          theme.pause();
          theme.resume("7d");
          await flush();
          assert.equal(theme.painted.length, 2, "the 24h snapshot stays away from the 7d stream");

          theme.pause();
          theme.resume("24h");
          await flush();
          assert.equal(theme.painted.length, 3);
          assert.equal(theme.painted.at(-1), "codex@101");
        """)

    def test_a_tab_seen_before_is_painted_before_its_new_snapshot_arrives(self) -> None:
        self.run_js(r"""
          const page = nativePage(), { theme, bridge } = page;
          theme.resume();
          page.liveStream().send(nativeSnapshot("antigravity", 100));
          bridge.setProvider("codex");
          assert.equal(theme.painted.at(-1), "antigravity@100", "an unseen tab has to wait");
          page.respond(page.requests.at(-1), nativeSnapshot("codex", 101));
          await flush();

          bridge.setProvider("antigravity");
          assert.equal(theme.painted.at(-1), "antigravity@100", "painted in the same task as the click");
          assert.equal(bridge.isSwitching(), false);
          assert.match(page.requests.at(-1).url, /provider=antigravity/);
          page.respond(page.requests.at(-1), nativeSnapshot("antigravity", 102));
          await flush();
          assert.deepEqual(theme.painted, ["antigravity@100", "codex@101", "antigravity@100", "antigravity@102"]);
        """)

    def test_f11_double_switch_never_delivers_the_other_provider(self) -> None:
        self.run_js(r"""
          const page = nativePage(), { theme, bridge, requests } = page;
          theme.resume();
          page.liveStream().send(nativeSnapshot("antigravity", 100));
          bridge.setProvider("codex");
          const done = theme.fetchOnce();
          const codexRequest = requests.at(-1);
          assert.match(codexRequest.url, /provider=codex/);
          bridge.setProvider("claude");
          page.respond(codexRequest, nativeSnapshot("codex", 101));
          await flush();
          const retry = requests.at(-1);
          assert.match(retry.url, /provider=claude/);
          assert.notEqual(retry, codexRequest);

          // The tab changes twice more while the retry is in flight.
          bridge.setProvider("codex");
          bridge.setProvider("claude");
          page.respond(retry, nativeSnapshot("claude", 102));
          for (let i = 0; i < 4; i++) {
            await flush();
            for (const request of page.pending("/api/snapshot")) {
              page.respond(request, nativeSnapshot(new URL(request.url, "http://x").searchParams.get("provider"), 103));
            }
          }
          await done;
          await flush();
          assert.ok(theme.painted.length > 1);
          assert.ok(theme.painted.slice(1).every(entry => entry.startsWith("claude@")), theme.painted.join());
          assert.equal(bridge.getRenderedProvider(), "claude");
        """)

    def test_l02_age_advances_when_the_browser_clock_lags(self) -> None:
        self.run_js(r"""
          const page = nativePage({ provider: "codex", lang: "en" });
          page.clock.wall = START - 3600 * 1000;
          page.theme.resume();
          page.liveStream().send(nativeSnapshot("codex", NOW));
          const age = () => page.bridge.codexFreshness({ lastUpdatedAt: ago(600) }, { lang: "en" }).age;
          assert.equal(age(), 600);
          page.advance(1200);
          assert.equal(age(), 1800);

          const tabs = tabsPage({ lang: "en" });
          tabs.clock.wall = START - 3600 * 1000;
          tabs.receive(tabSnapshot());
          const line = () => tabs.fragment(tabs.h.accountLastSync(codexAccount({ lastUpdatedAt: ago(1200) }), "codex")).textContent;
          assert.match(line(), /\(20m ago\)/);
          tabs.advance(1200);
          assert.match(line(), /\(40m ago\)/);
        """)

    def test_ca09_automatic_sharing_is_explained_without_an_early_alarm(self) -> None:
        self.run_js(r"""
          const account = (age, extra) => ({ id: "codex-1", sharedMode: "auto", sharedAccountEffective: true,
            externalUsageDetected: true, externalJumpCount: 2, lastUpdatedAt: ago(age), ...extra });
          const page = nativePage({ provider: "codex" });
          const info = (age, extra, lang = "tr") => page.bridge.codexFreshness(account(age, extra), { lang });

          for (const age of [60, 1799]) {
            assert.notEqual(info(age).state, "external");
            assert.equal(info(age).external, false);
            assert.equal(info(age).showOnCard, true);
            assert.match(info(age).text, /^Paylaşımlı \(oto\) · Son kayıt: /);
            assert.match(info(age, {}, "en").text, /^Shared \(auto\) · Last seen: /);
          }
          assert.match(info(60).title, /Tek Kişi.*2 sıçrama/);
          assert.equal(info(1800).state, "external");
          assert.match(info(1800).text, /Diğer cihaz etkinliği/);

          const single = { sharedMode: "single", sharedAccountEffective: false };
          assert.equal(info(60, single).showOnCard, false);
          assert.equal(info(2400, single).external, false);
          assert.doesNotMatch(info(2400, single).text, /Paylaşımlı|cihaz/);

          page.theme.resume();
          page.liveStream().send(nativeSnapshot("codex", NOW, [account(60)]));
          await flush();
          const line = page.$(".tm-native-freshness");
          assert.match(line.textContent, /^Paylaşımlı \(oto\)/);
          assert.equal(line.dataset.tmState, "fresh");
        """)

    def test_m21_exact_zero_is_decided_per_window_and_names_stay_untouched(self) -> None:
        self.run_js(r"""
          const card = a => `<div data-account-id="${a.id}"><span class="acc-name">${a.name}</span>${a.rows}</div>`;
          const row = (label, value) => `<div class="row"><span>${label}</span><b>${value}</b></div>`;
          const shared = { sharedMode: "shared", sharedAccountEffective: true };
          const page = nativePage({ provider: "claude", card });
          page.theme.resume();
          page.liveStream().send(nativeSnapshot("claude", 100, [
            { ...shared, id: "zero-5h", name: "74.5%", quotaSource5h: "exact", quotaSource7d: "calibrated",
              last5h: { remainPct: 0 }, last7d: { remainPct: 62.5 },
              rows: row("5s", "0.0%") + row("7g", "62.5%") + "<p>5s %0 · 7g %62</p>" },
            // The weekly row comes first here, and only that one is exact.
            { ...shared, id: "zero-7d", name: "%12", quotaSource5h: "calibrated", quotaSource7d: "exact",
              last5h: { remainPct: 0 }, last7d: { remainPct: 0 },
              rows: row("Haftalık", "%0.0") + row("5 Saatlik", "%0.0") }
          ]));
          await flush();
          page.bridge.polishCodexDom();
          const texts = (id, selector) => page.$(`[data-account-id="${id}"]`).querySelectorAll(selector).map(el => el.textContent);
          assert.deepEqual(texts("zero-5h", "b"), ["0.0%", "≤ 62.5%"]);
          assert.deepEqual(texts("zero-5h", "p"), ["5s %0 · 7g ≤ %62"]);
          assert.deepEqual(texts("zero-7d", "b"), ["%0.0", "≤ %0.0"]);
          assert.deepEqual([...texts("zero-5h", ".acc-name"), ...texts("zero-7d", ".acc-name")], ["74.5%", "%12"]);
        """)

    def test_m21_account_name_elements_of_all_themes_are_known(self) -> None:
        self.run_js(r"""
          const files = fs.readdirSync(THEMES).filter(name => /^\d\d-.*\.html$/.test(name));
          assert.equal(files.length, 20);
          const names = new Map();
          for (const file of files) {
            const source = fs.readFileSync(path.join(THEMES, file), "utf8");
            const found = [...source.matchAll(/<span class="([\w-]+)"[^>]*>(?:\$\{esc\(acc\.name\)\}|' \+ esc\(acc\.name\) \+ ')<\/span>/g)];
            assert.ok(found.length, "no account name found in " + file);
            for (const [, name] of found) names.set(name, file);
          }
          const page = nativePage({ card: a => `<div data-account-id="${a.id}"><span class="${a.id}">74.5%</span><b>62.5%</b></div>` });
          page.theme.resume();
          page.liveStream().send(nativeSnapshot("antigravity", 100,
            [...names.keys()].map(id => ({ id, sharedMode: "shared", sharedAccountEffective: true }))));
          await flush();
          for (const [name, file] of names) {
            const card = page.$(`[data-account-id="${name}"]`);
            assert.equal(card.querySelector("span").textContent, "74.5%", `${file}: .${name}`);
            assert.equal(card.querySelector("b").textContent, "≤ 62.5%");
          }
        """)


class SourceSettingsTests(UiScenarioCase):
    def test_h17_saving_without_changes_sends_nothing(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: tabSnapshot() });
          await openSettings(page);
          press(page, "[data-save-sources]");
          await flush();
          assert.equal(settingsPosts(page).length, 0);
          assert.equal(modalOpen(page), false);

          await openSettings(page);
          press(page, '[data-source-vis="codex:hide"]');
          press(page, '[data-source-vis="codex:show"]');
          press(page, "[data-save-sources]");
          await flush();
          assert.equal(settingsPosts(page).length, 0, "a reverted change is no change");
          assert.equal(modalOpen(page), false);
        """)

    def test_h17_only_changed_entries_are_sent(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: tabSnapshot() });
          const body = () => JSON.parse(settingsPosts(page).at(-1).init.body);
          await openSettings(page);
          press(page, '[data-share-account="claude-1"][data-share-mode="shared"]');
          press(page, "[data-save-sources]");
          assert.deepEqual(body(), { accountSharing: { claude: { "claude-1": "shared" } } });
          page.respond(settingsPosts(page).at(-1), { ok: true });
          await flush();
          assert.equal(modalOpen(page), false);

          await openSettings(page);
          press(page, '[data-source-vis="codex:hide"]');
          press(page, '[data-toggle-sharing="antigravity"]');
          press(page, '[data-share-account="acc-2"][data-share-mode="single"]');
          press(page, "[data-save-sources]");
          assert.deepEqual(body(), {
            providers: { codex: { customPath: "~/custom", visibility: "hide" } },
            accountSharing: { antigravity: { "acc-2": "single" } }
          });
        """)

    def test_m23_dialog_cannot_be_dismissed_while_saving(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: tabSnapshot() });
          await openSettings(page);
          press(page, '[data-source-vis="codex:hide"]');
          press(page, "[data-save-sources]");
          await flush();
          assert.ok(page.$$("#tmSourcesModal button, #tmSourcesModal input").every(el => el.disabled));

          page.key("Escape");
          page.$("#tmSourcesModal").click();
          for (const button of page.$$("[data-close-sources]")) {
            button.click();
            button.dispatchEvent(new DomEvent("click", { bubbles: true }));
          }
          assert.equal(page.key("Tab").defaultPrevented, true, "focus stays inside the dialog");
          assert.equal(modalOpen(page), true);

          page.respond(settingsPosts(page)[0], { ok: false, error: "Folder not found" }, 400);
          await flush();
          assert.equal(modalOpen(page), true);
          assert.equal(page.$(".tm-modal-error").textContent, "Folder not found");
          assert.equal(page.$('[data-source-vis="codex:hide"]').getAttribute("aria-pressed"), "true");
          assert.ok(page.document.activeElement.matches("[data-save-sources]"), "focus returns to Save");

          page.key("Escape");
          assert.equal(modalOpen(page), false);
        """)

    def test_m24_theme_shortcuts_do_not_fire_behind_the_dialog(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: tabSnapshot() }), seen = [];
          page.document.addEventListener("keydown", event => seen.push(event.key));
          page.key("P");
          assert.deepEqual(seen, ["P"]);
          await openSettings(page);
          for (const target of [page.$('[data-source-path="codex"]'), page.$("[data-save-sources]"), page.document.body]) {
            for (const key of ["P", "/", "1"]) {
              assert.equal(page.key(key, target).defaultPrevented, false, "typing still works");
            }
          }
          assert.deepEqual(seen, ["P"]);
          page.key("Escape");
          page.key("/");
          assert.deepEqual(seen, ["P", "/"]);
        """)

    def test_m24_scroll_position_survives_clicks_after_a_failed_save(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: tabSnapshot() }), scroller = () => page.$(".tm-modal-body");
          await openSettings(page);
          press(page, '[data-toggle-sharing="antigravity"]');
          press(page, '[data-source-vis="codex:hide"]');
          scroller().scrollTop = 200;
          press(page, "[data-save-sources]");
          page.respond(settingsPosts(page)[0], { ok: false, error: "Folder not found" }, 400);
          await flush();
          assert.equal(scroller().scrollTop, 0, "a new error is scrolled into view");

          scroller().scrollTop = 140;
          const pill = '[data-share-account="acc-2"][data-share-mode="shared"]';
          press(page, pill);
          assert.equal(scroller().scrollTop, 140);
          assert.equal(page.$(pill).getAttribute("aria-pressed"), "true");
          assert.ok(page.document.activeElement.matches(pill), "focus stays on the pill");
        """)

    def test_l05_every_setting_is_disabled_offline(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ protocol: "file:" });
          await page.tabs.openSourcesModal();
          const controls = page.$$("#tmSourcesModal button, #tmSourcesModal input").filter(el => !el.matches("[data-close-sources]"));
          for (const provider of ALL) {
            assert.ok(controls.some(el => el.matches(`[data-source-path="${provider}"]`)));
            assert.ok(controls.some(el => el.matches(`[data-clear-path="${provider}"]`)));
            assert.equal(controls.filter(el => (el.dataset.sourceVis || "").startsWith(provider + ":")).length, 3);
          }
          assert.ok(controls.some(el => el.matches("[data-save-sources]")));
          assert.deepEqual(controls.filter(el => !el.disabled).map(el => el.textContent), []);
          page.$("#tmSourcesModal form").dispatchEvent(new DomEvent("submit", { bubbles: true }));
          await flush();
          assert.equal(page.requests.length, 0);
          page.$("[data-close-sources]").click();
          assert.equal(modalOpen(page), false);
        """)

    def test_ca10_info_badge_is_not_part_of_the_dialog_name(self) -> None:
        self.run_js(r"""
          const nameOf = el => el.childNodes.map(n => n.nodeType === 3 ? n.nodeValue
            : n.getAttribute("aria-hidden") === "true" ? "" : nameOf(n)).join("").trim();
          const page = tabsPage({ snapshot: tabSnapshot(), tooltips: true });
          await openSettings(page);
          const title = () => page.$("#tmSourcesTitle"), badge = () => title().querySelector(".ag-info-btn");
          const check = () => {
            assert.equal(badge().getAttribute("aria-hidden"), "true");
            assert.equal(badge().getAttribute("tabindex"), "-1", "hidden elements must not take focus");
            assert.equal(badge().hasAttribute("role") || badge().hasAttribute("aria-label"), false);
            assert.equal(nameOf(title()), "AI Sources & Folders");
          };
          check();
          page.window.dispatchEvent(new DomEvent("ag:langchange"));
          check();

          const open = () => page.$("#agParamPopover").classList.contains("is-open");
          badge().dispatchEvent(new DomEvent("pointerover", { bubbles: true }));
          assert.equal(open(), true);
          badge().dispatchEvent(new DomEvent("pointerout", { bubbles: true }));
          assert.equal(open(), false);
          badge().click();
          assert.equal(open(), true);
        """)


class SharedViewTests(UiScenarioCase):
    def test_ca07_every_custom_account_card_has_the_shared_account_line(self) -> None:
        self.run_js(r"""
          const folder = path.join(THEMES, "provider-skins");
          const skins = fs.readdirSync(folder).filter(name => name.endsWith(".js") &&
            fs.readFileSync(path.join(folder, name), "utf8").includes("renderAccountCard")).map(name => name.slice(0, -3));
          assert.ok(skins.length >= 7);
          for (const skin of skins) {
            const page = tabsPage({ snapshot: tabSnapshot(), skin });
            assert.equal(typeof page.skin.renderAccountCard, "function", skin);
            const card = account => page.fragment(page.h.accountCard(account, 0, 2, "claude"));
            const shared = card(claudeAccount({ sharedMode: "shared", sharedAccountEffective: true }));
            const lines = shared.querySelectorAll(".tm-codex-freshness");
            assert.equal(lines.length, 1, skin);
            assert.match(lines[0].textContent, /Shared · Upper bound/);
            assert.equal(lines[0].dataset.tmPart, "account-sync", skin);
            assert.equal(shared.children.length, 1, skin + ": the line is inside the card");
            assert.ok(lines[0].closest('[data-account="claude-1"]'), skin);
            assert.equal(card(claudeAccount()).querySelectorAll(".tm-codex-freshness").length, 0, skin);
          }
        """)

    def test_m09_balance_of_a_returning_chain_comes_from_the_server(self) -> None:
        self.run_js(r"""
          const node = (provider, id, netTokens, children = []) => ({ provider, id, title: id, netTokens, totalTokens: netTokens, children });
          const project = (bands, rootTokens = 40) => {
            const run = { id: "cross-1", title: "Chain", isRunning: false, updatedEpoch: NOW, ...bands,
              tree: node("antigravity", "root", rootTokens, [node("codex", "middle", 10, [node("antigravity", "leaf", 50)])]) };
            const page = tabsPage({ snapshot: tabSnapshot({ crossRuns: [run] }) });
            const projected = page.data.crossRuns[0];
            const split = page.fragment(page.h.crossItem(projected)).querySelector('[data-param="cross_split"]');
            assert.equal(split.classList.contains("tm-live"), projected.targetBandOk);
            return projected.targetBandOk;
          };
          assert.equal(project({ netTargetBandOk: true }), true);
          assert.equal(project({ netTargetBandOk: false, targetBandOk: true }), false, "the selected metric wins");
          assert.equal(project({ targetBandOk: true }, 5), true);
          // Without a server value the root session is compared with everything below it.
          assert.equal(project({}), true);
          assert.equal(project({}, 5), false);
        """)

    def test_l01_runs_without_a_tree_keep_their_hierarchy_and_badge(self) -> None:
        self.run_js(r"""
          const legacy = { id: "cross-1", rootAntigravityId: "ag-root", title: "Root chat", isRunning: false, antigravityTokens: 60,
            spawnerWorkers: [
              { agId: "ag-root", agRole: "ANA", agTitle: "Root chat", isRoot: true, isRunning: false, agTokens: 40,
                codexSessions: [{ id: "cdx-direct", title: "Direct", totalTokens: 30 }], claudeSessions: [] },
              { agId: "ag-worker", agRole: "@builder", agTitle: "Worker", isRoot: false, isRunning: false, agTokens: 20,
                codexSessions: [], claudeSessions: [{ id: "cld-nested", title: "Nested", totalTokens: 10 }] }
            ] };
          const page = tabsPage({ snapshot: tabSnapshot({ crossRuns: [legacy] }) });
          const nodes = page.fragment(page.h.crossChain(page.data.crossRuns[0])).querySelectorAll('[data-tm-part="chain-node"]');
          const outline = nodes.map(el => [Number(el.dataset.tmDepth), el.querySelector(".tm-node-title").textContent]);
          assert.deepEqual(outline, [[0, "Root chat"], [1, "Worker"], [2, "Nested"], [1, "Direct"]]);
          assert.equal(nodes[1].querySelector(".tm-tag").textContent, "@builder");

          const badge = page.tabs.crossBadgeInfo(legacy, null);
          assert.equal(badge.text, "→ Codex + Claude");
          assert.equal(badge.crossId, "cross-1");
          assert.equal(page.tabs.crossBadgeInfo({ ...legacy, spawnerWorkers: [], codexCount: 1 }, null).text, "→ Codex");
          assert.equal(page.tabs.crossBadgeInfo(null, null), null);
        """)

    def test_l04_observations_alone_do_not_count_as_a_learned_limit(self) -> None:
        self.run_js(r"""
          const source = learning => {
            const page = tabsPage({ snapshot: tabSnapshot({ windowUsage: { activeAccountId: "acc-1", accounts: [agAccount()], learning } }) });
            return page.h.quotaInfo(agAccount(), "5h", "antigravity").source;
          };
          assert.notEqual(source({ observationCount: 2, pairCount: 0, baseLimit5h: 0, hasLearnedLimit: false }), "ols_learned");
          assert.notEqual(source({ observationCount: 2, pairCount: 0, baseLimit5h: 0 }), "ols_learned");
          assert.equal(source({ observationCount: 2, hasLearnedLimit: true }), "ols_learned");
          assert.equal(source({ observationCount: 4, pairCount: 3 }), "ols_learned");
        """)


class ProviderHintTests(unittest.TestCase):
    def test_gemini_hints_are_limited_to_antigravity(self) -> None:
        # The same page also shows Codex and Claude, where a hint about Gemini turns makes no sense.
        hints = [(path.name, line) for path in sorted((PROJECT_DIR / "themes").glob("[0-9]*.html"))
                 for line in path.read_text(encoding="utf-8").splitlines() if "yeni gemini turlar" in line.lower()]
        self.assertEqual(len(hints), 5)
        lines = (PROJECT_DIR / "themes" / "06-brutalist-mono.html").read_text(encoding="utf-8")
        self.assertIn('class="quota-subhead-note" data-tm-only="antigravity"', lines)
        for name, line in hints:
            if not name.startswith("06"):
                self.assertIn('data-tm-only="antigravity"', line, name)
        bridge = (PROJECT_DIR / "themes" / "provider-bridge.js").read_text(encoding="utf-8")
        self.assertIn('[data-tm-active-provider="claude"]) [data-tm-only="antigravity"]{display:none!important}', bridge)

    def test_theme_03_hides_the_calibration_bar_on_codex(self) -> None:
        # The rule used to name a class that the theme does not have, so the bar stayed visible.
        page = (PROJECT_DIR / "themes" / "03-bloomberg-terminal.html").read_text(encoding="utf-8")
        skin = (PROJECT_DIR / "themes" / "provider-skins" / "03-bloomberg-terminal.css").read_text(encoding="utf-8")
        rule = re.search(r'((?:html\[data-tm-active-provider="codex"\] [^{,]+,\s*)+[^{]+)\{\s*display: none;', skin).group(1)
        for name in ("cmd-sync-bar", "learn-strip", "obs-drawer"):
            self.assertIn(f'class="{name}"', page)
            self.assertIn(f".{name}", rule)


class SwitchCorrectionTests(UiScenarioCase):
    HELPERS = r"""
      const DAY = 86400, names = ["Alpha", "Beta & <b>Co</b>", "Gamma"];
      const context = (extra = {}) => ({ ok: true, now: NOW, first: NOW - 30 * DAY, rev: "r1", baseAt: NOW - 3600, activeAccountId: "acc-2",
        accounts: names.map((name, i) => ({ id: `acc-${i + 1}`, name })), more: true, canUndo: false,
        recent: [[30 * DAY, 1], [7200, 3], [3600, 2]].map(([s, n]) => ({ at: NOW - s, accountId: `acc-${n}` })),
        starts: [[5400.5, 900, 255], [20000, 7200, 12]].map(([s, gap, turns]) => ({ at: NOW - s, gap, turns, accountIds: ["acc-1"] })), ...extra });
      const plan = (extra = {}) => ({ ok: true, accountId: "acc-2", activeAccountId: "acc-2", from: NOW - 5400.5, to: null, movedTurns: 255,
        moved: [{ fromAccountId: "acc-1", toAccountId: "acc-2", turns: 255 }], dropped: [], resets: [], readings: [], ...extra });
      const switchSnapshot = (extra = {}) => tabSnapshot({ accountSwitch: { accountId: "acc-2", at: NOW - 3600, accountCount: 3, canUndo: false, fixedTurns: 0 }, ...extra });
      const dialogOpen = page => !page.$("#tmSwitchFix").hidden;
      const calls = (page, name) => page.requests.filter(r => r.url.includes("/api/accounts/switch/" + name));
      const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
      const answer = async (page, name, body, status) => { await pause(5); page.respond(page.pending("/api/accounts/switch/" + name)[0], body, status); await flush(); };
      async function openFix(page, ctx = context()) {
        page.$("#tmSourcesBtn").focus();
        page.window.dispatchEvent(new DomEvent("tm:open-switch-fix"));
        await answer(page, "context", ctx);
      }
      async function choose(page, body = plan()) {
        press(page, '[data-sf-account="acc-2"]');
        press(page, `[data-sf-start="${NOW - 5400.5}"]`);
        await answer(page, "preview", body);
      }
    """

    def run_js(self, scenario: str) -> None:
        super().run_js(self.HELPERS + scenario)

    def test_correction_always_addresses_antigravity(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          page.tabs.setTab("codex");
          await openFix(page);
          await choose(page);
          assert.equal(page.$("[data-sf-apply]").disabled, false);
          press(page, "[data-sf-apply]");
          const sent = calls(page, "correct")[0];
          assert.deepEqual(JSON.parse(sent.init.body), { accountId: "acc-2", from: NOW - 5400.5, rev: "r1", moveResets: [] });
          await answer(page, "correct", { ok: true, activeAccountId: "acc-2", rev: "r2", baseAt: NOW - 5400.5, movedTurns: 255, canUndo: true });
          assert.match(page.$('[data-tm-part="sf-done"]').textContent, /255\s+turns moved/);
          press(page, "[data-sf-undo]");
          assert.deepEqual(JSON.parse(calls(page, "undo")[0].init.body), { rev: "r2" });
          await answer(page, "undo", { ok: true, activeAccountId: "acc-2", rev: "r1", baseAt: NOW - 3600, movedTurns: 255, canUndo: false });
          assert.match(page.$('[data-tm-part="sf-done"]').textContent, /255\s+turns moved back/);
          assert.equal(page.$("[data-sf-undo]"), null);
          for (const request of calls(page, "")) {
            assert.equal(new URL(request.url, "http://x").searchParams.get("provider"), "antigravity", request.url);
          }
        """)

    def test_nothing_is_chosen_or_sent_before_the_user_decides(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          assert.equal(page.$$('#tmSwitchFix [aria-pressed="true"]').length, 0);
          assert.equal(page.$("[data-sf-apply]").disabled, true);
          press(page, '[data-sf-account="acc-2"]');
          await pause(5);
          assert.equal(calls(page, "preview").length, 0);
          press(page, `[data-sf-start="${NOW - 5400.5}"]`);
          assert.equal(page.$("[data-sf-apply]").disabled, true, "waits for the preview");
          await answer(page, "preview", { ok: false, code: "unchanged" }, 400);
          assert.match(page.$('[data-tm-part="sf-problem"]').textContent, /already recorded/);
          assert.equal(page.$("[data-sf-apply]").disabled, true);
          assert.equal(calls(page, "correct").length, 0);
          assert.equal(page.$('[data-sf-account="acc-2"]').textContent, names[1], "names are plain text");
          assert.equal(page.$$("#tmSwitchFix b").length, 0);
        """)

    def test_removed_switches_and_resets_need_the_user(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          await choose(page, plan({ dropped: [{ accountId: "acc-3", at: NOW - 4000 }],
            resets: [{ id: "r-1", at: NOW - 3590, window: "5h", late: true }, { id: "r-2", at: NOW - 5000, window: "7d", late: false }],
            readings: [{ id: "o-1", at: NOW - 4000, accountId: "acc-1", window: "5h", remainPct: 62 }] }));
          assert.equal(page.$("[data-sf-apply]").disabled, true);
          assert.match(page.$('[data-tm-part="sf-readings"]').textContent, /Alpha.*62%/s);
          const tick = (selector, on) => { const el = page.$(selector); el.checked = on; el.dispatchEvent(new DomEvent("change", { bubbles: true })); };
          tick("[data-sf-confirm]", true);
          assert.equal(page.$("[data-sf-apply]").disabled, false);
          press(page, "[data-sf-apply]");
          const body = JSON.parse(calls(page, "correct")[0].init.body);
          assert.deepEqual([body.moveResets, body.confirmDrops], [["r-1"], true]);
        """)

    def test_dialog_keeps_focus_and_escape_and_cannot_close_while_saving(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() }), seen = [];
          page.document.addEventListener("keydown", event => seen.push(event.key));
          await openFix(page);
          assert.ok(page.document.activeElement.matches("[data-sf-account]"));
          page.key("P");
          assert.deepEqual(seen, [], "theme shortcuts stay quiet");
          await choose(page);
          press(page, "[data-sf-apply]");
          assert.ok(page.$$("#tmSwitchFix button, #tmSwitchFix input, #tmSwitchFix select").every(el => el.disabled));
          page.key("Escape");
          page.$("#tmSwitchFix").click();
          assert.equal(page.key("Tab").defaultPrevented, true);
          assert.equal(dialogOpen(page), true);
          await answer(page, "correct", { ok: false, code: "save" }, 400);
          assert.match(page.$(".tm-modal-error").textContent, /Nothing was changed/);
          assert.ok(page.document.activeElement.matches("[data-sf-apply]"));
          page.key("Escape");
          assert.equal(dialogOpen(page), false);
          assert.equal(page.document.activeElement.id, "tmSourcesBtn");
        """)

    def test_a_switch_made_meanwhile_reloads_the_list(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          await choose(page);
          press(page, "[data-sf-apply]");
          await answer(page, "correct", { ok: false, code: "stale" }, 400);
          await answer(page, "context", context({ rev: "r2", baseAt: NOW - 60, activeAccountId: "acc-3" }));
          assert.match(page.$(".tm-modal-error").textContent, /changed while this was open/);
          await answer(page, "preview", plan());
          press(page, "[data-sf-apply]");
          assert.equal(JSON.parse(calls(page, "correct").at(-1).init.body).rev, "r2");
        """)

    def test_language_change_keeps_the_choice(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          await choose(page);
          assert.equal(page.$("#tmSwitchFixTitle").textContent, "Correct account switch");
          page.window.localStorage.setItem("ag_lang", "tr");
          page.document.documentElement.lang = "tr";
          page.window.dispatchEvent(new DomEvent("ag:langchange"));
          assert.equal(page.$("#tmSwitchFixTitle").textContent, "Hesap geçişini düzelt");
          assert.equal(page.$('[data-sf-account="acc-2"]').getAttribute("aria-pressed"), "true");
          assert.match(page.$('[data-tm-part="sf-total"]').textContent, /255\s+tur taşınacak/);
        """)

    def test_a_refusal_that_repeats_does_not_loop(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          press(page, '[data-sf-account="acc-2"]');
          press(page, `[data-sf-start="${NOW - 5400.5}"]`);
          await answer(page, "preview", { ok: false, code: "stale" }, 400);
          await answer(page, "context", context());
          await pause(20);
          assert.equal(calls(page, "preview").length, 1);
          assert.match(page.$(".tm-modal-error").textContent, /changed while this was open/);
        """)

    def test_a_lost_answer_is_not_reported_as_unchanged(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          await choose(page);
          press(page, "[data-sf-apply]");
          page.pending("/api/accounts/switch/correct")[0].reject(Object.assign(new Error("timed out"), { code: 23 }));
          await flush();
          await answer(page, "context", context({ rev: "r2", baseAt: NOW - 5401, canUndo: true }));
          assert.match(page.$(".tm-modal-error").textContent, /may have been saved/);
          assert.ok(page.$("[data-sf-undo]"));
          await answer(page, "preview", { ok: false, code: "unchanged" }, 400);
          assert.equal(page.$("[data-sf-apply]").disabled, true);
        """)

    def test_a_refused_correction_shows_what_must_be_confirmed(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page);
          await choose(page);
          press(page, "[data-sf-apply]");
          await answer(page, "correct", { ok: false, code: "crosses" }, 400);
          await answer(page, "context", context());
          await answer(page, "preview", plan({ dropped: [{ accountId: "acc-3", at: NOW - 4000 }] }));
          assert.match(page.$(".tm-modal-error").textContent, /confirm that first/);
          assert.ok(page.$("[data-sf-confirm]"));
          assert.equal(page.$("[data-sf-apply]").disabled, true);
        """)

    def test_the_chosen_end_survives_a_refusal(self) -> None:
        self.run_js(r"""
          const recent = [{ accountId: "acc-1", at: NOW - 3600 }, { accountId: "acc-3", at: NOW - 7200 }, { accountId: "acc-2", at: NOW - 9000 }];
          for (const [kept, list] of [[true, recent], [false, recent.slice(0, 2)]]) {
            const page = tabsPage({ snapshot: switchSnapshot() });
            await openFix(page, context({ recent }));
            await choose(page);
            const until = page.$("[data-sf-until]");
            until.value = String(NOW - 9000);
            until.dispatchEvent(new page.window.Event("change", { bubbles: true }));
            await answer(page, "preview", plan());
            press(page, "[data-sf-apply]");
            await answer(page, "correct", { ok: false, code: "limit" }, 400);
            await answer(page, "context", context({ recent: list }));
            assert.equal(page.$$("[data-sf-until] option").find(o => o.hasAttribute("selected")).getAttribute("value"), kept ? String(NOW - 9000) : "now");
          }
        """)

    def test_a_row_names_every_account_it_was_recorded_on(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          const row = (n, ...accountIds) => ({ at: NOW - n, gap: 900, turns: 3, accountIds });
          await openFix(page, context({ starts: [row(5000, "acc-1"), row(6000, "acc-1", "acc-3"), row(7000, "acc-1", "acc-3", "acc-1", "acc-3"), row(8000, "acc-1", "acc-3", "acc-1")] }));
          assert.deepEqual(page.$$(".tm-sf-owner").map(el => el.textContent), ["Alpha", "Alpha → Gamma", "Alpha → … → Gamma", "Alpha → … → Alpha"]);
        """)

    def test_a_paused_theme_shows_the_correction(self) -> None:
        self.run_js(r"""
          const page = nativePage({ provider: "antigravity", lang: "en" });
          let clicks = 0;
          const button = page.document.createElement("button");
          button.id = "refreshBtn";
          button.addEventListener("click", () => clicks++);
          page.document.body.appendChild(button);
          page.theme.resume();
          page.bridge.refreshSnapshot();
          assert.equal(clicks, 0, "a live page gets it through its stream");
          page.theme.pause();
          page.bridge.refreshSnapshot();
          assert.equal(clicks, 1);
        """)

    def test_undo_during_a_preview_shows_no_false_error(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          await openFix(page, context({ canUndo: true }));
          press(page, '[data-sf-account="acc-2"]');
          press(page, `[data-sf-start="${NOW - 5400.5}"]`);
          await pause(5);
          press(page, "[data-sf-undo]");
          await flush();
          assert.equal(page.$('[data-tm-part="sf-problem"]'), null);
          await answer(page, "undo", { ok: false, code: "save" }, 400);
          await pause(5);
          assert.equal(calls(page, "preview").length, 2, "the choice is checked again");
        """)

    def test_starts_load_once_and_short_pauses_replace_the_list(self) -> None:
        self.run_js(r"""
          const page = tabsPage({ snapshot: switchSnapshot() });
          const rows = () => page.$$("[data-sf-start]").map(el => Number(el.dataset.sfStart) - NOW);
          await openFix(page);
          press(page, "[data-sf-older]");
          assert.equal(page.$("[data-sf-older]").disabled, true);
          assert.equal(calls(page, "context").length, 2);
          await answer(page, "context", context({ more: false, starts: [{ at: NOW - 90000, gap: 900, turns: 3, accountIds: ["acc-1"] }] }));
          assert.deepEqual(rows(), [-5400.5, -20000, -90000]);
          press(page, `[data-sf-start="${NOW - 90000}"]`);
          press(page, "[data-sf-short]");
          await answer(page, "context", context({ starts: [{ at: NOW - 4000, gap: 70, turns: 3, accountIds: ["acc-1"] }] }));
          assert.match(calls(page, "context").at(-1).url, /short=1/);
          assert.deepEqual(rows(), [-4000]);
          assert.equal(page.$("[data-sf-short]"), null);
          assert.ok(page.$("[data-sf-from]").getAttribute("value"), "a chosen start that left the list stays visible");
          press(page, "[data-sf-older]");
          assert.match(calls(page, "context").at(-1).url, /short=1&before=/);
        """)

    def test_card_line_appears_only_when_it_can_help(self) -> None:
        self.run_js(r"""
          const accounts = [{ id: "acc-1" }, { id: "acc-2" }], sw = { accountId: "acc-2", at: NOW - 3600, accountCount: 2 };
          const show = async (provider, accountSwitch) => {
            const page = nativePage({ provider, lang: "en" });
            page.theme.resume();
            page.liveStream().send({ ...nativeSnapshot(provider, NOW, accounts), accountSwitch });
            await flush();
            return page;
          };
          const page = await show("antigravity", sw);
          const lines = page.$$(".tm-native-switch");
          assert.equal(lines.length, 1);
          assert.equal(lines[0].closest("[data-account-id]").dataset.accountId, "acc-2");
          assert.match(lines[0].textContent, /^Active since .*\d\d:\d\dCorrect$/);
          let opened = 0, cardClicks = 0;
          page.window.addEventListener("tm:open-switch-fix", () => opened++);
          page.$('[data-account-id="acc-2"]').addEventListener("click", () => cardClicks++);
          page.$("[data-tm-switch-fix]").click();
          assert.deepEqual([opened, cardClicks], [1, 0]);

          const text = lines[0].children[0].childNodes[0];
          page.bridge.polishCodexDom();
          assert.equal(page.$(".tm-native-switch"), lines[0]);
          assert.equal(lines[0].children[0].childNodes[0], text, "unchanged data writes nothing");
          page.window.__agDndDragging = true;
          page.$(".tm-native-switch").remove();
          page.bridge.polishCodexDom();
          assert.equal(page.$(".tm-native-switch"), null, "a dragged card is left alone");

          assert.equal((await show("antigravity", { ...sw, accountCount: 1 })).$(".tm-native-switch"), null);
          assert.equal((await show("antigravity", undefined)).$(".tm-native-switch"), null);
          assert.equal((await show("codex", sw)).$(".tm-native-switch"), null);
          assert.equal((await show("claude", sw)).$(".tm-native-switch"), null);
        """)


class TranslationTests(UiScenarioCase):
    CASES = r"""
          const cases = {
            "1.461 tur": "1.461 turns", "1.461 model turu": "1.461 turns", "1 tur": "1 turn", "(1.461 tur)": "(1.461 turns)",
            "1.461 adım": "1.461 steps", "· 1.461 adım": "· 1.461 steps", "// 2.048 adım": "// 2.048 steps",
            "1.024 KAYIT": "1.024 RECORDS", "1.024 SÜREÇ": "1.024 PROCESSES", "1.024 ana sohbet": "1.024 main chats",
            "1.024 Alt Ajan": "1.024 Subagents",
            "5s %74 · 7g %66": "5h 74% · 7d 66%", "5s ≤ %74 · 7g ≤ %66": "5h ≤ 74% · 7d ≤ 66%",
            "5s %0 · 7g ≤ %66": "5h 0% · 7d ≤ 66%", "5s 74.5% · 7g 66%": "5h 74.5% · 7d 66%",
            "5S YÜK:≥%25 | 7G:≥%60": "5H LOAD:≥25% | 7D:≥60%", "5S YÜK:%25 | 7G:%60": "5H LOAD:25% | 7D:60%",
            "Alpha (Pro 1×) — 5S Kalan: ≤%75.0 | 7G Kalan: %40.0 — Şalteri kapatmak için tıklayın":
              "Alpha (Pro 1×) — 5H Left: ≤75.0% | 7D Left: 40.0% — Click to close breaker"
          };
    """

    def test_ca11_l03_grouped_numbers_and_compact_quotas_are_translated(self) -> None:
        self.run_js(self.CASES + r"""
          const page = createPage();
          page.load("i18n.js");
          for (const [tr, en] of Object.entries(cases)) assert.equal(page.window.AG_I18N.t(tr, "en"), en);
        """)

    def test_ca11_l03_switching_back_restores_the_turkish_text(self) -> None:
        self.run_js(self.CASES + r"""
          const page = createPage({ html: Object.keys(cases).map(text => `<p title="${text}">${text}</p>`).join("") });
          page.load("i18n.js");
          const read = () => page.$$("p").map(el => [el.textContent, el.title]);
          const twice = texts => texts.map(text => [text, text]);
          for (let round = 0; round < 2; round++) {
            page.window.AG_I18N.setLang("en", { skipRemote: true });
            assert.deepEqual(read(), twice(Object.values(cases)));
            page.window.AG_I18N.setLang("tr", { skipRemote: true });
            assert.deepEqual(read(), twice(Object.keys(cases)));
          }
        """)

    def test_sample_data_is_translated_without_touching_real_names(self) -> None:
        self.run_js(r"""
          const page = createPage({ lang: "en" });
          page.load("i18n.js");
          const i18n = page.window.AG_I18N;
          const demo = { accounts: [{ name: "Ana Hesap", used: 5 }], rows: [{ title: "Swarm İşçisi @hub-server", child: "Alt Ajan · Birim Testler" }] };
          assert.equal(JSON.stringify(i18n.translateDemo(demo)), JSON.stringify(
            { accounts: [{ name: "Main Account", used: 5 }], rows: [{ title: "Swarm Worker @hub-server", child: "Subagent · Unit Tests" }] }));
          assert.equal(i18n.t("Ana Hesap", "en"), "Ana Hesap", "a real account keeps its name");
          i18n.setLang("tr", { skipRemote: true });
          assert.equal(i18n.translateDemo(demo), demo);
        """)

    def test_new_text_is_translated_before_the_next_frame(self) -> None:
        self.run_js(r"""
          const page = createPage({ lang: "en", html: '<p id="live"></p>' });
          let notify;
          page.window.MutationObserver = class { constructor(fn) { notify = fn; } observe() {} };
          page.window.requestAnimationFrame = () => 1;
          page.window.cancelAnimationFrame = () => {};
          page.load("i18n.js");
          const el = page.$("#live");
          const render = text => {
            el.textContent = text;
            notify([{ type: "childList", target: el, addedNodes: [el.childNodes[0]] }]);
            return el.textContent;
          };
          assert.equal(render("5 adım"), "5 steps");
          for (let i = 0; i < 40; i++) render(i + " adım");
          assert.equal(render("7 adım"), "7 adım", "a runaway loop falls back to the next frame");
        """)

    def test_text_the_parser_may_still_extend_is_left_alone(self) -> None:
        self.run_js(r"""
          const page = createPage({ lang: "tr", html: "<p>Kapat</p><p>Kapat</p>" });
          page.document.readyState = "loading";
          page.document.currentScript = { getAttribute: name => name === "data-ui-lang" ? "en" : null };
          page.load("i18n.js");
          const i18n = page.window.AG_I18N, read = () => page.$$("p").map(el => el.textContent);
          assert.equal(i18n.getLang(), "en", "the server's saved language wins over an old local copy");
          i18n.translateRoot(page.document.body);
          assert.deepEqual(read(), ["Close", "Kapat"]);
          page.document.readyState = "interactive";
          i18n.translateRoot(page.document.body);
          assert.deepEqual(read(), ["Close", "Close"]);
        """)


class ScadaThemeTests(UiScenarioCase):
    def test_ca12_breaker_plates_mark_shared_estimates(self) -> None:
        self.run_js(r"""
          const shared = { sharedMode: "shared", sharedAccountEffective: true };
          function plates({ ag = {}, codex = {}, claude = {} }) {
            const page = tabsPage({ skin: "15-scada-isometric", snapshot: tabSnapshot({
              windowUsage: { activeAccountId: "acc-1", learning: {}, accounts: [agAccount(ag)] },
              codex: { conversations: [], activeAccountId: "codex-1", accounts: [codexAccount(codex)] },
              claude: { available: true, conversations: [], activeAccountId: "claude-1", accounts: [claudeAccount(claude)] }
            }) });
            const read = html => {
              const view = page.fragment(html);
              return { readings: view.querySelectorAll(".tm-breaker-reading").map(el => el.textContent),
                labels: view.querySelectorAll(".tm-contact").map(el => el.getAttribute("aria-label")) };
            };
            const tab = accounts => ({ accounts, activeAccount: accounts[0], saving: false });
            return { overview: read(page.skin.overviewLayout(page.data, page.h)),
              codex: read(page.skin.codexLayout(tab(page.h.codexAccounts()), page.h)),
              claude: read(page.skin.claudeLayout(tab(page.h.claudeAccounts()), page.h)) };
          }
          const all = plates({ ag: shared, codex: shared, claude: shared });
          assert.deepEqual(all.overview.readings, ["≤75% / 0", "80% / 0", "≤75% / 0"]);
          assert.deepEqual(all.overview.labels, ["Antigravity · ≤75% · 0 running", "Codex · 80% · 0 running", "Claude · ≤75% · 0 running"]);
          assert.deepEqual(all.claude.readings, ["CLOSED ≤75%"]);
          assert.deepEqual(all.claude.labels, ["Q01 · Gamma · CLOSED ≤75%"]);
          assert.deepEqual(all.codex.readings, ["CLOSED"]);

          const none = plates({});
          assert.deepEqual(none.overview.readings, ["75% / 0", "80% / 0", "75% / 0"]);
          assert.deepEqual(none.claude.readings, ["CLOSED 75%"]);

          const exact = plates({ claude: { ...shared, quotaSource5h: "exact", remaining5hPct: 0 } });
          assert.deepEqual(exact.claude.readings, ["CLOSED 0%"]);
          assert.equal(exact.overview.readings[2], "0% / 0");
          assert.deepEqual(plates({ claude: { ...shared, remaining5hPct: 0 } }).claude.readings, ["CLOSED ≤0%"]);
        """)

    def test_f19_busbar_diagram_marks_shared_estimates(self) -> None:
        self.run_js(r"""
          const source = fs.readFileSync(path.join(THEMES, "15-scada-isometric.html"), "utf8").replace(/\r\n/g, "\n");
          const extract = name => {
            const start = source.indexOf(`\n    function ${name}(`), end = source.indexOf("\n    }\n", start);
            assert.ok(start > 0 && end > start, name);
            return source.slice(start, end + 7);
          };
          const page = createPage({ html: '<div id="mimicSvgHost"></div>' });
          const render = page.run("const state = { isDemo: false }, $ = id => document.getElementById(id);" +
            ["esc", "trunc", "fmtNum", "renderMimicBusbarSvg"].map(extract).join("") + "renderMimicBusbarSvg");
          function diagram(activeProvider, account) {
            render({ activeProvider, windowUsage: { accounts: [{ id: "acc-1", name: "Alpha", isActive: true,
              last5h: { remainPct: 75 }, last7d: { remainPct: 40 }, ...account }] } });
            const breaker = page.$("[data-svg-switch]");
            return [breaker.querySelector("title").textContent.split(" — ")[1],
              breaker.querySelectorAll("text").at(-1).textContent];
          }
          const shared = { sharedAccountEffective: true };
          assert.deepEqual(diagram("antigravity", shared), ["5S Kalan: ≤%75.0 | 7G Kalan: ≤%40.0", "5S YÜK:≥%25 | 7G:≥%60"]);
          assert.deepEqual(diagram("claude", shared), ["5S Kalan: ≤%75.0 | 7G Kalan: ≤%40.0", "5S YÜK:≥%25 | 7G:≥%60"]);
          assert.deepEqual(diagram("claude", { ...shared, quotaSource5h: "exact", quotaSource7d: "calibrated", last5h: { remainPct: 0 } }),
            ["5S Kalan: %0.0 | 7G Kalan: ≤%40.0", "5S YÜK:%100 | 7G:≥%60"]);
          const plain = ["5S Kalan: %75.0 | 7G Kalan: %40.0", "5S YÜK:%25 | 7G:%60"];
          assert.deepEqual(diagram("codex", shared), plain);
          assert.deepEqual(diagram("antigravity", {}), plain);
        """)


if __name__ == "__main__":
    unittest.main()
