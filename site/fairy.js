const root = document.documentElement;
const eye = document.querySelector('#fairy');
const header = document.querySelector('header');
const motion = document.querySelector('#motion');
const progress = document.querySelector('#progress');
const sky = document.querySelector('.sky');
const tracks = [...document.querySelectorAll('.orbit')];
const sections = [...document.querySelectorAll('main section')];
const nav = [...document.querySelectorAll('nav a')];
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const clamp = (x) => Math.min(1, Math.max(0, x));
const smooth = (x) => x * x * (3 - 2 * x);
let paused = reduced.matches;
let points,
  size,
  frame,
  previousTime = 0,
  active = -1;
let pointerX = 0,
  pointerY = 0,
  targetX = 0,
  targetY = 0;
let centerX = 0,
  centerY = 0;

// All measurements are cached between resizes. Scrolling uses only composited
// transforms and opacity, leaving normal browser scrolling and anchors intact.
const gaze = eye.querySelector('.gaze');
const face = eye.querySelector('.island-eye');
const lids = eye.querySelector('.lids');
const dots = [...document.querySelectorAll('aside a')];
const greet = document.querySelector('#home .focus');
const editor = document.querySelector('.editor');
const nodes = document.querySelectorAll('.nodes span');
let width,
  height,
  desiredY,
  visualY,
  hasPointer = false;
let lastInteraction = 0,
  glancing = false,
  blinkTimer,
  glanceTimer,
  blinkEnd;
