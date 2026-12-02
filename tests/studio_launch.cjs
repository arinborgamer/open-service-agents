// Run against scripts/upgrade_preview.py with a fresh isolated state.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_CORE_PATH || 'playwright-core');

async function run() {
  const [port, output] = process.argv.slice(2);
  const origin = 'http://127.0.0.1:' + Number(port);
  const browser = await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE});
  try {
    const page = await browser.newPage({viewport:{width:1365,height:1000}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(origin + '/studio');
    assert.equal((await page.request.get(origin + '/v1/operations')).status(), 401);
    await page.getByRole('button', {name:'Open fictional preview',exact:true}).click();
    const card = page.locator('#home-connections');
    await card.waitFor({state:'visible'});
    assert.match(await card.innerText(), /Payments: test \/ off/);
    assert.match(await card.innerText(), /Email: paused/);
    assert.equal(await page.locator('#focus-next h2').count(), 1);
    await page.screenshot({path:path.join(output,'private-home-desktop.png'),fullPage:true});
    await card.getByRole('button', {name:'Check connections',exact:true}).click();
    await page.locator('#view-setup').waitFor({state:'visible'});
    await page.evaluate(() => view('studio'));
    await page.evaluate(() => {
      document.querySelector('#brief-form').dispatchEvent(new CustomEvent('studio:show-step',{detail:{index:2}}));
      const details=document.querySelector('#brief-form [name=provider]').closest('details');
      if(details)details.open=true;
    });
    const model = page.locator('#brief-form [name=provider]');
    await model.selectOption('gemini');
    assert.equal(await model.inputValue(),'gemini');
    const fixtures=JSON.parse(fs.readFileSync(path.join(output,'fixture-access.json'),'utf8'));
    await page.route('**/v1/artwork',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({
      configured:true,primary_provider:'cloudflare',tasks:[],cloudflare_budget:{attempts_today:3,daily_attempt_limit:100,paused:false},
      providers:[{id:'gemini',name:'Gemini image',configured:true},{id:'cloudflare',name:'Cloudflare FLUX',configured:true}]
    })}));
    await page.evaluate(async id=>{await showJob(id);view('studio');},fixtures[0].job_id);
    const artwork=page.locator('#job-detail .artwork-options');
    await artwork.locator('summary').click();
    assert.match(await artwork.innerText(),/Image requests today: 3\/100/);
    assert.equal(await artwork.locator('[name=provider]').inputValue(),'cloudflare');
    await page.unroute('**/v1/artwork');
    await page.setViewportSize({width:390,height:844});
    await page.evaluate(() => view('home'));
    await card.waitFor({state:'visible'});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),true);
    await page.screenshot({path:path.join(output,'private-home-mobile.png'),fullPage:true});
    assert.deepEqual(errors, []);
    console.log('PASS: private operations authentication, honest payment/mail switches, navigation, mobile layout, no page errors.');
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode=1; });
