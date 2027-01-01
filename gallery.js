const $ = (id) => document.getElementById(id),
  big = $('big'),
  img = new Image(),
  draw = createFairyEye(big, img);
let t = 0,
  last = 0,
  speed = 1,
  paused = false,
  px = 0,
  py = 0,
  tx = 0,
  ty = 0;
if (location.protocol === 'file:') document.querySelector('header a').hidden = true;
window.fairyFrames = {};
const groups = ['สีหน้าและสายตา', 'เสียงและปฏิกิริยา', 'ฉากตอนว่าง', 'ภาพขณะคิด', 'โฮโลแกรม'],
  vid = $('vid'),
  bar = $('bar'),
  p = bar.getContext('2d'),
  seek = $('seek');
let idx = 0,
  item,
  auto = false,
  left = 0,
  ready = false,
  bank = [],
  data = [],
  wall = 0,
  serial = 0;
const buttons = [];
groups.forEach((name, g) => {
  const box = document.createElement('details'),
    grid = document.createElement('section');
  box.innerHTML =
    '<summary>' + name + '<span>' + list.filter((x) => x.g === g).length + '</span></summary>';
  box.append(grid);
  $('menu').append(box);
  list.forEach((o, i) => {
    if (o.g !== g) return;
    let btn = document.createElement('button');
    btn.textContent = o.title;
    btn.onclick = () => {
      setAuto(false);
      select(i);
      if (innerWidth <= 820) scrollTo({ top: 0, behavior: 'smooth' });
    };
    grid.append(btn);
    buttons.push(btn);
  });
});
function setAuto(v) {
  auto = v;
  left = list.length;
  $('all').classList.toggle('on', v);
  $('all').textContent = v ? 'หยุดเล่นชุด' : 'เล่นครบทุกท่า';
}
function pause(v) {
  if (!item) return;
  paused = v;
  $('hold').textContent = v ? 'เล่นต่อ' : 'หยุด';
  if (item.g === 3) {
    if (v) vid.pause();
    else vid.play().catch(() => {});
  }
}
function unavailable(id) {
  if (id !== serial) return;
  ready = false;
  setAuto(false);
  pause(true);
  $('help').textContent = 'โหลดท่านี้ไม่ได้ กดชื่อท่าเพื่อลองอีกครั้ง หรือเลือกท่าอื่น';
}
async function select(i) {
  const id = ++serial;
  ready = false;
  vid.pause();
  vid.onerror = null;
  idx = (i + list.length) % list.length;
  item = list[idx];
  t = 0;
  seek.max = item.d;
  seek.value = 0;
  $('title').textContent = item.title;
  $('count').textContent = String(idx + 1).padStart(2, '0') + ' / ' + list.length;
  $('group').textContent = groups[item.g];
  $('help').textContent =
    item.k === 'follow'
      ? 'เลื่อนเมาส์หรือลากนิ้วบนตาขยาย'
      : item.g === 3
        ? 'ภาพจากตัววาดสามมิติของแอป • ตัวอย่าง 5 วินาที'
        : 'เลือกท่าเพื่อเล่นวน • กด ← → เปลี่ยนท่า หรือ Space เพื่อหยุด';
  buttons.forEach((btn, j) => btn.classList.toggle('on', j === idx));
  const box = buttons[idx].closest('details');
  for (const b of $('menu').children) b.open = b === box;
  if (innerWidth > 820) {
    const m = $('menu');
    m.scrollTop +=
      buttons[idx].getBoundingClientRect().top - m.getBoundingClientRect().top - m.clientHeight / 2;
  }
  $('view').classList.toggle('scene', item.g === 2 || item.g === 4);
  vid.hidden = item.g !== 3;
  $('stack').hidden = !vid.hidden;
  bank = [];
  const path = 'motion/' + item.k;
  if (!vid.hidden) {
    vid.onerror = () => unavailable(id);
    vid.src = path + '.mp4';
    vid.playbackRate = speed;
    vid.onended = () => {
      if (id === serial) finish();
    };
  } else {
    if (!window.fairyFrames[item.k]) {
      const s = document.createElement('script');
      s.src = path + '.js';
      await new Promise((r) => {
        s.onload = s.onerror = r;
        document.head.append(s);
      });
      s.remove();
    }
    if (id !== serial) return;
    data = window.fairyFrames[item.k];
    if (!data) return unavailable(id);
    let blinkAt = -50;
    data.forEach((f, n) => {
      if (f.lid > 0.76) blinkAt = n;
      f.age = (n - blinkAt) / 24 + 0.15;
      if (f.props && !bank[Math.floor(n / 24)]) {
        let j = Math.floor(n / 24);
        bank[j] = new Image();
        bank[j].src = path + j + '.webp';
      }
    });
    try {
      await Promise.all(bank.map((v) => v.decode()));
    } catch {
      return unavailable(id);
    }
    if (id !== serial) return;
  }
  ready = true;
  pause(false);
  render();
}
function finish() {
  if (auto) {
    if (--left > 0) {
      select(idx + 1);
      return;
    }
    setAuto(false);
    pause(true);
    return;
  }
  t = 0;
  if (item.g === 3) {
    vid.currentTime = 0;
    pause(false);
  }
}
function render() {
  seek.value = t;
  $('clock').textContent = t.toFixed(1) + ' / ' + item.d.toFixed(1) + ' s';
  if (item.g === 3) return;
  const n = Math.min(data.length - 1, Math.floor(t * 24)),
    f = data[n];
  px = (f.lx || 0) * 22;
  py = (f.ly || 0) * 22;
  if (item.k === 'follow') {
    px = tx || 16 * Math.sin(t * 2);
    py = ty || 10 * Math.cos(t * 2);
  }
  draw(wall, f.age, px, py, { ...f, working: item.k === 'working' });
  let sx = (f.sx || 1) * (1 + 0.008 * (f.breath || 0)),
    sy = (f.sy || 1) * (1 + 0.008 * (f.breath || 0));
  big.style.transform =
    'translateX(' +
    (f.eye_x || 0) * 3 * (item.g === 2 ? 0 : 1) +
    'px) rotate(' +
    (f.turn || 0) +
    'rad) scale(' +
    sx +
    ',' +
    sy +
    ')';
  big.style.filter = f.glitch ? 'drop-shadow(5px 0 #ff264c) drop-shadow(-5px 0 cyan)' : 'none';
  p.setTransform(5, 0, 0, 5, 480, 160);
  p.clearRect(-96, -32, 192, 64);
  p.save();
  let w = f.w || 84,
    h = f.h || 38;
  p.beginPath();
  p.roundRect((f.x || 0) - w / 2, (f.y || 0) - h / 2, w, h, h / 2);
  p.fillStyle = '#01040a';
  p.fill();
  p.strokeStyle = f.rim ? '#74dcff' : '#23466a';
  p.lineWidth = 0.5 + (f.rim || 0);
  p.stroke();
  p.clip();
  function props(j) {
    if (f.props)
      p.drawImage(
        bank[Math.floor(n / 24)],
        (n % 4) * 576,
        Math.floor((n % 24) / 4) * 384 + j * 192,
        576,
        192,
        -96,
        -32,
        192,
        64,
      );
  }
  props(0);
  p.save();
  p.translate(f.eye_x || 0, f.eye_y || 0);
  p.scale(sx, sy);
  p.rotate(f.turn || 0);
  if (f.glitch) {
    p.shadowBlur = 12;
    p.shadowColor = 'red';
  }
  p.drawImage(big, -13, -13, 26, 26);
  p.restore();
  props(1);
  p.restore();
}
function tick(now) {
  let dt = Math.min(0.08, (now - last) / 1000) * speed;
  last = now;
  if (ready && !paused && !document.hidden) {
    wall += dt;
    t = item.g === 3 ? vid.currentTime : t + dt;
    if (t >= item.d && item.g !== 3) finish();
    if (ready) render();
  }
  requestAnimationFrame(tick);
}
$('prev').onclick = () => {
  setAuto(false);
  select(idx - 1);
};
$('next').onclick = () => {
  setAuto(false);
  select(idx + 1);
};
$('hold').onclick = () => pause(!paused);
$('rate').onclick = () => {
  speed = speed === 1 ? 0.5 : speed === 0.5 ? 0.25 : speed === 0.25 ? 2 : 1;
  vid.playbackRate = speed;
  $('rate').textContent = speed + '×';
};
$('all').onclick = () => {
  setAuto(!auto);
  if (auto) select(0);
};
seek.oninput = () => {
  if (!ready) return;
  t = +seek.value;
  if (item.g === 3) vid.currentTime = t;
  render();
};
document.onkeydown = (e) => {
  if (e.target === seek || (e.target.tagName === 'BUTTON' && e.code === 'Space')) return;
  if (e.code === 'ArrowRight') $('next').click();
  if (e.code === 'ArrowLeft') $('prev').click();
  if (e.code === 'Space') {
    e.preventDefault();
    pause(!paused);
  }
};
document.addEventListener('visibilitychange', () => {
  if (document.hidden && ready && !paused) pause(true);
});
big.style.touchAction = 'none';
big.onpointermove = (e) => {
  let r = big.getBoundingClientRect();
  tx = 42 * ((e.clientX - r.left) / r.width - 0.5);
  ty = 42 * ((e.clientY - r.top) / r.height - 0.5);
};
img.onload = () => {
  select(24).then(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) pause(true);
  });
  requestAnimationFrame(tick);
};
img.src = 'eye.webp';
