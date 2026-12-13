import * as THREE from 'three';
import { mulberry32, fbm2D, valueNoise2D, worley2D, stripe1D, clamp, smoothstep } from './noise.js';

/* ============================================================
   程序化 PBR 贴图工厂
   每个函数返回 { map, normalMap, roughnessMap }（CanvasTexture）
   —— 全部为可平铺贴图，颜色贴图走 sRGB，数据贴图走线性
   ============================================================ */

const _texCache = new Map();

export function newCanvas(size) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  return c;
}

function ctx2d(canvas) {
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.imageSmoothingEnabled = true;
  return ctx;
}

export function toTexture(canvas, { srgb = false, repeat = 1, aniso = 8 } = {}) {
  const t = new THREE.CanvasTexture(canvas);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = aniso;
  t.repeat.set(repeat, repeat);
  t.needsUpdate = true;
  return t;
}

// 由高度图生成法线图（Sobel）
export function heightToNormal(heightCanvas, strength = 2.0) {
  const size = heightCanvas.width;
  const src = ctx2d(heightCanvas).getImageData(0, 0, size, size).data;
  const out = newCanvas(size);
  const octx = ctx2d(out);
  const img = octx.createImageData(size, size);
  const h = (x, y) => {
    const xi = (x + size) % size, yi = (y + size) % size;
    return src[(yi * size + xi) * 4] / 255;
  };
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (h(x + 1, y) - h(x - 1, y)) * strength;
      const dy = (h(x, y + 1) - h(x, y - 1)) * strength;
      // 法线朝 +Z
      let nx = -dx, ny = dy, nz = 1.0;
      const len = Math.hypot(nx, ny, nz) || 1;
      nx /= len; ny /= len; nz /= len;
      const i = (y * size + x) * 4;
      img.data[i] = (nx * 0.5 + 0.5) * 255;
      img.data[i + 1] = (ny * 0.5 + 0.5) * 255;
      img.data[i + 2] = (nz * 0.5 + 0.5) * 255;
      img.data[i + 3] = 255;
    }
  }
  octx.putImageData(img, 0, 0);
  return out;
}

// 通用逐像素填充
function fillPixels(canvas, fn) {
  const size = canvas.width;
  const ctx = ctx2d(canvas);
  const img = ctx.createImageData(size, size);
  const d = img.data;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4;
      const c = fn(x, y, x / size, y / size);
      d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; d[i + 3] = c.length > 3 ? c[3] : 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return canvas;
}

function grayCanvas(size, v = 128) {
  const c = newCanvas(size);
  const ctx = ctx2d(c);
  ctx.fillStyle = `rgb(${v},${v},${v})`;
  ctx.fillRect(0, 0, size, size);
  return c;
}

function lerp(a, b, t) { return a + (b - a) * t; }
function jitter(base, amt, rnd) { return base + (rnd() - 0.5) * amt; }

/* ------------------------------------------------------------
   1. 花岗岩铺装（广场）
   4x4 块 / 贴图，1 贴图 ≈ 4.8m，板缝 + 石粒 + 湿痕
------------------------------------------------------------ */
export function granitePaving(size = 1024) {
  const rnd = mulberry32(7781);
  const N = 4;                       // 4x4 块
  const cell = size / N;
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 190);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 205);
  const rctx = ctx2d(rough);

  cctx.fillStyle = '#84837e';
  cctx.fillRect(0, 0, size, size);

  const tileTone = [];
  for (let ty = 0; ty < N; ty++) {
    for (let tx = 0; tx < N; tx++) {
      const t = rnd();
      tileTone.push(t);
      const g = Math.round(lerp(124, 150, t));
      const warm = Math.round(lerp(-3, 5, rnd()));
      const x = tx * cell, y = ty * cell;
      // 石材底色（略偏暖灰）
      cctx.fillStyle = `rgb(${g + warm},${g + 1},${g - 4})`;
      cctx.fillRect(x, y, cell, cell);
      // 每块石板的细微色差云斑
      const grd = cctx.createLinearGradient(x, y, x + cell, y + cell);
      grd.addColorStop(0, `rgba(255,255,255,${0.02 + rnd() * 0.04})`);
      grd.addColorStop(0.5, 'rgba(0,0,0,0)');
      grd.addColorStop(1, `rgba(0,0,0,${0.02 + rnd() * 0.05})`);
      cctx.fillStyle = grd;
      cctx.fillRect(x, y, cell, cell);
      // 高度：石板中部微凸
      const hg = hctx.createRadialGradient(x + cell / 2, y + cell / 2, cell * 0.1, x + cell / 2, y + cell / 2, cell * 0.72);
      hg.addColorStop(0, 'rgba(255,255,255,0.10)');
      hg.addColorStop(1, 'rgba(0,0,0,0.05)');
      hctx.fillStyle = hg;
      hctx.fillRect(x, y, cell, cell);
      // 粗糙度每块不同
      const rr = Math.round(lerp(190, 225, rnd()));
      rctx.fillStyle = `rgba(${rr},${rr},${rr},0.35)`;
      rctx.fillRect(x, y, cell, cell);
    }
  }

  // 石粒 / 结晶颗粒（保留每块石板的色差）
  fillPixels(color, (x, y, u, v) => {
    const n1 = fbm2D(u * 96, v * 96, 96, 3, 11);
    const n2 = valueNoise2D(u * 320, v * 320, 320, 29);
    const tile = tileTone[Math.min(N - 1, Math.floor(y / cell)) * N + Math.min(N - 1, Math.floor(x / cell))] ?? 0.5;
    const base = 126 + tile * 24 + (n1 - 0.5) * 48;
    let r = base + 6, g = base + 2, b = base - 6;
    // 长石/石英亮点与黑云母暗点
    if (n2 > 0.80) { r += 44; g += 44; b += 42; }
    if (n2 < 0.16) { r -= 52; g -= 50; b -= 46; }
    if (n1 > 0.62) { r += 8; g += 6; b += 4; }
    return [clamp(r, 40, 235), clamp(g, 40, 235), clamp(b, 40, 235)];
  });

  // 板缝（1 张 4 块 → 缝宽 3px ≈ 1.4cm）
  const gap = Math.max(3, size / 300);
  for (let i = 0; i <= N; i++) {
    const p = i * cell;
    // 缝内阴影
    cctx.strokeStyle = 'rgba(38,37,34,0.75)';
    cctx.lineWidth = gap;
    cctx.beginPath(); cctx.moveTo(p, 0); cctx.lineTo(p, size); cctx.stroke();
    cctx.beginPath(); cctx.moveTo(0, p); cctx.lineTo(size, p); cctx.stroke();
    // 缝边缘微高光（倒角）
    cctx.strokeStyle = 'rgba(255,255,255,0.10)';
    cctx.lineWidth = 1;
    cctx.beginPath(); cctx.moveTo(p + gap, 0); cctx.lineTo(p + gap, size); cctx.stroke();
    cctx.beginPath(); cctx.moveTo(0, p + gap); cctx.lineTo(size, p + gap); cctx.stroke();
    // 高度：缝凹陷
    hctx.strokeStyle = 'rgba(20,20,20,0.95)';
    hctx.lineWidth = gap + 1;
    hctx.beginPath(); hctx.moveTo(p, 0); hctx.lineTo(p, size); hctx.stroke();
    hctx.beginPath(); hctx.moveTo(0, p); hctx.lineTo(size, p); hctx.stroke();
    // 粗糙度：缝里更粗糙 + 积灰
    rctx.strokeStyle = 'rgba(255,255,255,0.9)';
    rctx.lineWidth = gap + 2;
    rctx.beginPath(); rctx.moveTo(p, 0); rctx.lineTo(p, size); rctx.stroke();
    rctx.beginPath(); rctx.moveTo(0, p); rctx.lineTo(size, p); rctx.stroke();
  }
  // 缝内积灰/苔痕
  for (let i = 0; i < 220; i++) {
    const onV = rnd() > 0.5;
    const p = Math.round(rnd() * N) * cell + (rnd() - 0.5) * 3;
    const along = rnd() * size;
    const r = 1 + rnd() * 5;
    const green = rnd() > 0.55;
    cctx.fillStyle = green ? `rgba(72,84,52,${0.05 + rnd() * 0.12})` : `rgba(48,46,42,${0.06 + rnd() * 0.14})`;
    cctx.beginPath();
    cctx.arc(onV ? p : along, onV ? along : p, r, 0, Math.PI * 2);
    cctx.fill();
  }

  // 湿痕 / 水渍（深色不规则斑，粗糙度骤降）
  for (let i = 0; i < 9; i++) {
    const cx = rnd() * size, cy = rnd() * size, r = size * (0.05 + rnd() * 0.12);
    const g = cctx.createRadialGradient(cx, cy, r * 0.1, cx, cy, r);
    g.addColorStop(0, `rgba(52,54,54,${0.10 + rnd() * 0.13})`);
    g.addColorStop(0.7, `rgba(60,62,60,${0.05})`);
    g.addColorStop(1, 'rgba(60,62,60,0)');
    cctx.fillStyle = g;
    cctx.beginPath(); cctx.arc(cx, cy, r, 0, Math.PI * 2); cctx.fill();
    const g2 = rctx.createRadialGradient(cx, cy, r * 0.1, cx, cy, r);
    g2.addColorStop(0, 'rgba(40,40,40,0.55)');
    g2.addColorStop(1, 'rgba(40,40,40,0)');
    rctx.fillStyle = g2;
    rctx.beginPath(); rctx.arc(cx, cy, r, 0, Math.PI * 2); rctx.fill();
  }

  // 细微划痕
  cctx.lineWidth = 0.7;
  for (let i = 0; i < 90; i++) {
    const x = rnd() * size, y = rnd() * size, a = rnd() * Math.PI, l = 6 + rnd() * 30;
    cctx.strokeStyle = rnd() > 0.5 ? `rgba(255,255,255,${0.04 + rnd() * 0.06})` : `rgba(40,40,40,${0.03 + rnd() * 0.05})`;
    cctx.beginPath(); cctx.moveTo(x, y); cctx.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); cctx.stroke();
  }

  return {
    map: toTexture(color, { srgb: true, aniso: 16 }),
    normalMap: toTexture(heightToNormal(height, 1.5), { aniso: 16 }),
    roughnessMap: toTexture(rough, { aniso: 16 })
  };
}

