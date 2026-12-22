const geometry = ['overflow', 'clipping', 'overlap', 'offscreen', 'contrast'];
const categories = [...geometry, 'console', 'http404', 'otherNetwork', 'skinErrors', 'incomplete'];
const total = (rows, field) => rows.reduce((n, r) => n + r[field], 0);

export function summarize(results, structural) {
  for (const r of results) {
    const count = type => r.events.filter(e => e.type === type).length;
    r.counts = {
      ...Object.fromEntries(geometry.map(k => [k, r.audit?.issues[k].length || 0])),
      console: count('console') + count('pageerror'),
      http404: r.events.filter(e => e.status === 404).length,
      otherNetwork: r.events.filter(e => e.type === 'network' || (e.type === 'http' && e.status !== 404)).length,
      skinErrors: r.events.filter(e => e.skin).length,
      incomplete: Number(!!r.error),
    };
    r.status = r.error ? 'ERROR' : Object.values(r.counts).some(Boolean) ? 'FAIL' : 'PASS';
  }
  const flagged = Object.values(structural).flatMap(t => t.pairs.filter(p => p.flagged));
  const perTheme = Object.entries(Object.groupBy(results, r => r.themeId)).map(([themeId, rows]) => {
    const counts = Object.fromEntries(categories.map(k => [k, total(rows.map(r => r.counts), k)]));
    const flaggedPairs = flagged.filter(p => p.a === themeId || p.b === themeId).length;
    return { themeId, views: rows.length, ...counts, flaggedPairs,
      status: counts.incomplete ? 'ERROR' : flaggedPairs || rows.some(r => r.status !== 'PASS') ? 'FAIL' : 'PASS' };
  });
  const overall = { themes: perTheme.length, views: results.length, screenshots: results.filter(r => r.screenshot).length,
    passedViews: results.filter(r => r.status === 'PASS').length, failedViews: results.filter(r => r.status === 'FAIL').length,
    incompleteViews: total(perTheme, 'incomplete'), checkedText: results.reduce((n,r) => n + (r.audit?.checkedText || 0), 0),
    ellipsis: results.reduce((n,r) => n + (r.audit?.ellipsis.length || 0), 0), flaggedPairs: flagged.length };
  overall.status = overall.incompleteViews ? 'ERROR' : overall.failedViews || flagged.length ? 'FAIL' : 'PASS';
  return { overall, perTheme };
}

const escape = value => String(value ?? '—').replace(/\s+/g, ' ').replaceAll('|', '\\|').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
const table = (header, rows) => [
  header, header.map(() => '---'), ...rows,
].map(row => '| ' + row.map(escape).join(' | ') + ' |').join('\n');
const decimal = n => n == null ? '—' : n.toFixed(3);
const link = r => r.screenshot ? `[${r.screenshot}](${r.screenshot})` : 'Unavailable';

