// The presentation and the motion gallery use the same Dynamic Island artwork.
function createFairyEye(big, img) {
  const c = big.getContext('2d'),
    tau = Math.PI * 2,
    size = big.width;

  function circle(r, x = 0, y = 0) {
    c.beginPath();
    c.arc(x, y, r, 0, tau);
  }
  function art() {
    c.drawImage(img, -235.68, -236.16, 480, 480);
  }
  function disk(r, angle = 0) {
    c.save();
    circle(r);
    c.clip();
    c.rotate(angle);
    art();
    c.restore();
  }
  function clean(r) {
    c.save();
    circle(r);
    c.clip();
    art();
    c.beginPath();
    c.rect(0, -145, 145, 290);
    c.clip();
    c.scale(-1, 1);
    art();
    c.restore();
  }
  let fixedRim;
  return function paint(time, b, px, py, f = {}) {
    c.setTransform(size / 500, 0, 0, size / 500, size / 2, size / 2);
    c.clearRect(-250, -250, 500, 500);
    let close =
      b < 0
        ? 0
        : b < 0.115
          ? (1 - Math.cos((Math.PI * b) / 0.115)) / 2
          : b < 0.155
            ? 1
            : b < 0.355
              ? (1 + Math.cos((Math.PI * (b - 0.155)) / 0.2)) / 2
              : 0;
    close = Math.max(f.lid ?? close, (f.smile || 0) * 0.18);
    function bounce(delay) {
      let u = b - 0.252 - delay;
      return u > 0 ? Math.sin(u * 23) * Math.exp(-6 * u) : 0;
    }
    const drift = Math.sin(time * 2.25),
      x = px + 3 * Math.sin(time * 1.6),
      y = py + 2 * Math.sin(time * 1.1);
    if (!fixedRim) {
      c.shadowColor = '#108bff';
      c.shadowBlur = size * 0.055;
      circle(201);
      c.fillStyle = '#1368fb';
      c.fill();
      c.shadowBlur = 0;
      disk(208.2);
      // Fixed enamel and lighting. Only the four tips change angle.
      const rim = c.createRadialGradient(0, 0, 149, 0, 0, 199);
      rim.addColorStop(0, '#0037c8');
      rim.addColorStop(0.78, '#0956f3');
      rim.addColorStop(1, '#0956f300');
      circle(199);
      c.fillStyle = rim;
      c.fill();
      const light = c.createLinearGradient(0, -193, 0, 193);
      light.addColorStop(0, '#58cdff66');
      light.addColorStop(0.5, '#0042f500');
      light.addColorStop(1, '#00137455');
      c.save();
      circle(199);
      c.clip();
      c.fillStyle = light;
      c.fill();
      c.restore();
      fixedRim = document.createElement('canvas');
      fixedRim.width = fixedRim.height = size;
      fixedRim.getContext('2d').drawImage(big, 0, 0);
    } else c.drawImage(fixedRim, -250, -250, 500, 500);
    const a = (time * tau) / 15 - 0.982;
    c.beginPath();
    for (let j = 0; j < 4; j++) {
      const u = a + (j * tau) / 4;
      c.arc(0, 0, 156, u - tau / 4 + 0.2, u - 0.2);
      c.arcTo(
        187 * Math.cos(u),
        187 * Math.sin(u),
        156 * Math.cos(u + 0.2),
        156 * Math.sin(u + 0.2),
        3,
      );
      c.lineTo(156 * Math.cos(u + 0.2), 156 * Math.sin(u + 0.2));
    }
    c.closePath();
    const ink = c.createRadialGradient(0, 0, 128, 0, 0, 176);
    ink.addColorStop(0, '#0d3897');
    ink.addColorStop(0.58, '#031445');
    ink.addColorStop(1, '#020b2c');
    c.fillStyle = ink;
    c.fill();
    c.strokeStyle = '#45b8ff';
    c.lineWidth = 1.35;
    c.stroke();
    c.save();
    circle(150);
    c.clip();
    function layer(level, r, dx, dy) {
      let q = bounce(level * 0.022),
        wave = Math.sin(time * 2.25 - level * 0.48);
      let h = 0.005 * wave + (0.067 + 0.014 * level) * q - 0.035 * close;
      c.save();
      c.translate(dx, dy + level * 1.3 * q);
      c.scale(1 - h * 0.49, 1 + h);
      if (level === 3) c.scale(f.pupil || 1, f.pupil || 1);
      clean(r);
      c.restore();
    }
    layer(0, 141, 0, 0);
    layer(1, 100, x * 0.42, y * 0.42);
    layer(2, 73, x * 0.76, y * 0.76);
    layer(3, 53, x, y);
    if (f.glint !== false) {
      c.save();
      c.rotate(f.orbit || 0);
      c.translate(41 + x * 0.8 + 1.5 * drift, 58 + y * 0.7 + 4 * bounce(0.08));
      let g = bounce(0.09);
      c.scale(1 - 0.05 * g, 1 + 0.1 * g);
      circle(31);
      c.shadowColor = '#10296766';
      c.shadowBlur = size / 80;
      c.shadowOffsetY = size / 200;
      c.fillStyle = '#fff';
      c.fill();
      c.shadowColor = 'transparent';
      c.clip();
      c.translate(-41.28, -58.56);
      art();
      c.restore();
    }
    if (close > 0) {
      let h = -154 + close * 320;
      c.beginPath();
      c.moveTo(-153, -155);
      c.lineTo(153, -155);
      c.lineTo(153, h - 14);
      c.quadraticCurveTo(0, h + 14, -153, h - 14);
      c.closePath();
      let lid = c.createLinearGradient(0, h - 170, 0, h);
      lid.addColorStop(0, '#031036');
      lid.addColorStop(0.9, '#0a2969');
      lid.addColorStop(1, '#1154ac');
      c.fillStyle = lid;
      c.fill();
      c.strokeStyle = '#75ddff';
      c.lineWidth = 2;
      c.stroke();
    }

    if (f.working) {
      c.strokeStyle = '#6efeff';
      c.lineWidth = 10;
      c.beginPath();
      c.arc(0, 0, 139, time * 5, time * 5 + 1.22);
      c.stroke();
    }
    c.restore();
  };
}
