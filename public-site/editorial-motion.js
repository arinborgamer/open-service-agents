import {criticalStep} from './motion-math.js';

const EXPO_OUT = 'cubic-bezier(.16,1,.3,1)';
const SYMBOLS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ·+/#';

// Width comes from the original full word, including its native kerning. The
// decorative character windows are positioned over it and never affect flow.
function buildWord(text, index) {
  const word = document.createElement('span');
  word.className = 'roll-word';
  const reference = document.createElement('span');
  reference.className = 'roll-word-reference';
  reference.textContent = text;
  const visual = document.createElement('span');
  visual.className = 'roll-word-visual';
  const characters = Array.from(text);
  let offset = 0;
  const slots = characters.map((character, i) => {
    const slot = document.createElement('span');
    slot.className = 'roll-slot';
    const glyph = document.createElement('span');
    glyph.className = 'roll-glyph-reference';
    glyph.textContent = character;
    const strip = document.createElement('span');
    strip.className = 'roll-strip';
    const sequence = Array.from({length:6}, (_, step) => SYMBOLS[(character.codePointAt(0) + i * 7 + step * 11 + index) % SYMBOLS.length]);
    sequence.push(character);
    sequence.forEach(symbol => {
      const row = document.createElement('span');
      row.textContent = symbol;
      strip.append(row);
    });
    slot.append(glyph, strip);
    visual.append(slot);
    const record = {slot, strip, start:offset, end:offset + character.length};
    offset += character.length;
    return record;
  });
  word.append(reference, visual);
  return {word, reference, slots};
}

function measureWord({word, reference, slots}) {
  if (!reference.firstChild || !word.getClientRects().length) return;
  const box = reference.getBoundingClientRect();
  const range = document.createRange();
  slots.forEach(({slot, start, end}) => {
    range.setStart(reference.firstChild, start);
    range.setEnd(reference.firstChild, end);
    const glyph = range.getBoundingClientRect();
    slot.style.left = (glyph.left - box.left) + 'px';
    slot.style.width = glyph.width + 'px';
  });
}

function plainLabel(element) {
  const copy = element.cloneNode(true);
  copy.querySelectorAll('[aria-hidden="true"]').forEach(node => node.remove());
  copy.querySelectorAll('br').forEach(node => node.replaceWith(' '));
  return copy.textContent.replace(/\s+/g, ' ').trim();
}