function defect(kind, d) {
  switch (kind) {
    case 'overflow': return `${d.scrollWidth}px in ${d.clientWidth}px${d.tinyEllipsis ? ' (tiny ellipsis)' : ''}`;
    case 'clipping': return `Clipped by ${d.x}px horizontally, ${d.y}px vertically`;
    case 'overlap': return `${d.width}×${d.height}px with ${d.other.selector} ${d.other.text}`;
    case 'offscreen': return `x = ${d.left}…${d.right}px in ${d.viewportWidth}px`;
    case 'contrast': return `${decimal(d.ratio)} / ${d.required} · fg rgb(${d.fg}) · bg rgb(${d.bg}) · ${d.fontSize}px · ${d.fontWeight}`;
  }
}
export function markdown(report) {
  const { summary: { overall: s, perTheme }, snapshot: snap, structural, results } = report;
  const lines = [`# Token Monitor visual audit · ${escape(report.tag)}`, '', report.generatedAt, '',
    '## Overall Summary', '',
    table(['Result', 'Themes', 'Views', 'Screenshots', 'View passes', 'View failures', 'Incomplete', 'Text checked', 'Allowed ellipses', 'Flagged pairs'],
      [[s.status, s.themes, s.views, s.screenshots, s.passedViews, s.failedViews, s.incompleteViews, s.checkedText, s.ellipsis, s.flaggedPairs]]), '',
    table(['Antigravity sessions', 'Codex accounts', 'Codex sessions', 'Claude accounts', 'Claude sessions', 'Cross runs', 'Initially visible tabs', 'Enabled in test copy'],
      [[snap.agSessions, snap.codexAccounts, snap.codexSessions, snap.claudeAccounts ?? 0, snap.claudeSessions ?? 0, snap.crossRuns, snap.visibleTabs?.join(', '), snap.enabledForAudit.join(', ') || '—']]), '',
    'View results describe DOM and runtime checks. Theme and overall results also include structural failures. Antigravity uses its native view, so only the shared tab bar and document width are audited there.', '',
    '## Structural Distinctness Summary', '',
    'At 1440×900, a pair fails when similarity reaches 0.78 or when layout, grid and chrome each reach 0.85. The score weights are 30% layout, 25% grid, 20% typography and 25% chrome. Clusters are connected components of flagged pairs. A dash indicates no comparison.', '',
    table(['Tab', 'Themes measured', 'Pairs', 'Flagged', 'Distinct %', 'Mean', 'Max', 'Min', 'Clusters'],
      Object.entries(structural).map(([tab, t]) => [tab, t.themesMeasured, t.totalPairs, t.flaggedPairsCount,
        t.distinctPairsPct?.toFixed(2), decimal(t.meanSimilarity), decimal(t.maxSimilarity), decimal(t.minSimilarity), t.estimatedDistinctClusters])), '',
    '### Top Flagged Pairs', ''];
  const top = Object.entries(structural).flatMap(([tab, t]) => t.topFlaggedPairs.map(p =>
    [tab, p.a, p.b, ...[p.similarity, p.layout, p.grid, p.typo, p.chrome].map(decimal), p.verdict]));
  lines.push(top.length ? table(['Tab', 'A', 'B', 'Similarity', 'Layout', 'Grid', 'Type', 'Chrome', 'Verdict'], top) : 'No flagged pairs.', '',
    '## Per-Theme Pass/Fail Table', '',
    table(['Theme', 'Result', 'Views', 'Overflow', 'Clipping', 'Overlap', 'Offscreen', 'Contrast', 'Console', '404', 'Other network', 'Skin errors', 'Incomplete', 'Flagged pairs'],
      perTheme.map(t => [t.themeId, t.status, t.views, ...categories.map(k => t[k]), t.flaggedPairs])), '',
    'Console includes uncaught page errors. Skin errors are also counted under network errors. Allowed ellipses and all pair scores are in [report.json](report.json).', '',
    '## Detailed Defect List', '');
  for (const r of results.filter(r => r.status !== 'PASS')) {
    const rows = [];
    if (r.error) rows.push(['Incomplete', '', r.error]);
    for (const e of r.events)
      rows.push([e.skin ? 'SKIN LOAD FAIL' : e.type, e.url || e.location?.url || '', e.status ? 'HTTP ' + e.status : e.message]);
    for (const k of geometry) for (const d of r.audit?.issues[k] ?? [])
      rows.push([k, d.selector + (d.text ? ' · ' + d.text : ''), defect(k, d)]);
    lines.push(`### ${r.themeId} · ${r.tab} · ${r.viewport}`, '', link(r), '', table(['Check', 'Element or source', 'Details'], rows), '');
  }
  if (s.passedViews === s.views) lines.push('No DOM or runtime defects.', '');
  if (s.flaggedPairs) {
    const links = new Map(results.map(r => [[r.themeId, r.tab, r.viewport].join('/'), link(r)]));
    lines.push('### All structural failures · 1440×900', '',
      table(['Tab', 'Screenshot A', 'Screenshot B', 'Similarity', 'Result'], Object.entries(structural).flatMap(([tab, t]) =>
        t.pairs.filter(p => p.flagged).map(p => [tab, ...[p.a,p.b].map(id => links.get([id, tab, t.viewport].join('/'))),
          decimal(p.similarity), p.verdict]))), '');
  }
  return lines.join('\n');
}
