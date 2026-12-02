/* sW1TE wordmark. A signed-distance mask feeds one WebGL2 fragment pass. */
export const HERO_TUNING = Object.freeze({revealSeconds:1.45,waveSpeed:1.32,halftoneScale:7.4,refraction:.046,maxPixels:330000});
const VERTEX = `#version 300 es
void main(){
  vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));
  gl_Position=vec4(2.*p-1.,0.,1.);
}`;
const FRAGMENT = `#version 300 es
precision highp float;
uniform sampler2D uMask;
uniform vec2 uResolution,uSize,uPointer;
uniform float uTime,uReveal,uWaveSpeed,uHalftoneScale,uRefraction,uImpulse;
out vec4 color;
float hash(vec2 p){
  vec3 q=fract(vec3(p.xyx)*.1031);
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
  vec2 i=floor(p), f=fract(p);
  f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
vec3 atmosphere(vec2 p,float t){
  vec2 q=vec2(p.x*2.9,p.y*2.6);
  float warp=noise(q*.9+vec2(t*.085,-t*.054));
  float cloud=noise(q+vec2(warp*1.6-t*.053,warp*.62+t*.049));
  float small=noise(q*2.1+vec2(t*.074,-t*.068));
  float indigo=smoothstep(.12,.9,cloud*.76+small*.24);
  float warmth=exp(-3.8*dot(p-vec2(.36,.54)+vec2(.23*sin(t*.23),.16*cos(t*.21)),p-vec2(.36,.54)+vec2(.23*sin(t*.23),.16*cos(t*.21))));
  float violet=exp(-3.5*dot(p+vec2(.46,-.19),p+vec2(.46,-.19)));
  return vec3(.022,.027,.040)+vec3(.046,.052,.24)*indigo+vec3(.17,.062,.022)*warmth*cloud+vec3(.053,.024,.09)*violet;
}
vec2 maskCoord(vec2 p){
  float width=min(uSize.x*.96,uSize.y*2.62);
  return p*uSize/vec2(width,width*.375)+.5;
}
float sd(vec2 uv){
  if(any(lessThan(uv,vec2(0)))||any(greaterThan(uv,vec2(1))))return -26.;
  return (texture(uMask,uv).r-.5)*52.;
}
void main(){
  vec2 uv=vec2(gl_FragCoord.x/uResolution.x,1.-gl_FragCoord.y/uResolution.y),p=uv-.5;
  vec2 aspect=vec2(uSize.x/uSize.y,1.),pos=p*aspect;
  float t=uTime, vignette=1.-smoothstep(.08,1.05,length(pos*vec2(.94,1.2)));
  vec3 bg=atmosphere(pos,t)*(.32+.68*vignette);
  float grain=hash(floor(gl_FragCoord.xy))-.5;
  bg+=grain*.014;
  vec2 st=maskCoord(p);
  float distance=sd(st),aa=max(.58,fwidth(distance)*.78);
  float inside=smoothstep(-aa,aa,distance);
  float depth=sd(maskCoord(p-vec2(3.6,5.2)/uSize));
  float shadow=smoothstep(-12.,3.,sd(maskCoord(p-vec2(9.,13.)/uSize)));
  bg*=1.-shadow*.48;
  bg=mix(bg,vec3(.080,.091,.15)+bg*.55,smoothstep(-aa,aa,depth)*.82);
  vec3 rest=bg;
  vec2 cursor=(uPointer-.5)*aspect;
  float cursorGlow=exp(-dot(pos-cursor,pos-cursor)*11.);
  if(distance>-aa*1.5){
    vec2 texel=1./vec2(textureSize(uMask,0));
    vec2 gradient=vec2(sd(st+vec2(texel.x*2.,0.))-sd(st-vec2(texel.x*2.,0.)),sd(st+vec2(0.,texel.y*2.))-sd(st-vec2(0.,texel.y*2.)));
    float bevel=1.-smoothstep(.0,11.5,max(0.,distance));
    vec2 n=-gradient/(length(gradient)+.002)*bevel*.94;
    float nz=sqrt(max(.12,1.-dot(n,n)));
    vec3 N=vec3(n,nz),L=normalize(vec3(-.68+cursor.x*.54,-.77+cursor.y*.44,.85));
    float fresnel=pow(1.-nz,2.8);
    float spec=pow(max(0.,dot(N,normalize(L+vec3(0,0,1)))),19.);
    vec2 refractUV=pos+(n+cursor*.19)*uRefraction*(.5+cursorGlow*.65);
    vec3 refracted=atmosphere(refractUV,t);
    // Slight wavelength split along the normal. Same procedural scene is sampled through the bevel.
    if(bevel>.12){
      refracted.r=atmosphere(refractUV+n*.013,t).r;
      refracted.b=atmosphere(refractUV-n*.017,t).b;
    }
    vec2 dots=(uv*uSize)*mat2(.70710678,-.70710678,.70710678,.70710678)/uHalftoneScale;
    vec2 offset=fract(dots)-.5;
    float wave=.5+.5*sin(pos.x*11.4+pos.y*4.2-t*uWaveSpeed+cursorGlow*2.2);
    float radius=.105+.225*pow(wave,1.4)+cursorGlow*.042;
    float ink=1.-smoothstep(radius-.09,radius+.055,length(offset));
    vec3 copper=mix(vec3(.29,.088,.025),vec3(.98,.59,.32),pow(wave,2.));
    float fringe=1.-smoothstep(.15,3.8,abs(distance));
    vec3 glass=refracted*1.24+vec3(.032,.047,.079)+copper*ink*(.23+.18*wave);
    glass+=vec3(.67,.75,1.)*(.42*fresnel+.115*spec+.38*fringe);
    glass+=vec3(.74,.81,1.)*bevel*max(0.,dot(n,L.xy))*.48;
    rest=mix(bg,glass,inside);
  }
  vec3 outputColor=rest;
  float entry=clamp(uReveal,0.,1.);
  float flash=max((1.-entry)*.9,uImpulse);
  if(entry<1.||flash>.035){
    float gate=clamp(entry*1.3,0.,1.);
    float pitch=entry<.25?22.:entry<.47?13.:entry<.65?8.:entry<.82?4.:2.;
    if(entry>=1.)pitch=4.+7.*flash;
    vec2 cell=floor(uv*uSize/pitch);
    vec2 gridUV=(cell+.5)*pitch/uSize;
    float tileSdf=sd(maskCoord(gridUV-.5)),r=hash(cell+pitch);
    float tile=step(-.5,tileSdf)*step(r,gate);
    if(entry>=1.)tile=step(-.8,tileSdf)*step(.7,r)*cursorGlow*flash;
    float transitionEdge=1.-smoothstep(1.5,8.,abs(tileSdf));
    vec3 tileColor=mix(vec3(.95,.965,1.),vec3(1.,.40,.16),transitionEdge*step(.62,r)*flash);
    vec3 mosaic=mix(bg,tileColor,tile);
    float lock=smoothstep(.72,.86,entry);
    if(entry<1.)outputColor=mix(mosaic,mix(mix(bg,vec3(.975,.982,1.),inside),rest,smoothstep(.86,1.,entry)),lock);
    else outputColor=mix(rest,tileColor,tile*transitionEdge*.8);
  }
  color=vec4(clamp(outputColor,0.,1.),1.);
}`;