/* ------------------------------------------------------------
   2. 石材砌块（台基、驳岸、挡墙）
------------------------------------------------------------ */
export function stoneBlocks(size = 512, rows = 5) {
  const rnd = mulberry32(3311);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 150);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 200);
  const rctx = ctx2d(rough);
  const rowH = size / rows;

  cctx.fillStyle = '#6f6d66';
  cctx.fillRect(0, 0, size, size);

  for (let r = 0; r < rows; r++) {
    let x = -rnd() * size * 0.3;
    while (x < size) {
      const w = size * (0.18 + rnd() * 0.26);
      const g = Math.round(lerp(120, 152, rnd()));
      cctx.fillStyle = `rgb(${g + 3},${g + 1},${g - 4})`;
      cctx.fillRect(x + 2, r * rowH + 2, w - 4, rowH - 4);
      // 石纹
      for (let k = 0; k < 26; k++) {
        const px = x + rnd() * w, py = r * rowH + rnd() * rowH;
        cctx.fillStyle = rnd() > 0.5 ? `rgba(255,255,255,${0.03 + rnd() * 0.05})` : `rgba(0,0,0,${0.03 + rnd() * 0.06})`;
        cctx.fillRect(px, py, 1 + rnd() * 10, 1);
      }
      // 凿痕
      for (let k = 0; k < 16; k++) {
        const px = x + 4 + rnd() * (w - 8), py = r * rowH + 4 + rnd() * (rowH - 8);
        cctx.strokeStyle = `rgba(255,255,255,${0.05 + rnd() * 0.05})`;
        cctx.lineWidth = 0.8;
        cctx.beginPath();
        cctx.moveTo(px, py);
        cctx.lineTo(px + (rnd() - 0.5) * 8, py + (rnd() - 0.5) * 8);
        cctx.stroke();
      }
      // 高度：块面平整、边缘倒角
      hctx.fillStyle = `rgb(${180 + Math.round(rnd() * 25)},${180},${180})`;
      hctx.fillRect(x + 3, r * rowH + 3, w - 6, rowH - 6);
      x += w;
    }
    // 灰缝
    cctx.fillStyle = 'rgba(58,56,50,0.75)';
    cctx.fillRect(0, r * rowH, size, 3);
    hctx.fillStyle = 'rgb(40,40,40)';
    hctx.fillRect(0, r * rowH, size, 4);
    rctx.fillStyle = 'rgba(255,255,255,0.9)';
    rctx.fillRect(0, r * rowH, size, 4);
  }

  // 底部青苔 / 水渍（v 大 = 下部）
  const moss = cctx.createLinearGradient(0, size * 0.62, 0, size);
  moss.addColorStop(0, 'rgba(58,70,44,0)');
  moss.addColorStop(0.55, 'rgba(56,68,42,0.16)');
  moss.addColorStop(1, 'rgba(44,56,34,0.34)');
  cctx.fillStyle = moss;
  cctx.fillRect(0, size * 0.62, size, size * 0.38);

  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 2.4)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   3. 白灰泥墙（书院外墙）—— 抹痕 + 雨痕 + 细裂 + 底部污渍