function initReels(reduced) {
  const headings = [...document.querySelectorAll('h2,.intro-label,.section-label')]
    .filter(element => !element.closest('dialog') && !element.closest('[aria-hidden="true"]'));
  const entries = [];
  let disposed = false, fastUntil = 0, scrollFrame = 0, lastY = scrollY, lastTime = performance.now();

  headings.forEach(element => {
    const original = [...element.childNodes].map(node => node.cloneNode(true));
    const originalLabel = element.getAttribute('aria-label');
    const entry = {element, original, originalLabel, words:[], animations:[], played:false};
    const label = plainLabel(element);
    const isHeading = /^H[1-6]$/.test(element.tagName);
    if (isHeading) element.setAttribute('aria-label', label);
    if (!reduced.matches) {
      const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT, {
        acceptNode:node => node.textContent.trim() && !node.parentElement.closest('[aria-hidden="true"]') ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT
      });
      const nodes = [];
      while (walker.nextNode()) nodes.push(walker.currentNode);
      nodes.forEach(node => {
        // Keep one text-node-sized flex item (the intro label also has an icon).
        const phrase = document.createElement('span');
        phrase.className = 'roll-phrase';
        phrase.setAttribute('aria-hidden','true');
        node.textContent.split(/(\s+)/).forEach(text => {
          if (!text) return;
          if (/^\s+$/.test(text)) { phrase.append(document.createTextNode(text)); return; }
          const record = buildWord(text, entry.words.length);
          record.word.setAttribute('aria-hidden', 'true');
          entry.words.push(record);
          phrase.append(record.word);
        });
        node.replaceWith(phrase);
      });
      if (!isHeading) {
        // Paragraphs do not consistently expose aria-label as an accessible
        // name. Keep one real text alternative; the reel visuals stay hidden.
        const accessible = document.createElement('span');
        accessible.className = 'roll-sr-only';
        accessible.textContent = label;
        element.append(accessible);
      }
    }
    element.dataset.rollState = reduced.matches ? 'static' : 'ready';
    entries.push(entry);
  });

  const finish = entry => {
    entry.animations.forEach(animation => animation.cancel());
    entry.animations = [];
    entry.words.forEach(word => word.slots.forEach(({strip}) => { strip.style.willChange = ''; }));
    entry.element.dataset.rollState = 'settled';
  };
  const play = entry => {
    if (entry.played || disposed) return;
    entry.played = true;
    if (reduced.matches || document.hidden || performance.now() < fastUntil) { finish(entry); return; }
    entry.words.forEach(measureWord);
    const slots = entry.words.flatMap(word => word.slots);
    entry.element.dataset.rollState = 'rolling';
    slots.forEach(({strip}, index) => {
      strip.style.willChange = 'transform';
      const animation = strip.animate([
        {transform:'translate3d(0,0,0)'},
        {transform:'translate3d(0,-6em,0)'}
      ], {duration:650, delay:slots.length > 1 ? index / (slots.length - 1) * 120 : 0, easing:EXPO_OUT});
      entry.animations.push(animation);
    });
    Promise.all(entry.animations.map(animation => animation.finished.catch(() => undefined))).then(() => {
      if (!disposed) finish(entry);
    });
  };
  const observer = new IntersectionObserver(records => records.forEach(record => {
    if (!record.isIntersecting) return;
    const entry = entries.find(item => item.element === record.target);
    if (entry) play(entry);
    observer.unobserve(record.target);
  }), {threshold:.18});
  entries.forEach(entry => observer.observe(entry.element));
  const measure = () => entries.forEach(entry => entry.words.forEach(measureWord));
  const resize = new ResizeObserver(measure);
  entries.forEach(entry => resize.observe(entry.element));
  document.fonts.ready.then(() => { if (!disposed) measure(); });
  document.fonts.addEventListener('loadingdone', measure);

  const onScroll = () => {
    if (scrollFrame) return;
    scrollFrame = requestAnimationFrame(now => {
      scrollFrame = 0;
      const delta = scrollY - lastY;
      const velocity = delta / Math.max(1, now - lastTime);
      lastY = scrollY; lastTime = now;
      if (Math.abs(velocity) > 1.8) {
        fastUntil = now + 220;
        entries.forEach(entry => {
          entry.element.dataset.scrollDirection = delta >= 0 ? 'down' : 'up';
          if (entry.element.dataset.rollState === 'rolling') finish(entry);
        });
      }
    });
  };
  const onReduced = () => { if (reduced.matches) entries.forEach(finish); };
  const onVisibility = () => { if (document.hidden) entries.forEach(entry => { if (entry.played) finish(entry); }); };
  window.addEventListener('scroll', onScroll, {passive:true});
  document.addEventListener('visibilitychange', onVisibility);
  reduced.addEventListener('change', onReduced);
  return () => {
    disposed = true;
    observer.disconnect(); resize.disconnect(); cancelAnimationFrame(scrollFrame);
    document.fonts.removeEventListener('loadingdone', measure);
    window.removeEventListener('scroll', onScroll);
    document.removeEventListener('visibilitychange', onVisibility);
    reduced.removeEventListener('change', onReduced);
    entries.forEach(entry => {
      finish(entry);
      entry.element.replaceChildren(...entry.original);
      if (entry.originalLabel === null) entry.element.removeAttribute('aria-label');
      else entry.element.setAttribute('aria-label', entry.originalLabel);
      delete entry.element.dataset.rollState;
      delete entry.element.dataset.scrollDirection;
    });
  };
}

