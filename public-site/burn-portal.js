import {HoldState,criticalStep,clamp,TOKENS,thermalRadius} from './motion-math.js';
import {createAsciiField} from './ascii-field.js';

const VERTEX = `#version 300 es
in vec2 position;
void main(){gl_Position=vec4(position,0.,1.);}`;
const FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 resolution,origin;
uniform float progress,maxRadius;
out vec4 pixel;
vec2 gradient(vec2 p){
  vec3 h=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
  h+=dot(h,h.yzx+33.33);
  return normalize(fract((h.xx+h.yz)*h.zy)*2.-1.+.00001);
}
float simplex(vec2 v){
  const float F=.3660254038,G=.2113248654;
  vec2 i=floor(v+dot(v,vec2(F))),x=v-i+dot(i,vec2(G));
  vec2 o=x.x>x.y?vec2(1.,0.):vec2(0.,1.);
  vec2 y=x-o+G,z=x-1.+2.*G;
  vec3 m=max(.5-vec3(dot(x,x),dot(y,y),dot(z,z)),0.);
  m=m*m;m=m*m;
  return 70.*dot(m,vec3(dot(gradient(i),x),dot(gradient(i+o),y),dot(gradient(i+1.),z)));
}
float fbm(vec2 p){
  float value=0.,a=.5;
  for(int i=0;i<4;i++){value+=a*simplex(p);p=p*2.+vec2(17.1,9.2);a*=.5;}
  return value/.9375;
}
void main(){
  vec2 uv=vec2(gl_FragCoord.x/resolution.x,1.-gl_FragCoord.y/resolution.y);
  vec2 aspect=vec2(resolution.x/resolution.y,1.);
  float field=length((uv-origin)*aspect)+fbm(uv*4.8+progress*.08)*.075;
  float threshold=mix(-.18,maxRadius+.18,progress);
  float d=field-threshold;
  float grain=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);
  vec3 paper=vec3(.97255,.98039,.98824)+(grain-.5)*.018;
  vec3 charred=vec3(.1098,.0784,.0627);
  vec3 cobalt=vec3(.1451,.3882,.9216),cyan=vec3(.0235,.7137,.8314);
  float scorch=1.-smoothstep(.005,.037,d);
  vec3 color=mix(paper,charred,scorch);
  float alpha=1.;
  if(d<0.){
    color=mix(cobalt,cyan,clamp(-d/.05,0.,1.));
    alpha=(1.-smoothstep(.006,.058,-d))*.9;
  }
  float ridge=1.-smoothstep(.002,.007,abs(d));
  color=mix(color,vec3(.97255,.98039,.98824),ridge);
  alpha=max(alpha,ridge);
  pixel=vec4(color,alpha);
}`;

class BurnSurface {
  constructor(dialog,origin,onFailure) {
    this.origin=origin;this.progress=0;this.target=0;this.raf=0;this.disposed=false;this.onFailure=onFailure;
    this.canvas=document.createElement('canvas');this.canvas.className='burn-overlay';this.canvas.setAttribute('aria-hidden','true');
    this.sparks=document.createElement('canvas');this.sparks.className='burn-particles';this.sparks.setAttribute('aria-hidden','true');
    dialog.append(this.canvas,this.sparks);
    this.gl=this.canvas.getContext('webgl2',{alpha:true,premultipliedAlpha:false,antialias:false,powerPreference:'low-power'});
    if(!this.gl){this.dispose();throw new Error('WebGL2 unavailable');}
    const gl=this.gl;
    const compile=(type,source)=>{const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){gl.deleteShader(s);throw new Error('Burn shader unavailable');}return s;};
    try {
      const vs=compile(gl.VERTEX_SHADER,VERTEX);this.vertex=vs;
      const fs=compile(gl.FRAGMENT_SHADER,FRAGMENT);this.fragment=fs;
      this.program=gl.createProgram();gl.attachShader(this.program,vs);gl.attachShader(this.program,fs);gl.linkProgram(this.program);
      if(!gl.getProgramParameter(this.program,gl.LINK_STATUS))throw new Error('Burn program unavailable');
      gl.useProgram(this.program);this.buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,this.buffer);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
      const attr=gl.getAttribLocation(this.program,'position');gl.enableVertexAttribArray(attr);gl.vertexAttribPointer(attr,2,gl.FLOAT,false,0,0);
      this.uniforms=Object.fromEntries(['resolution','origin','progress','maxRadius'].map(key=>[key,gl.getUniformLocation(this.program,key)]));
      this.ctx=this.sparks.getContext('2d');this.particles=[];this.last=performance.now();this.resize();
      this.onResize=()=>{this.resize();this.render();};
      window.addEventListener('resize',this.onResize);
      this.lost=event=>{event.preventDefault();if(!this.disposed){this.dispose();this.onFailure();}};
      this.canvas.addEventListener('webglcontextlost',this.lost);
      this.render();
    } catch(error){this.dispose();throw error;}
  }
  resize() {
    const width=innerWidth,height=innerHeight;
    const dpr=Math.min(devicePixelRatio||1,2,Math.sqrt(650000/(width*height)));
    this.width=width;this.height=height;
    this.canvas.width=Math.round(width*dpr);this.canvas.height=Math.round(height*dpr);
    this.sparks.width=Math.round(width*dpr);this.sparks.height=Math.round(height*dpr);
    this.dpr=dpr;this.gl.viewport(0,0,this.canvas.width,this.canvas.height);
    const aspect=width/height,[x,y]=this.origin;
    this.radius=Math.hypot(Math.max(x,1-x)*aspect,Math.max(y,1-y));
  }
  render() {
    if(this.disposed)return;
    const started=performance.now(),gl=this.gl,u=this.uniforms;
    gl.useProgram(this.program);
    gl.uniform2f(u.resolution,this.canvas.width,this.canvas.height);gl.uniform2f(u.origin,...this.origin);
    gl.uniform1f(u.progress,this.progress);gl.uniform1f(u.maxRadius,this.radius);gl.drawArrays(gl.TRIANGLES,0,3);
    this.canvas.dataset.progress=this.progress.toFixed(3);
    this.canvas.dataset.frameMs=(performance.now()-started).toFixed(3);
  }
  emit(dt) {
    if(!this.ctx)return;
    const ctx=this.ctx,w=this.width,h=this.height,aspect=w/h;
    const threshold=-.18+(this.radius+.36)*this.progress;
    if(threshold>0&&this.progress<.99){
      for(let n=0;n<Math.min(5,Math.ceil(dt*180));n++){
        const angle=Math.random()*Math.PI*2;
        const r=thermalRadius(angle,threshold,this.origin,aspect,this.progress);
        if(this.particles.length<96)this.particles.push({x:(this.origin[0]+Math.cos(angle)*r/aspect)*w,y:(this.origin[1]+Math.sin(angle)*r)*h,vx:Math.cos(angle)*35,vy:Math.sin(angle)*22-35,life:1,size:.8+Math.random()*1.5,ash:Math.random()>.7});
      }
    }
    ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.clearRect(0,0,w,h);
    ctx.globalCompositeOperation='lighter';
    this.particles=this.particles.filter(p=>p.life>0);
    for(const p of this.particles){p.vx*=Math.exp(-dt*2);p.vy=p.vy*Math.exp(-dt*.7)-dt*18;p.x+=p.vx*dt;p.y+=p.vy*dt;p.life-=dt*1.2;ctx.globalAlpha=Math.max(0,p.life)**2;ctx.fillStyle=p.ash?'#94A3B8':'#5BD9FF';ctx.fillRect(p.x,p.y,p.size,p.size);}
    ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';
  }
  to(target,done) {
    cancelAnimationFrame(this.raf);this.target=target;this.done=done;
    const from=this.progress,start=performance.now(),duration=Math.max(180,TOKENS.burnMs*Math.abs(target-from));
    this.last=start;
    const step=now=>{
      if(this.disposed)return;
      const t=clamp((now-start)/duration),ease=t*t*(3-2*t),dt=clamp((now-this.last)/1000,0,.04);
      this.last=now;this.progress=from+(target-from)*ease;this.render();this.emit(dt);
      if(t<1)this.raf=requestAnimationFrame(step);else{this.raf=0;done();}
    };
    this.raf=requestAnimationFrame(step);
  }
  dispose() {
    if(this.disposed)return;
    this.disposed=true;cancelAnimationFrame(this.raf);
    if(this.onResize)window.removeEventListener('resize',this.onResize);
    if(this.lost)this.canvas.removeEventListener('webglcontextlost',this.lost);
    const gl=this.gl;
    if(gl){if(this.buffer)gl.deleteBuffer(this.buffer);if(this.program)gl.deleteProgram(this.program);if(this.vertex)gl.deleteShader(this.vertex);if(this.fragment)gl.deleteShader(this.fragment);gl.getExtension('WEBGL_lose_context')?.loseContext();}
    this.canvas.remove();this.sparks.remove();this.particles=[];
  }
}

export function initBurnPortal(reduced,onModeChange=()=>{}) {
  const button=document.getElementById('ignite-button'),status=document.getElementById('ignite-status');
  const dialog=document.getElementById('studio-mode'),content=dialog.querySelector('.dark-content'),back=document.getElementById('restore-light');
  const model=new HoldState(),field=createAsciiField(dialog.querySelector('canvas'),{dark:true,reduced,visibilityTarget:dialog});
  field.setActive(false);
  let phase='idle',raf=0,fill={value:0,velocity:0},last=0,surface=null,origin=[.5,.5],vibrated=false,pointerId=null,heldKey=null;
  const signal=new AbortController(),options={signal:signal.signal};
  const setStatus=text=>{if(status.textContent!==text)status.textContent=text;};
  const setPhase=value=>{phase=value;button.dataset.state=value;dialog.dataset.state=value;};
  function paint() {
    button.style.setProperty('--hold',String(clamp(fill.value)));
    button.classList.toggle('is-hot',model.state==='holding'&&model.progress>=.8&&!reduced.matches);
  }
  function tick(now) {
    raf=0;const dt=last?Math.min(.04,(now-last)/1000):1/60;last=now;
    if(model.state==='holding'){
      const complete=model.tick(now);fill={value:model.progress,velocity:0};
      setStatus(model.progress<.35?'Keep holding...':model.progress<.75?'Getting warm...':'Almost there...');
      if(model.progress>=.8&&!vibrated){vibrated=true;if(model.input==='touch'&&!reduced.matches)navigator.vibrate?.(8);}
      paint();if(complete){releaseCapture();open();return;}
    }else if(model.state==='returning'){
      fill=criticalStep(fill,0,dt);
      if(Math.abs(fill.value)<.001&&Math.abs(fill.velocity)<.01){fill={value:0,velocity:0};model.reset();setPhase('idle');setStatus('Press and hold');paint();return;}
      paint();
    }else return;
    raf=requestAnimationFrame(tick);
  }
  function begin(input) {
    if(phase!=='idle'&&phase!=='returning')return;
    if(!model.begin(performance.now(),input))return;
    setPhase('holding');vibrated=false;last=0;setStatus('Keep holding...');
    cancelAnimationFrame(raf);raf=requestAnimationFrame(tick);
  }
  function releaseCapture(){
    if(pointerId!==null&&button.hasPointerCapture(pointerId))button.releasePointerCapture(pointerId);
    pointerId=null;
  }
  function cancel() {
    if(!model.cancel())return;
    releaseCapture();setPhase('returning');setStatus('Press and hold');
    button.classList.remove('is-hot');
    cancelAnimationFrame(raf);last=0;raf=requestAnimationFrame(tick);
  }
  function release() {
    // A delayed animation frame must not turn a completed 1500ms hold into
    // an early release. Blur/pointercancel still abort through cancel().
    if(model.state==='holding'&&model.tick(performance.now())){
      cancelAnimationFrame(raf);raf=0;fill={value:1,velocity:0};paint();releaseCapture();open();
    }else cancel();
  }
  function finishDark() {
    surface?.dispose();surface=null;
    if(!dialog.open)return;
    setPhase('dark');dialog.removeAttribute('aria-busy');content.inert=false;
    field.setActive(true);back.focus({preventScroll:true});
  }
  function finishLight() {
    surface?.dispose();surface=null;field.setActive(false);
    dialog.close();document.documentElement.classList.remove('portal-open');onModeChange(false);
    content.inert=false;dialog.removeAttribute('aria-busy');
    model.reset();fill={value:0,velocity:0};setPhase('idle');setStatus('Press and hold');paint();
    button.focus({preventScroll:true});
  }
  function makeSurface(initial) {
    try{surface=new BurnSurface(dialog,origin,()=>phase==='closing'?finishLight():finishDark());surface.progress=initial;surface.render();return true;}
    catch{surface=null;return false;}
  }
  function open() {
    setPhase('opening');button.classList.remove('is-hot');
    onModeChange(true);
    const box=button.getBoundingClientRect();origin=[clamp((box.left+box.width/2)/innerWidth),clamp((box.top+box.height/2)/innerHeight)];
    const contact=document.getElementById('contact-link'),darkContact=dialog.querySelector('.dark-contact');
    if(contact.hidden||!contact.hasAttribute('href'))darkContact.hidden=true;
    else{darkContact.href=contact.href;darkContact.hidden=false;}
    content.inert=true;dialog.setAttribute('aria-busy','true');
    const animated=!reduced.matches&&makeSurface(0);
    dialog.showModal();dialog.focus({preventScroll:true});document.documentElement.classList.add('portal-open');
    field.setActive(false);field.renderStatic();
    if(animated)surface.to(1,finishDark);else finishDark();
  }
  function close() {
    if(phase==='closing'||!dialog.open)return;
    setPhase('closing');field.setActive(false);content.inert=true;dialog.setAttribute('aria-busy','true');dialog.focus({preventScroll:true});
    if(reduced.matches){finishLight();return;}
    if(!surface&&!makeSurface(1)){finishLight();return;}
    surface.to(0,finishLight);
  }
  button.addEventListener('pointerdown',event=>{
    if(!event.isPrimary||event.button!==0)return;
    event.preventDefault();button.focus({preventScroll:true});begin(event.pointerType);
    if(model.state==='holding'){pointerId=event.pointerId;button.setPointerCapture(pointerId);}
  },options);
  button.addEventListener('pointermove',event=>{
    if(pointerId!==event.pointerId||model.state!=='holding')return;
    const b=button.getBoundingClientRect();
    if(event.clientX<b.left-12||event.clientX>b.right+12||event.clientY<b.top-12||event.clientY>b.bottom+12)cancel();
  },options);
  button.addEventListener('pointerup',release,options);button.addEventListener('pointercancel',cancel,options);
  button.addEventListener('lostpointercapture',cancel,options);
  button.addEventListener('keydown',event=>{
    if(![' ','Enter'].includes(event.key))return;
    event.preventDefault();if(!event.repeat&&model.state!=='holding'){heldKey=event.key;begin(event.key);}
  },options);
  button.addEventListener('keyup',event=>{if(event.key===model.input){event.preventDefault();release();}},options);
  button.addEventListener('blur',cancel,options);
  button.addEventListener('click',event=>event.preventDefault(),options);
  // Enter can still be physically held when focus reaches the return button.
  // Consume its carried-over repeat/default activation until that same key is released.
  document.addEventListener('keydown',event=>{
    if(event.key===heldKey&&event.repeat){event.preventDefault();event.stopImmediatePropagation();}
  },{...options,capture:true});
  document.addEventListener('keyup',event=>{
    if(event.key!==heldKey)return;
    heldKey=null;
    if(phase==='opening'||phase==='dark'||phase==='closing'){event.preventDefault();event.stopImmediatePropagation();}
  },{...options,capture:true});
  window.addEventListener('blur',cancel,options);
  window.addEventListener('pagehide',()=>{cancel();if(dialog.open)finishLight();},options);
  document.addEventListener('visibilitychange',()=>{if(document.hidden){cancel();if(phase==='opening')finishDark();else if(phase==='closing')finishLight();}},options);
  back.addEventListener('click',close,options);
  dialog.addEventListener('cancel',event=>{event.preventDefault();close();},options);
  dialog.addEventListener('keydown',event=>{
    // Keep a one-control modal inside the browser page rather than tabbing into chrome.
    if(event.key!=='Tab')return;
    const controls=[...content.querySelectorAll('button,a[href]')].filter(e=>!e.hidden&&e.getClientRects().length&&!content.inert);
    if(!controls.length){event.preventDefault();return;}
    const first=controls[0],last=controls.at(-1);
    if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
    else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
  },options);
  const motionChanged=()=>{if(reduced.matches){if(phase==='opening')finishDark();else if(phase==='closing')finishLight();}};
  reduced.addEventListener('change',motionChanged);
  setPhase('idle');
  return ()=>{
    signal.abort();cancelAnimationFrame(raf);surface?.dispose();surface=null;field.dispose();
    reduced.removeEventListener('change',motionChanged);releaseCapture();
    if(dialog.open)dialog.close();
    document.documentElement.classList.remove('portal-open');onModeChange(false);content.inert=false;dialog.removeAttribute('aria-busy');
    model.reset();heldKey=null;fill={value:0,velocity:0};setPhase('idle');setStatus('Press and hold');paint();
  };
}