------------------------------------------------------------ */
export function plasterWall(size = 1024) {
  const rnd = mulberry32(9021);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 160);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 215);
  const rctx = ctx2d(rough);

  fillPixels(color, (x, y, u, v) => {
    const n = fbm2D(u * 5, v * 5, 5, 5, 3);
    const fine = valueNoise2D(u * 260, v * 260, 260, 71);
    const base = 224 + (n - 0.5) * 22 + (fine - 0.5) * 9;
    return [base, base - 3, base - 10];
  });

  // 抹刀弧痕
  for (let i = 0; i < 90; i++) {
    const cx = rnd() * size, cy = rnd() * size, r = 60 + rnd() * 260;
    cctx.strokeStyle = rnd() > 0.45 ? `rgba(255,255,255,${0.03 + rnd() * 0.05})` : `rgba(150,148,140,${0.02 + rnd() * 0.035})`;
    cctx.lineWidth = 6 + rnd() * 26;
    cctx.beginPath();
    cctx.arc(cx, cy, r, rnd() * Math.PI, rnd() * Math.PI + 0.6 + rnd());
    cctx.stroke();
    // 高度同步
    hctx.strokeStyle = 'rgba(255,255,255,0.06)';
    hctx.lineWidth = 10;
    hctx.beginPath();
    hctx.arc(cx, cy, r, rnd() * Math.PI, rnd() * Math.PI + 0.5);
    hctx.stroke();
  }

  // 细裂缝
  for (let i = 0; i < 16; i++) {
    let x = rnd() * size, y = rnd() * size;
    cctx.strokeStyle = `rgba(96,92,84,${0.10 + rnd() * 0.14})`;
    cctx.lineWidth = 0.6 + rnd() * 0.9;
    cctx.beginPath(); cctx.moveTo(x, y);
    hctx.strokeStyle = 'rgba(40,40,40,0.5)';
    hctx.lineWidth = 1.4;
    hctx.beginPath(); hctx.moveTo(x, y);
    let a = rnd() * Math.PI * 2;
    for (let s = 0; s < 24; s++) {
      a += (rnd() - 0.5) * 0.8;
      x += Math.cos(a) * (4 + rnd() * 12);
      y += Math.sin(a) * (4 + rnd() * 12);
      cctx.lineTo(x, y); hctx.lineTo(x, y);
    }
    cctx.stroke(); hctx.stroke();
  }

  // 雨痕（自檐口向下）
  for (let i = 0; i < 40; i++) {
    const x = rnd() * size;
    const w = 2 + rnd() * 16;
    const top = rnd() * size * 0.35;
    const len = size * (0.25 + rnd() * 0.7);
    const g = cctx.createLinearGradient(0, top, 0, top + len);
    const a = 0.02 + rnd() * 0.05;
    g.addColorStop(0, `rgba(96,94,86,${a})`);
    g.addColorStop(0.5, `rgba(104,102,94,${a * 0.6})`);
    g.addColorStop(1, 'rgba(104,102,94,0)');
    cctx.fillStyle = g;
    cctx.fillRect(x, top, w, len);
  }

  // 底部溅水污渍
  const dirt = cctx.createLinearGradient(0, size * 0.55, 0, size);
  dirt.addColorStop(0, 'rgba(110,106,96,0)');
  dirt.addColorStop(0.7, 'rgba(112,108,98,0.10)');
  dirt.addColorStop(1, 'rgba(96,92,82,0.26)');
  cctx.fillStyle = dirt;
  cctx.fillRect(0, size * 0.55, size, size * 0.45);
  const dirt2 = rctx.createLinearGradient(0, size * 0.6, 0, size);
  dirt2.addColorStop(0, 'rgba(255,255,255,0)');
  dirt2.addColorStop(1, 'rgba(255,255,255,0.22)');
  rctx.fillStyle = dirt2;
  rctx.fillRect(0, size * 0.6, size, size * 0.4);

  // 少量剥落
  for (let i = 0; i < 10; i++) {
    const x = rnd() * size, y = size * (0.1 + rnd() * 0.8), r = 2 + rnd() * 7;
    cctx.fillStyle = `rgba(168,164,154,${0.35 + rnd() * 0.3})`;
    cctx.beginPath();
    for (let k = 0; k < 7; k++) {
      const a = (k / 7) * Math.PI * 2, rr = r * (0.6 + rnd() * 0.7);
      const px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr;
      k ? cctx.lineTo(px, py) : cctx.moveTo(px, py);
    }
    cctx.closePath(); cctx.fill();
  }

  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 1.1)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   4. 板瓦（屋面平铺层）
------------------------------------------------------------ */
export function roofPanTiles(size = 512) {
  const rnd = mulberry32(4417);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 128);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 190);
  const rctx = ctx2d(rough);

  const cols = 10;               // 每贴图 10 道瓦垄
  const cw = size / cols;
  const rows = 8;
  const rh = size / rows;

  cctx.fillStyle = '#4d5256';
  cctx.fillRect(0, 0, size, size);

  for (let c = 0; c < cols; c++) {
    for (let r = 0; r < rows; r++) {
      const x = c * cw, y = r * rh;
      const t = rnd();
      const g = Math.round(lerp(74, 100, t));
      // 凹瓦：横向渐变（中间深、两侧亮）
      const g2 = cctx.createLinearGradient(x, 0, x + cw, 0);
      g2.addColorStop(0, `rgb(${g + 26},${g + 28},${g + 28})`);
      g2.addColorStop(0.35, `rgb(${g + 4},${g + 6},${g + 7})`);
      g2.addColorStop(0.5, `rgb(${g - 8},${g - 6},${g - 5})`);
      g2.addColorStop(0.72, `rgb(${g + 6},${g + 8},${g + 8})`);
      g2.addColorStop(1, `rgb(${g + 22},${g + 24},${g + 24})`);
      cctx.fillStyle = g2;
      cctx.fillRect(x, y, cw, rh);
      // 瓦片搭接阴影
      const sg = cctx.createLinearGradient(0, y, 0, y + rh * 0.18);
      sg.addColorStop(0, 'rgba(0,0,0,0.55)');
      sg.addColorStop(1, 'rgba(0,0,0,0)');
      cctx.fillStyle = sg;
      cctx.fillRect(x, y, cw, rh * 0.2);
      // 高度：凹弧
      const hg = hctx.createLinearGradient(x, 0, x + cw, 0);
      hg.addColorStop(0, 'rgb(210,210,210)');
      hg.addColorStop(0.5, 'rgb(90,90,90)');
      hg.addColorStop(1, 'rgb(210,210,210)');
      hctx.fillStyle = hg;
      hctx.fillRect(x, y, cw, rh);
      hctx.fillStyle = 'rgba(30,30,30,0.5)';
      hctx.fillRect(x, y, cw, 2);
      // 粗糙度：瓦面较光滑（釉/压实），积尘处更粗
      const rv = Math.round(lerp(150, 200, rnd()));
      rctx.fillStyle = `rgba(${rv},${rv},${rv},0.5)`;
      rctx.fillRect(x, y, cw, rh);
    }
  }

  // 苔痕 / 积尘 / 鸟粪
  for (let i = 0; i < 90; i++) {
    const x = rnd() * size, y = rnd() * size, r = 3 + rnd() * 22;
    const kind = rnd();
    cctx.fillStyle = kind > 0.72
      ? `rgba(96,108,72,${0.06 + rnd() * 0.14})`
      : kind > 0.5
        ? `rgba(150,146,136,${0.05 + rnd() * 0.10})`
        : `rgba(210,208,198,${0.04 + rnd() * 0.09})`;
    cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
  }

  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 3.0)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   5. 竹竿（含竹节、白粉、纵向纤维）
