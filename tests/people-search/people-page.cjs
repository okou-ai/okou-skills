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

    // Show human-readable facts in the shortlist but keep the CSV values intact.
    await page.goto('about:blank');
    const evidence = 'The published work matches the brief. '.repeat(18) + 'End of the full evidence.';
    Object.assign(data, {
      title: 'Creator shortlist',
      tableColumns: [{ key: 'tier', label: 'Priority' }, { key: 'platform', label: 'Platform' }, { key: 'scale', label: 'Audience' }],
      people: [
        { id: 'a', name: 'Ana Lee', email: 'ana@example.org', emailStatus: 'verified', status: 'Ready', match: 92, evidence,
          fields: { tier: 'P0', platform: 'YouTube', scale: 125000, breakout: false, views: 0 },
          links: ['a', 'b'].map(id => ({ label: 'Featured video', url: 'https://www.youtube.com/watch?v=' + id })) },
        { id: 'b', name: 'Bo', status: 'On hold', fields: { breakout: true } }
      ]
    });
    await page.setViewportSize({ width: 1024, height: 800 });
    await render();
    assert(await page.locator('#people-table-wrap').evaluate(el => el.scrollWidth <= el.clientWidth));
    const row = page.locator('[data-row-id="a"]');
    assert.match(await row.innerText(), /125,000.*Verified.*Ready/s);
    assert.equal(await row.locator('.pill').count(), 0);
    assert.match(await page.innerText('[data-row-id="b"]'), /Missing/);
    await row.press('Enter');
    assert(await page.getByRole('dialog', { name: 'Contact details' }).isVisible());
    const drawer = page.locator('#drawer-body');
    const text = await drawer.innerText();
    assert(text.indexOf('Why selected') >= 0 && text.indexOf('Why selected') < text.indexOf('Contact'));
    assert.match(text, /Breakout\s+No/);
    assert.match(text, /Views\s+0/);
    assert.match(text, /Featured video 1.*Featured video 2/s);
    await page.getByRole('button', { name: 'Show more' }).click();
    assert.equal(await page.innerText('#evidence-copy'), evidence);
    assert(await page.getByRole('button', { name: 'Show less' }).isVisible());
    await page.keyboard.press('Escape');
    await page.setViewportSize({ width: 390, height: 844 });
    const top = () => page.locator('#people-table-wrap').evaluate(el => el.getBoundingClientRect().top);
    const start = await top();
    await page.selectOption('#email-filter', 'verified');
    assert.equal(await top(), start);
    assert.deepEqual(await ids(), ['a']);
    const exported = page.waitForEvent('download');
    await page.click('#btn-export-csv');
    const shortlistCsv = fs.readFileSync(await (await exported).path(), 'utf8');
    assert(shortlistCsv.includes(evidence));
    assert.match(shortlistCsv, /"Ready".*"verified".*"125000","false","0"/);
    assert(!shortlistCsv.includes('"Bo"'));
    await page.click('#clear-filters');
    await page.selectOption('#status-filter', 'On hold');
    assert.deepEqual(await ids(), ['b']);
    await page.goto('about:blank');
    data.sequence = { steps: [{ subject: 'Intro', body: 'Question' }, { subject: 'Follow up', body: 'Any thoughts?' }] };
    await render();
    await page.click('[data-people-mode="outreach"]');
    await row.press('Enter');
    const timeline = await drawer.innerText();
    assert(timeline.indexOf('Sequence timeline') >= 0 && timeline.indexOf('Sequence timeline') < timeline.indexOf('Why selected'));
    assert.match(timeline, /Step 2\s+Not sent/);
    assert.doesNotMatch(timeline, /Step 1 · Step 1/);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
}
test().catch(error => { console.error(error); process.exitCode = 1; });
