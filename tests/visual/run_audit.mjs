// Run from the repo root with Node 24. Findings are report data, incomplete runs exit nonzero.
import { spawn, execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { copyFile, mkdir, mkdtemp, readdir, realpath, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import path from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { parseArgs } from 'node:util';
import { auditPage } from './dom_audit.mjs';
import { signature, distinctness } from './structure.mjs';
import { summarize, markdown } from './report.mjs';
import { openSwitchFix } from './switch_fix.mjs';

const HERE = import.meta.dirname;
const ROOT = path.resolve(HERE, '../..');
const HOST = '127.0.0.1';
const REFERENCE = '1440x900';
const controller = new AbortController();
const { signal } = controller;
let server, browser;

function playwright() {
  const require = createRequire(import.meta.url);
  const candidates = ['playwright-core'];
  if (process.env.APPDATA) candidates.push(path.join(process.env.APPDATA, 'npm/node_modules/playwright-core'));
  for (const name of candidates) {
    try { return require(name); } catch (e) { if (e.code !== 'MODULE_NOT_FOUND') throw e; }
  }
  const root = execFileSync('npm', ['root', '-g'],
    { encoding: 'utf8', shell: process.platform === 'win32', windowsHide: true }).trim();
  return require(path.join(root, 'playwright-core'));
}

function positive(value, name, max = Number.MAX_SAFE_INTEGER) {
  if (!/^\d+$/.test(value) || +value < 1 || +value > max) throw Error('Invalid ' + name + ': ' + value);
  return +value;
}

function csv(value) {
  const items = value.split(',').map(s => s.trim());
  if (items.includes('')) throw Error('Empty CSV item in ' + value);
  return [...new Set(items)];
}

async function options() {
  const { values: v } = parseArgs({ options: {
    out: { type: 'string', default: path.join(HERE, 'output') },
    tag: { type: 'string', default: 'audit' }, themes: { type: 'string' },
    tabs: { type: 'string', default: 'codex,claude,overview' },
    viewports: { type: 'string', default: '1440x900,1280x800,900x700' },
    'capture-ref': { type: 'boolean', default: false },
    concurrency: { type: 'string', default: '4' }, port: { type: 'string' },
  } });
  const all = (await readdir(path.join(ROOT, 'themes'))).filter(f => /^\d\d-.*\.html$/.test(f))
    .sort().map(f => f.slice(0, -5));
  const themes = v.themes === undefined ? all : [...new Set(csv(v.themes).map(id => {
    const theme = all.find(t => t === id || t.slice(0, 2) === id.padStart(2, '0'));
    if (!theme) throw Error('Unknown theme: ' + id);
    return theme;
  }))].sort();
  if (!themes.length) throw Error('No theme HTML files found');
  const tabs = csv(v.tabs), viewports = csv(v.viewports);
  for (const t of tabs) if (!['codex', 'claude', 'overview', 'antigravity', 'switchfix'].includes(t)) throw Error('Unknown tab: ' + t);
  for (const size of viewports) if (!/^[1-9]\d*x[1-9]\d*$/.test(size)) throw Error('Invalid viewport: ' + size);
  const port = v.port === undefined ? null : positive(v.port, 'port', 65535);
  if (port === 8765) throw Error('Port 8765 is reserved and cannot be used');
  const out = path.resolve(v.out);
  await checkOutput(out);
  return { out, themes, tabs, viewports, port, tag: v.tag, captureRef: v['capture-ref'],
    concurrency: positive(v.concurrency, 'concurrency') };
}

// Refuse paths outside the test tree, including junctions to other directories.
async function checkOutput(file) {
  const inside = p => {
    const rel = path.relative(HERE, p);
    return !path.isAbsolute(rel) && rel !== '..' && !rel.startsWith('..' + path.sep);
  };
  if (!inside(file)) throw Error('--out must be inside tests/visual/');
  let parent = file;
  while (!existsSync(parent)) parent = path.dirname(parent);
  if (!inside(await realpath(parent))) throw Error('Output link leaves tests/visual/: ' + parent);
}

async function freePort(port) {
  const probe = createServer();
  await new Promise((resolve, reject) => {
    probe.once('error', reject);
    probe.listen({ port: port ?? 0, host: HOST, exclusive: true }, resolve);
  });
  const selected = probe.address().port;
  await new Promise(resolve => probe.close(resolve));
  if (port === null && selected < 18765) return freePort(null);
  return selected;
}

async function startServer(tmp, port) {
  const files = ['accounts.json', 'turns_history.jsonl'];
  for (const name of files) {
    const original = path.join(ROOT, name);
    if (existsSync(original)) await copyFile(original, path.join(tmp, name));
  }
  signal.throwIfAborted();
  const url = 'http://' + HOST + ':' + port;
  const child = spawn('python', ['server.py', '--host', HOST, '--port', String(port), '--no-autostart-sync',
    '--accounts-file', path.join(tmp, files[0]), '--turns-file', path.join(tmp, files[1])], {
    cwd: ROOT, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', PYTHONIOENCODING: 'utf-8', TMP: tmp, TEMP: tmp },
  });
  server = child;
  let log = '', error;
  const append = chunk => { log = (log + chunk).slice(-3000); };
  child.stdout.on('data', append);
  child.stderr.on('data', append);
  child.on('error', e => { error = e; });
  const deadline = Date.now() + 30000;
  let last;
  while (Date.now() < deadline) {
    signal.throwIfAborted();
    if (error) throw error;
    if (child.exitCode !== null || child.signalCode) throw Error('Server exited: ' + log);
    try {
      const res = await fetch(url + '/api/snapshot?limit=60&range=7d', {
        signal: AbortSignal.any([signal, AbortSignal.timeout(Math.max(1, deadline - Date.now()))]),
        redirect: 'error',
      });
      if (res.status !== 200) throw Error('HTTP ' + res.status);
      const snap = await res.json();
      if (!snap || typeof snap !== 'object') throw Error('Invalid snapshot');
      return { url, snap };
    } catch (e) { last = e; }
    await delay(160, undefined, { signal });
  }
  throw Error('Server was not ready after 30s: ' + last + '\n' + log);
}

async function stopServer() {
  const child = server;
  if (!child?.pid || child.exitCode !== null || child.signalCode) return;
  // Direct child, no shell or process-tree/port matching. On Windows kill uses TerminateProcess.
  await new Promise(resolve => {
    child.once('exit', resolve);
    child.kill('SIGTERM');
    const timer = setTimeout(() => child.kill('SIGKILL'), 2500);
    timer.unref();
    child.once('exit', () => clearTimeout(timer));
  });
}

for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => {
  if (signal.aborted) return;
  process.exitCode = sig === 'SIGINT' ? 130 : 143;
  controller.abort(Error(sig));
  void stopServer();
  void browser?.close().catch(() => {});
});

async function launch(tmp) {
  const { chromium } = playwright();
  const settings = { headless: true, handleSIGINT: false, handleSIGTERM: false, handleSIGHUP: false,
    downloadsPath: tmp, args: ['--disable-background-networking', '--disable-sync', '--no-first-run'] };
  const dirs = [process.env.ProgramFiles, process.env['ProgramFiles(x86)'], process.env.LOCALAPPDATA].filter(Boolean);
  for (const exe of ['Google/Chrome/Application/chrome.exe', 'Microsoft/Edge/Application/msedge.exe']) {
    const executablePath = dirs.map(d => path.join(d, exe)).find(p => existsSync(p));
    if (executablePath) return chromium.launch({ ...settings, executablePath });
  }
  return chromium.launch({ ...settings, channel: 'chrome' });
}

function jobsFor(config) {
  return config.themes.flatMap(themeId => {
    const jobs = config.tabs.flatMap(tab => config.viewports.map(viewport => ({ themeId, tab, viewport })));
    if (config.captureRef && !jobs.some(j => j.tab === 'antigravity' && j.viewport === REFERENCE))
      jobs.push({ themeId, tab: 'antigravity', viewport: REFERENCE, referenceOnly: true });
    return jobs;
  });
}

function diagnostics(page, events) {
  const httpErrors = new WeakSet();
  const skin = url => /\/provider-skins\/[^?#]+\.(css|js)(?:[?#]|$)/i.test(url);
  page.on('console', msg => {
    if (msg.type() === 'error') events.push({ type: 'console', message: msg.text(), location: msg.location() });
  });
  page.on('pageerror', e => events.push({ type: 'pageerror', message: e.message, stack: e.stack }));
  page.on('response', res => {
    if (res.status() < 400) return;
    httpErrors.add(res.request());
    events.push({ type: 'http', status: res.status(), url: res.url(), skin: skin(res.url()) });
  });
  page.on('requestfailed', req => {
    if (!httpErrors.has(req) && skin(req.url()))
      events.push({ type: 'network', url: req.url(), skin: true, message: req.failure()?.errorText });
  });
}

async function render(page, url, { themeId, tab: view }) {
  // The correction dialog opens above the native Antigravity view.
  const tab = view === 'switchfix' ? 'antigravity' : view;
  const [nav, data] = await Promise.all([
    page.goto(url + '/?theme=' + themeId, { waitUntil: 'domcontentloaded' }),
    page.waitForResponse(r => new URL(r.url()).pathname === '/api/snapshot' && r.status() === 200),
  ]);
  const served = nav.headers()['x-ui-theme'];
  if (served && served !== themeId) throw Error('Unexpected theme served: ' + served);
  // The end of a request is sometimes never reported. The checks below still notice a page without data.
  await Promise.race([data.finished(), delay(5000, undefined, { signal })]);
  await page.waitForFunction(() => window.TM_PROVIDER_TABS?.setTab && document.querySelector('#tmProviderWorkspace')
    && document.querySelector('#tmProviderTabBar [data-tab]'));
  // A theme can finish its own fetch before the provider module has populated
  // the first, nonempty placeholder render. Await the module's public refresh.
  await page.evaluate(async key => {
    const tabs = window.TM_PROVIDER_TABS;
    let timer;
    try {
      await Promise.race([tabs.refresh?.(), new Promise((_, reject) => {
        timer = setTimeout(() => reject(Error('Provider refresh timed out')), 15000);
      })]);
    } finally { clearTimeout(timer); }
    tabs.setTab(key);
  }, tab);
  await page.waitForFunction(key => {
    const w = document.querySelector('#tmProviderWorkspace');
    const active = window.TM_PROVIDER_TABS.getActiveTab?.() ??
      document.querySelector('#tmProviderTabBar [aria-current="page"]')?.dataset.tab;
    if (active !== key || !w) return false;
    // Native Antigravity deliberately empties and hides the shared workspace.
    if (key === 'antigravity') return !w.getClientRects().length && document.body.innerText.trim().length > 0;
    return w.getClientRects().length > 0 && !!w.innerText.trim();
  }, tab);
  if (view === 'switchfix') await openSwitchFix(page);
  await page.evaluate(async () => { await document.fonts.ready; });
  await delay(250, undefined, { signal });
}

// Keep the original screenshot. A second paint without glyphs exposes the true
// backgrounds under text, including blurred glass, gradients and translucent layers.
const inkMask = `
:is(#tmProviderWorkspace,#tmProviderTabBar,#tmSwitchFix),
:is(#tmProviderWorkspace,#tmProviderTabBar,#tmSwitchFix) *,
:is(#tmProviderWorkspace,#tmProviderTabBar,#tmSwitchFix) *::placeholder {
  -webkit-text-fill-color:transparent!important; text-shadow:none!important;
  caret-color:transparent!important; text-decoration-color:transparent!important;
}
:is(#tmProviderWorkspace,#tmProviderTabBar,#tmSwitchFix) svg text {fill:transparent!important}
`;

// Keep four rendering contexts busy without bursting a dozen simultaneous
// socket opens into the small default listen queue of ThreadingHTTPServer.
let lastRequest = Promise.resolve();
async function routeLocal(route, url) {
  if (new URL(route.request().url()).origin !== url) return route.abort('blockedbyclient');
  const ready = lastRequest;
  lastRequest = ready.then(() => delay(15));
  await ready;
  await route.continue();
}

async function capture(job, url, out) {
  const [width, height] = job.viewport.split('x').map(Number);
  const result = { ...job, events: [], screenshot: null };
  const file = `screens/${job.themeId}/${job.tab}_${job.viewport}.png`;
  const target = path.join(out, file);
  let context;
  try {
    await checkOutput(target);
    await mkdir(path.dirname(target), { recursive: true });
    context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, serviceWorkers: 'block' });
    await context.route('**/*', route => routeLocal(route, url));
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    diagnostics(page, result.events);
    const connectionFailure = new Promise((_, reject) => {
      page.on('requestfailed', request => {
        const reason = request.failure()?.errorText || '';
        if (/ERR_CONNECTION_(REFUSED|RESET|CLOSED|TIMED_OUT)/.test(reason))
          reject(Error(reason + ' ' + request.url()));
      });
    });
    await Promise.race([render(page, url, job), connectionFailure]);
    await page.screenshot({ path: target, fullPage: false });
    result.screenshot = file;
    if (job.viewport === REFERENCE && job.tab !== 'antigravity')
      result.signature = await page.evaluate(signature, job.tab);
    const background = await page.screenshot({ fullPage: false, style: inkMask });
    result.audit = await page.evaluate(auditPage, background.toString('base64'));
  } catch (e) {
    result.error = e.message;
    console.error(job.themeId, job.tab, job.viewport, e.message);
  } finally {
    await context?.close().catch(() => {});
  }
  return result;
}