------------------------------------------------------------ */
export function bambooCulm(size = 512) {
  const rnd = mulberry32(1207);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 150);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 160);
  const rctx = ctx2d(rough);

  fillPixels(color, (x, y, u, v) => {
    const fiber = stripe1D(u * 40, 40, 5, 4);
    const mott = fbm2D(u * 3, v * 3, 3, 3, 17);
    const base = 150 + (fiber - 0.5) * 34 + (mott - 0.5) * 26;
    // 黄绿 → 青绿
    return [base * 0.92, base * 1.02, base * 0.62];
  });

  // 白粉（竹青上的蜡质）
  for (let i = 0; i < 60; i++) {
    const x = rnd() * size, y = rnd() * size;
    cctx.fillStyle = `rgba(226,228,214,${0.03 + rnd() * 0.07})`;
    cctx.beginPath();
    cctx.ellipse(x, y, 6 + rnd() * 40, 12 + rnd() * 90, 0, 0, Math.PI * 2);
    cctx.fill();
  }
  // 竹节：上下各一道（保证纵向平铺时节点连续）
  const drawNode = (yy) => {
    const g = cctx.createLinearGradient(0, yy - 14, 0, yy + 16);
    g.addColorStop(0, 'rgba(120,120,80,0)');
    g.addColorStop(0.42, 'rgba(92,96,58,0.55)');
    g.addColorStop(0.5, 'rgba(66,70,42,0.85)');
    g.addColorStop(0.58, 'rgba(150,150,104,0.65)');
    g.addColorStop(0.72, 'rgba(214,214,186,0.35)');
    g.addColorStop(1, 'rgba(214,214,186,0)');
    cctx.fillStyle = g;
    cctx.fillRect(0, yy - 14, size, 30);
    // 高度：节处凸起
    const hg = hctx.createLinearGradient(0, yy - 10, 0, yy + 10);
    hg.addColorStop(0, 'rgba(140,140,140,0)');
    hg.addColorStop(0.5, 'rgba(255,255,255,0.9)');
    hg.addColorStop(1, 'rgba(140,140,140,0)');
    hctx.fillStyle = hg;
    hctx.fillRect(0, yy - 10, size, 20);
    // 节下更光滑
    rctx.fillStyle = 'rgba(90,90,90,0.5)';
    rctx.fillRect(0, yy + 8, size, 26);
  };
  drawNode(6);
  drawNode(size - 6);

  // 竹身污渍
  for (let i = 0; i < 40; i++) {
    const x = rnd() * size, y = rnd() * size, r = 2 + rnd() * 10;
    cctx.fillStyle = `rgba(78,74,48,${0.05 + rnd() * 0.12})`;
    cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
  }

  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 2.2)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   6. 竹叶卡片（RGBA，alphaTest）
------------------------------------------------------------ */
export function bambooLeafCard(size = 512) {
  const rnd = mulberry32(881);
  const c = newCanvas(size);
  const ctx = ctx2d(c);
  ctx.clearRect(0, 0, size, size);

  const drawLeaf = (cx, cy, len, ang, curve, col) => {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(ang);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.bezierCurveTo(len * 0.28, -len * 0.16 - curve, len * 0.72, -len * 0.12 - curve, len, 0);
    ctx.bezierCurveTo(len * 0.72, len * 0.12 - curve, len * 0.28, len * 0.16 - curve, 0, 0);
    const g = ctx.createLinearGradient(0, 0, len, 0);
    g.addColorStop(0, `rgba(${col[0] * 0.72},${col[1] * 0.78},${col[2] * 0.7},1)`);
    g.addColorStop(0.45, `rgba(${col[0]},${col[1]},${col[2]},1)`);
    g.addColorStop(1, `rgba(${col[0] * 1.12},${col[1] * 1.1},${col[2] * 0.9},1)`);
    ctx.fillStyle = g;
    ctx.fill();
    // 主脉
    ctx.strokeStyle = `rgba(${col[0] * 0.6},${col[1] * 0.66},${col[2] * 0.5},0.55)`;
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(0, 0);
    ctx.quadraticCurveTo(len * 0.5, -curve * 0.5, len, 0);
    ctx.stroke();
    // 侧脉
    ctx.strokeStyle = `rgba(${col[0] * 0.7},${col[1] * 0.74},${col[2] * 0.6},0.28)`;
    ctx.lineWidth = 0.6;
    for (let i = 1; i < 6; i++) {
      const t = i / 6;
      ctx.beginPath();
      ctx.moveTo(len * t, 0);
      ctx.lineTo(len * t + len * 0.12, -len * 0.11 * (1 - t) - curve * 0.2);
      ctx.moveTo(len * t, 0);
      ctx.lineTo(len * t + len * 0.12, len * 0.11 * (1 - t) - curve * 0.2);
      ctx.stroke();
    }
    ctx.restore();
  };

  for (let i = 0; i < 78; i++) {
    const cx = size * (0.06 + rnd() * 0.84);
    const cy = size * (0.08 + rnd() * 0.84);
    const len = size * (0.12 + rnd() * 0.17);
    const ang = rnd() * Math.PI * 2;
    const curve = (rnd() - 0.5) * len * 0.4;
    const green = [
      lerp(54, 104, rnd()),
      lerp(84, 140, rnd()),
      lerp(32, 62, rnd())
    ];
    drawLeaf(cx, cy, len, ang, curve, green);
  }
  return toTexture(c, { srgb: true });
}

