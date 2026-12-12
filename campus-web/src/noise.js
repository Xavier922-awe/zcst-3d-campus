// 可平铺的程序化噪声库（periodic value noise / fbm / voronoi / worley）
export function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// 周期性 hash：ix,iy 在 [0,period) 内循环，保证纹理无缝
function hash2(ix, iy, period, seed) {
  let x = ix % period; if (x < 0) x += period;
  let y = iy % period; if (y < 0) y += period;
  let h = x * 374761393 + y * 668265263 + seed * 1442695041;
  h = (h ^ (h >>> 13)) * 1274126177;
  h = h ^ (h >>> 16);
  return ((h >>> 0) % 100000) / 100000;
}

function smooth(t) { return t * t * (3 - 2 * t); }

export function valueNoise2D(x, y, period, seed) {
  const x0 = Math.floor(x), y0 = Math.floor(y);
  const fx = x - x0, fy = y - y0;
  const a = hash2(x0, y0, period, seed);
  const b = hash2(x0 + 1, y0, period, seed);
  const c = hash2(x0, y0 + 1, period, seed);
  const d = hash2(x0 + 1, y0 + 1, period, seed);
  const u = smooth(fx), v = smooth(fy);
  return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v;
}

// 分形叠加，保持周期（每层 period 翻倍）
export function fbm2D(x, y, basePeriod, octaves, seed, gain = 0.5, lacunarity = 2) {
  let sum = 0, amp = 0.5, norm = 0, p = basePeriod, f = 1;
  for (let i = 0; i < octaves; i++) {
    sum += amp * valueNoise2D(x * f, y * f, p, seed + i * 37);
    norm += amp;
    amp *= gain; f *= lacunarity; p *= lacunarity;
  }
  return sum / norm;
}

// 周期性 Worley / 细胞噪声：返回 [F1, F2] 距离（归一化到 0..1 附近）
export function worley2D(x, y, period, seed) {
  const xi = Math.floor(x), yi = Math.floor(y);
  let f1 = 9, f2 = 9;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      const cx = xi + dx, cy = yi + dy;
      const r1 = hash2(cx, cy, period, seed);
      const r2 = hash2(cx, cy, period, seed + 91);
      const px = cx + 0.15 + 0.7 * r1;
      const py = cy + 0.15 + 0.7 * r2;
      const d = Math.hypot(x - px, y - py);
      if (d < f1) { f2 = f1; f1 = d; } else if (d < f2) { f2 = d; }
    }
  }
  return [f1, f2];
}

// 一维条带噪声（用于木纹、竹节）
export function stripe1D(x, period, seed, octaves = 4) {
  let v = 0, amp = 0.5, p = period, f = 1, norm = 0;
  for (let i = 0; i < octaves; i++) {
    v += amp * valueNoise2D(x * f, 0.37 * f, p, seed + i * 13);
    norm += amp; amp *= 0.5; f *= 2; p *= 2;
  }
  return v / norm;
}

// 颜色工具
export function mixColor(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}
export function clamp(v, a = 0, b = 1) { return v < a ? a : v > b ? b : v; }
export function smoothstep(e0, e1, x) {
  const t = clamp((x - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
}
