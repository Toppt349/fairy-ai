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
const clamp = x => Math.min(1, Math.max(0, x));
const smooth = x => x * x * (3 - 2 * x);
let paused = reduced.matches;
let points, size, frame, previousTime = 0, clock = 0, active = -1;
let pointerX = 0, pointerY = 0, targetX = 0, targetY = 0, tracking = false;
let centerX = 0, centerY = 0, tilt = 0, scrollDirty = true;

const stars = Array.from({length: 155}, () => ({
  x: Math.random(), y: Math.random(), radius: Math.random() * 1.1 + 0.25,
  phase: Math.random() * Math.PI * 2
}));
function paintStars() {
  ctx.clearRect(0, 0, innerWidth, innerHeight);
  ctx.fillStyle = '#a6e4ff';
  for (const star of stars) {
    ctx.globalAlpha = .36 + .3 * Math.sin(clock * .0013 + star.phase);
    ctx.beginPath();
    ctx.arc(star.x * innerWidth, star.y * innerHeight, star.radius, 0, Math.PI * 2);
    ctx.fill();
  }
}

function measure() {
  const dpr = Math.min(2, devicePixelRatio);
  canvas.width = innerWidth * dpr;
  canvas.height = innerHeight * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  size = eye.offsetWidth;
  points = sections.map((section, index) => {
    const rect = section.querySelector('.focus').getBoundingClientRect();
    return {
      x: rect.x + rect.width / 2, y: scrollY + rect.y + rect.height / 2,
      at: section.offsetTop + section.offsetHeight / 2 - innerHeight / 2,
      scale: [1, .87, .49, .86, .74][index]
    };
  });
  points[0].at = 0;
  points[4].at = root.scrollHeight - innerHeight;
  scrollDirty = true;
  schedule();
}

function layout() {
  scrollDirty = false;
  const y = Math.max(scrollY, 0);
  let index = 0;
  while (index < points.length - 2 && y >= points[index + 1].at) index++;
  const a = points[index], b = points[index + 1];
  const fraction = clamp((y - a.at) / (b.at - a.at));
  const t = paused ? Number(fraction >= .5) : smooth(fraction);
  const blend = key => a[key] + (b[key] - a[key]) * t;
  const phase = index + t;
  const arc = paused ? 0 : Math.sin(Math.PI * fraction);
  centerX = blend('x');
  centerY = paused ? blend('y') - y : blend('y') - (a.at + t * (b.at - a.at));
  if (innerWidth <= 850 || paused) centerY = blend('y') - y;
  // Clear the hero title before curving into the first chapter.
  if (index === 0 && !paused) {
    centerX -= Math.min(innerWidth * .235, 365) * arc;
    centerY -= innerHeight * .18 * arc;
  }
  if (innerWidth <= 850 && index > 0 && !paused) {
    centerX += (index === 1 ? 1 : -1) * arc * innerWidth * .29;
  }
  const scale = blend('scale') * (1 - arc * .55);
  eye.style.transform = `translate3d(${centerX-size/2}px,${centerY-size/2}px,0) scale(${scale})`;
  tilt = paused ? 0 : Math.sin(phase * Math.PI) * 22;
  const fade = clamp(Math.min(phase, 4 - phase) * 1.25);
  root.style.setProperty('--fade',fade);
  sky.style.transform = `scale(${1 + fade * .16})`;
  progress.style.transform = `scaleX(${clamp(y / points[4].at)})`;
  header.classList.toggle('solid',y > 40);
  const next = Math.round(phase);
  if (next !== active) {
    active = next;
    nav.forEach((link,i) => {
      if (active === i) link.setAttribute('aria-current','location');
      else link.removeAttribute('aria-current');
    });
  }
  for (const section of sections.slice(1,4)) {
    const distance = (section.offsetTop + section.offsetHeight / 2 - y - innerHeight / 2) / innerHeight;
    const part = paused ? 0 : Math.max(-1, Math.min(1, distance));
    const copy = section.querySelector('.copy');
    copy.style.transform = `translateY(${part * 55}px)`;
    copy.style.opacity = 1 - smooth(clamp((Math.abs(part) - .2) * 1.65));
  }
  if (!tracking) {
    targetX = [0, 12, -13, 12, 0][active];
    targetY = arc * 17;
  }
}

function schedule() {
  if (!frame && !document.hidden) frame = requestAnimationFrame(draw);
}
function draw(time) {
  frame = 0;
  const dt = Math.min(50, time - previousTime);
  previousTime = time;
  if (!paused) clock += dt;
  if (scrollDirty) layout();
  const ease = 1 - Math.exp(-dt / 85);
  pointerX = paused ? 0 : pointerX + (targetX - pointerX) * ease;
  pointerY = paused ? 0 : pointerY + (targetY - pointerY) * ease;
  eye.style.setProperty('--look-x', pointerX / 8 + '%');
  eye.style.setProperty('--look-y', pointerY / 8 + '%');
  tracks.forEach((track,i) => {
    const base = [-14,19,-27][i];
    const angle = base + tilt * (i === 1 ? -1 : 1) + (paused ? 0 : Math.sin(clock / 3400 + i) * 6);
    track.style.transform = `rotate(${angle}deg)`;
  });
  if (paused || Math.floor(clock / 66) !== Math.floor((clock - dt) / 66) || clock === dt) paintStars();
  if (!paused) schedule();
}
function setMotion(stop) {
  paused = stop;
  root.classList.toggle('paused',paused);
  motion.title = paused ? 'เปิดภาพเคลื่อนไหว' : 'หยุดภาพเคลื่อนไหว';
  motion.setAttribute('aria-label',motion.title);
  scrollDirty = true;
  schedule();
}
motion.addEventListener('click', () => setMotion(!paused));
reduced.addEventListener('change', event => setMotion(event.matches));
window.addEventListener('pointermove', event => {
  if (event.pointerType === 'touch' || paused) return;
  tracking = true;
  const dx = event.clientX - centerX, dy = event.clientY - centerY;
  const distance = Math.max(150, Math.hypot(dx,dy));
  targetX = 22 * dx / distance;
  targetY = 22 * dy / distance;
});
window.addEventListener('scroll', () => {
  tracking = false;
  scrollDirty = true;
  schedule();
}, {passive:true});
window.addEventListener('resize',measure);
document.addEventListener('visibilitychange', schedule);
document.documentElement.addEventListener('pointerleave', () => {
  tracking = false;
  scrollDirty = true;
});
const wave = document.querySelector('.wave');
for (let n = -24; n <= 24; n++) {
  const bar = document.createElement('i');
  bar.style.height = 12 + Math.cos(n/16) * (22 + Math.random()*65) + '%';
  bar.style.animationDelay = -Math.random()*2 + 's';
  wave.append(bar);
}
const choices = document.querySelectorAll('.choice button');
choices.forEach(choice => choice.addEventListener('click', () => {
  const online = choice.dataset.mode === 'cloud';
  for (const option of choices) option.setAttribute('aria-pressed',String(choice === option));
  eye.classList.toggle('cloud', online);
  document.querySelector('#detail').textContent = online
    ? 'ใช้คีย์ API ของคุณกับบริการอย่าง Gemini, OpenAI หรือ Groq ข้อความจะส่งไปยังผู้ให้บริการที่เลือก'
    : 'ใช้โมเดลที่ดาวน์โหลดไว้ หรือเชื่อมกับ LM Studio และ Ollama บนคอมพิวเตอร์ของคุณ';
  measure();
}));
setMotion(paused);
measure();
document.fonts.ready.then(measure);
new ResizeObserver(measure).observe(document.body);
