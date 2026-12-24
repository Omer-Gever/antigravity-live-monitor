// Opens the account switch correction dialog with fixed synthetic answers, so every theme shows the same content.
const DAY = 86400;

export function switchFixAnswers(now = Date.now() / 1000) {
  const day = Math.floor(now / DAY) * DAY, at = (days, hours) => day - days * DAY + hours * 3600;
  const accounts = [1, 2, 3, 4].map(n => ({ id: 'acc-' + n, name: ['Hesap 1', 'Hesap 2', 'Hesap 3', 'Yedek hesap'][n - 1] }));
  const starts = [[1, 20.84, 11640, 255, 3], [1, 14.2, 4320, 83, 3], [1, 9.05, 61200, 41, 4], [2, 15.6, 960, 12, 1],
    [2, 13.1, 7500, 118, [1, 4]], [3, 18.4, 190800, 64, 2]].map(([d, h, gap, turns, acc]) => ({ at: at(d, h), gap, turns, accountIds: [].concat(acc).map(n => 'acc-' + n) }));
  const recent = [[9, 8, 1], [3, 18.4, 2], [2, 13.1, 1], [1, 9.05, 4], [1, 14.2, 3], [0, -0.4, 2]]
    .map(([d, h, acc]) => ({ at: at(d, h), accountId: 'acc-' + acc }));
  const baseAt = recent.at(-1).at;
  return {
    context: { ok: true, now, first: at(30, 8), rev: 'a', baseAt, activeAccountId: 'acc-2', accounts, recent, starts, more: true, canUndo: true },
    preview: { ok: true, accountId: 'acc-2', activeAccountId: 'acc-2', from: starts[1].at, to: null, since: starts[1].at, movedTurns: 338,
      moved: [{ fromAccountId: 'acc-3', toAccountId: 'acc-2', turns: 255 }, { fromAccountId: 'acc-4', toAccountId: 'acc-2', turns: 83 }],
      dropped: [{ accountId: 'acc-3', at: at(1, 14.2) }],
      resets: [{ id: 'r5', at: baseAt + 40, window: '5h', late: true }, { id: 'r7', at: baseAt + 40, window: '7d', late: true }],
      readings: [{ id: 'o1', at: baseAt - 5400, accountId: 'acc-3', window: '5h', remainPct: 62 },
        { id: 'o2', at: baseAt - 5400, accountId: 'acc-3', window: '7d', remainPct: 81 }] },
    correct: { ok: true, rev: 'b', activeAccountId: 'acc-2', baseAt: starts[1].at, movedTurns: 338, canUndo: true },
  };
}

export async function openSwitchFix(page, { state = 'form' } = {}) {
  const answers = switchFixAnswers();
  await page.route('**/api/accounts/switch/*', route => {
    const name = new URL(route.request().url()).pathname.split('/').at(-1);
    return route.fulfill({ json: answers[name] || { ok: false, code: 'server' } });
  });
  await page.evaluate(() => window.TM_PROVIDER_TABS.openSwitchFix());
  await page.locator('#tmSwitchFix [data-sf-account="acc-2"]').click();
  if (state === 'empty') return;
  await page.locator('#tmSwitchFix [data-sf-start]').nth(1).click();
  await page.locator('#tmSwitchFix [data-tm-part="sf-dropped"]').waitFor();
  await page.locator('#tmSwitchFix [data-sf-confirm]').check();
  if (state === 'form') await page.locator('#tmSwitchFix .tm-modal-body').evaluate(el => { el.scrollTop = 0; });
  if (state === 'done') {
    await page.locator('#tmSwitchFix [data-sf-apply]').click();
    await page.locator('#tmSwitchFix [data-tm-part="sf-done"]').waitFor();
  }
}
