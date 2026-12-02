/* Wall, quarter-cylinder and floor share one continuous filament coordinate. */
const vertex = `#version 300 es
void main() {
  vec2 corner = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
}`;
const fragment = `#version 300 es
precision highp float;
uniform vec2 size;
uniform float clock;
out vec4 pixel;
float hash(float x) {
  x = fract(x * 0.1031);
  x *= x + 33.33;
  return fract(x * (x + x));
}
vec3 tint(float h) {
  if (h < 0.12) return vec3(0.96, 0.48, 0.24);
  if (h < 0.29) return vec3(1.0, 0.72, 0.36);
  if (h < 0.40) return vec3(0.95, 0.91, 0.84);
  if (h < 0.73) return vec3(0.42, 0.72, 1.0);
  return vec3(0.30, 0.39, 0.74);
}
void main() {
  vec2 uv = gl_FragCoord.xy / size;
  float aspect = size.x / size.y;
  vec2 p = uv - 0.5;
  vec3 eye = vec3(0.0, 1.12, 5.0);
  vec3 ray = vec3(p.x * aspect * 0.93, p.y * 0.93 - 0.05, -1.0);
  const float radius = 0.43;
  const float bendLength = radius * 1.5707963;
  float wallY = eye.y + eye.z * ray.y;
  float floorT = -eye.y / min(-0.0001, ray.y);
  float floorZ = eye.z - floorT;

  float t = eye.z;
  float arc = radius - wallY;
  if (wallY < radius) {
    if (floorZ >= radius) {
      t = floorT;
      arc = bendLength + floorZ - radius;
    } else {
      vec2 q = eye.yz - radius;
      vec2 d = ray.yz;
      float a = dot(d,d), b = dot(q,d);
      t = (-b + sqrt(max(0.0, b*b - a*(dot(q,q) - radius*radius)))) / a;
      vec2 hit = eye.yz + t * d;
      arc = radius * atan(max(0.0, radius - hit.x), max(0.00001, radius - hit.y));
    }
  }

  float band = ray.x * t / (aspect * 1.14) + 0.5;
  float lanes = mix(138.0, 204.0, smoothstep(0.7, 2.5, aspect));
  float lattice = band * lanes;
  float lane = floor(lattice);
  float offset = hash(lane + 11.7) * 0.46 + 0.27;
  float edge = abs(fract(lattice) - offset);
  float feather = max(0.012, fwidth(lattice) * 0.63);
  float core = 1.0 - smoothstep(0.027, 0.027 + feather, edge);
  float halo = pow(max(0.0, 1.0 - edge * 2.0), 5.0) * 0.105;
  float phase = arc * (0.33 + hash(lane + 38.0) * 0.47)
              - clock * (0.39 + hash(lane + 59.0) * 0.55) + hash(lane + 91.0) * 28.0;
  float lengthFactor = 0.18 + hash(lane + 37.0) * 0.54;
  float segment = fract(phase);
  float pulse = smoothstep(0.0, lengthFactor * 0.46, segment)
              * (1.0 - smoothstep(lengthFactor * 0.78, lengthFactor, segment));
  float boundary = smoothstep(0.0, 0.055, band) * (1.0 - smoothstep(0.945, 1.0, band));
  float attenuation = mix(0.54, 1.0, hash(lane + 73.0));
  float v = 1.0 - smoothstep(0.37, 0.78, abs(p.x) + abs(p.y)*0.32) * 0.55;
  vec3 light = tint(hash(lane + 8.7)) * (core * (0.21 + pulse * 0.79) + halo * (0.4 + pulse));
  pixel = vec4(vec3(3.0, 3.0, 5.0)/255.0 + light * boundary * v * attenuation, 1.0);
}`;

export function initFilamentField(canvas, reducedMotion) {
  const section = canvas.closest('.process-section');
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, powerPreference: 'low-power' });
  if (!gl) return () => {};

  const listeners = new AbortController();
  const options = {signal: listeners.signal};
  const shaders = [];
  const program = gl.createProgram();
  let frame = 0, visible = false, disposed = false, lastFrame = 0, time = 0;
  let resizeObserver, visibilityObserver, clockLocation, sizeLocation;

  function compile(type, source) {
    const shader = gl.createShader(type);
    shaders.push(shader);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    const log = gl.getShaderInfoLog(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS) || log?.trim()) {
      throw new Error(log || 'Filament shader failed to compile');
    }
    return shader;
  }

  function stop() {
    cancelAnimationFrame(frame);
    frame = 0;
    lastFrame = 0;
    canvas.dataset.active = 'false';
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    stop();
    listeners.abort();
    resizeObserver?.disconnect();
    visibilityObserver?.disconnect();
    shaders.forEach(shader => gl.deleteShader(shader));
    gl.deleteProgram(program);
    if (!gl.isContextLost()) gl.getExtension('WEBGL_lose_context')?.loseContext();
    section.removeAttribute('data-filaments');
  }

  function draw() {
    gl.uniform2f(sizeLocation, canvas.width, canvas.height);
    gl.uniform1f(clockLocation, reducedMotion.matches ? 1.75 : time);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  function resize() {
    const {width, height} = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const ratio = Math.min(devicePixelRatio || 1, 2, Math.sqrt(330000 / (width * height)), 4096 / Math.max(width, height));
    canvas.width = Math.max(1, Math.floor(width * ratio));
    canvas.height = Math.max(1, Math.floor(height * ratio));
    gl.viewport(0, 0, canvas.width, canvas.height);
    if (visible && !document.hidden) draw();
  }

  function update(now) {
    frame = 0;
    if (disposed || !visible || document.hidden || reducedMotion.matches) return;
    if (lastFrame) time += Math.min((now - lastFrame) / 1000, 0.05);
    lastFrame = now;
    draw();
    frame = requestAnimationFrame(update);
  }

  function sync() {
    stop();
    if (!visible || document.hidden || disposed) return;
    draw();
    if (!reducedMotion.matches) {
      canvas.dataset.active = 'true';
      frame = requestAnimationFrame(update);
    }
  }

  try {
    gl.attachShader(program, compile(gl.VERTEX_SHADER, vertex));
    gl.attachShader(program, compile(gl.FRAGMENT_SHADER, fragment));
    gl.linkProgram(program);
    const log = gl.getProgramInfoLog(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS) || log?.trim()) {
      throw new Error(log || 'Filament program failed to link');
    }

    gl.useProgram(program);
    clockLocation = gl.getUniformLocation(program, 'clock');
    sizeLocation = gl.getUniformLocation(program, 'size');
    resize();
    resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(canvas);
    visibilityObserver = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      sync();
    });
    visibilityObserver.observe(section);
    document.addEventListener('visibilitychange', sync, options);
    reducedMotion.addEventListener('change', sync, options);
    canvas.addEventListener('webglcontextlost', event => {
      event.preventDefault();
      dispose();
    }, options);
    section.dataset.filaments = 'webgl2';
  } catch (error) {
    canvas.dataset.shaderError = error.message;
    dispose();
  }
  return dispose;
}