async function run(config, tmp) {
  const port = await freePort(config.port);
  const { url, snap } = await startServer(tmp, port);
  const jobs = jobsFor(config);
  const snapshot = {
    agSessions: snap.conversations?.length ?? 0, codexAccounts: snap.codex?.accounts?.length ?? 0,
    codexSessions: (snap.codex?.conversations ?? snap.codex?.sessions)?.length ?? 0,
    claudeAccounts: snap.claude?.accounts?.length ?? 0,
    claudeSessions: (snap.claude?.conversations ?? snap.claude?.sessions)?.length ?? 0,
    crossRuns: snap.crossRuns?.length ?? 0, visibleTabs: snap.providers?.visibleTabs, enabledForAudit: [],
  };
  // On single-provider machines expose the requested tabs via supported settings
  // on the disposable copy only. Never synthesize sessions, accounts or HTML.
  if (snapshot.visibleTabs && jobs.some(j => j.tab !== 'switchfix' && !snapshot.visibleTabs.includes(j.tab))) {
    const providers = {};
    for (const id of ['antigravity', 'codex', 'claude']) {
      if (!snapshot.visibleTabs.includes(id)) providers[id] = { visibility: 'show' };
    }
    const response = await fetch(url + '/api/settings/providers', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ providers }),
      signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]), redirect: 'error',
    });
    if (!(await response.json()).ok) throw Error('Could not enable requested tabs on isolated server');
    snapshot.enabledForAudit = Object.keys(providers);
  }
  console.log('Audit server', url, 'PID', server.pid, snapshot);
  signal.throwIfAborted();
  browser = await launch(tmp);
  const results = new Array(jobs.length);
  let next = 0, done = 0;
  async function worker() {
    while (!signal.aborted && next < jobs.length) {
      const i = next++;
      results[i] = await capture(jobs[i], url, config.out);
      if (++done % 10 === 0 || done === jobs.length) console.log(`${done}/${jobs.length} views`);
    }
  }
  await Promise.all(Array.from({ length: Math.min(config.concurrency, jobs.length) }, async (_, index) => {
    await delay(100 * index);
    await worker();
  }));
  // Retry transient transport failures once without competing page loads.
  // Preserve the original diagnostics and never retry visual or HTTP findings.
  for (const [i, first] of results.entries()) {
    signal.throwIfAborted();
    if (!/ERR_CONNECTION_|ERR_EMPTY_RESPONSE/.test(first.error || '')) continue;
    const result = await capture(jobs[i], url, config.out);
    result.previousAttempt = { error: first.error, events: first.events };
    results[i] = result;
  }
  signal.throwIfAborted();
  const structural = distinctness(results, config.tabs);
  const summary = summarize(results, structural);
  const report = { tag: config.tag, generatedAt: new Date().toISOString(), config: { ...config, port },
    snapshot, summary, structural, results };
  for (const [name, data] of [['report.json', JSON.stringify(report, null, 2)], ['report.md', markdown(report)]]) {
    const file = path.join(config.out, name);
    await checkOutput(file);
    await writeFile(file, data + '\n', 'utf8');
  }
  console.log('Report:', path.join(config.out, 'report.md'), summary.overall);
  if (results.some(r => r.error)) process.exitCode = 1;
}

async function main() {
  const config = await options();
  const tmp = await mkdtemp(path.join(HERE, '.audit-'));
  // Playwright also creates an ephemeral Chrome profile and artifacts directory.
  process.env.TEMP = process.env.TMP = process.env.TMPDIR = tmp;
  try {
    await run(config, tmp);
  } finally {
    try { await stopServer(); }
    finally {
      await browser?.close().catch(() => {});
      await rm(tmp, { force: true, recursive: true, maxRetries: 5, retryDelay: 200 });
    }
  }
}

main().catch(error => {
  console.error(signal.aborted ? signal.reason.message : error);
  process.exitCode ||= 1;
});