/* ------------------------------------------------------------
   7. 树皮
------------------------------------------------------------ */
export function treeBark(size = 512) {
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 120);
  const hctx = ctx2d(height);

  fillPixels(color, (x, y, u, v) => {
    const fissure = Math.abs(fbm2D(u * 9, v * 2.2, 9, 5, 55) - 0.5);
    const deep = smoothstep(0.13, 0.0, fissure);
    const grain = valueNoise2D(u * 180, v * 60, 180, 23);
    let base = 96 + (grain - 0.5) * 26 - deep * 62;
    // 青苔 / 地衣
    const lichen = smoothstep(0.62, 0.78, fbm2D(u * 6, v * 6, 6, 4, 91));
    base += lichen * 26;
    const r = base + 8 + lichen * 6;
    const g = base + (lichen > 0.4 ? 18 : 2);
    const b = base - 4;
    return [clamp(r, 20, 200), clamp(g, 20, 200), clamp(b, 18, 190)];
  });
  // 高度对应裂纹
  fillPixels(height, (x, y, u, v) => {
    const fissure = Math.abs(fbm2D(u * 9, v * 2.2, 9, 5, 55) - 0.5);
    const deep = smoothstep(0.13, 0.0, fissure);
    const g = 200 - deep * 150;
    return [g, g, g];
  });
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 2.6))
  };
}

