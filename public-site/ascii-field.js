import { fbm2 } from './motion-math.js';

const RAMP = ' .:-=+*#%@';
const TONES = 16;
const MAX_CELLS = 3200;
const MAX_BACKING_PIXELS = 1_500_000;
const MAX_BACKING_EDGE = 4096;
const WAKE_SECONDS = 0.22;

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

/** A bounded, atlas-backed field. It never creates a DOM character grid. */
export function createAsciiField(canvas, {
  dark = false,
  reduced = matchMedia('(prefers-reduced-motion: reduce)'),
  visibilityTarget = canvas,
} = {}) {
  const scene = canvas.closest('.scene');
  const markRenderer = value => {
    canvas.dataset.renderer = value;
    if (scene) scene.dataset.renderer = value;
  };
  markRenderer('static');
  canvas.dataset.active = 'false';
  let context = null;
  try { context = canvas.getContext('2d', { alpha: true }); } catch { /* Static CSS is the fallback. */ }
  if (!context) {
    canvas.hidden = true;
    return { dispose() {}, setActive() {}, renderStatic() {} };
  }

  const atlas = document.createElement('canvas');
  const atlasContext = atlas.getContext('2d');
  if (!atlasContext) {
    canvas.hidden = true;
    return { dispose() {}, setActive() {}, renderStatic() {} };
  }

  let disposed = false;
  let enabled = true;
  let onscreen = true;
  let raf = 0;
  let previousFrame = 0;
  let clock = 0;
  let frames = 0;
  let width = 1;
  let height = 1;
  let dpr = 1;
  let atlasDpr = 1;
  let cellWidth = 11;
  let cellHeight = 15;
  let columns = 1;
  let rows = 1;
  let tileWidth = 0;
  let tileHeight = 0;
  let previousPointer = null;
  const pointer = { x: 0.5, y: 0.5, vx: 0, vy: 0 };
  const dust = Array.from({ length: 26 }, (_, index) => ({
    x: ((index * 0.61803398875) % 1),
    y: ((index * 0.38196601125 + 0.17) % 1),
    size: index % 3 ? 0.6 : 1.1,
  }));

  function buildAtlas() {
    const fontSize = Math.max(10, Math.min(12, cellWidth));
    atlasDpr = clamp(dpr, 1, 2);
    tileWidth = Math.ceil((fontSize + 4) * atlasDpr);
    tileHeight = Math.ceil((fontSize + 7) * atlasDpr);
    atlas.width = tileWidth * RAMP.length;
    atlas.height = tileHeight * TONES;
    atlasContext.font = `${fontSize * atlasDpr}px ui-monospace, SFMono-Regular, Consolas, monospace`;
    atlasContext.textAlign = 'center';
    atlasContext.textBaseline = 'middle';
    const from = dark ? [37, 99, 235] : [148, 163, 184];
    const to = dark ? [6, 182, 212] : [37, 99, 235];
    for (let tone = 0; tone < TONES; tone++) {
      const mix = tone / (TONES - 1);
      atlasContext.fillStyle = `rgb(${from.map((channel, index) => Math.round(channel + (to[index] - channel) * mix)).join(',')})`;
      for (let glyph = 1; glyph < RAMP.length; glyph++) {
        atlasContext.fillText(RAMP[glyph], (glyph + 0.5) * tileWidth, (tone + 0.52) * tileHeight);
      }
    }
  }

  function resize() {
    if (disposed) return;
    const box = canvas.getBoundingClientRect();
    width = Math.max(1, box.width);
    height = Math.max(1, box.height);
    dpr = Math.min(window.devicePixelRatio || 1, 2,
      Math.sqrt(MAX_BACKING_PIXELS / (width * height)), MAX_BACKING_EDGE / width, MAX_BACKING_EDGE / height);
    const backingWidth = Math.max(1, Math.floor(width * dpr));
    const backingHeight = Math.max(1, Math.floor(height * dpr));
    // Reset one edge before allocation: a tall-to-wide resize must not briefly
    // combine the new width with the previous height into an oversized bitmap.
    canvas.width = 1;
    canvas.height = backingHeight;
    canvas.width = backingWidth;
    context.setTransform(backingWidth / width, 0, 0, backingHeight / height, 0, 0);
    cellWidth = Math.max(11, Math.sqrt(width * height / (MAX_CELLS * 1.35)));
    cellHeight = cellWidth * 1.35;
    columns = Math.min(MAX_CELLS, Math.max(1, Math.floor(width / cellWidth)));
    rows = Math.min(Math.floor(MAX_CELLS / columns), Math.max(1, Math.floor(height / cellHeight)));
    cellWidth = width / columns;
    cellHeight = height / rows;
    canvas.dataset.cells = String(columns * rows);
    canvas.dataset.dpr = String(dpr);
    buildAtlas();
    renderStatic();
    schedule();
  }

  function draw(time, staticFrame = false) {
    const started = performance.now();
    context.clearRect(0, 0, width, height);
    const speed = Math.hypot(pointer.vx, pointer.vy);
    const strength = staticFrame ? 0 : Math.min(1, speed / 750);
    const directionX = speed > 0.01 ? pointer.vx / speed : 1;
    const directionY = speed > 0.01 ? pointer.vy / speed : 0;
    for (let row = 0; row < rows; row++) {
      const y = (row + 0.5) * cellHeight;
      const ny = y / height;
      for (let column = 0; column < columns; column++) {
        const x = (column + 0.5) * cellWidth;
        const nx = x / width;
        let trail = 0;
        let wake = 0;
        if (strength > 0.0001) {
          const dx = nx - pointer.x;
          const dy = ny - pointer.y;
          const along = dx * directionX + dy * directionY;
          const side = -dx * directionY + dy * directionX;
          trail = Math.exp(-(side * side * 85 + (along + 0.1) ** 2 * 16));
          const ripple = Math.sin(Math.hypot(dx, dy) * 42 - time * 5.5 - along * 16);
          wake = strength * trail * (0.22 + ripple * 0.16);
        }
        const field = 0.5 + fbm2(nx * 3.2 + time * 0.024, ny * 2.6 - time * 0.018, 3) * 0.5;
        const luminance = clamp(field + wake, 0, 0.999);
        const glyph = Math.floor(luminance * RAMP.length);
        if (!glyph) continue;
        const crest = clamp((luminance - 0.48) * 2.2 + strength * trail * 0.65, 0, 1);
        const tone = Math.round(crest * (TONES - 1));
        const edge = Math.min(1, Math.min(nx, 1 - nx, ny, 1 - ny) * 9);
        context.globalAlpha = (dark ? 0.13 + crest * 0.23 : 0.14 + crest * 0.24) * edge;
        context.drawImage(atlas, glyph * tileWidth, tone * tileHeight, tileWidth, tileHeight,
          x - tileWidth / atlasDpr / 2, y - tileHeight / atlasDpr / 2, tileWidth / atlasDpr, tileHeight / atlasDpr);
      }
    }
    if (dark) {
      context.fillStyle = '#93c5fd';
      for (let index = 0; index < dust.length; index++) {
        const mote = dust[index];
        const x = (mote.x + Math.sin(time * 0.13 + index) * 0.012 + 1) % 1;
        const y = (mote.y - time * (0.003 + index % 4 * 0.0005) + 100) % 1;
        context.globalAlpha = 0.14 + Math.sin(index + time * 0.2) ** 2 * 0.15;
        context.fillRect(x * width, y * height, mote.size, mote.size);
      }
    }
    context.globalAlpha = 1;
    canvas.dataset.frameMs = (performance.now() - started).toFixed(3);
    canvas.dataset.frames = String(++frames);
  }

  const canAnimate = () => !disposed && enabled && onscreen && !document.hidden && !reduced.matches;

  function stop() {
    cancelAnimationFrame(raf);
    raf = 0;
    previousFrame = 0;
    canvas.dataset.active = 'false';
  }

  function schedule() {
    if (!canAnimate()) return;
    markRenderer('canvas');
    canvas.dataset.active = 'true';
    if (!raf) raf = requestAnimationFrame(tick);
  }

  function tick(now) {
    raf = 0;
    if (!canAnimate()) { stop(); return; }
    const elapsed = previousFrame ? clamp((now - previousFrame) / 1000, 0, 0.05) : 1 / 60;
    previousFrame = now;
    clock += elapsed;
    const decay = Math.exp(-elapsed / WAKE_SECONDS);
    pointer.vx *= decay;
    pointer.vy *= decay;
    draw(clock);
    schedule();
  }

  function renderStatic() {
    if (disposed) return;
    markRenderer('static');
    draw(0, true);
  }

  function pointerMove(event) {
    if (!canAnimate() || event.pointerType === 'touch') return;
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    if (x < 0 || y < 0 || x > width || y > height) { previousPointer = null; return; }
    const now = performance.now();
    if (previousPointer) {
      const elapsed = clamp((now - previousPointer.time) / 1000, 0.008, 0.05);
      pointer.vx += (clamp((x - previousPointer.x) / elapsed, -1600, 1600) - pointer.vx) * 0.4;
      pointer.vy += (clamp((y - previousPointer.y) / elapsed, -1600, 1600) - pointer.vy) * 0.4;
    }
    pointer.x = x / width;
    pointer.y = y / height;
    previousPointer = { x, y, time: now };
  }

  function visibilityChanged() {
    if (document.hidden) stop();
    else schedule();
  }

  function motionChanged() {
    stop();
    if (reduced.matches) renderStatic();
    else schedule();
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  const intersectionObserver = new IntersectionObserver(entries => {
    onscreen = entries[0].isIntersecting;
    if (onscreen) schedule();
    else stop();
  });
  intersectionObserver.observe(visibilityTarget);
  window.addEventListener('pointermove', pointerMove, { passive: true });
  window.addEventListener('resize', resize, { passive: true });
  document.addEventListener('visibilitychange', visibilityChanged);
  reduced.addEventListener('change', motionChanged);
  resize();

  return {
    setActive(active) {
      if (disposed) return;
      enabled = Boolean(active);
      stop();
      if (enabled && reduced.matches) renderStatic();
      else schedule();
    },
    renderStatic,
    dispose() {
      if (disposed) return;
      disposed = true;
      stop();
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      window.removeEventListener('pointermove', pointerMove);
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', visibilityChanged);
      reduced.removeEventListener('change', motionChanged);
      context.clearRect(0, 0, width, height);
      canvas.width = 0;
      canvas.height = 0;
      atlas.width = 0;
      atlas.height = 0;
      canvas.dataset.disposed = 'true';
    },
  };
}