let lastLayout = -1;
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) entry.target.classList.toggle('onscreen', entry.isIntersecting);
});
sections.slice(1, 4).forEach((section) => observer.observe(section));
function paintStars() {
  const dpr = Math.min(1.5, devicePixelRatio);
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = '#b7e5ff';
  for (let i = 0; i < 185; i++) {
    const x = Math.random() * width,
      y = Math.random() * height;
    ctx.globalAlpha = 0.2 + Math.random() * 0.6;
    ctx.beginPath();
    ctx.arc(x, y, Math.random() * 0.94 + 0.24, 0, Math.PI * 2);
    ctx.fill();
    if (i % 16 === 0) {
      ctx.globalAlpha = 0.35;
      ctx.fillRect(x - 3, y, 6, 0.65);
      ctx.fillRect(x, y - 3, 0.65, 6);
    }
  }
}
function measure() {
  const resized = width !== innerWidth || height !== innerHeight;
  width = innerWidth;
  height = innerHeight;
  size = eye.offsetWidth;
  points = sections.map((section, index) => {
    const rect = section.querySelector('.focus').getBoundingClientRect();
    return {
      x: rect.x + rect.width / 2,
      y: scrollY + rect.y + rect.height / 2,
      at: section.offsetTop + section.offsetHeight / 2 - height / 2,
      scale: [1, 0.91, 0.49, 0.89, 0.76][index],
      copy: section.querySelector('.copy'),
    };
  });
  points[0].at = 0;
  points[4].at = root.scrollHeight - height;
  desiredY = visualY = Math.max(scrollY, 0);
  lastLayout = -1;
  if (resized) paintStars();
  schedule();
}
function layout() {
  const y = visualY;
  let index = 0;
  while (index < points.length - 2 && y >= points[index + 1].at) index++;
  const a = points[index],
    b = points[index + 1];
  const fraction = clamp((y - a.at) / Math.max(1, b.at - a.at));
  const t = paused ? Number(fraction >= 0.5) : smooth(fraction);
  const blend = (key) => a[key] + (b[key] - a[key]) * t;
  const phase = index + t;
  const arc = paused ? 0 : Math.sin(Math.PI * fraction);
  centerX = blend('x');
  centerY = blend('y') - blend('at');
  if (width <= 850 || paused) centerY = blend('y') - y;
  if (index === 0 && !paused) {
    centerX -= Math.min(width * 0.235, 365) * arc;
    centerY -= height * 0.18 * arc;
  } else if (width <= 850 && !paused) {
    centerX += (index === 1 ? 1 : -1) * arc * width * 0.29;
  }
  // Catch up to the departing title when a mouse wheel jumps a whole line.
  if (index === 0 && !paused) centerY -= Math.max(0, Math.min(90, desiredY - y)) * (1 - t);
  const scale = blend('scale') * (1 - arc * 0.51);
  eye.style.transform = `translate3d(${centerX - size / 2}px,${centerY - size / 2}px,0) scale(${scale})`;
  const tilt = paused ? 0 : Math.sin(phase * Math.PI) * 24;
  tracks.forEach((track, i) => (track.style.rotate = tilt * (i === 1 ? -1 : 1) + 'deg'));
  const fade = clamp(Math.min(phase, 4 - phase) * 1.25);
  sky.style.opacity = 1 - fade * 0.87;
  sky.style.transform = `scale(${1 + fade * 0.13})`;
  progress.style.transform = `scaleX(${clamp(y / points[4].at)})`;
  header.classList.toggle('solid', y > 40);
  const next = Math.round(phase);
  if (next !== active) {
    active = next;
    [...nav, ...dots].forEach((link) => {
      if (link.hash === '#' + sections[active].id) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  for (let i = 1; i <= 3; i++) {
    const { at, copy } = points[i];
    const part = paused ? 0 : Math.max(-1, Math.min(1, (at - y) / height));
    copy.style.transform = `translate3d(0,${part * 38}px,0)`;
    copy.style.opacity = 1 - smooth(clamp((Math.abs(part) - 0.23) * 1.6));
    if (i === 2)
      editor.style.transform = `perspective(1100px) rotateY(${-7 - part * 12}deg) rotateX(${4 + part * 8}deg) translateY(${part * 38}px)`;
  }
  if (!hasPointer) {
    targetX = [0, 13, -14, 13, 0][active];
    targetY = arc * 15;
  }
}
function schedule() {
  if (!frame && !document.hidden) frame = requestAnimationFrame(draw);
}
function draw(time) {
  frame = 0;
  const dt = Math.max(1, Math.min(40, time - previousTime));
  previousTime = time;
  const ease = (v, to, ms) =>
    paused || Math.abs(to - v) < 0.09 ? to : to + (v - to) * Math.exp(-dt / ms);
  visualY = ease(visualY, desiredY, 48);
  if (visualY !== lastLayout) {
    layout();
    lastLayout = visualY;
  }
  pointerX = ease(pointerX, paused ? 0 : targetX, 72);
  pointerY = ease(pointerY, paused ? 0 : targetY, 72);
  gaze.style.transform = `translate3d(${pointerX / 8}%,${pointerY / 8}%,0)`;
  face.style.rotate = pointerX * 0.19 + 'deg';
  if (visualY !== desiredY || (!paused && (pointerX !== targetX || pointerY !== targetY))) schedule();
}

// The lids slide over the original iris. Avoid continuously running JS when idle.
function blink(double = false) {
  if (paused || document.hidden) return;
  clearTimeout(blinkEnd);
  lids.classList.add('shut');
  blinkEnd = setTimeout(() => {
    lids.classList.remove('shut');
    if (double) blinkEnd = setTimeout(() => blink(), 205);
  }, 94);
}
function planBlink() {
  clearTimeout(blinkTimer);
  if (paused || document.hidden) return;
  blinkTimer = setTimeout(
    () => {
      blink(Math.random() < 0.13);
      planBlink();
    },
    3200 + Math.random() * 4400,
  );
}
function glance() {
  clearTimeout(glanceTimer);
  if (paused || document.hidden) return;
  const now = performance.now();
  if (now - lastInteraction > 2700 && visualY === desiredY) {
    if (glancing) {
      targetX = [0, 11, -12, 11, 0][active];
      targetY = 0;
      glancing = false;
    } else {
      targetX = (Math.random() < 0.5 ? -1 : 1) * (10 + Math.random() * 8);
      targetY = Math.random() * 17 - 9;
      glancing = true;
    }
    schedule();
  }
  glanceTimer = setTimeout(glance, glancing ? 630 + Math.random() * 640 : 3100 + Math.random() * 2300);
}
function react() {
  if (paused) return;
  lastInteraction = performance.now();
  glancing = false;
  targetX = targetY = 0;
  schedule();
  blink(true);
  planBlink();
  eye
    .getAnimations({ subtree: true })
    .filter((a) => a.id === 'greeting')
    .forEach((a) => a.cancel());
  face.animate(
    [
      { transform: 'scale(1)' },
      { transform: 'translateY(4%) scale(1.06,.92)', offset: 0.16 },
      { transform: 'translateY(-13%) scale(.98,1.05)', offset: 0.42 },
      { transform: 'translateY(2%) scale(1.02,.98)', offset: 0.77 },
      { transform: 'scale(1)' },
    ],
    { duration: 730, easing: 'ease-in-out', id: 'greeting' },
  );
  eye.querySelectorAll('.sparkles i').forEach((star, i) => {
    const x = [-1, 1, 0.78][i],
      y = [-0.7, -0.85, 0.48][i];
    star.animate(
      [
        { transform: 'scale(0)', opacity: 0 },
        {
          transform: `translate(${x * size * 0.54}px,${y * size * 0.5}px) scale(1) rotate(45deg)`,
          opacity: 1,
          offset: 0.44,
        },
        {
          transform: `translate(${x * size * 0.68}px,${y * size * 0.72}px) scale(0) rotate(120deg)`,
          opacity: 0,
        },
      ],
      { duration: 930, delay: i * 55, easing: 'ease-out', id: 'greeting' },
    );
  });
}
function setMotion(stop) {
  paused = stop;
  root.classList.toggle('paused', paused);
  motion.title = paused ? 'เปิดภาพเคลื่อนไหว' : 'หยุดภาพเคลื่อนไหว';
  motion.setAttribute('aria-label', motion.title);
  greet.disabled = paused;
  clearTimeout(blinkEnd);
  lids.classList.remove('shut');
  if (paused)
    eye
      .getAnimations({ subtree: true })
      .filter((a) => a.id === 'greeting')
      .forEach((a) => a.cancel());
  hasPointer = false;
  lastLayout = -1;
  planBlink();
  glance();
  schedule();
}
motion.addEventListener('click', () => setMotion(!paused));
greet.addEventListener('click', react);
// The same eye can be tapped after it travels to the other sections.
document.addEventListener('click', (event) => {
  if (paused || event.target.closest('a,button')) return;
  const rect = face.getBoundingClientRect();
  const distance = Math.hypot(
    event.clientX - rect.left - rect.width / 2,
    event.clientY - rect.top - rect.height / 2,
  );
  if (distance < rect.width * 0.44) react();
});
reduced.addEventListener('change', (event) => setMotion(event.matches));
window.addEventListener('pointermove', (event) => {
  if (event.pointerType === 'touch' || paused) return;
  hasPointer = true;
  lastInteraction = performance.now();
  glancing = false;
  const dx = event.clientX - centerX,
    dy = event.clientY - centerY;
  const distance = Math.max(125, Math.hypot(dx, dy));
  targetX = (22 * dx) / distance;
  targetY = (22 * dy) / distance;
  schedule();
});
window.addEventListener(
  'scroll',
  () => {
    hasPointer = false;
    lastInteraction = performance.now();
    glancing = false;
    desiredY = Math.max(scrollY, 0);
    schedule();
  },
  { passive: true },
);
window.addEventListener('resize', measure);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) cancelAnimationFrame(frame);
  frame = 0;
  planBlink();
  glance();
  schedule();
});
document.documentElement.addEventListener('pointerleave', () => {
  hasPointer = false;
  lastLayout = -1;
  schedule();
});
const wave = document.querySelector('.wave');
for (let n = -24; n <= 24; n++) {
  const bar = document.createElement('i');
  bar.style.height = 12 + Math.cos(n / 16) * (22 + Math.random() * 65) + '%';
  bar.style.animationDelay = -Math.random() * 2 + 's';
  wave.append(bar);
}
const choices = document.querySelectorAll('.choice button');
choices.forEach((choice) =>
  choice.addEventListener('click', () => {
    const online = choice.dataset.mode === 'cloud';
    for (const option of choices) option.setAttribute('aria-pressed', String(choice === option));
    eye.classList.toggle('cloud', online);
    document.querySelector('#detail').textContent = online
      ? 'ใช้คีย์ API ของคุณกับบริการอย่าง Gemini, OpenAI หรือ Groq ข้อความจะส่งไปยังผู้ให้บริการที่เลือก'
      : 'ใช้โมเดลที่ดาวน์โหลดไว้ หรือเชื่อมกับ LM Studio และ Ollama บนคอมพิวเตอร์ของคุณ';
    nodes[0].textContent = online ? 'Gemini' : 'LM Studio';
    nodes[1].textContent = online ? 'Groq' : 'Ollama';
    blink();
    measure();
  }),
);
setMotion(paused);
measure();
document.fonts.ready.then(measure);
new ResizeObserver(measure).observe(document.body);
