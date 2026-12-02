// Local public-site verification; no purchases, messages, deployments or owner API requests.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_CORE_PATH||'playwright-core');

async function run(){
  const [port='8790',output='.local/site-reference']=process.argv.slice(2);
  assert.ok(/^\d{1,5}$/.test(port),'Use the loopback preview port.');
  const origin='http://127.0.0.1:'+port;
  const directory=path.resolve(output);fs.mkdirSync(directory,{recursive:true});
  const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE,args:['--enable-unsafe-swiftshader']});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[],external=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
    page.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)external.push(new URL(r.url()).origin);});
    await page.goto(origin+'/');await page.evaluate(()=>document.fonts.ready);
    assert.equal(await page.locator('form,input,iframe').count(),0);
    assert.equal(await page.locator('a[href*="pricing"],.pricing-section').count(),0);
    assert.equal(await page.locator('.hero .primary').getAttribute('href'),'#contact');
    assert.equal(await page.locator('.hero button,.hero .hero-note').count(),0);
    assert.equal(await page.locator('#contact #ignite-button').count(),1);
    assert.equal(await page.locator('.format-card svg,.format-art').count(),0);
    assert.deepEqual(await page.locator('.format-index').allTextContents(),['01','02','03']);
    assert.equal(await page.locator('#contact-link').getAttribute('href'),'mailto:hellosw1te@gmail.com');
    assert.equal(await page.locator('#work,.work-grid,.book-stack,#preview-dialog,a[href="#work"]').count(),0);
    assert.match(await page.locator('#contact-link').innerText(),/Request a discovery call/);
    for(const width of [1440,1024,768,390,320]){
      await page.setViewportSize({width,height:1000});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
      if(width===1440||width===390)await page.screenshot({path:path.join(directory,'site-'+width+'.png'),fullPage:true});
    }
    const summary=page.locator('.faq summary').first();await summary.focus();await page.keyboard.press('Enter');
    assert.equal(await summary.evaluate(s=>s.parentElement.open),true);
    for(const route of ['/about','/contact','/business','/terms','/privacy','/refunds']){
      const response=await page.request.get(origin+route);assert.equal(response.status(),200);
      assert.ok(response.headers()['content-security-policy'].includes("connect-src 'none'"));
      assert.equal(response.headers()['x-content-type-options'],'nosniff');
    }
    for(const route of ['/.env','/studio','/v1/jobs','/business-draft.json','/pricing','/pricing.html','/examples','/sample','/shop/checkout','/p/guide/sample'])assert.equal((await page.request.get(origin+route)).status(),404);
    await page.setViewportSize({width:1440,height:1000});
    await page.locator('#process').scrollIntoViewIfNeeded();
    await page.waitForFunction(()=>document.querySelector('.filament-field').dataset.active==='true');
    const frameTimes=await page.evaluate(()=>new Promise(resolve=>{
      const times=[];
      function sample(now){
        times.push(now);
        if(times.length<61)requestAnimationFrame(sample);
        else resolve(times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b));
      }
      requestAnimationFrame(sample);
    }));
    assert.equal(await page.locator('.filament-field').evaluate(c=>c.getContext('webgl2').getError()),0);
    await page.locator('#process').screenshot({path:path.join(directory,'filament-process.png')});
    await page.emulateMedia({reducedMotion:'reduce'});await page.goto(origin+'/');
    await page.locator('#process').scrollIntoViewIfNeeded();
    await page.waitForFunction(()=>document.querySelector('#process').dataset.filaments==='webgl2');
    assert.equal(await page.locator('.filament-field').getAttribute('data-active'),'false');
    assert.equal(await page.locator('.roll-strip').count(),0);
    assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
    const result={desktopAndMobileWidths:[1440,1024,768,390,320],discoveryInquiry:true,heroSingleCta:true,productFormats:3,filamentMedianMs:frameTimes[30],filamentP95Ms:frameTimes[57],pricingRemoved:true,nativeFaqKeyboard:true,reducedMotion:true,privateRoutesBlocked:true,pageErrors:errors,externalRequests:external,published:false};
    fs.writeFileSync(path.join(directory,'browser-check.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
  }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
