// Run against a freshly seeded scripts/upgrade_preview.py instance.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_CORE_PATH || 'playwright-core');

async function run() {
  const [fixtureFile, port] = process.argv.slice(2);
  const base = new URL('http://127.0.0.1');
  base.port = port;
  const fixtures = JSON.parse(fs.readFileSync(fixtureFile, 'utf8'));
  const [approved, other] = fixtures;
  const browser = await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(base.origin + '/studio');
    assert.equal(await page.locator('body').getAttribute('data-workspace-mode'), 'preview');
    await page.getByRole('button',{name:'Open fictional preview',exact:true}).click();
    await page.locator('#workspace').waitFor({state:'visible'});
    const openJob = id => page.evaluate(async jobId => { await showJob(jobId); view('studio'); }, id);
    const pricing = page.getByRole('button', {name:'Approve product & price',exact:true});
    await openJob(approved.job_id);
    assert.equal(await pricing.count(), 0);
    const headers = {Authorization:'Bearer ' + approved.token};
    const snapshot = await (await page.request.get(base.origin+'/creator-api/workspace',{headers})).json();
    const review = await page.request.post(base.origin+'/creator-api/approve',{
      headers, data:{version:snapshot.version,job_id:snapshot.draft.id,digest:snapshot.draft.digest,note:'QA review'}
    });
    assert.ok(review.ok(), await review.text());
    await openJob(approved.job_id);
    assert.equal(await pricing.count(), 1);
    assert.equal(await page.getByRole('button',{name:'Edit this draft',exact:true}).count(), 0);

    const splitPath = '**/v1/revenue-split/'+approved.job_id;
    let receiveSplit;
    const splitRequest = new Promise(resolve => { receiveSplit = resolve; });
    await page.route(splitPath, route => { receiveSplit(route); });
    // Completion is observed in page context after the pending handler returns.
    const pending = page.evaluate(id => approveProduct(id), approved.job_id);
    const held = await splitRequest;
    await openJob(other.job_id);
    await held.continue();
    await pending;
    assert.equal(await page.locator('#editor-dialog[open]').count(),0);
    await page.unroute(splitPath);

    const jobPath = '**/v1/jobs/'+approved.job_id;
    let receive;
    const received = new Promise(resolve => { receive=resolve; });
    await page.route(jobPath, route => { receive(route); });
    const older = page.evaluate(id => showJob(id), approved.job_id);
    const slow = await received;
    await openJob(other.job_id);
    const visibleTitle = await page.locator('#job-detail h2').innerText();
    await slow.continue();
    await older;
    assert.equal(await page.locator('#job-detail h2').innerText(), visibleTitle);
    assert.equal(await page.evaluate(() => selectedJob.id), other.job_id);
    await page.unroute(jobPath);

    await openJob(approved.job_id);
    const title = await page.locator('#job-detail h2').innerText();
    await pricing.click();
    const dialog = page.locator('#editor-dialog');
    await dialog.waitFor({state:'visible'});
    assert.ok((await dialog.locator('h2').innerText()).includes(title));
    await dialog.locator('[name=id]').fill('approved-pricing-check');
    await dialog.locator('[type=checkbox]').check();
    const creation = page.waitForResponse(response => response.url().endsWith('/v1/products') && response.request().method()==='POST');
    await dialog.getByRole('button',{name:'Approve product',exact:true}).click();
    assert.ok((await creation).ok());
    await page.locator('#view-store').waitFor({state:'visible'});
    await openJob(approved.job_id);
    assert.equal(await pricing.count(),0);
    const product = await page.evaluate(async () => (await api('/v1/products')).find(p => p.id==='approved-pricing-check'));
    assert.equal(product.job_id, approved.job_id);
    assert.equal(product.partner_bps, 6000);
    assert.deepEqual(errors,[]);
    console.log('Passed creator review, edition lock, pricing, delayed approval, overlapping draft selection and recorded 60% creator share.');
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode=1; });
