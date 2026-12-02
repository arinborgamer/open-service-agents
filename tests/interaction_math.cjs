const assert=require('node:assert/strict');
(async()=>{
 const {HoldState,criticalStep,simplex2,fbm2,thermalField,thermalRadius}=await import('../public-site/motion-math.js');
 const hold=new HoldState();
 assert.equal(hold.begin(100,'pointer'),true);
 assert.equal(hold.begin(200,'repeat'),false);
 assert.equal(hold.tick(1599),false);assert.ok(hold.progress<1);
 assert.equal(hold.cancel(),true);assert.equal(hold.tick(9999),false);
 assert.equal(hold.begin(2000,'Enter'),true);
 assert.equal(hold.tick(3499),false);assert.equal(hold.tick(3500),true);
 assert.equal(hold.tick(3501),false);assert.equal(hold.cancel(),false);
 hold.reset();assert.equal(hold.state,'idle');
 let spring={value:1,velocity:0};
 for(let i=0;i<120;i++)spring=criticalStep(spring,0,1/60);
 assert.ok(Math.abs(spring.value)<.0001);
 let a={value:0,velocity:0},b={value:0,velocity:0};
 for(let i=0;i<60;i++)a=criticalStep(a,1,1/60);
 for(let i=0;i<120;i++)b=criticalStep(b,1,1/120);
 assert.ok(Math.abs(a.value-b.value)<1e-10);
 for(let i=-15;i<15;i++){assert.equal(simplex2(i/7,i/9),simplex2(i/7,i/9));assert.ok(Math.abs(fbm2(i/7,i/9,4))<=1);}
 for(const aspect of [.4,1,1.6])for(let i=0;i<32;i++){
  const angle=i*Math.PI/16,origin=[.2,.7],progress=.4,threshold=.6;
  const r=thermalRadius(angle,threshold,origin,aspect,progress);
  assert.ok(Math.abs(thermalField(origin[0]+Math.cos(angle)*r/aspect,origin[1]+Math.sin(angle)*r,origin,aspect,progress)-threshold)<.001);
 }
 console.log('Hold timing/cancel/repeat; frame-independent spring; deterministic bounded noise: passed');
})().catch(e=>{console.error(e);process.exitCode=1;});

