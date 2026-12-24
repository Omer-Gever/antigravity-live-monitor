// Self-contained for page.evaluate. Exclude theme IDs, content strings and palette
// values from the scores: changing just a theme name or hue earns no distinction.
export function signature(tab) {
  // The correction dialog is measured on its own: its head takes the place of the tab bar.
  const dialog = tab === 'switchfix';
  const work = document.querySelector(dialog ? '#tmSwitchFix' : '#tmProviderWorkspace');
  const bar = dialog ? work.querySelector('.tm-modal-head') : document.querySelector('#tmProviderTabBar');
  const page = work.querySelector(dialog ? '.tm-dialog' : '.tm-page') || work;
  const styled = el => getComputedStyle(el);
  const visible = el => el.getClientRects().length && el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
  const nodes = [...new Set([work, ...work.querySelectorAll('*'), bar, ...bar.querySelectorAll('*')])].filter(visible);
  let regions = [...work.querySelectorAll('[data-tm-region],[data-sf-step],[data-tm-part=sf-effect],[data-tm-part=sf-now]')].filter(el => el !== page && visible(el));
  const regionSource = regions.length ? 'data-tm-region' : page === work ? 'workspace children' : '.tm-page > *';
  if (!regions.length) regions = [...page.children].filter(visible);
  if (!regions.length) regions = [...work.querySelectorAll('section,article,main,header')].filter(visible);
  const round = n => +n.toFixed(4);
  const unique = xs => [...new Set(xs)].sort();
  function histogram(xs) {
    const counts = {};
    for (const x of xs) counts[x] = (counts[x] ?? 0) + 1;
    return Object.fromEntries(Object.entries(counts).map(([k, v]) => [k, round(v / xs.length)]));
  }
  const regionLayout = regions.map((el, index) => {
    const r = el.getBoundingClientRect();
    return { name: el.dataset.tmRegion || el.dataset.sfStep || el.dataset.tmPart || 'region-' + (index + 1),
      x: round(r.x / innerWidth), y: round(r.y / innerHeight),
      w: round(r.width / innerWidth), h: round(r.height / innerHeight) };
  });
  const axis = key => [...new Set(regionLayout.map(b => Math.round(b[key] * 100)))].sort((a, b) => a - b);
  const rows = axis('y'), columns = axis('x');
  for (const a of regionLayout) {
    a.row = rows.indexOf(Math.round(a.y * 100));
    a.column = columns.indexOf(Math.round(a.x * 100));
  }
  function template(el, role) {
    const s = styled(el);
    const tracks = [...s.gridTemplateColumns.matchAll(/([\d.]+)px/g)].map(m => +m[1]);
    const base = Math.min(...tracks.filter(n => n > 0));
    const proportions = tracks.map(t => +(t / base).toFixed(1) + 'fr').join(':');
    return { role, display: s.display, columns: tracks.length,
      proportions: proportions || s.gridTemplateColumns, areas: s.gridTemplateAreas.replace(/\s+/g, ' '),
      flexDirection: s.display.includes('flex') ? s.flexDirection + '/' + s.flexWrap : null,
      alignment: s.justifyContent + '/' + s.alignItems };
  }
  const primary = [...new Set([work, page, bar, ...regions])];
  const gridTemplates = primary.map(el => template(el,
    el === work ? 'workspace' : el === page ? 'page' : el === bar ? 'bar' : 'region'));
  const nested = new Set();
  for (const el of nodes) {
    if (primary.includes(el) || !/grid|flex/.test(styled(el).display)) continue;
    const item = template(el, 'nested');
    const key = JSON.stringify(item);
    if (!nested.has(key)) gridTemplates.push(item);
    nested.add(key);
  }

  const fontGroups = { body: [work], heading: [], number: [], label: [] };
  for (const el of nodes) {
    if (el.matches('h1,h2,h3,h4,h5,h6,[role=heading],.tm-title')) fontGroups.heading.push(el);
    else if (el.matches('code,.tm-number,.tm-big,.tm-tokens,.tm-context strong,[data-tm-pct]')) fontGroups.number.push(el);
    else if (el.matches('th,label,button,.tm-tag,.tm-status,.tm-dim,.tm-live')) fontGroups.label.push(el);
    else if ([...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) fontGroups.body.push(el);
  }
  function font(el) {
    const s = styled(el);
    const family = s.fontFamily.split(',')[0].replace(/["']/g, '').trim().toLowerCase();
    return { family, size: parseFloat(s.fontSize), weight: s.fontWeight, transform: s.textTransform,
      spacingEm: +((parseFloat(s.letterSpacing) || 0) / parseFloat(s.fontSize)).toFixed(2),
      tabular: s.fontVariantNumeric.includes('tabular-nums'),
      type: /mono|consolas|courier|menlo|fixed|cascadia/.test(family) ? 'mono' :
        /^(serif|georgia|times|garamond|baskerville|palatino)|cambria|book antiqua/.test(family) ? 'serif' : 'sans' };
  }
  const fontSignature = {};
  for (const [role, elements] of Object.entries(fontGroups)) {
    const samples = elements.map(font);
    fontSignature[role] = Object.fromEntries(Object.keys(font(work)).map(k => [k, histogram(samples.map(f => f[k]))]));
  }
  fontSignature.headingToBody = round(font(fontGroups.heading[0] || work).size / font(work).size);

  const selectors = {
    panel: '.tm-panel,section,[data-tm-region]', card: '.tm-card,article,[data-tm-card],.tm-sf-start',
    button: 'button,input,select', meter: '.tm-meter,meter,progress,[role=progressbar],[data-tm-meter]',
    tag: '.tm-tag,.tm-live,.tm-status,.tm-project,.tm-sf-account',
    bar: dialog ? '.tm-modal-head' : '#tmProviderTabBar', tab: '#tmProviderTabBar [data-tab]',
  };
  const radiusSignature = {}, surfaces = {};
  const sides = ['Top', 'Right', 'Bottom', 'Left'];
  function shadow(s) {
    if (s.backdropFilter !== 'none' && /blur/.test(s.backdropFilter)) return 'glass-blur';
    if (s.boxShadow === 'none') return 'none';
    if (/inset/.test(s.boxShadow)) return 'inset';
    const lengths = s.boxShadow.match(/-?[\d.]+px/g) || [];
    return parseFloat(lengths[2]) > 0 ? 'soft-elevation' : 'hard-offset';
  }
  const meters = [];
  for (const [role, selector] of Object.entries(selectors)) {
    const elements = nodes.filter(el => el.matches(selector));
    if (!elements.length) continue;
    const radii = [], borders = [], widths = [], shadows = [];
    for (const el of elements) {
      const s = styled(el);
      const corners = [s.borderTopLeftRadius, s.borderTopRightRadius, s.borderBottomRightRadius, s.borderBottomLeftRadius];
      radii.push(...corners);
      borders.push(sides.map(side => s['border' + side + 'Style']).join('/'));
      widths.push(sides.map(side => s['border' + side + 'Width']).join('/'));
      shadows.push(shadow(s));
      if (role === 'meter') {
        const h = el.getBoundingClientRect().height;
        const radius = parseFloat(corners[0]);
        const shape = /repeating-|linear-gradient/.test(s.backgroundImage) ? 'striped' :
          !radius ? 'square' : radius >= h / 2 || corners[0].includes('%') ? 'pill' : 'rounded';
        meters.push(round(h) + 'px/' + shape);
      }
    }
    radiusSignature[role] = { exact: histogram(radii), buckets: histogram(radii.map(v => {
      const px = parseFloat(v);
      return !px ? 'square' : v.includes('%') || px >= 24 ? 'pill' : px <= 4 ? 'small' : px <= 10 ? 'medium' : 'large';
    })) };
    surfaces[role] = { widths: histogram(widths), styles: histogram(borders), shadows: histogram(shadows) };
  }
  const hooks = unique(nodes.flatMap(el => [...el.attributes].filter(a => a.name.startsWith('data-tm-') || a.name === 'data-skin')
    .map(a => /(?:layout|variant|skin)$/.test(a.name) ? a.name + '=' + a.value : a.name)));
  const bs = styled(bar);
  const surfaceChrome = { surfaces, meters: histogram(meters), hooks,
    tabBar: [bs.justifyContent, bs.alignItems, bs.flexDirection, bs.borderBottomStyle, bs.borderBottomWidth] };
  return { regionSource, regionLayout, gridTemplates, fontSignature, radiusSignature, surfaceChrome };
}

const mean = xs => xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 1;
const round = n => +n.toFixed(6);
const keys = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])];
function histogramSimilarity(a, b) {
  const names = keys(a, b);
  if (!names.length) return 1;
  const intersection = names.reduce((sum, k) => sum + Math.min(a[k] || 0, b[k] || 0), 0);
  const union = names.reduce((sum, k) => sum + Math.max(a[k] || 0, b[k] || 0), 0);
  return union ? intersection / union : 1;
}
function profiles(a, b) {
  return mean(keys(a, b).map(k => !a[k] || !b[k] ? 0 :
    mean(keys(a[k], b[k]).map(field => histogramSimilarity(a[k][field], b[k][field])))));
}
function layoutSimilarity(a, b) {
  // Match named regions even when CSS changes their order. Baseline names
  // encode source order. Missing regions contribute zero in both directions.
  function directed(from, to) {
    const available = [...to];
    let score = 0;
    for (const x of from) {
      const index = available.findIndex(y => y.name === x.name);
      if (index < 0) continue;
      const [y] = available.splice(index, 1);
      const w = Math.max(0, Math.min(x.x + x.w, y.x + y.w) - Math.max(x.x, y.x));
      const h = Math.max(0, Math.min(x.y + x.h, y.y + y.h) - Math.max(x.y, y.y));
      const union = x.w * x.h + y.w * y.h - w * h;
      const iou = union > 0 ? Math.min(1, w * h / union) : 0;
      score += .9 * iou + .05 * Number(x.row === y.row) + .05 * Number(x.column === y.column);
    }
    return score / Math.max(1, from.length, to.length);
  }
  return mean([directed(a, b), directed(b, a)]);
}
function gridSimilarity(a, b) {
  const select = (list, nested) => list.filter(x => (x.role === 'nested') === nested);
  const mainA = select(a, false), mainB = select(b, false);
  const main = Array.from({ length: Math.max(mainA.length, mainB.length) }, (_, i) => {
    const x = mainA[i], y = mainB[i];
    if (!x || !y || x.display !== y.display || x.role !== y.role) return 0;
    const fields = x.display.includes('grid') ? ['columns', 'proportions', 'areas', 'alignment'] :
      x.display.includes('flex') ? ['flexDirection', 'alignment'] : ['display'];
    return mean(fields.map(f => Number(x[f] === y[f])));
  });
  const shapes = list => Object.fromEntries(select(list, true).map(t => [JSON.stringify(t), 1]));
  return .75 * mean(main) + .25 * histogramSimilarity(shapes(a), shapes(b));
}
function compare(a, b) {
  const layout = layoutSimilarity(a.regionLayout, b.regionLayout);
  const grid = gridSimilarity(a.gridTemplates, b.gridTemplates);
  const { headingToBody: first, ...fontsA } = a.fontSignature;
  const { headingToBody: second, ...fontsB } = b.fontSignature;
  const typo = .85 * profiles(fontsA, fontsB) + .15 * Math.min(first, second) / Math.max(first, second);
  const x = a.surfaceChrome, y = b.surfaceChrome;
  const chrome = .4 * profiles(a.radiusSignature, b.radiusSignature) + .35 * profiles(x.surfaces, y.surfaces)
    + .15 * histogramSimilarity(x.meters, y.meters) + .1 * mean(x.tabBar.map((v, i) => Number(v === y.tabBar[i])));
  const similarity = .30 * layout + .25 * grid + .20 * typo + .25 * chrome;
  const flagged = similarity >= .78 || (layout >= .85 && grid >= .85 && chrome >= .85);
  return { similarity: round(similarity), layout: round(layout), grid: round(grid), typo: round(typo),
    chrome: round(chrome), flagged, verdict: flagged ? 'RECOLOR-ONLY FAIL' : 'PASS' };
}