const MASK_WIDTH=1024,MASK_HEIGHT=384,MAX_DISTANCE=26;
function distanceField(bytes, inside) {
  const distances=new Float32Array(MASK_WIDTH*MASK_HEIGHT);
  for(let i=0;i<distances.length;i++)distances[i]=((bytes[i*4+3]>=128)===inside)?0:1e4;
  const pass=direction=>{
    for(let y=direction===1?0:MASK_HEIGHT-1;y>=0&&y<MASK_HEIGHT;y+=direction){
      for(let x=direction===1?0:MASK_WIDTH-1;x>=0&&x<MASK_WIDTH;x+=direction){
        const i=y*MASK_WIDTH+x,previous=x-direction,row=y-direction;
        let d=distances[i];
        if(previous>=0&&previous<MASK_WIDTH)d=Math.min(d,distances[i-direction]+1);
        if(row>=0&&row<MASK_HEIGHT){
          const j=row*MASK_WIDTH+x;
          d=Math.min(d,distances[j]+1);
          if(x>0)d=Math.min(d,distances[j-1]+Math.SQRT2);
          if(x+1<MASK_WIDTH)d=Math.min(d,distances[j+1]+Math.SQRT2);
        }
        distances[i]=d;
      }
    }
  };
  pass(1);pass(-1);
  return distances;
}
function wordmarkTexture() {
  const canvas=document.createElement('canvas');
  canvas.width=MASK_WIDTH;canvas.height=MASK_HEIGHT;
  const ctx=canvas.getContext('2d',{willReadFrequently:true});
  if(!ctx)throw new Error('Cannot rasterize the wordmark');
  ctx.font='700 310px Manrope, Arial, sans-serif';
  ctx.letterSpacing='-19px';
  const word='sW1TE',metrics=ctx.measureText(word);
  ctx.translate(MASK_WIDTH/2,MASK_HEIGHT/2);
  ctx.scale(875/metrics.width,1);
  ctx.fillText(word,-metrics.width/2,(metrics.actualBoundingBoxAscent-metrics.actualBoundingBoxDescent)/2);
  const bytes=ctx.getImageData(0,0,MASK_WIDTH,MASK_HEIGHT).data;
  const outside=distanceField(bytes,true),inside=distanceField(bytes,false),sdf=new Uint8Array(inside.length);
  for(let i=0;i<sdf.length;i++){
    const a=bytes[i*4+3]/255;
    const signed=a>0&&a<1?a-.5:inside[i]>0?inside[i]-.5:.5-outside[i];
    sdf[i]=Math.round(255*(.5+Math.max(-MAX_DISTANCE,Math.min(MAX_DISTANCE,signed))/(2*MAX_DISTANCE)));
  }
  return sdf;
}
export function initBrandHero(canvas,reduced,tuning=HERO_TUNING) {
  const stage=canvas.closest('.brand-stage'),controller=new AbortController();
  stage.dataset.renderer='static';
  const opts={signal:controller.signal};
  let gl,program,texture,resizeObserver,intersectionObserver,raf=0,seen=false,enabled=true,disposed=false;
  let elapsed=0,previous=0,lastPointer=0,impulse=0,width=1,height=1,frames=0;
  const target=[.5,.5],pointer=[.5,.5];
  const resources=[];
  const cleanup=()=>{
    stop();
    resizeObserver?.disconnect();intersectionObserver?.disconnect();controller.abort();
    if(gl){for(const [method,resource] of resources)gl[method](resource);gl.getExtension('WEBGL_lose_context')?.loseContext();}
    stage.dataset.renderer='static';
  };
  function dispose(){if(disposed)return;disposed=true;cleanup();}
  function stop(){cancelAnimationFrame(raf);raf=0;previous=0;canvas.dataset.active='false';}
  function resize(){
    const bounds=stage.getBoundingClientRect();
    width=Math.max(1,bounds.width);height=Math.max(1,bounds.height);
    const dpr=Math.min(devicePixelRatio||1,2,Math.sqrt(tuning.maxPixels/(width*height)),4096/Math.max(width,height));
    canvas.width=Math.max(1,Math.floor(width*dpr));canvas.height=Math.max(1,Math.floor(height*dpr));
    gl.viewport(0,0,canvas.width,canvas.height);
    if(seen&&enabled)draw();
  }
  let uniforms;
  function draw(){
    const u=uniforms;
    gl.uniform2f(u.uResolution,canvas.width,canvas.height);gl.uniform2f(u.uSize,width,height);
    gl.uniform2f(u.uPointer,...pointer);gl.uniform1f(u.uTime,elapsed);
    const reveal=reduced.matches?1:Math.min(1,elapsed/tuning.revealSeconds);
    gl.uniform1f(u.uReveal,reveal);
    gl.uniform1f(u.uImpulse,reduced.matches?0:impulse);
    gl.drawArrays(gl.TRIANGLES,0,3);
    canvas.dataset.frames=String(++frames);
    canvas.dataset.reveal=reveal.toFixed(3);
  }
  const canRun=()=>!disposed&&enabled&&seen&&!document.hidden;
  function tick(now){
    raf=0;if(!canRun()||reduced.matches)return;
    const dt=previous?Math.min(.04,(now-previous)/1000):1/60;previous=now;elapsed+=dt;
    const blend=1-Math.exp(-dt*9);
    pointer[0]+=(target[0]-pointer[0])*blend;pointer[1]+=(target[1]-pointer[1])*blend;
    impulse*=Math.exp(-dt*5.6);draw();raf=requestAnimationFrame(tick);
  }
  function resume(){
    if(!canRun())return;
    if(reduced.matches){draw();canvas.dataset.active='false';}
    else if(!raf){canvas.dataset.active='true';raf=requestAnimationFrame(tick);}
  }
  function listen(){
    resizeObserver=new ResizeObserver(resize);resizeObserver.observe(stage);
    intersectionObserver=new IntersectionObserver(([entry])=>{seen=entry.isIntersecting;if(seen)resume();else stop();});intersectionObserver.observe(stage);
    document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();else resume();},opts);
    reduced.addEventListener('change',()=>{stop();resume();},opts);
    stage.addEventListener('pointermove',event=>{
      if(event.pointerType==='touch'||reduced.matches)return;
      const box=stage.getBoundingClientRect(),now=performance.now();
      const x=(event.clientX-box.left)/box.width,y=(event.clientY-box.top)/box.height;
      if(lastPointer&&now-lastPointer<120&&Math.hypot((x-target[0])*width,(y-target[1])*height)/Math.max(8,now-lastPointer)>1.1)impulse=.58;
      target[0]=x;target[1]=y;lastPointer=now;
    },opts);
    stage.addEventListener('pointerleave',()=>{target[0]=target[1]=.5;lastPointer=0;},opts);
    stage.addEventListener('pointerdown',event=>{
      if(!event.isPrimary||event.button!==0||reduced.matches)return;
      const box=stage.getBoundingClientRect();
      target[0]=(event.clientX-box.left)/box.width;target[1]=(event.clientY-box.top)/box.height;impulse=1;
    },opts);
    canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();dispose();},opts);
  }
  async function init(){
    await document.fonts.ready;
    if(disposed)return;
    try{
      gl=canvas.getContext('webgl2',{alpha:false,antialias:false,powerPreference:'low-power'});
      if(!gl)return;
      const compile=(type,source)=>{
        const shader=gl.createShader(type);
        resources.push(['deleteShader',shader]);
        gl.shaderSource(shader,source);gl.compileShader(shader);
        const log=gl.getShaderInfoLog(shader);
        if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)||log?.trim())throw new Error(log||'Shader compile failed');
        return shader;
      };
      program=gl.createProgram();resources.push(['deleteProgram',program]);
      gl.attachShader(program,compile(gl.VERTEX_SHADER,VERTEX));gl.attachShader(program,compile(gl.FRAGMENT_SHADER,FRAGMENT));gl.linkProgram(program);
      const linkLog=gl.getProgramInfoLog(program);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS)||linkLog?.trim())throw new Error(linkLog||'Shader link failed');
      gl.useProgram(program);texture=gl.createTexture();resources.push(['deleteTexture',texture]);
      gl.bindTexture(gl.TEXTURE_2D,texture);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.R8,MASK_WIDTH,MASK_HEIGHT,0,gl.RED,gl.UNSIGNED_BYTE,wordmarkTexture());
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      uniforms=Object.fromEntries(['uMask','uResolution','uSize','uPointer','uTime','uReveal','uWaveSpeed','uHalftoneScale','uRefraction','uImpulse'].map(key=>[key,gl.getUniformLocation(program,key)]));
      gl.uniform1i(uniforms.uMask,0);gl.uniform1f(uniforms.uWaveSpeed,tuning.waveSpeed);gl.uniform1f(uniforms.uHalftoneScale,tuning.halftoneScale);gl.uniform1f(uniforms.uRefraction,tuning.refraction);
      resize();draw();stage.dataset.renderer='webgl2';listen();
    }catch(error){stage.dataset.shaderError=String(error.message);dispose();}
  }
  init();
  return {dispose,setActive(active){enabled=active;if(active)resume();else stop();}};
}

