import * as THREE from 'three';
import { MAT } from './materials.js';
import { B, CYL, PLANE, TILE } from './campus.js';
import { boxUV, planeUV, cylUV, merge, pondShape, ribbonGeometry } from './geo.js';
import { signPlaque } from './textures.js';
import { mulberry32 } from './noise.js';
import {
  buildBambooCluster, buildTree, buildShrub, buildLantern,
  buildBench, buildBin, buildSign, buildBike, buildLitter, addWind
} from './props.js';

/* ============================================================
   珠海科技学院 · 国学院园区（按实景照片重建）
   主色：赤陶红砖 + 米色山花 + 绿琉璃瓦 + 深色木构
   ============================================================ */

// 注意：MAT 在 buildMaterials() 后才可用，这里用 getter 延迟取
const RED = () => MAT.brick;
const CREAM = () => MAT.cream;
const TILE_G = () => MAT.roofGreen;
const STONE_W = () => MAT.whiteStone;
const ROOF = () => MAT.roofGreenDS;

/* ---------------- 屋面几何 ---------------- */
// 四坡顶（带起翘）：w×d 平面，h 举高，over 出檐，lift 角部起翘
function hipRoofGeo(w, d, h, over, lift, seg = 10) {
  const hw = w / 2 + over, hd = d / 2 + over;
  const ridge = Math.max(0, (w - d) / 2);
  const pos = [], uv = [], idx = [];
  const apexA = [-ridge, h, 0], apexB = [ridge, h, 0];

  // 四条檐边采样点（顺时针）
  const edge = [];
  const corners = [
    [-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]
  ];
  for (let s = 0; s < 4; s++) {
    const a = corners[s], b = corners[(s + 1) % 4];
    for (let i = 0; i < seg; i++) {
      const t = i / seg;
      const x = a[0] + (b[0] - a[0]) * t;
      const z = a[1] + (b[1] - a[1]) * t;
      const y = lift * Math.pow(Math.abs(2 * t - 1), 2.2);
      edge.push([x, y, z]);
    }
  }
  // 顶点：0,1 = 脊两端；其余 = 檐口环
  pos.push(...apexA, ...apexB);
  edge.forEach(p => pos.push(...p));
  uv.push(0, 0, 1, 0);
  edge.forEach((p, i) => uv.push(p[0] / 1.8, (p[2] + p[1]) / 1.8));

  const N = edge.length;
  for (let i = 0; i < N; i++) {
    const a = 2 + i, b = 2 + ((i + 1) % N);
    const zc = (pos[a * 3 + 2] + pos[b * 3 + 2]) / 2;
    // 用脊的哪一端：靠近 +x 用 apexB
    const ap = zc > 0 ? 0 : 1;
    if (pos[a * 3] < pos[b * 3]) idx.push(ap, a, b);
    else idx.push(ap, b, a);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

// 双坡顶（悬山），沿 X 展开，前坡朝 +Z
function gableRoofGeo(w, d, h, over, lift, segX = 24, segZ = 8) {
  const pos = [], uv = [], idx = [];
  const hw = w / 2 + over, hd = d / 2 + over;
  const push = (x, y, z) => { pos.push(x, y, z); uv.push(x / 1.8, (z + y) / 1.8); };
  for (const sign of [1, -1]) {
    const base = pos.length / 3;
    for (let j = 0; j <= segZ; j++) {
      const t = j / segZ;
      for (let i = 0; i <= segX; i++) {
        const u = i / segX;
        const x = -hw + 2 * hw * u;
        const z = sign * (hd - (hd) * t);
        // 举折：越靠近脊越陡
        const y = h * Math.pow(t, 0.86);
        // 角部起翘
        const corner = Math.pow(Math.abs(2 * u - 1), 3) * Math.pow(1 - t, 2) * lift;
        push(x, y + corner, z);
      }
    }
    for (let j = 0; j < segZ; j++) {
      for (let i = 0; i < segX; i++) {
        const a = base + j * (segX + 1) + i;
        const b = a + 1, c = a + segX + 1, dd = c + 1;
        if (sign > 0) idx.push(a, c, b, b, c, dd);
        else idx.push(a, b, c, b, dd, c);
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

function addRoof(parent, geo, y, mat = ROOF(), x = 0, z = 0) {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}

// 正脊 + 端部起翘
function ridgeCap(parent, w, y, z = 0, h = 0.42) {
  B(parent, TILE_G(), w, h, 0.5, 0, y, z, { tile: 1.2 });
  B(parent, MAT.tileCap, w + 0.2, 0.08, 0.6, 0, y + h / 2, z, { tile: 1 });
  for (const s of [-1, 1]) {
    const tail = B(parent, MAT.tileCap, 0.3, h * 1.1, 0.34, s * (w / 2), y + h * 0.6, z, { tile: 1 });
    tail.rotation.z = -s * 0.55;
  }
}

/* ============================================================
   正心楼：五层红砖教学楼 + 西端五重塔
   ============================================================ */
function buildZhengxin(root, meta) {
  const g = new THREE.Group();
  g.name = 'zhengxin';
  root.add(g);

  const W = 96, D = 20, Z0 = -28;
  const frontZ = Z0 + D / 2;      // -18
  const floors = 5, fh = 3.9;
  const baseY = 0.9;
  const topY = baseY + floors * fh;   // 20.4

  // 台基
  B(g, MAT.stone, W + 3, baseY, D + 3, 0, baseY / 2, Z0, { tile: TILE.stone });
  B(g, MAT.stone, W + 3.4, 0.12, D + 3.4, 0, baseY + 0.06, Z0, { tile: TILE.stone });

  // 主体体量
  B(g, RED(), W, floors * fh, D, 0, baseY + floors * fh / 2, Z0, { tile: 1.44 });
  // 楼层线脚（米色）
  for (let i = 1; i <= floors; i++) {
    B(g, CREAM(), W + 0.16, 0.22, D + 0.16, 0, baseY + i * fh - 0.11, Z0, { tile: 3.0 });
  }
  // 竖向米色壁柱（4 道）
  for (const x of [-40, -14, 14, 40]) {
    B(g, CREAM(), 2.2, floors * fh, 0.36, x, baseY + floors * fh / 2, frontZ + 0.14, { tile: 3.0 });
    B(g, CREAM(), 2.2, floors * fh, 0.36, x, baseY + floors * fh / 2, Z0 - D / 2 - 0.14, { tile: 3.0 });
  }

  // 立面窗带（2-5 层）
  for (let i = 1; i < floors; i++) {
    const y = baseY + i * fh + fh * 0.52;
    const h = fh * 0.62;
    for (let b = 0; b < 12; b++) {
      const bx = -W / 2 + 4 + b * 8;
      const w = 6.4;
      // 窗洞底（深色）
      B(g, MAT.interior, w, h, 0.08, bx, y, frontZ + 0.01, { tile: 1, cast: false });
      // 玻璃
      const gl = PLANE(g, MAT.glass, w, h, bx, y, frontZ + 0.06, { tile: 1, cast: false });
      gl.renderOrder = 1;
      // 窗框
      B(g, MAT.frame, w + 0.14, 0.1, 0.14, bx, y + h / 2, frontZ + 0.08, { tile: 1, cast: false });
      B(g, MAT.frame, w + 0.14, 0.1, 0.14, bx, y - h / 2, frontZ + 0.08, { tile: 1, cast: false });
      for (let k = 0; k <= 3; k++) {
        B(g, MAT.frame, 0.07, h, 0.12, bx - w / 2 + w * k / 3, y, frontZ + 0.08, { tile: 1, cast: false });
      }
      // 窗套：外凸 0.18，形成真实阴影线
      B(g, CREAM(), w + 0.5, 0.18, 0.34, bx, y + h / 2 + 0.1, frontZ + 0.05, { tile: 3.0 });
      B(g, CREAM(), w + 0.5, 0.16, 0.4, bx, y - h / 2 - 0.08, frontZ + 0.05, { tile: 3.0 });
      B(g, CREAM(), 0.18, h + 0.36, 0.34, bx - w / 2 - 0.16, y, frontZ + 0.05, { tile: 3.0 });
      B(g, CREAM(), 0.18, h + 0.36, 0.34, bx + w / 2 + 0.16, y, frontZ + 0.05, { tile: 3.0 });
      // 背立面
      B(g, MAT.interior, w, h, 0.08, bx, y, Z0 - D / 2 - 0.01, { tile: 1, cast: false });
    }
  }

  // 首层柱廊
  const colY = baseY;
  for (let i = 0; i <= 24; i++) {
    const x = -W / 2 + i * (W / 24);
    B(g, RED(), 0.62, fh - 0.2, 0.62, x, colY + (fh - 0.2) / 2, frontZ + 2.0, { tile: 1.44 });
    B(g, MAT.stone, 0.78, 0.18, 0.78, x, colY + 0.09, frontZ + 2.0, { tile: TILE.stone });
  }
  // 柱廊顶板 + 绿瓦小檐
  B(g, CREAM(), W + 0.4, 0.5, 2.4, 0, colY + fh - 0.25, frontZ + 1.1, { tile: 3.0 });
  const pentGeo = gableRoofGeo(W + 1.2, 2.6, 0.9, 0.5, 0.35, 30, 4);
  const pent = addRoof(g, pentGeo, colY + fh - 0.05, ROOF(), 0, frontZ + 1.1);
  pent.rotation.x = 0; // 前坡朝 +Z
  // 首层玻璃
  B(g, MAT.interior, W - 1, fh - 0.6, 0.2, 0, colY + fh / 2 - 0.1, frontZ - 0.2, { tile: 1, cast: false });
  const g0 = PLANE(g, MAT.glass, W - 1, fh - 0.7, 0, colY + fh / 2 - 0.1, frontZ - 0.08, { tile: 1, cast: false });
  g0.renderOrder = 1;
  for (let i = 0; i <= 24; i++) {
    const x = -W / 2 + i * (W / 24);
    B(g, MAT.frame, 0.1, fh - 0.6, 0.12, x, colY + fh / 2 - 0.1, frontZ - 0.06, { tile: 1, cast: false });
  }

  // 入口门斗（中间三开间，略突出）
  B(g, CREAM(), 16, 4.2, 2.6, 0, baseY + 2.1, frontZ + 2.4, { tile: 3.0 });
  const doorGlass = PLANE(g, MAT.glass, 12, 3.4, 0, baseY + 1.8, frontZ + 3.72, { tile: 1, cast: false });
  doorGlass.renderOrder = 2;
  for (let k = -2; k <= 2; k++) {
    B(g, MAT.frame, 0.12, 3.4, 0.14, k * 3, baseY + 1.8, frontZ + 3.74, { tile: 1, cast: false });
  }
  // 门斗雨棚
  const porchRoof = addRoof(g, gableRoofGeo(18, 3.4, 1.1, 0.6, 0.4, 16, 4), baseY + 4.25);
  porchRoof.position.z = frontZ + 2.4;
  // 匾额
  const plq = signPlaque('正心楼', { w: 2048, h: 600, bg: '#3a2a1c', fg: '#e0c07a', font: '700 300px "KaiTi","STKaiti",serif', sub: 'ZHENGXIN BUILDING' });
  const plqMat = MAT.plaque.clone(); plqMat.map = plq;
  PLANE(g, plqMat, 4.6, 1.35, 0, baseY + 5.35, frontZ + 2.45, { tile: 1 });
  B(g, MAT.timber, 4.9, 1.55, 0.12, 0, baseY + 5.35, frontZ + 2.38, { tile: TILE.woodDark });

  /* ---- 屋面：主脊 + 三段前出山花 ---- */
  const roofBase = topY + 0.2;
  const mainRoof = addRoof(g, gableRoofGeo(W + 3, D + 3, 5.4, 0.2, 0.55, 36, 10), roofBase, ROOF(), 0, Z0);
  // 檐口封檐板（前后）+ 檐下暗带（模拟挑檐投影）
  for (const zs of [1, -1]) {
    const ez = Z0 + zs * (D / 2 + 1.6);
    B(g, MAT.timber, W + 3.2, 0.34, 0.16, 0, roofBase - 0.16, ez, { tile: TILE.woodDark });
    B(g, MAT.timber, W + 3.2, 0.5, 0.08, 0, roofBase - 0.58, ez - zs * 0.12, { tile: TILE.woodDark, cast: false });
  }
  ridgeCap(g, W + 3.4, roofBase + 5.4, Z0, 0.5);

  // 前出抱厦（十字脊）：沿立面 4 处，米色山花 + 深木交叉撑
  for (const cx of [-30, -2, 26, 46]) {
    const gw = 15, gd = 13;
    const geo = gableRoofGeo(gw, gd, 5.0, 0.5, 0.5, 14, 8);
    geo.rotateY(Math.PI / 2);
    addRoof(g, geo, roofBase - 0.1, ROOF(), cx, frontZ - gd / 2 + 2.6);

    // 山花三角面（朝向 +Z）
    const shp = new THREE.Shape();
    shp.moveTo(-gd / 2, 0);
    shp.lineTo(gd / 2, 0);
    shp.lineTo(0, 5.0);
    shp.closePath();
    const sm = new THREE.Mesh(new THREE.ShapeGeometry(shp), CREAM());
    sm.position.set(cx, roofBase - 0.1, frontZ + 2.65);
    sm.castShadow = true; sm.receiveShadow = true;
    g.add(sm);

    // 深木横梁 + 交叉撑
    B(g, MAT.timber, gd + 0.4, 0.34, 0.18, cx, roofBase + 0.15, frontZ + 2.72, { tile: TILE.woodDark, cast: false });
    for (const ss of [-1, 1]) {
      const dg = B(g, MAT.timber, 0.26, 5.0, 0.18, cx, roofBase + 2.2, frontZ + 2.72, { tile: TILE.woodDark, cast: false });
      dg.rotation.z = ss * 0.62;
    }
    // 抱厦檐口封板
    B(g, MAT.timber, 0.2, 0.3, gd + 1.0, cx - gw / 2 + 0.1, roofBase + 0.05, frontZ - gd / 2 + 2.6, { tile: TILE.woodDark, cast: false });
    B(g, MAT.timber, 0.2, 0.3, gd + 1.0, cx + gw / 2 - 0.1, roofBase + 0.05, frontZ - gd / 2 + 2.6, { tile: TILE.woodDark, cast: false });
  }

  /* ---- 西端五重塔 ---- */
  const TX = -W / 2 - 7;      // 西端外侧
  const TZ = Z0;
  const towerBase = baseY;
  // 塔基座
  B(g, MAT.stone, 18, 1.6, 18, TX, 0.8, TZ, { tile: TILE.stone });
  B(g, MAT.stone, 18.4, 0.14, 18.4, TX, 1.66, TZ, { tile: TILE.stone });
  // 首层柱廊
  for (let i = 0; i < 4; i++) {
    const a = i * Math.PI / 2 + Math.PI / 4;
    for (const s of [-1, 1]) {
      const px = TX + Math.cos(a) * 6.8 * s, pz = TZ + Math.sin(a) * 6.8 * s;
      CYL(g, RED(), 0.3, 0.34, 4.2, px, towerBase + 2.1, pz, { seg: 10, tile: 1.44 });
    }
  }
  B(g, RED(), 13, 5.0, 13, TX, towerBase + 2.5, TZ, { tile: 1.44 });

  let ty = towerBase + 5.0;
  let size = 13;
  for (let t = 0; t < 5; t++) {
    // 塔身
    const h = t === 0 ? 5.0 : 4.8;
    B(g, RED(), size, h, size, TX, ty + h / 2, TZ, { tile: 1.44 });
    // 每面窗
    for (const zs of [1, -1]) {
      const ww = size * 0.34, wh = h * 0.38;
      B(g, MAT.interior, ww, wh, 0.1, TX, ty + h * 0.58, TZ + zs * (size / 2 + 0.02), { tile: 1, cast: false });
      B(g, MAT.frame, ww + 0.18, 0.12, 0.14, TX, ty + h * 0.58 + wh / 2, TZ + zs * (size / 2 + 0.05), { tile: 1, cast: false });
      B(g, MAT.frame, ww + 0.18, 0.12, 0.14, TX, ty + h * 0.58 - wh / 2, TZ + zs * (size / 2 + 0.05), { tile: 1, cast: false });
      B(g, MAT.frame, 0.1, wh, 0.12, TX, ty + h * 0.58, TZ + zs * (size / 2 + 0.05), { tile: 1, cast: false });
      for (const xs of [-1, 1]) {
        B(g, MAT.frame, 0.1, wh, 0.12, TX + xs * ww / 2, ty + h * 0.58, TZ + zs * (size / 2 + 0.05), { tile: 1, cast: false });
      }
    }
    // 平座 + 木栏杆
    B(g, MAT.timber, size + 0.9, 0.18, size + 0.9, TX, ty + h + 0.09, TZ, { tile: TILE.woodDark });
    for (let k = 0; k < 4; k++) {
      const side = k % 2 === 0 ? 1 : -1;
      const off = (size + 0.9) / 2;
      const rot = k < 2 ? 0 : Math.PI / 2;
      const bx = rot ? TX + side * off : TX;
      const bz = rot ? TZ : TZ + side * off;
      const rl = B(g, MAT.timber, size + 0.9, 0.09, 0.09, bx, ty + h + 0.95, bz, { tile: TILE.woodDark, ry: rot, cast: false });
      for (let n = -7; n <= 7; n++) {
        const dx = rot ? 0 : n * (size + 0.7) / 14;
        const dz = rot ? n * (size + 0.7) / 14 : 0;
        B(g, MAT.timber, 0.07, 0.85, 0.07, bx + dx, ty + h + 0.55, bz + dz, { tile: TILE.woodDark, cast: false });
      }
    }
    // 腰檐
    const roofY = ty + h + 0.02;
    addRoof(g, hipRoofGeo(size + 1.0, size + 1.0, 1.7, 1.0, 0.62, 8), roofY, ROOF(), TX, TZ);
    // 檐底（厚檐效果）
    addRoof(g, hipRoofGeo(size + 0.98, size + 0.98, 1.55, 1.0, 0.62, 8), roofY - 0.3, MAT.timber, TX, TZ);
    B(g, CREAM(), size + 0.24, 0.28, size + 0.24, TX, roofY - 0.16, TZ, { tile: 3.0, cast: false });
    // 檐口封板（四面）+ 瓦口
    const eo = (size + 1.0) / 2 + 0.95;
    for (const zs of [1, -1]) {
      B(g, MAT.timber, size + 2.6, 0.34, 0.18, TX, roofY - 0.16, TZ + zs * eo, { tile: TILE.woodDark, cast: false });
      B(g, MAT.tileCap, size + 2.8, 0.1, 0.3, TX, roofY - 0.02, TZ + zs * eo, { tile: 1, cast: false });
    }
    for (const xs of [1, -1]) {
      B(g, MAT.timber, 0.18, 0.34, size + 2.6, TX + xs * eo, roofY - 0.16, TZ, { tile: TILE.woodDark, cast: false });
      B(g, MAT.tileCap, 0.3, 0.1, size + 2.8, TX + xs * eo, roofY - 0.02, TZ, { tile: 1, cast: false });
    }
    // 转角立柱
    for (const xs of [1, -1]) for (const zs of [1, -1]) {
      CYL(g, MAT.timber, 0.13, 0.13, h, TX + xs * (size / 2 + 0.02), ty + h / 2, TZ + zs * (size / 2 + 0.02), { seg: 8, tile: TILE.woodDark });
    }
    B(g, MAT.tileCap, size + 2.2, 0.14, 0.22, TX, roofY + 0.04, TZ + (size + 1.0) / 2 + 1.0, { tile: 1, cast: false });
    ty = roofY + 1.45;
    size *= 0.93;
  }
  // 塔顶
  addRoof(g, hipRoofGeo(size + 1.6, size + 1.6, 4.6, 1.8, 0.8, 10), ty + 0.2, ROOF(), TX, TZ);
  B(g, MAT.tileCap, 0.34, 0.34, 0.34, TX, ty + 5.0, TZ, { tile: 1 });
  CYL(g, MAT.tileCap, 0.1, 0.18, 1.6, TX, ty + 5.8, TZ, { seg: 8, tile: 1 });

  meta.towerPos = new THREE.Vector3(TX, ty, TZ);
  meta.zhengxin = g;
  return g;
}

/* ============================================================
   学术交流中心：中轴对称 + 中央门廊 + 两侧山墙
   ============================================================ */
function buildExchange(root, meta) {
  const g = new THREE.Group();
  g.name = 'exchange';
  g.position.set(66, 0, -4);
  root.add(g);

  const W = 34, D = 20, H = 13.5;
  B(g, MAT.stone, W + 3, 0.8, D + 3, 0, 0.4, 0, { tile: TILE.stone });
  // 主体
  B(g, RED(), W, H, D, 0, 0.8 + H / 2, 0, { tile: 1.44 });
  // 两翼山墙屋面（前后坡）
  for (const s of [-1, 1]) {
    const cx = s * 11;
    const roof = addRoof(g, gableRoofGeo(12, D + 2.4, 3.2, 1.0, 0.5, 12, 6), 0.8 + H, ROOF(), cx, 0);
    // 山花
    const shp = new THREE.Shape();
    shp.moveTo(-6, 0); shp.lineTo(6, 0); shp.lineTo(0, 3.4); shp.closePath();
    const sm = new THREE.Mesh(new THREE.ShapeGeometry(shp), CREAM());
    sm.position.set(cx, 0.8 + H, D / 2 + 0.2);
    sm.castShadow = true;
    g.add(sm);
    // 山花木构
    B(g, MAT.timber, 12, 0.3, 0.14, cx, 0.8 + H + 0.15, D / 2 + 0.28, { tile: TILE.woodDark, cast: false });
    for (const ss of [-1, 1]) {
      const dg = B(g, MAT.timber, 0.24, 3.6, 0.14, cx, 0.8 + H + 1.6, D / 2 + 0.28, { tile: TILE.woodDark, cast: false });
      dg.rotation.z = ss * 0.6;
    }
    B(g, MAT.timber, 12, 0.24, 0.14, cx, 0.8 + H + 3.0, D / 2 + 0.28, { tile: TILE.woodDark, cast: false });
    // 圆形窗（左翼）
    if (s < 0) {
      CYL(g, MAT.frame, 1.0, 1.0, 0.2, cx, 0.8 + H * 0.62, D / 2 + 0.12, { seg: 24, rx: Math.PI / 2, tile: 1, cast: false });
    }
  }
  // 中央门廊（橙色梁架 + 白柱）
  const pw = 12;
  B(g, MAT.timberOrange, pw + 2, 0.6, 3.4, 0, 0.8 + H * 0.62, D / 2 + 1.4, { tile: 1 });
  for (const s of [-1, 1]) {
    CYL(g, MAT.whiteStone, 0.42, 0.46, 8.6, s * 4.4, 0.8 + 4.3, D / 2 + 2.2, { seg: 16, tile: 2 });
  }
  // 门廊顶（橙色山花）
  const portico = addRoof(g, gableRoofGeo(pw + 3, 5.2, 2.6, 0.9, 0.6, 12, 5), 0.8 + 8.6, ROOF(), 0, D / 2 + 0.9);
  const shp2 = new THREE.Shape();
  shp2.moveTo(-6.5, 0); shp2.lineTo(6.5, 0); shp2.lineTo(0, 2.6); shp2.closePath();
  const pm = new THREE.Mesh(new THREE.ShapeGeometry(shp2), MAT.timberOrange);
  pm.position.set(0, 0.8 + 8.6, D / 2 + 3.6);
  g.add(pm);
  // 玻璃门
  const dg2 = PLANE(g, MAT.glass, 10, 7.2, 0, 0.8 + 3.6, D / 2 + 0.1, { tile: 1, cast: false });
  dg2.renderOrder = 2;
  for (let k = -2; k <= 2; k++) B(g, MAT.frame, 0.14, 7.2, 0.16, k * 2.5, 0.8 + 3.6, D / 2 + 0.16, { tile: 1, cast: false });
  // 匾额
  const plq = signPlaque('学术交流中心', { w: 2048, h: 512, bg: '#8a3a26', fg: '#f0d79a', font: '700 220px "KaiTi","STKaiti",serif' });
  const pm2 = MAT.plaque.clone(); pm2.map = plq;
  PLANE(g, pm2, 7.0, 1.75, 0, 0.8 + 9.4, D / 2 + 3.65, { tile: 1 });
  // 台阶
  for (let i = 0; i < 4; i++) {
    B(g, MAT.stone, 14, 0.16, 1.0 - i * 0.2, 0, 0.08 + i * 0.16, D / 2 + 3.6 + i * 0.9, { tile: TILE.stone });
  }

  meta.exchange = g;
  return g;
}

/* ============================================================
   教师办公楼：四层红砖 + 米色檐口
   ============================================================ */
function buildOffice(root, meta) {
  const g = new THREE.Group();
  g.name = 'office';
  g.position.set(-98, 0, -4);
  g.rotation.y = 0.10;
  root.add(g);

  const W = 46, D = 16, floors = 4, fh = 3.6;
  const H = floors * fh;
  B(g, MAT.stone, W + 2, 0.7, D + 2, 0, 0.35, 0, { tile: TILE.stone });
  B(g, RED(), W, H, D, 0, 0.7 + H / 2, 0, { tile: 1.44 });
  // 檐口米色带
  B(g, CREAM(), W + 0.3, 0.7, D + 0.3, 0, 0.7 + H - 0.35, 0, { tile: 3.0 });
  // 楼层线脚
  for (let i = 1; i < floors; i++) {
    B(g, CREAM(), W + 0.16, 0.26, D + 0.16, 0, 0.7 + i * fh - 0.13, 0, { tile: 3.0 });
  }
  // 窗
  for (let i = 0; i < floors; i++) {
    const y = 0.7 + i * fh + fh * 0.55;
    for (let b = 0; b < 10; b++) {
      const bx = -W / 2 + 3.4 + b * 4.6;
      const w = 3.4, h = fh * 0.6;
      B(g, MAT.interior, w, h, 0.08, bx, y, D / 2 + 0.01, { tile: 1, cast: false });
      const gl = PLANE(g, MAT.glass, w, h, bx, y, D / 2 + 0.06, { tile: 1, cast: false });
      gl.renderOrder = 1;
      B(g, MAT.frame, w + 0.12, 0.09, 0.12, bx, y + h / 2, D / 2 + 0.08, { tile: 1, cast: false });
      B(g, MAT.frame, w + 0.12, 0.09, 0.12, bx, y - h / 2, D / 2 + 0.08, { tile: 1, cast: false });
      B(g, MAT.frame, 0.07, h, 0.1, bx, y, D / 2 + 0.08, { tile: 1, cast: false });
      B(g, CREAM(), w + 0.44, 0.16, 0.3, bx, y + h / 2 + 0.09, D / 2 + 0.05, { tile: 3.0 });
      B(g, CREAM(), w + 0.44, 0.14, 0.36, bx, y - h / 2 - 0.07, D / 2 + 0.05, { tile: 3.0 });
    }
  }
  // 屋面
  const roof = addRoof(g, gableRoofGeo(W + 2.4, D + 2.4, 3.6, 1.0, 0.45, 20, 8), 0.7 + H);
  ridgeCap(g, W + 2.6, 0.7 + H + 3.6, 0, 0.4);

  meta.office = g;
  return g;
}

/* ============================================================
   场地：广场 + 莲花池 + 弧形栈道 + 汉白玉栏板 + 驳岸石
   ============================================================ */
function buildSite(root, meta) {
  const site = new THREE.Group();
  site.name = 'site';
  root.add(site);

  const PW = 52, PD = 26, PCX = 0, PCZ = 6;

  // 远景地面（环形）
  const farShape = new THREE.Shape();
  farShape.moveTo(-320, -320); farShape.lineTo(320, -320);
  farShape.lineTo(320, 320); farShape.lineTo(-320, 320); farShape.closePath();
  const farHole = new THREE.Path();
  farHole.moveTo(-70, -46); farHole.lineTo(-70, 42);
  farHole.lineTo(70, 42); farHole.lineTo(70, -46); farHole.closePath();
  farShape.holes.push(farHole);
  const farGeo = new THREE.ShapeGeometry(farShape, 2);
  farGeo.rotateX(-Math.PI / 2);
  {
    const uv = farGeo.attributes.uv, pp = farGeo.attributes.position;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, pp.getX(i) / 14, pp.getZ(i) / 14);
    uv.needsUpdate = true;
  }
  const far = new THREE.Mesh(farGeo, new THREE.MeshStandardMaterial({ color: 0x44503a, roughness: 0.98 }));
  far.position.set(0, -0.04, 0);
  far.receiveShadow = true;
  site.add(far);

  // 广场铺装（挖水池洞）
  const shape = new THREE.Shape();
  shape.moveTo(-70, -46); shape.lineTo(70, -46);
  shape.lineTo(70, 42); shape.lineTo(-70, 42); shape.closePath();
  const hole = pondShape(PW + 4, PD + 4, 1.2).getPoints(80)
    .map(p => new THREE.Vector2(p.x + PCX, -(p.y + PCZ))).reverse();
  shape.holes.push(new THREE.Path(hole));
  const geo = new THREE.ShapeGeometry(shape, 4);
  geo.rotateX(-Math.PI / 2);
  {
    const uv = geo.attributes.uv, pp = geo.attributes.position;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, pp.getX(i) / TILE.paving, pp.getZ(i) / TILE.paving);
    uv.needsUpdate = true;
  }
  const pave = new THREE.Mesh(geo, MAT.paving);
  pave.position.set(0, 0, 0);
  pave.receiveShadow = true;
  site.add(pave);

  // 正心楼前平台 + 台阶
  B(site, MAT.stone, 100, 0.3, 3.2, 0, 0.15, -16.2, { tile: TILE.stone });
  for (let i = 0; i < 3; i++) {
    B(site, MAT.stone, 14, 0.15, 0.8, 0, 0.075 + i * 0.15, -14.2 - i * 0.8, { tile: TILE.stone });
  }
  // 广场石材分隔带（对照实景的深浅铺装）
  for (let i = 0; i < 6; i++) {
    B(site, MAT.stoneRed, 120, 0.02, 0.9, 0, 0.012, -10 + i * 7.2, { tile: TILE.stone, cast: false });
  }

  meta.pondSpec = { PW, PD, PCX, PCZ };
  return site;
}

function buildPond(root, meta) {
  const g = new THREE.Group();
  g.name = 'pond';
  root.add(g);
  const { PW, PD, PCX, PCZ } = meta.pondSpec;
  const waterY = -0.45;
  const shape = pondShape(PW, PD, 1.2);

  // 池底
  const bottomGeo = new THREE.ShapeGeometry(shape, 64);
  bottomGeo.rotateX(-Math.PI / 2);
  const bottom = new THREE.Mesh(bottomGeo, new THREE.MeshStandardMaterial({ color: 0x2a352c, roughness: 0.95 }));
  bottom.position.set(PCX, -1.6, PCZ);
  bottom.receiveShadow = true;
  g.add(bottom);

  // 驳岸（石砌）
  const ringShape = new THREE.Shape(pondShape(PW + 2.2, PD + 2.2, 1.2).getPoints(80));
  ringShape.holes.push(new THREE.Path(pondShape(PW, PD, 1.2).getPoints(80).reverse()));
  const ringGeo = new THREE.ExtrudeGeometry(ringShape, { depth: 1.2, bevelEnabled: false, curveSegments: 40 });
  ringGeo.rotateX(-Math.PI / 2);
  {
    const uv = ringGeo.attributes.uv, pp = ringGeo.attributes.position;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, pp.getX(i) / TILE.stone, pp.getZ(i) / TILE.stone);
    uv.needsUpdate = true;
  }
  const ring = new THREE.Mesh(ringGeo, MAT.stone);
  ring.position.set(PCX, waterY, PCZ);
  ring.castShadow = true; ring.receiveShadow = true;
  g.add(ring);

  // 驳岸压顶
  const copShape = new THREE.Shape(pondShape(PW + 3.0, PD + 3.0, 1.2).getPoints(80));
  copShape.holes.push(new THREE.Path(pondShape(PW + 0.7, PD + 0.7, 1.2).getPoints(80).reverse()));
  const copGeo = new THREE.ExtrudeGeometry(copShape, { depth: 0.16, bevelEnabled: false, curveSegments: 40 });
  copGeo.rotateX(-Math.PI / 2);
  const cop = new THREE.Mesh(copGeo, MAT.stone);
  cop.position.set(PCX, 0.08, PCZ);
  cop.castShadow = true; cop.receiveShadow = true;
  g.add(cop);

  meta.pond = { center: new THREE.Vector3(PCX, waterY, PCZ), shape, waterY, size: [PW, PD] };
  return g;
}

function buildBoardwalk(root, meta) {
  const g = new THREE.Group();
  g.name = 'boardwalk';
  root.add(g);
  const { PCX, PCZ } = meta.pondSpec;
  // 弧形栈道贴着水池西/南岸
  const CX = PCX - 4, CZ = PCZ - 12, R = 22;
  const a0 = THREE.MathUtils.degToRad(18), a1 = THREE.MathUtils.degToRad(128);
  const pts = [];
  const N = 48;
  for (let i = 0; i <= N; i++) {
    const t = i / N, a = a0 + (a1 - a0) * t;
    pts.push(new THREE.Vector3(CX + Math.cos(a) * R, 0, CZ + Math.sin(a) * R));
  }
  const deck = ribbonGeometry(pts, 2.6, 0.24, 0.09);
  const duv = deck.attributes.uv, dpos = deck.attributes.position;
  for (let i = 0; i < duv.count; i++) {
    duv.setXY(i, (dpos.getX(i) + dpos.getZ(i)) / TILE.woodDeck, dpos.getY(i) / TILE.woodDeck);
  }
  duv.needsUpdate = true;
  const deckMesh = new THREE.Mesh(deck, MAT.woodDeck);
  deckMesh.castShadow = true; deckMesh.receiveShadow = true;
  g.add(deckMesh);

  // 木栏杆（临水一侧）
  for (const side of [1, -1]) {
    for (let i = 1; i < pts.length - 1; i += 2) {
      const p = pts[i];
      const a = pts[i - 1], b = pts[i + 1];
      const dir = new THREE.Vector3().subVectors(b, a).normalize();
      const nrm = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(side * 1.2);
      const h = side > 0 ? 1.05 : 0.5;
      B(g, MAT.timber, 0.1, h, 0.1, p.x + nrm.x, 0.28 + h / 2, p.z + nrm.z, { tile: TILE.woodDark });
    }
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1];
      const mid = a.clone().add(b).multiplyScalar(0.5);
      const len = a.distanceTo(b);
      const ang = Math.atan2(b.z - a.z, b.x - a.x);
      const dir = new THREE.Vector3().subVectors(b, a).normalize();
      const nrm = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(side * 1.2);
      const h = side > 0 ? 1.3 : 0.72;
      B(g, MAT.timber, len * 1.06, 0.09, 0.09, mid.x + nrm.x, 0.28 + h, mid.z + nrm.z, { tile: TILE.woodDark, ry: -ang, cast: false });
      if (side > 0) B(g, MAT.timber, len * 1.06, 0.06, 0.06, mid.x + nrm.x, 0.28 + 0.78, mid.z + nrm.z, { tile: TILE.woodDark, ry: -ang, cast: false });
    }
  }
  // 支撑桩
  for (let i = 3; i < pts.length - 2; i += 6) {
    const p = pts[i];
    for (const s of [-1, 1]) {
      const a = pts[i - 1], b = pts[i + 1];
      const dir = new THREE.Vector3().subVectors(b, a).normalize();
      const nrm = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(s * 0.95);
      CYL(g, MAT.stone, 0.12, 0.14, 2.0, p.x + nrm.x, -0.7, p.z + nrm.z, { seg: 10, tile: TILE.stone });
    }
  }
  meta.boardwalk = { group: g, pts };
  return g;
}

// 汉白玉栏板（沿水池南岸）
function buildBalustrade(root, meta) {
  const g = new THREE.Group();
  g.name = 'balustrade';
  root.add(g);
  const { PW, PD, PCX, PCZ } = meta.pondSpec;
  const outline = pondShape(PW + 2.6, PD + 2.6, 1.2).getPoints(120);
  // 取南侧一段（y>0.15 的弧段）
  const south = outline.filter(p => p.y > PD * 0.12);
  south.sort((a, b) => a.x - b.x);
  const step = Math.max(1, Math.floor(south.length / 46));
  for (let i = 0; i < south.length - step; i += step) {
    const p = south[i], q = south[Math.min(south.length - 1, i + step)];
    const mx = (p.x + q.x) / 2 + PCX, mz = (p.y + q.y) / 2 + PCZ;
    const ang = Math.atan2(q.y - p.y, q.x - p.x);
    const len = Math.hypot(q.x - p.x, q.y - p.y);
    // 望柱
    B(g, STONE_W(), 0.22, 1.05, 0.22, p.x + PCX, 0.52, p.y + PCZ, { tile: 2 });
    CYL(g, STONE_W(), 0.11, 0.13, 0.14, p.x + PCX, 1.11, p.y + PCZ, { seg: 8, tile: 2 });
    // 栏板
    B(g, STONE_W(), len * 0.92, 0.6, 0.12, mx, 0.45, mz, { tile: 2, ry: -ang });
    // 地栿
    B(g, STONE_W(), len * 0.98, 0.14, 0.2, mx, 0.09, mz, { tile: 2, ry: -ang, cast: false });
  }
  return g;
}

/* ============================================================
   植被：竹林（沿池岸密植）+ 乔木 + 灌木 + 荷叶
   ============================================================ */
function buildVegetation(root, meta) {
  const rnd = mulberry32(20261211);
  const foliage = new THREE.Group();
  foliage.name = 'foliage';
  root.add(foliage);

  const culms = [], leaves = [];
  // 池岸竹林（对照实景：水池四周被竹林包围）
  const { PW, PD, PCX, PCZ } = meta.pondSpec;
  const ring = pondShape(PW + 9, PD + 9, 1.2).getPoints(26);
  for (let i = 0; i < ring.length; i += 2) {
    const p = ring[i];
    // 南侧（正对主楼）留出视线通廊，仅两侧密植
    const southGap = p.y > PD * 0.18 && Math.abs(p.x) < PW * 0.42;
    const n = southGap ? 2 : 7 + Math.floor(rnd() * 5);
    buildBambooCluster(PCX + p.x * 1.02, PCZ + p.y * 1.02, n, rnd, culms, leaves,
      { baseR: southGap ? 0.8 : 1.6, hMin: southGap ? 3.2 : 5.5, hMax: southGap ? 4.6 : 9.0 });
  }
  // 建筑两侧竹林
  buildBambooCluster(-58, 16, 22, rnd, culms, leaves, { baseR: 3.4, hMin: 6, hMax: 9.5 });
  buildBambooCluster(44, 18, 20, rnd, culms, leaves, { baseR: 3.2, hMin: 6, hMax: 9.5 });
  buildBambooCluster(84, 12, 18, rnd, culms, leaves, { baseR: 3.0, hMin: 5.5, hMax: 8.5 });
  buildBambooCluster(-84, 8, 18, rnd, culms, leaves, { baseR: 3.0, hMin: 5.5, hMax: 8.5 });

  const culmMat = addWind(MAT.bamboo.clone(), 0.1, 0.9, 8);
  const leafMat = addWind(MAT.bambooLeaf.clone(), 0.34, 1.25, 8);
  const culmMesh = new THREE.Mesh(merge(culms), culmMat);
  culmMesh.castShadow = true; culmMesh.receiveShadow = true;
  const leafMesh = new THREE.Mesh(merge(leaves), leafMat);
  leafMesh.castShadow = true; leafMesh.receiveShadow = true;
  foliage.add(culmMesh, leafMesh);
  meta.windMats = [culmMat, leafMat];

  // 乔木
  const barkGeos = [], canopyGeos = [];
  buildTree(-34, 26, rnd, barkGeos, canopyGeos, { h: 8.4, r: 0.36 });
  buildTree(30, 24, rnd, barkGeos, canopyGeos, { h: 7.8, r: 0.32 });
  buildTree(-52, -6, rnd, barkGeos, canopyGeos, { h: 7.2, r: 0.3 });
  buildTree(52, -2, rnd, barkGeos, canopyGeos, { h: 7.0, r: 0.28 });
  const barkMesh = new THREE.Mesh(merge(barkGeos), MAT.bark);
  barkMesh.castShadow = true; barkMesh.receiveShadow = true;
  const canopyMat = addWind(MAT.canopy.clone(), 0.16, 0.7, 9);
  const canopyMesh = new THREE.Mesh(merge(canopyGeos), canopyMat);
  canopyMesh.castShadow = true; canopyMesh.receiveShadow = true;
  foliage.add(barkMesh, canopyMesh);
  meta.windMats.push(canopyMat);

  // 灌木（池岸与墙基）
  const shrubGeos = [];
  const bank = pondShape(PW + 5, PD + 5, 1.2).getPoints(30);
  bank.forEach(p => buildShrub(PCX + p.x, PCZ + p.y, rnd, shrubGeos, 0.85));
  for (let i = 0; i < 16; i++) buildShrub(-46 + rnd() * 92, -15.5 + (rnd() - 0.5) * 1.2, rnd, shrubGeos, 0.9);
  const shrubMesh = new THREE.Mesh(merge(shrubGeos), canopyMat);
  shrubMesh.castShadow = true; shrubMesh.receiveShadow = true;
  foliage.add(shrubMesh);

  // 荷叶
  const padGeo = new THREE.CircleGeometry(0.46, 16);
  const pads = [], flowers = [];
  for (let i = 0; i < 40; i++) {
    const a = rnd() * Math.PI * 2, r = Math.pow(rnd(), 0.6);
    const px = PCX + Math.cos(a) * r * PW * 0.4;
    const pz = PCZ + Math.sin(a) * r * PD * 0.4;
    const pg = padGeo.clone();
    pg.rotateX(-Math.PI / 2 + (rnd() - 0.5) * 0.12);
    pg.rotateY(rnd() * Math.PI);
    pg.scale(0.8 + rnd() * 0.8, 0.8 + rnd() * 0.8, 1);
    pg.translate(px, meta.pond.waterY + 0.03, pz);
    pads.push(pg);
    if (i % 6 === 0) {
      const fg = new THREE.ConeGeometry(0.14, 0.28, 6, 1, true);
      fg.rotateX(Math.PI);
      fg.translate(px + 0.1, meta.pond.waterY + 0.17, pz + 0.1);
      flowers.push(fg);
    }
  }
  const padMat = new THREE.MeshStandardMaterial({ color: 0x3f6b3a, roughness: 0.55, side: THREE.DoubleSide });
  const flMat = new THREE.MeshStandardMaterial({ color: 0xe8b6c4, roughness: 0.6, side: THREE.DoubleSide });
  foliage.add(new THREE.Mesh(merge(pads), padMat));
  foliage.add(new THREE.Mesh(merge(flowers), flMat));

  meta.foliage = foliage;
  return foliage;
}

/* ============================================================
   地物
   ============================================================ */
function buildProps(root, meta) {
  const rnd = mulberry32(7712);
  const detail = new THREE.Group();
  detail.name = 'detail';
  root.add(detail);

  // 石灯笼沿栈道
  buildLantern(detail, -18, 22, meta);
  buildLantern(detail, 14, 22, meta);
  buildLantern(detail, -8, -13.5, meta);
  buildLantern(detail, 8, -13.5, meta);

  buildBench(detail, -26, 18, 0.2);
  buildBench(detail, 24, 17, -0.2);
  buildBin(detail, -22, 20);
  buildBin(detail, 20, 19);
  buildSign(detail, -3, 24, 0.1, '国学院 · 莲花池');
  buildSign(detail, 34, -12, Math.PI, '正心楼');

  for (let i = 0; i < 4; i++) buildBike(detail, 40 + i * 0.62, -2 + i * 0.15, 0.1, rnd);

  // 落叶
  const litter = buildLitter(detail, rnd, meta);

  // 接触阴影
  const spots = [
    [-34, 26, 3.4], [30, 24, 3.2], [-52, -6, 2.8], [52, -2, 2.8],
    [-18, 22, 1.1], [14, 22, 1.1], [-8, -13.5, 1.1], [8, -13.5, 1.1],
    [-26, 18, 1.5], [24, 17, 1.5]
  ];
  const geo = new THREE.PlaneGeometry(1, 1);
  geo.rotateX(-Math.PI / 2);
  const im = new THREE.InstancedMesh(geo, MAT.contact, spots.length);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), pv = new THREE.Vector3();
  spots.forEach(([x, z, r], i) => {
    pv.set(x, 0.014, z); sc.set(r * 2, 1, r * 2);
    m.compose(pv, q, sc); im.setMatrixAt(i, m);
  });
  im.renderOrder = 1;
  detail.add(im);

  meta.detailGroup = detail;
  meta.litter = litter;
  return detail;
}

/* ============================================================
   组装
   ============================================================ */
export function buildZcst(scene) {
  const meta = { glass: [], lamps: [], detail: [], windMats: [] };
  const root = new THREE.Group();
  root.name = 'zcst';
  scene.add(root);

  buildSite(root, meta);
  buildZhengxin(root, meta);
  buildExchange(root, meta);
  buildOffice(root, meta);
  buildPond(root, meta);
  buildBoardwalk(root, meta);
  buildBalustrade(root, meta);
  buildVegetation(root, meta);
  buildProps(root, meta);

  return { root, meta };
}
