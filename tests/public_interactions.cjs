const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_CORE_PATH||'playwright-core');
async function run(){
 const origin='http://127.0.0.1:'+(process.argv[2]||'8792'),dir=path.resolve('.local/site-reference');
 const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE,args:['--enable-unsafe-swiftshader']});
 const errors=[],external=[];
 const watch=page=>{page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});page.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)external.push(r.url());});};
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}});watch(page);
  await page.addInitScript(()=>{
    window.layoutShift=0;window.shiftSources=[];window.phaseFrames={opening:[],dark:[],closing:[]};
    new PerformanceObserver(list=>list.getEntries().forEach(e=>{if(!e.hadRecentInput){window.layoutShift+=e.value;window.shiftSources.push({time:e.startTime,value:e.value,state:document.querySelector('#studio-mode')?.dataset.state,sources:e.sources.map(s=>({tag:s.node?.className,text:s.node?.textContent?.slice(0,80),before:s.previousRect.toJSON(),after:s.currentRect.toJSON()}))});}})).observe({type:'layout-shift',buffered:true});
    let last=0;function sample(now){const state=document.querySelector('#studio-mode')?.dataset.state;if(last&&window.phaseFrames[state]?.length<180)window.phaseFrames[state].push(now-last);last=now;requestAnimationFrame(sample);}requestAnimationFrame(sample);
  });
  await page.goto(origin);await page.evaluate(()=>document.fonts.ready);await page.waitForTimeout(1000);
  const hold=page.locator('#ignite-button'),dialog=page.locator('#studio-mode');
  await page.waitForFunction(()=>document.querySelector('.brand-stage').dataset.renderer==='webgl2');
  await page.waitForFunction(()=>Number(document.querySelector('#terrain').dataset.reveal)>=.24);
  await page.screenshot({path:path.join(dir,'shader-mosaic.png')});
  const frameMetrics=await page.evaluate(()=>new Promise(resolve=>{
   const stamps=[];let last=0;
   function sample(now){if(last)stamps.push(now-last);last=now;if(stamps.length<90)requestAnimationFrame(sample);else{stamps.sort((a,b)=>a-b);resolve({medianFrameMs:stamps[45],p95FrameMs:stamps[85],estimatedFps:1000/stamps[45]});}}
   requestAnimationFrame(sample);
  }));
  await hold.focus();await page.keyboard.down('Space');await page.waitForTimeout(450);await page.keyboard.up('Space');
  await page.waitForTimeout(750);assert.equal(await dialog.evaluate(d=>d.open),false);
  assert.equal(await hold.getAttribute('data-state'),'idle');
  assert.ok(Number(await hold.evaluate(b=>b.style.getPropertyValue('--hold')))<.001);
  await page.keyboard.down('Enter');await page.waitForTimeout(450);await hold.blur();await page.keyboard.up('Enter');await page.waitForTimeout(750);
  assert.equal(await dialog.evaluate(d=>d.open),false);
  // Full pointer hold, then inspect a real mid-burn GPU frame.
  const box=await hold.boundingBox();await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();
  await page.waitForTimeout(1650);await page.mouse.up();
  assert.equal(await dialog.evaluate(d=>d.open),true);
  const burnOrigin=await page.locator('.burn-overlay').count();
  assert.equal(burnOrigin,1,'Actual WebGL burn overlay should exist mid-transition');
  const actualOrigin=await page.locator('.burn-overlay').evaluate(c=>{const gl=c.getContext('webgl2');return [...gl.getUniform(gl.getParameter(gl.CURRENT_PROGRAM),gl.getUniformLocation(gl.getParameter(gl.CURRENT_PROGRAM),'origin'))];});
  assert.ok(Math.abs(actualOrigin[0]-(box.x+box.width/2)/1440)<.001);
  assert.ok(Math.abs(actualOrigin[1]-(box.y+box.height/2)/1000)<.001);
  await page.waitForFunction(()=>Number(document.querySelector('.burn-overlay')?.dataset.progress)>=.4);
  await page.screenshot({path:path.join(dir,'burn-mid.png')});
  await page.waitForFunction(()=>document.querySelector('#studio-mode').dataset.state==='dark',{},{timeout:10000});
  assert.equal(await page.locator('.burn-overlay,.burn-particles').count(),0);
  assert.equal(await page.locator('#restore-light').evaluate(b=>b===document.activeElement),true);
  await page.waitForTimeout(800);
  await page.locator('.dark-header .wordmark').focus();
  await page.keyboard.press('Shift+Tab');assert.equal(await page.locator('.dark-contact').evaluate(b=>b===document.activeElement),true);
  await page.keyboard.press('Tab');assert.equal(await page.locator('.dark-header .wordmark').evaluate(b=>b===document.activeElement),true);
  await page.keyboard.press('Tab');assert.equal(await page.locator('#restore-light').evaluate(b=>b===document.activeElement),true);
  await page.screenshot({path:path.join(dir,'studio-dark-1440.png')});
  assert.equal(await page.locator('.dark-contact').getAttribute('href'),'mailto:biswapurin@gmail.com');
  assert.equal(await page.locator('#terrain').getAttribute('data-active'),'false');
  await page.locator('#restore-light').click();await page.waitForFunction(()=>!document.querySelector('#studio-mode').open);
  assert.equal(await page.locator('.burn-overlay,.burn-particles').count(),0);
  assert.equal(await hold.evaluate(b=>b===document.activeElement),true);
  const thermalFrames=await page.evaluate(()=>Object.fromEntries(Object.entries(window.phaseFrames).map(([phase,values])=>{const sorted=values.toSorted((a,b)=>a-b);return[phase,{samples:sorted.length,medianMs:sorted[Math.floor(sorted.length*.5)],p95Ms:sorted[Math.floor(sorted.length*.95)]}];})));
  // Verify actual word geometry remains stable while its reels run.
  await page.locator('.brand-stage').click({position:{x:100,y:100}});
  await page.waitForFunction(()=>{
    const gl=document.querySelector('#terrain').getContext('webgl2'),program=gl.getParameter(gl.CURRENT_PROGRAM);
    return gl.getUniform(program,gl.getUniformLocation(program,'uImpulse'))>.1;
  });
  await page.evaluate(()=>document.querySelector('#process h2').scrollIntoView({behavior:'instant'}));
  await page.waitForFunction(()=>document.querySelector('#terrain').dataset.active==='false');
  await page.waitForTimeout(950);
  const widths=await page.locator('.roll-word').evaluateAll(words=>words.slice(0,30).map(word=>Math.abs(word.getBoundingClientRect().width-word.querySelector('.roll-word-reference').getBoundingClientRect().width)));
  assert.ok(widths.every(d=>d<.1));
  assert.ok(await page.locator('#process h2').getAttribute('aria-label'));
  const cls=await page.evaluate(()=>window.layoutShift);
  fs.writeFileSync(path.join(dir,'layout-shifts.json'),JSON.stringify(await page.evaluate(()=>window.shiftSources),null,2));
  assert.ok(cls<.01,'Unexpected layout shift '+cls);
  await page.emulateMedia({reducedMotion:'reduce'});await page.goto(origin);await page.waitForTimeout(300);
  const before=await page.locator('#terrain').getAttribute('data-frames');await page.waitForTimeout(150);
  assert.equal(await page.locator('#terrain').getAttribute('data-frames'),before);
  assert.equal(await page.locator('.roll-strip').count(),0);
  await hold.focus();await page.keyboard.down('Enter');await page.waitForTimeout(1600);
  await page.keyboard.down('Enter');await page.keyboard.up('Enter');
  assert.equal(await dialog.getAttribute('data-state'),'dark');assert.equal(await page.locator('.burn-overlay').count(),0);
  for(const width of [1440,768,390,320]){await page.setViewportSize({width,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);if(width===390)await page.screenshot({path:path.join(dir,'studio-dark-390.png')});}
  await page.keyboard.press('Escape');assert.equal(await dialog.evaluate(d=>d.open),false);
  for(const size of [{width:7680,height:4320},{width:320,height:12000}]){
    await page.setViewportSize(size);await page.waitForTimeout(100);
    assert.equal(await page.locator('#terrain').evaluate(c=>c.width*c.height<=330000),true);
    assert.ok(await page.locator('#terrain').evaluate(c=>Math.max(c.width,c.height)<=4096));
  }
  await page.setViewportSize({width:1440,height:1000});
  const fallback=await browser.newPage();watch(fallback);
  await fallback.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){return type==='webgl2'?null:original.call(this,type,...args);};});
  await fallback.goto(origin);
  assert.equal(await fallback.locator('.brand-stage').getAttribute('data-renderer'),'static');
  assert.equal(await fallback.locator('.stage-wordmark').isVisible(),true);await fallback.locator('#ignite-button').focus();await fallback.keyboard.down('Enter');await fallback.waitForTimeout(1650);await fallback.keyboard.up('Enter');
  assert.equal(await fallback.locator('#studio-mode').getAttribute('data-state'),'dark');
  assert.equal(await fallback.locator('.burn-overlay,.burn-particles').count(),0);
  await fallback.locator('#restore-light').click();assert.equal(await fallback.locator('#studio-mode').evaluate(d=>d.open),false);
  await fallback.close();
  const lost=await browser.newPage();watch(lost);await lost.goto(origin);await lost.locator('#ignite-button').focus();await lost.keyboard.down('Space');await lost.waitForTimeout(1570);
  await lost.locator('.burn-overlay').evaluate(c=>c.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext());
  await lost.waitForFunction(()=>document.querySelector('#studio-mode').dataset.state==='dark');await lost.keyboard.up('Space');
  assert.equal(await lost.locator('.burn-overlay,.burn-particles').count(),0);await lost.emulateMedia({reducedMotion:'reduce'});await lost.locator('#restore-light').click();await lost.close();
  // Real touch events exercise both early release and the full confirmation path.
  const touch=await browser.newPage({viewport:{width:390,height:844},hasTouch:true,reducedMotion:'reduce'});watch(touch);await touch.goto(origin);
  await touch.locator('#ignite-button').scrollIntoViewIfNeeded();
  const tb=await touch.locator('#ignite-button').boundingBox(),point={x:tb.x+tb.width/2,y:tb.y+tb.height/2};
  const cdp=await touch.context().newCDPSession(touch);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point]});await touch.waitForTimeout(250);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await touch.waitForTimeout(750);
  assert.equal(await touch.locator('#studio-mode').evaluate(d=>d.open),false);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point]});await touch.waitForTimeout(1650);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  assert.equal(await touch.locator('#studio-mode').getAttribute('data-state'),'dark');await touch.locator('#restore-light').click();await touch.close();
  const disposal=await browser.newPage();watch(disposal);await disposal.goto(origin);await disposal.locator('#ignite-button').focus();await disposal.keyboard.down('Space');await disposal.waitForTimeout(250);
  await disposal.evaluate(async()=>{(await import('/interactions.js')).dispose();});
  assert.equal(await disposal.locator('#ignite-button').getAttribute('data-state'),'idle');
  assert.equal(await disposal.locator('#ignite-status').innerText(),'Press and hold');
  assert.equal(await disposal.locator('.burn-overlay,.burn-particles').count(),0);
  await disposal.keyboard.up('Space');await disposal.close();
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  const result={webglHero:true,offscreenPause:true,pointerImpulse:true,holdCancellation:true,keyboardBlurCancellation:true,fullPointerHold:true,burnCanvasObserved:!!burnOrigin,reverseCleanup:true,modalFocus:true,reelsPreserveWordWidths:true,layoutShift:cls,reducedMotion:true,heldEnterRepeatGuard:true,touchHoldAndCancel:true,activeHoldDisposal:true,largeViewportCaps:true,webglContextLoss:true,webgl2Fallback:true,frameMetrics,thermalFrames,errors,external,published:false};
  fs.writeFileSync(path.join(dir,'interaction-check.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
 }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});

