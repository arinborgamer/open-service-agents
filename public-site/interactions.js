import {initFilamentField} from './filament-field.js';
import {initBrandHero} from './brand-hero.js';
import {initEditorialMotion} from './editorial-motion.js';
import {initBurnPortal} from './burn-portal.js';
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const hero=initBrandHero(document.getElementById('terrain'),reduced);
const stopEditorial=initEditorialMotion(reduced);
const stopPortal=initBurnPortal(reduced,active=>hero.setActive(!active));
const stopFilaments=initFilamentField(document.querySelector('.filament-field'),reduced);
let disposed=false;
export const dispose=()=>{if(disposed)return;disposed=true;hero.dispose();stopEditorial();stopPortal();stopFilaments();};
window.addEventListener('pagehide',event=>{if(!event.persisted)dispose();},{once:true});