/* ------------------------------------------------------------
   8. 树冠叶片卡片（RGBA）
------------------------------------------------------------ */
export function canopyCard(size = 512) {
  const rnd = mulberry32(6612);
  const c = newCanvas(size);
  const ctx = ctx2d(c);
  ctx.clearRect(0, 0, size, size);
  const cx = size / 2, cy = size / 2;

  for (let i = 0; i < 260; i++) {
    const a = rnd() * Math.PI * 2;
    const r = Math.pow(rnd(), 0.62) * size * 0.47;
    const x = cx + Math.cos(a) * r;
    const y = cy + Math.sin(a) * r * 0.86;
    const s = size * (0.022 + rnd() * 0.035);
    const rot = rnd() * Math.PI * 2;
    // 边缘稀疏
    const edge = smoothstep(size * 0.5, size * 0.3, r);
    if (rnd() > 0.25 + edge * 0.8) continue;
    const t = rnd();
    const col = [
      lerp(48, 96, t),
      lerp(84, 132, t),
      lerp(34, 58, t)
    ];
    ctx.save();
    ctx.translate(x, y); ctx.rotate(rot);
    ctx.beginPath();
    ctx.ellipse(0, 0, s, s * 0.52, 0, 0, Math.PI * 2);
    ctx.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},${0.75 + rnd() * 0.25})`;
    ctx.fill();
    ctx.strokeStyle = `rgba(${col[0] * 0.62},${col[1] * 0.68},${col[2] * 0.5},0.5)`;
    ctx.lineWidth = 0.8;
    ctx.beginPath(); ctx.moveTo(-s, 0); ctx.lineTo(s, 0); ctx.stroke();
    ctx.restore();
  }
  return toTexture(c, { srgb: true });
}

/* ------------------------------------------------------------
   9. 木板（栈道 / 柱梁 / 美人靠）
------------------------------------------------------------ */
export function woodPlanks(size = 512, opts = {}) {
  const { planks = 5, weathered = 0.5, dark = false } = opts;
  const rnd = mulberry32(3319);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 170);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 190);
  const rctx = ctx2d(rough);
  const ph = size / planks;

  for (let p = 0; p < planks; p++) {
    const y = p * ph;
    const t = rnd();
    const base = dark
      ? lerp(58, 78, t)
      : lerp(120, 168, t) * lerp(1.0, 0.82, weathered);
    cctx.fillStyle = `rgb(${base * (dark ? 1.05 : 1.0)},${base * (dark ? 0.78 : 0.72)},${base * (dark ? 0.6 : 0.5)})`;
    cctx.fillRect(0, y, size, ph);

    // 木纹
    for (let k = 0; k < 26; k++) {
      const gy = y + rnd() * ph;
      const amp = 1 + rnd() * 4;
      cctx.strokeStyle = rnd() > 0.5
        ? `rgba(${base * 0.62},${base * 0.44},${base * 0.32},${0.08 + rnd() * 0.16})`
        : `rgba(${base * 1.25},${base * 0.95},${base * 0.72},${0.05 + rnd() * 0.10})`;
      cctx.lineWidth = 0.7 + rnd() * 1.6;
      cctx.beginPath();
      for (let x = 0; x <= size; x += 8) {
        const yy = gy + Math.sin(x * 0.02 + rnd() * 0.1) * amp + (valueNoise2D(x * 0.01, gy * 0.05, 32, 9) - 0.5) * 4;
        x === 0 ? cctx.moveTo(x, yy) : cctx.lineTo(x, yy);
      }
      cctx.stroke();
    }
    // 木节
    if (rnd() > 0.55) {
      const kx = rnd() * size, ky = y + ph * (0.3 + rnd() * 0.4);
      const kr = 3 + rnd() * 7;
      for (let i = 5; i > 0; i--) {
        cctx.strokeStyle = `rgba(${base * 0.5},${base * 0.35},${base * 0.26},0.4)`;
        cctx.lineWidth = 1;
        cctx.beginPath();
        cctx.ellipse(kx, ky, kr * i * 0.5, kr * i * 0.28, 0.2, 0, Math.PI * 2);
        cctx.stroke();
      }
    }
    // 板缝
    cctx.fillStyle = 'rgba(20,14,10,0.8)';
    cctx.fillRect(0, y, size, 2.5);
    hctx.fillStyle = 'rgb(40,40,40)';
    hctx.fillRect(0, y, size, 4);
    rctx.fillStyle = 'rgba(255,255,255,0.85)';
    rctx.fillRect(0, y, size, 4);
    // 螺钉
    for (let i = 0; i < 3; i++) {
      const sx = (i + 0.5) * size / 3 + (rnd() - 0.5) * 20;
      const sy = y + ph * 0.5;
      cctx.fillStyle = 'rgba(40,36,32,0.75)';
      cctx.beginPath(); cctx.arc(sx, sy, 2.2, 0, Math.PI * 2); cctx.fill();
      cctx.fillStyle = 'rgba(190,188,180,0.25)';
      cctx.beginPath(); cctx.arc(sx - 0.6, sy - 0.6, 1.1, 0, Math.PI * 2); cctx.fill();
    }
  }

  // 风化：整体灰化 + 污渍
  if (weathered > 0.2) {
    cctx.fillStyle = `rgba(126,120,110,${0.10 + weathered * 0.16})`;
    cctx.fillRect(0, 0, size, size);
    for (let i = 0; i < 30; i++) {
      const x = rnd() * size, y = rnd() * size, r = 4 + rnd() * 26;
      cctx.fillStyle = `rgba(70,68,60,${0.03 + rnd() * 0.07})`;
      cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
    }
  }

  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 1.4)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   10. 地被 / 草地
------------------------------------------------------------ */
export function groundCover(size = 512) {
  const rnd = mulberry32(2207);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 130);
  const hctx = ctx2d(height);

  fillPixels(color, (x, y, u, v) => {
    const n = fbm2D(u * 8, v * 8, 8, 5, 31);
    const dirt = smoothstep(0.42, 0.2, n);
    const g = 74 + (n - 0.5) * 54;
    let r = g * 0.62 + dirt * 62;
    let gg = g * 0.92 + dirt * 34;
    let b = g * 0.42 + dirt * 34;
    return [clamp(r, 30, 170), clamp(gg, 34, 160), clamp(b, 20, 130)];
  });

  // 草叶笔触
  for (let i = 0; i < 2600; i++) {
    const x = rnd() * size, y = rnd() * size;
    const len = 3 + rnd() * 9;
    const a = -Math.PI / 2 + (rnd() - 0.5) * 1.4;
    const t = rnd();
    cctx.strokeStyle = `rgba(${lerp(54, 120, t)},${lerp(86, 150, t)},${lerp(38, 70, t)},${0.35 + rnd() * 0.5})`;
    cctx.lineWidth = 0.7 + rnd() * 1.1;
    cctx.beginPath();
    cctx.moveTo(x, y);
    cctx.quadraticCurveTo(x + Math.cos(a) * len * 0.6, y + Math.sin(a) * len * 0.6, x + Math.cos(a) * len, y + Math.sin(a) * len);
    cctx.stroke();
  }
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 1.0))
  };
}

/* ------------------------------------------------------------
   11. 卵石 / 碎石铺装（植栽床）
------------------------------------------------------------ */
export function pebbleBed(size = 512) {
  const rnd = mulberry32(5171);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 60);
  const hctx = ctx2d(height);
  cctx.fillStyle = '#3a3833';
  cctx.fillRect(0, 0, size, size);
  hctx.fillStyle = '#202020';
  hctx.fillRect(0, 0, size, size);

  const N = 22;
  for (let gy = 0; gy < N; gy++) {
    for (let gx = 0; gx < N; gx++) {
      const cx = (gx + 0.5 + (rnd() - 0.5) * 0.8) * size / N;
      const cy = (gy + 0.5 + (rnd() - 0.5) * 0.8) * size / N;
      const r = size / N * (0.32 + rnd() * 0.24);
      const g = Math.round(lerp(96, 176, rnd()));
      cctx.beginPath();
      cctx.ellipse(cx, cy, r, r * (0.7 + rnd() * 0.3), rnd() * Math.PI, 0, Math.PI * 2);
      const gg = cctx.createRadialGradient(cx - r * 0.3, cy - r * 0.3, r * 0.1, cx, cy, r);
      gg.addColorStop(0, `rgb(${g + 26},${g + 24},${g + 18})`);
      gg.addColorStop(1, `rgb(${g - 18},${g - 20},${g - 24})`);
      cctx.fillStyle = gg;
      cctx.fill();
      hctx.beginPath();
      hctx.ellipse(cx, cy, r, r * 0.8, 0, 0, Math.PI * 2);
      hctx.fillStyle = 'rgb(210,210,210)';
      hctx.fill();
    }
  }
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 2.6))
  };
}

/* ------------------------------------------------------------
   12. 水面涟漪法线（双层滚动）
------------------------------------------------------------ */
export function waterNormal(size = 512) {
  const c = newCanvas(size);
  fillPixels(c, (x, y, u, v) => {
    const h1 = fbm2D(u * 4, v * 4, 4, 4, 7);
    const h2 = fbm2D(u * 11, v * 11, 11, 3, 41);
    const hh = h1 * 0.65 + h2 * 0.35;
    const g = hh * 255;
    return [g, g, g];
  });
  return toTexture(heightToNormal(c, 1.6));
}

/* ------------------------------------------------------------
   13. 混凝土（台阶/路缘）
------------------------------------------------------------ */
export function concrete(size = 512) {
  const rnd = mulberry32(9182);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 170);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 200);
  const rctx = ctx2d(rough);

  fillPixels(color, (x, y, u, v) => {
    const n = fbm2D(u * 14, v * 14, 14, 4, 61);
    const spec = valueNoise2D(u * 300, v * 300, 300, 13);
    let g = 158 + (n - 0.5) * 26;
    if (spec > 0.86) g += 22;
    if (spec < 0.12) g -= 26;
    return [g, g - 1, g - 5];
  });
  for (let i = 0; i < 40; i++) {
    const x = rnd() * size, y = rnd() * size, r = 2 + rnd() * 12;
    cctx.fillStyle = `rgba(96,94,88,${0.02 + rnd() * 0.06})`;
    cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
  }
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 0.8)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   14. 木匾（可写中文）/ 标识牌
------------------------------------------------------------ */
export function signPlaque(text, opts = {}) {
  const {
    w = 2048, h = 512, bg = '#2b211a', fg = '#d8b87a',
    font = '700 300px "KaiTi","STKaiti","Microsoft YaHei",serif',
    border = true, vertical = false, sub = ''
  } = opts;
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const ctx = ctx2d(c);
  // 木底
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, bg);
  g.addColorStop(0.5, '#1d1611');
  g.addColorStop(1, bg);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, h);
  // 木纹
  const rnd = mulberry32(4112);
  for (let i = 0; i < 70; i++) {
    ctx.strokeStyle = `rgba(255,235,200,${0.015 + rnd() * 0.03})`;
    ctx.lineWidth = 1 + rnd() * 2;
    ctx.beginPath();
    for (let x = 0; x <= w; x += 12) {
      const y = rnd() * h + Math.sin(x * 0.01 + i) * 3;
      x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  if (border) {
    ctx.strokeStyle = 'rgba(201,168,106,0.55)';
    ctx.lineWidth = 6;
    ctx.strokeRect(14, 14, w - 28, h - 28);
    ctx.strokeStyle = 'rgba(201,168,106,0.22)';
    ctx.lineWidth = 2;
    ctx.strokeRect(26, 26, w - 52, h - 52);
  }
  ctx.font = font;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  // 刻字：先暗刻再亮面
  ctx.fillStyle = 'rgba(0,0,0,0.55)';
  ctx.fillText(text, w / 2 + 3, h / 2 + (sub ? -18 : 4));
  ctx.fillStyle = fg;
  ctx.fillText(text, w / 2, h / 2 + (sub ? -20 : 2));
  if (sub) {
    ctx.font = '400 74px "Microsoft YaHei",sans-serif';
    ctx.fillStyle = 'rgba(201,168,106,0.8)';
    ctx.fillText(sub, w / 2, h - 96);
  }
  return toTexture(c, { srgb: true });
}

/* ------------------------------------------------------------
   15. 格栅窗（alpha，木格）
------------------------------------------------------------ */
export function latticePattern(size = 512, cols = 6, rows = 12) {
  const c = newCanvas(size);
  const ctx = ctx2d(c);
  ctx.clearRect(0, 0, size, size);
  const cw = size / cols, rh = size / rows;
  ctx.strokeStyle = '#7a5637';
  ctx.lineWidth = Math.max(4, size / 120);
  for (let i = 0; i <= cols; i++) {
    ctx.beginPath(); ctx.moveTo(i * cw, 0); ctx.lineTo(i * cw, size); ctx.stroke();
  }
  for (let j = 0; j <= rows; j++) {
    ctx.beginPath(); ctx.moveTo(0, j * rh); ctx.lineTo(size, j * rh); ctx.stroke();
  }
  // 冰裂纹装饰：斜撑
  ctx.lineWidth = Math.max(2, size / 260);
  ctx.strokeStyle = '#6b4a30';
  for (let i = 0; i < cols; i++) {
    for (let j = 0; j < rows; j += 2) {
      ctx.beginPath();
      ctx.moveTo(i * cw + 4, j * rh + 4);
      ctx.lineTo((i + 1) * cw - 4, (j + 1) * rh - 4);
      ctx.stroke();
    }
  }
  return toTexture(c, { srgb: true });
}

/* ------------------------------------------------------------
   16. 落叶 / 杂物（RGBA 小卡片）
------------------------------------------------------------ */
export function leafLitter(size = 256) {
  const rnd = mulberry32(777);
  const c = newCanvas(size);
  const ctx = ctx2d(c);
  ctx.clearRect(0, 0, size, size);
  for (let i = 0; i < 10; i++) {
    const x = size * (0.15 + rnd() * 0.7), y = size * (0.15 + rnd() * 0.7);
    const s = size * (0.08 + rnd() * 0.14);
    const t = rnd();
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rnd() * Math.PI * 2);
    ctx.beginPath();
    ctx.moveTo(0, -s);
    ctx.bezierCurveTo(s * 0.7, -s * 0.5, s * 0.55, s * 0.5, 0, s);
    ctx.bezierCurveTo(-s * 0.55, s * 0.5, -s * 0.7, -s * 0.5, 0, -s);
    ctx.fillStyle = `rgba(${lerp(96, 158, t)},${lerp(72, 116, t)},${lerp(38, 60, t)},1)`;
    ctx.fill();
    ctx.strokeStyle = `rgba(${lerp(70, 110, t)},${lerp(52, 80, t)},${lerp(28, 42, t)},0.8)`;
    ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(0, -s * 0.9); ctx.lineTo(0, s * 0.9); ctx.stroke();
    ctx.restore();
  }
  return toTexture(c, { srgb: true });
}

/* 接触阴影（软圆斑，用于物体落地） */
export function contactShadow(size = 256) {
  const c = newCanvas(size);
  const ctx = ctx2d(c);
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, 'rgba(0,0,0,0.55)');
  g.addColorStop(0.45, 'rgba(0,0,0,0.34)');
  g.addColorStop(0.75, 'rgba(0,0,0,0.10)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  return toTexture(c, { srgb: true });
}

/* ------------------------------------------------------------
   17. 金属涂装（栏杆 / 灯具）
------------------------------------------------------------ */
export function paintedMetal(size = 512, base = [42, 46, 50]) {
  const rnd = mulberry32(6161);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const rough = grayCanvas(size, 110);
  const rctx = ctx2d(rough);
  fillPixels(color, (x, y, u, v) => {
    const n = fbm2D(u * 12, v * 12, 12, 3, 3);
    const d = (n - 0.5) * 16;
    return [clamp(base[0] + d), clamp(base[1] + d), clamp(base[2] + d)];
  });
  // 掉漆 / 锈点
  for (let i = 0; i < 90; i++) {
    const x = rnd() * size, y = rnd() * size, r = 1 + rnd() * 4;
    cctx.fillStyle = `rgba(120,78,44,${0.05 + rnd() * 0.18})`;
    cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
    rctx.fillStyle = 'rgba(255,255,255,0.6)';
    rctx.beginPath(); rctx.arc(x, y, r * 1.6, 0, Math.PI * 2); rctx.fill();
  }
  return {
    map: toTexture(color, { srgb: true }),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   18. 赤陶红砖墙（国学院主色）
------------------------------------------------------------ */
export function redBrick(size = 1024) {
  const rnd = mulberry32(6412);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 170);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 205);
  const rctx = ctx2d(rough);

  // 1 贴图 = 1.44m：砖 240×60mm → 6 列 × 24 行
  const cols = 6, rows = 24;
  const bw = size / cols, bh = size / rows;

  cctx.fillStyle = '#8d7a6c';       // 灰浆
  cctx.fillRect(0, 0, size, size);
  hctx.fillStyle = 'rgb(70,70,70)';
  hctx.fillRect(0, 0, size, size);

  for (let r = 0; r < rows; r++) {
    const offset = (r % 2) * bw * 0.5;
    for (let c = -1; c <= cols; c++) {
      const x = c * bw + offset + 1.5;
      const y = r * bh + 1.5;
      const t = rnd();
      // 赤陶：偏橙红，随机深浅
      const rr = Math.round(lerp(138, 176, t));
      const gg = Math.round(lerp(58, 82, t));
      const bb = Math.round(lerp(42, 58, t));
      cctx.fillStyle = `rgb(${rr},${gg},${bb})`;
      cctx.fillRect(x, y, bw - 3, bh - 3);
      // 砖面斑驳
      for (let k = 0; k < 6; k++) {
        cctx.fillStyle = rnd() > 0.5
          ? `rgba(255,220,190,${0.02 + rnd() * 0.05})`
          : `rgba(60,30,22,${0.03 + rnd() * 0.07})`;
        cctx.fillRect(x + rnd() * bw, y + rnd() * bh, 2 + rnd() * 14, 1 + rnd() * 3);
      }
      hctx.fillStyle = `rgb(${185 + Math.round(rnd() * 30)},190,190)`;
      hctx.fillRect(x, y, bw - 3, bh - 3);
      rctx.fillStyle = `rgba(${Math.round(lerp(196, 226, rnd()))},0,0,0.5)`;
      rctx.fillRect(x, y, bw - 3, bh - 3);
    }
  }
  // 整体水痕 / 泛碱
  for (let i = 0; i < 26; i++) {
    const x = rnd() * size, y = rnd() * size;
    const g = cctx.createRadialGradient(x, y, 2, x, y, 20 + rnd() * 90);
    g.addColorStop(0, `rgba(226,220,208,${0.03 + rnd() * 0.06})`);
    g.addColorStop(1, 'rgba(226,220,208,0)');
    cctx.fillStyle = g;
    cctx.fillRect(0, 0, size, size);
  }
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 1.6)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   19. 米色山花 / 檐下抹灰（国学院的浅色填充面）
------------------------------------------------------------ */
export function creamPanel(size = 512) {
  const rnd = mulberry32(2233);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 170);
  const hctx = ctx2d(height);
  fillPixels(color, (x, y, u, v) => {
    const n = fbm2D(u * 6, v * 6, 6, 4, 9);
    const f = valueNoise2D(u * 200, v * 200, 200, 41);
    const base = 226 + (n - 0.5) * 16 + (f - 0.5) * 6;
    return [base, base - 12, base - 34];
  });
  // 抹痕 + 轻微污渍
  for (let i = 0; i < 40; i++) {
    cctx.strokeStyle = `rgba(255,255,255,${0.02 + rnd() * 0.04})`;
    cctx.lineWidth = 6 + rnd() * 22;
    cctx.beginPath();
    cctx.arc(rnd() * size, rnd() * size, 40 + rnd() * 160, rnd() * 3, rnd() * 3 + 1);
    cctx.stroke();
  }
  for (let i = 0; i < 14; i++) {
    const x = rnd() * size, y = rnd() * size, r = 6 + rnd() * 40;
    const g = cctx.createRadialGradient(x, y, 1, x, y, r);
    g.addColorStop(0, `rgba(160,150,132,${0.03 + rnd() * 0.05})`);
    g.addColorStop(1, 'rgba(160,150,132,0)');
    cctx.fillStyle = g;
    cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
  }
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 0.7))
  };
}

/* ------------------------------------------------------------
   20. 绿琉璃瓦（筒瓦垄 + 釉面高光）
------------------------------------------------------------ */
export function greenGlazedTile(size = 512) {
  const rnd = mulberry32(9021);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  const height = grayCanvas(size, 120);
  const hctx = ctx2d(height);
  const rough = grayCanvas(size, 90);
  const rctx = ctx2d(rough);

  const cols = 8, rows = 8;
  const cw = size / cols, rh = size / rows;
  cctx.fillStyle = '#2b4a36';
  cctx.fillRect(0, 0, size, size);

  for (let c = 0; c < cols; c++) {
    for (let r = 0; r < rows; r++) {
      const x = c * cw, y = r * rh;
      const t = rnd();
      const g = Math.round(lerp(62, 86, t));
      // 筒瓦：横向圆弧，中间亮、两侧暗
      const grd = cctx.createLinearGradient(x, 0, x + cw, 0);
      grd.addColorStop(0, `rgb(${g * 0.62},${g * 1.12},${g * 0.78})`);
      grd.addColorStop(0.28, `rgb(${g * 0.86},${g * 1.42},${g * 1.0})`);
      grd.addColorStop(0.5, `rgb(${g * 0.98},${g * 1.56},${g * 1.08})`);
      grd.addColorStop(0.75, `rgb(${g * 0.8},${g * 1.3},${g * 0.92})`);
      grd.addColorStop(1, `rgb(${g * 0.58},${g * 1.06},${g * 0.74})`);
      cctx.fillStyle = grd;
      cctx.fillRect(x, y, cw, rh);
      // 瓦当搭接阴影
      const sg = cctx.createLinearGradient(0, y, 0, y + rh * 0.22);
      sg.addColorStop(0, 'rgba(0,0,0,0.45)');
      sg.addColorStop(1, 'rgba(0,0,0,0)');
      cctx.fillStyle = sg;
      cctx.fillRect(x, y, cw, rh * 0.22);

      const hg = hctx.createLinearGradient(x, 0, x + cw, 0);
      hg.addColorStop(0, 'rgb(80,80,80)');
      hg.addColorStop(0.5, 'rgb(240,240,240)');
      hg.addColorStop(1, 'rgb(80,80,80)');
      hctx.fillStyle = hg;
      hctx.fillRect(x, y, cw, rh);
      hctx.fillStyle = 'rgba(20,20,20,0.55)';
      hctx.fillRect(x, y, cw, 2);
      // 釉面：粗糙度低且有变化
      const rv = Math.round(lerp(52, 108, rnd()));
      rctx.fillStyle = `rgba(${rv},${rv},${rv},0.75)`;
      rctx.fillRect(x, y, cw, rh);
    }
  }
  // 釉色深浅斑（烧制色差）
  for (let i = 0; i < 50; i++) {
    const x = rnd() * size, y = rnd() * size, r = 8 + rnd() * 40;
    cctx.fillStyle = rnd() > 0.5
      ? `rgba(120,180,130,${0.03 + rnd() * 0.06})`
      : `rgba(30,60,40,${0.03 + rnd() * 0.07})`;
    cctx.beginPath(); cctx.arc(x, y, r, 0, Math.PI * 2); cctx.fill();
  }
  return {
    map: toTexture(color, { srgb: true }),
    normalMap: toTexture(heightToNormal(height, 2.8)),
    roughnessMap: toTexture(rough)
  };
}

/* ------------------------------------------------------------
   21. 汉白玉 / 白色石栏板
------------------------------------------------------------ */
export function whiteStone(size = 512) {
  const rnd = mulberry32(3377);
  const color = newCanvas(size);
  const cctx = ctx2d(color);
  fillPixels(color, (x, y, u, v) => {
    const n = fbm2D(u * 8, v * 8, 8, 4, 61);
    const base = 226 + (n - 0.5) * 14;
    return [base, base - 2, base - 8];
  });
  for (let i = 0; i < 40; i++) {
    cctx.strokeStyle = `rgba(150,150,145,${0.04 + rnd() * 0.08})`;
    cctx.lineWidth = 0.8;
    cctx.beginPath();
    const x = rnd() * size, y = rnd() * size;
    cctx.moveTo(x, y);
    cctx.lineTo(x + (rnd() - 0.5) * 60, y + (rnd() - 0.5) * 60);
    cctx.stroke();
  }
  return { map: toTexture(color, { srgb: true }) };
}
