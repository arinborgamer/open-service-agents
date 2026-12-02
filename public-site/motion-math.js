/* Shared, deterministic interaction math. No services, randomness or dependencies. */
export const TOKENS = Object.freeze({holdMs:1500,burnMs:1100,omega:20,expo:'cubic-bezier(0.16,1,0.3,1)'});
export const clamp = (value,low=0,high=1)=>Math.min(high,Math.max(low,value));

// Exact solution of a critically damped unit-mass spring; stable across frame rates.
export function criticalStep(state,target,dt,omega=TOKENS.omega) {
  const time=clamp(dt,0,.064), displacement=state.value-target;
  const c=state.velocity+omega*displacement, decay=Math.exp(-omega*time);
  return {value:target+(displacement+c*time)*decay,velocity:(state.velocity-omega*c*time)*decay};
}
const gradients=[[1,0],[-1,0],[0,1],[0,-1],[.70710678,.70710678],[-.70710678,.70710678],[.70710678,-.70710678],[-.70710678,-.70710678]];
function hash(x,y){let h=Math.imul(x,374761393)^Math.imul(y,668265263);h=Math.imul(h^(h>>>13),1274126177);return (h^(h>>>16))>>>0;}
// Independently implemented 2D simplex triangular lattice, three compact gradient kernels.
export function simplex2(x,y) {
  const f=.3660254037844386,g=.21132486540518713,s=(x+y)*f;
  const i=Math.floor(x+s),j=Math.floor(y+s),t=(i+j)*g;
  const x0=x-i+t,y0=y-j+t,ix=x0>y0?1:0,iy=1-ix;
  const corner=(px,py,hx,hy)=>{const m=.5-px*px-py*py;if(m<=0)return 0;const v=gradients[hash(hx,hy)&7];return m*m*m*m*(v[0]*px+v[1]*py);};
  return clamp(70*(corner(x0,y0,i,j)+corner(x0-ix+g,y0-iy+g,i+ix,j+iy)+corner(x0-1+2*g,y0-1+2*g,i+1,j+1)),-1,1);
}
export function fbm2(x,y,octaves=3) {
  let sum=0,weight=.5,total=0;
  for(let i=0;i<octaves;i++){sum+=simplex2(x,y)*weight;total+=weight;x=x*2+17.1;y=y*2+9.2;weight*=.5;}
  return sum/total;
}
export class HoldState {
  constructor(duration=TOKENS.holdMs){this.duration=duration;this.reset();}
  reset(){this.state='idle';this.started=0;this.progress=0;this.input=null;}
  begin(now,input){if(this.state==='holding'||this.state==='complete')return false;this.state='holding';this.started=now;this.progress=0;this.input=input;return true;}
  tick(now){if(this.state!=='holding')return false;this.progress=clamp((now-this.started)/this.duration);if(this.progress===1){this.state='complete';return true;}return false;}
  cancel(){if(this.state!=='holding')return false;this.state='returning';return true;}
}


// Float-hash gradient math shared with the thermal shader (not the ASCII integer hash).
const fract=value=>value-Math.floor(value);
function thermalGradient(x,y) {
  let a=fract(x*.1031),b=fract(y*.1030),c=fract(x*.0973);
  const d=a*(b+33.33)+b*(c+33.33)+c*(a+33.33);a+=d;b+=d;c+=d;
  const gx=fract((a+b)*c)*2-1+.00001,gy=fract((a+c)*b)*2-1+.00001,length=Math.hypot(gx,gy);
  return [gx/length,gy/length];
}
function thermalSimplex(x,y) {
  const f=.3660254038,g=.2113248654,s=(x+y)*f,i=Math.floor(x+s),j=Math.floor(y+s),t=(i+j)*g;
  const x0=x-i+t,y0=y-j+t,ix=x0>y0?1:0,iy=1-ix;
  const corner=(px,py,hx,hy)=>{const m=Math.max(.5-px*px-py*py,0),grad=thermalGradient(hx,hy);return m*m*m*m*(grad[0]*px+grad[1]*py);};
  return 70*(corner(x0,y0,i,j)+corner(x0-ix+g,y0-iy+g,i+ix,j+iy)+corner(x0-1+2*g,y0-1+2*g,i+1,j+1));
}
export function thermalFbm(x,y) {
  let value=0,a=.5;
  for(let i=0;i<4;i++){value+=a*thermalSimplex(x,y);x=x*2+17.1;y=y*2+9.2;a*=.5;}
  return value/.9375;
}
export function thermalField(u,v,origin,aspect,progress) {
  return Math.hypot((u-origin[0])*aspect,v-origin[1])+thermalFbm(u*4.8+progress*.08,v*4.8+progress*.08)*.075;
}
export function thermalRadius(angle,threshold,origin,aspect,progress) {
  let low=Math.max(0,threshold-.15),high=Math.max(.15,threshold+.15);
  // Bracket the real warped boundary, then bisect; fixed-point iteration can
  // diverge where high-frequency octaves locally reverse the field gradient.
  for(let i=0;i<12;i++){
    const r=(low+high)/2,u=origin[0]+Math.cos(angle)*r/aspect,v=origin[1]+Math.sin(angle)*r;
    if(thermalField(u,v,origin,aspect,progress)<threshold)low=r;else high=r;
  }
  return (low+high)/2;
}

