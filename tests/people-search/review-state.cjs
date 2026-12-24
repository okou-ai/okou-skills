// Offline check with playwright-core and a local Chromium.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

async function test() {
  const template = fs.readFileSync(path.join(__dirname, '../../people-search/templates/people-artifact-empty.html'), 'utf8');
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || '/usr/bin/chromium' });
  try {
    const page = await browser.newPage({ timezoneId: 'America/Los_Angeles' });
    await page.route('**/*', route => route.abort());
    page.setDefaultTimeout(3000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const row = { id: 'a', name: 'Ana Lee', email: 'a@example.org', emailStatus: 'verified', status: 'Ready' };
    const data = { title: 'Speakers', people: [row], sequence: { timeZone: 'Asia/Shanghai',
      steps: [{ subject: 'Hi', body: 'Talk?' }, { subject: 'Re: Hi', body: 'Outline?' }] } };
    const render = async () => {
      await page.goto('about:blank');
      await page.setContent(template.replace(/(<script id="okou-artifact-data"[^>]*>)[\s\S]*?<\/script>/,
        (_, open) => open + JSON.stringify(data) + '</script>'));
      await page.click('#tabs [data-people-mode="outreach"]');
    };
    await render();
    assert.doesNotMatch(await page.innerText('body'), /Draft ready|Awaiting your review/i);
    Object.assign(row, { status: 'In sequence', stepsSent: [1], nextDueAt: '2025-03-01T10:00:00Z' });
    data.people.push({ id: 'b', name: 'Bo Li', stepsSent: [1], status: 'OOO' },
      { id: 'c', name: 'Cal Wu', stepsSent: [1], status: 'Bounced' });
    await render();
    const table = await page.innerText('#table-body');
    for (const label of ['Out of office', 'Following up', 'Delivery failed']) assert(table.includes(label));
    assert.doesNotMatch(table, /OOO|Awaiting your review/);
    await page.fill('#search-input', 'out of office');
    assert.equal(await page.locator('[data-row-id]').count(), 1);
    assert.match(await page.innerText('#table-body'), /Bo Li/);
    delete row.nextDueAt;
    Object.assign(row, { pendingDraftStep: 2, lastCheckedAt: '2025-03-01T11:00:00Z' });
    await render();
    await page.click('[data-row-id="a"] .person-name');
    assert.match(await page.innerText('#drawer-body'), /Awaiting your review/);
    assert.match(await page.innerText('#drawer-body'), /Mailbox checked/i);
    row.status = 'Replied';
    await render();
    await page.click('[data-row-id="a"] .person-name');
    assert.doesNotMatch(await page.innerText('#drawer-body'), /Awaiting your review/);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
test().catch(error => { console.error(error); process.exitCode = 1; });