export function distinctness(results, tabs) {
  const reports = {};
  for (const tab of tabs.filter(t => t !== 'antigravity')) {
    const rows = results.filter(r => r.tab === tab && r.signature);
    const components = new Map(rows.map(r => [r.themeId, r.themeId]));
    const pairs = [];
    for (const [i, a] of rows.entries()) for (const b of rows.slice(i + 1)) {
      const pair = { a: a.themeId, b: b.themeId, ...compare(a.signature, b.signature) };
      pairs.push(pair);
      if (!pair.flagged) continue;
      const from = components.get(pair.b), to = components.get(pair.a);
      for (const [id, component] of components) if (component === from) components.set(id, to);
    }
    pairs.sort((a, b) => b.similarity - a.similarity);
    const flagged = pairs.filter(p => p.flagged);
    const clusters = Object.values(Object.groupBy([...components.keys()], id => components.get(id)));
    reports[tab] = { viewport: '1440x900', themesMeasured: rows.length, totalPairs: pairs.length,
      flaggedPairsCount: flagged.length, distinctPairsPct: pairs.length ? round(100 * (1 - flagged.length / pairs.length)) : null,
      meanSimilarity: pairs.length ? round(mean(pairs.map(p => p.similarity))) : null,
      maxSimilarity: pairs[0]?.similarity ?? null, minSimilarity: pairs.at(-1)?.similarity ?? null,
      estimatedDistinctClusters: clusters.length, clusters, topFlaggedPairs: flagged.slice(0, 15), pairs };
  }
  return reports;
}
