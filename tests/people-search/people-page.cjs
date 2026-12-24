// Run with Node, playwright-core and a local Chromium. No network or provider calls.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const os = require('node:os');

async function test() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'people-page-'));
  const file = path.join(dir, 'index.html');
  const template = fs.readFileSync(path.join(__dirname, '../../people-search/templates/people-artifact-empty.html'), 'utf8');
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || '/usr/bin/chromium' });
  try {
    const page = await browser.newPage({ acceptDownloads: true });
    page.setDefaultTimeout(3000);
    await page.route('**/*', route => route.request().url().startsWith('file:') ? route.continue() : route.abort());
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const people = [
      { id: 'a', name: 'Ana Lee', status: 'On hold', fields: { system: 'Project A / Project B' },
        links: [{ label: 'Talk', url: 'https://example.org/talk' }, { label: 'Blog', url: 'https://example.org/blog' }],
        personalizedSubject: 'Review the API?', personalizedBody: 'A single question.' },
      { id: 'b', name: 'Ben Wu', status: 'On hold', fields: { system: 'Project C' },
        links: [{ label: 'Case Study', url: 'https://example.org/case' }],
        evidence: 'Joint work with Ana Lee, compared to Project A.' }
    ];
    const data = { title: 'Reviewers', people,
      sequence: { previewOnly: true, steps: [{ subject: 'Intro', body: 'Question' }] } };
    async function render() {
      const html = template.replace(/(<script id="okou-artifact-data"[^>]*>)[\s\S]*?<\/script>/,
        (_, open) => open + JSON.stringify(data) + '</script>');
      fs.writeFileSync(file, html);
      if (page.url().startsWith('file:')) await page.reload();
      else await page.goto(pathToFileURL(file).href);
    }
    const ids = () => page.locator('[data-row-id]:visible').evaluateAll(rows => rows.map(r => r.dataset.rowId));
    await render();
    assert(!await page.isVisible('#tab-plan'));
    assert(!await page.isVisible('#tab-activity'));
    for (const q of [' ANA  LEE ', 'Project A', 'Project B']) {
      await page.fill('#search-input', q);
      assert.deepEqual(await ids(), ['a']);
    }
    const download = page.waitForEvent('download');
    await page.click('#btn-export-csv');
    const csv = fs.readFileSync(await (await download).path(), 'utf8');
    const header = csv.split('\n')[0];
    assert.match(header, /"Links"/);
    assert.doesNotMatch(header, /"LinkedIn"|"Website"|"Talk"|"Blog"|"Case Study"/);
    assert.match(csv, /Talk: https:\/\/example\.org\/talk \| Blog: https:\/\/example\.org\/blog/);
    assert.match(csv, /Ana Lee/);
    assert.doesNotMatch(csv, /Ben Wu/);
    await page.fill('#search-input', '');
    await page.click('[data-row-id="a"] .person-name');
    assert.match(await page.innerText('#drawer-body'), /Review the API/);
    people[0].previewNeedsReview = true;
    await render();
    for (const selector of ['#drawer-body', '#view-sequence']) {
      if (selector === '#view-sequence') {
        await page.keyboard.press('Escape');
        await page.click('#rail [data-view=sequence]');
      }
      const text = await page.innerText(selector);
      assert.match(text, /Profile updated/);
      assert.doesNotMatch(text, /Review the API/);
    }
    delete data.sequence.previewOnly;
    for (const filter of ['DUE', 'In sequence']) {
      Object.assign(people[1], { status: 'In sequence', stepsSent: [1], nextDueAt: '2024-01-01T00:00:00Z' });
      await render();
      await page.click('[data-slice="' + filter + '"]');
      assert.deepEqual(await ids(), ['b']);
      people[1].status = 'Paused';
      delete people[1].nextDueAt;
      await render();
      assert.deepEqual(await ids(), []);
      assert(await page.isDisabled('#btn-export-csv'));
      await page.click('#clear-filters');
      assert.deepEqual(await ids(), ['a', 'b']);
    }
    data.people = [];
    data.sequence = null;
    await render();
    assert(!await page.isVisible('#tab-plan'));
    assert(!await page.isVisible('#tab-activity'));
    assert(!await page.isVisible('#btn-export-csv'));
    data.people = [{ id: 'c', name: 'Cal', status: 'Paused', stepsSent: [1], doNotContact: true }];
    await render();
    assert.match(await page.innerText('[data-row-id="c"]'), /Do not contact/);
    await page.fill('#search-input', 'do not contact');
    assert.deepEqual(await ids(), ['c']);
    await page.fill('#search-input', '');
    for (const view of ['plan', 'activity']) {
      await page.click('#rail [data-view="' + view + '"]');
      await page.reload();
      assert(await page.isVisible('#view-' + view));
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
}
test().catch(error => { console.error(error); process.exitCode = 1; });
