// Isolated UI regression: run against scripts/upgrade_preview.py, never the owner store.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PLAYWRIGHT_CORE_PATH || 'playwright-core');

async function run() {
  const [fixtureFile, port] = process.argv.slice(2);
  assert.ok(/^\d{1,5}$/.test(port), 'Supply the isolated preview port.');
  const origin = 'http://127.0.0.1:' + port;
  const fixture = JSON.parse(fs.readFileSync(fixtureFile, 'utf8'))[1];
  const browser = await chromium.launch({executablePath: process.env.BROWSER_EXECUTABLE});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(origin + '/studio');
    assert.equal(await page.locator('body').getAttribute('data-workspace-mode'), 'preview');
    await page.getByRole('button', {name:'Open fictional preview', exact:true}).click();
    await page.locator('#workspace').waitFor({state:'visible'});
    const style = page.locator('#brief-form [name=design_layout]');
    assert.equal(await style.inputValue(), 'creator');
    await style.evaluate(select => select.dispatchEvent(new Event('change', {bubbles:true})));
    await page.waitForFunction(() => document.querySelector('#brief-form .design-preview small')?.textContent.includes('Creator guide'));

    const ownerPath = '**/v1/creator-projects/' + fixture.project_id;
    await page.route(ownerPath, async route => {
      const response = await route.fetch();
      const body = await response.json();
      delete body.design; // Simulate a persisted project created before design existed.
      await route.fulfill({response, json:body});
    });
    await page.evaluate(id => openCreator(id), fixture.project_id);
    assert.equal(await page.locator('#creator-project-form [name=design_layout]').inputValue(), 'editorial');
    await page.unroute(ownerPath);
    await page.evaluate(() => openCreator(null));
    assert.equal(await page.locator('#creator-project-form [name=design_layout]').inputValue(), 'creator');

    await page.route('**/creator-api/workspace', async route => {
      const response = await route.fetch();
      const body = await response.json();
      delete body.design;
      await route.fulfill({response, json:body});
    });
    await page.goto(origin + '/creator');
    await page.locator('#portal-key').fill(fixture.token);
    await page.getByRole('button', {name:'Open my workspace'}).click();
    await page.locator('#portal-workspace').waitFor({state:'visible'});
    assert.equal(await page.locator('#creator-brief-form [name=layout]').inputValue(), 'editorial');
    assert.equal(await page.locator('#creator-brief-form [name=layout] option[value=creator]').count(), 1);
    assert.deepEqual(errors, []);
    console.log('PASS: new creator defaults, owner caption, legacy owner/portal fallback, no page errors.');
  } finally {
    await browser.close();
  }
}

run().catch(error => {console.error(error); process.exitCode=1;});