function initNav(reduced) {
  const nav = document.querySelector('.glass-nav');
  if (!nav) return () => {};
  const lens = nav.querySelector('.nav-lens');
  const links = [...nav.querySelectorAll('a')];
  if (!lens || !links.length) return () => {};
  let selected = Math.max(0, links.findIndex(link => link.classList.contains('is-current')));
  let hovered = -1, frame = 0, lastTime = 0, baseWidth = 1, disposed = false, measured = false;
  let x = {value:0,velocity:0}, width = {value:1,velocity:0}, target = {x:0,width:1};
  const cleanups = [];
  const listen = (element, event, handler) => {element.addEventListener(event,handler);cleanups.push(() => element.removeEventListener(event,handler));};
  const render = () => {
    lens.style.transform = 'translate3d('+x.value+'px,0,0) scaleX('+(width.value/baseWidth)+')';
    nav.dataset.lensX = x.value.toFixed(2);
    nav.dataset.lensWidth = width.value.toFixed(2);
  };
  const tick = now => {
    frame = 0;
    const dt = Math.min(.05, (now-lastTime)/1000 || 1/60); lastTime = now;
    x = criticalStep(x,target.x,dt,20); width = criticalStep(width,target.width,dt,20);
    const settled = Math.abs(x.value-target.x)<.03 && Math.abs(width.value-target.width)<.03 && Math.abs(x.velocity)<.05 && Math.abs(width.velocity)<.05;
    if (settled) {x={value:target.x,velocity:0};width={value:target.width,velocity:0};}
    render();
    if (!settled && !disposed) frame = requestAnimationFrame(tick);
  };
  const chosen = () => {
    const focused = links.indexOf(document.activeElement);
    return hovered >= 0 ? hovered : focused >= 0 ? focused : selected;
  };
  const measure = () => {
    if (disposed || !nav.getClientRects().length) return;
    const link = links[chosen()];
    const navBox = nav.getBoundingClientRect();
    const naturalBox = item => {
      const box = item.getBoundingClientRect();
      const scale = Number.parseFloat(getComputedStyle(item).scale) || 1;
      const width = box.width / scale, height = box.height / scale;
      return {width,height,x:box.left-(width-box.width)/2-navBox.left-nav.clientLeft,y:box.top-(height-box.height)/2-navBox.top-nav.clientTop};
    };
    const box = naturalBox(link);
    baseWidth = Math.max(1,naturalBox(links[0]).width);
    lens.style.width = baseWidth+'px';
    lens.style.height = box.height+'px';
    lens.style.top = box.y+'px';
    target = {x:box.x,width:box.width};
    if (!measured || reduced.matches || document.hidden) {
      x={value:target.x,velocity:0};width={value:target.width,velocity:0};measured=true;
      cancelAnimationFrame(frame);frame=0;render();
    } else if (!frame) {lastTime=performance.now();frame=requestAnimationFrame(tick);}
  };
  const select = index => {
    selected = index;
    links.forEach((link,i) => {
      link.classList.toggle('is-current',i===index);
      if (i===index) link.setAttribute('aria-current','location'); else link.removeAttribute('aria-current');
    });
    measure();
  };
  links.forEach((link,index) => {
    listen(link,'pointerenter',()=>{hovered=index;measure();});
    listen(link,'focus',()=>{hovered=-1;measure();});
    listen(link,'click',()=>select(index));
  });
  listen(nav,'pointerleave',()=>{hovered=-1;measure();});
  listen(nav,'focusout',event=>{if (!nav.contains(event.relatedTarget)) queueMicrotask(measure);});
  const onHash = () => {const index=links.findIndex(link=>link.hash===location.hash);if(index>=0)select(index);};
  listen(window,'hashchange',onHash);
  listen(reduced,'change',measure);
  listen(document,'visibilitychange',measure);
  const resize = new ResizeObserver(measure);
  resize.observe(nav);links.forEach(link=>resize.observe(link));
  document.fonts.ready.then(()=>{if(!disposed)measure();});
  document.fonts.addEventListener('loadingdone',measure);
  measure();onHash();
  return () => {
    disposed=true;cancelAnimationFrame(frame);resize.disconnect();cleanups.forEach(fn=>fn());
    document.fonts.removeEventListener('loadingdone',measure);
    lens.removeAttribute('style');delete nav.dataset.lensX;delete nav.dataset.lensWidth;
  };
}

function initMagnets(reduced) {
  const cleanups = [];
  document.querySelectorAll('.ink-button:not([data-hold]):not(.hold-button)').forEach(button => {
    const contents = [...button.children].filter(child=>child.tagName==='SPAN'&&!child.classList.contains('hold-fill')&&!child.classList.contains('hold-glow'));
    if (!contents.length) return;
    let frame=0,last=0,targetX=0,targetY=0,x={value:0,velocity:0},y={value:0,velocity:0};
    const render=()=>contents.forEach(child=>{child.style.transform='translate3d('+x.value+'px,'+y.value+'px,0)';});
    const tick=now=>{
      frame=0;const dt=Math.min(.05,(now-last)/1000||1/60);last=now;
      x=criticalStep(x,targetX,dt,20);y=criticalStep(y,targetY,dt,20);render();
      if(Math.abs(x.value-targetX)+Math.abs(y.value-targetY)+Math.abs(x.velocity)+Math.abs(y.velocity)>.03)frame=requestAnimationFrame(tick);
    };
    const wake=()=>{if(!frame){last=performance.now();frame=requestAnimationFrame(tick);}};
    const reset=()=>{targetX=0;targetY=0;if(reduced.matches||document.hidden){cancelAnimationFrame(frame);frame=0;x={value:0,velocity:0};y={value:0,velocity:0};render();}else wake();};
    const move=event=>{
      if(reduced.matches||event.pointerType!=='mouse')return;
      const rect=button.getBoundingClientRect();
      targetX=Math.max(-3,Math.min(3,(event.clientX-rect.left-rect.width/2)/rect.width*6));
      targetY=Math.max(-3,Math.min(3,(event.clientY-rect.top-rect.height/2)/rect.height*6));wake();
    };
    button.addEventListener('pointermove',move);button.addEventListener('pointerleave',reset);button.addEventListener('blur',reset);
    reduced.addEventListener('change',reset);document.addEventListener('visibilitychange',reset);
    cleanups.push(()=>{cancelAnimationFrame(frame);button.removeEventListener('pointermove',move);button.removeEventListener('pointerleave',reset);button.removeEventListener('blur',reset);reduced.removeEventListener('change',reset);document.removeEventListener('visibilitychange',reset);contents.forEach(child=>child.style.removeProperty('transform'));});
  });
  return ()=>cleanups.forEach(fn=>fn());
}

export function initEditorialMotion(reduced = matchMedia('(prefers-reduced-motion: reduce)')) {
  const disposeReels=initReels(reduced),disposeNav=initNav(reduced),disposeMagnets=initMagnets(reduced);
  return () => {disposeReels();disposeNav();disposeMagnets();};
}
