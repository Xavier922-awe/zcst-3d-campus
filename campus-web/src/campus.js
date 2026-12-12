import * as THREE from 'three';
import { MAT } from './materials.js';
import { boxUV, planeUV, cylUV, merge, pondShape, ribbonGeometry } from './geo.js';
import { signPlaque } from './textures.js';
import { mulberry32 } from './noise.js';

export const TILE = {
  paving: 4.8, stone: 2.6, plaster: 4.2, roof: 2.2,
  bamboo: 1.0, bark: 1.6, woodDark: 1.2, woodDeck: 1.4,
  woodWarm: 1.1, ground: 2.4, pebble: 1.6, concrete: 2.0, metal: 2.0
};

/* ---------------- 基础构件助手 ---------------- */
export function B(parent, mat, w, h, d, x, y, z, o = {}) {
  const g = boxUV(new THREE.BoxGeometry(w, h, d), w, h, d, o.tile ?? 1);
  const m = new THREE.Mesh(g, mat);
  m.position.set(x, y, z);
  if (o.ry) m.rotation.y = o.ry;
  if (o.rx) m.rotation.x = o.rx;
  if (o.rz) m.rotation.z = o.rz;
  m.castShadow = o.cast !== false;
  m.receiveShadow = o.receive !== false;
  parent.add(m);
  return m;
}

export function CYL(parent, mat, rTop, rBot, h, x, y, z, o = {}) {
  const g = new THREE.CylinderGeometry(rTop, rBot, h, o.seg ?? 16, 1, !!o.open);
  cylUV(g, Math.max(rTop, rBot), h, o.tile ?? 1);
  const m = new THREE.Mesh(g, mat);
  m.position.set(x, y, z);
  if (o.rx) m.rotation.x = o.rx;
  if (o.rz) m.rotation.z = o.rz;
  if (o.ry) m.rotation.y = o.ry;
  m.castShadow = o.cast !== false;
  m.receiveShadow = o.receive !== false;
  parent.add(m);
  return m;
}

export function PLANE(parent, mat, w, h, x, y, z, o = {}) {
  const g = planeUV(new THREE.PlaneGeometry(w, h, o.segW ?? 1, o.segH ?? 1), w, h, o.tile ?? 1);
  const m = new THREE.Mesh(g, mat);
  m.position.set(x, y, z);
  if (o.rx !== undefined) m.rotation.x = o.rx;
  if (o.ry !== undefined) m.rotation.y = o.ry;
  if (o.rz !== undefined) m.rotation.z = o.rz;
  m.castShadow = o.cast !== false;
  m.receiveShadow = o.receive !== false;
  parent.add(m);
  return m;
}

/* ============================================================
   场地：广场铺装、路缘、台阶、种植池
   ============================================================ */
function buildSite(root) {
  const site = new THREE.Group();
  site.name = 'site';
  root.add(site);

  // 远景地面（环形，中间挖空广场，避免盖住水池）
  const farShape = new THREE.Shape();
  farShape.moveTo(-300, -300);
  farShape.lineTo(300, -300);
  farShape.lineTo(300, 300);
  farShape.lineTo(-300, 300);
  farShape.closePath();
  const farHole = new THREE.Path();
  farHole.moveTo(-33, -28);
  farHole.lineTo(-33, 28);
  farHole.lineTo(33, 28);
  farHole.lineTo(33, -28);
  farHole.closePath();
  farShape.holes.push(farHole);
  const farGeo = new THREE.ShapeGeometry(farShape, 2);
  farGeo.rotateX(-Math.PI / 2);
  {
    const uv = farGeo.attributes.uv, pp = farGeo.attributes.position;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, pp.getX(i) / 14, pp.getZ(i) / 14);
    uv.needsUpdate = true;
  }
  const far = new THREE.Mesh(farGeo, new THREE.MeshStandardMaterial({ color: 0x46503c, roughness: 0.98, metalness: 0 }));
  far.position.set(0, -0.04, 1);
  far.receiveShadow = true;
  site.add(far);

  // 远景树线（打断地平线）
  {
    const rnd = mulberry32(5150);
    const treeMat = new THREE.MeshStandardMaterial({ color: 0x22301f, roughness: 1, metalness: 0 });
    const g = new THREE.IcosahedronGeometry(1, 0);
    const count = 120;
    const im = new THREE.InstancedMesh(g, treeMat, count);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), pv = new THREE.Vector3();
    for (let i = 0; i < count; i++) {
      const a = rnd() * Math.PI * 2;
      const r = 150 + rnd() * 80;
      const s = 5 + rnd() * 6;
      pv.set(Math.cos(a) * r, s * 0.3 - 2, Math.sin(a) * r - 4);
      q.setFromEuler(new THREE.Euler(0, rnd() * Math.PI, 0));
      sc.set(s * (0.7 + rnd() * 0.6), s * (0.7 + rnd() * 0.5), s * (0.7 + rnd() * 0.6));
      m.compose(pv, q, sc);
      im.setMatrixAt(i, m);
    }
    im.castShadow = false;
    im.receiveShadow = false;
    site.add(im);
  }

  // 主广场（花岗岩铺装）——中间挖出水池洞口
  const paveShape = new THREE.Shape();
  paveShape.moveTo(-33, -28);
  paveShape.lineTo(33, -28);
  paveShape.lineTo(33, 28);
  paveShape.lineTo(-33, 28);
  paveShape.closePath();
  // 注意：ShapeGeometry 旋转 -90° 后 (x, y) → (x, 0, -y)，故洞口中心 y = -CZ
  const holePts = pondShape(23.2, 14.2, 1.2).getPoints(72)
    .map(p => new THREE.Vector2(p.x + 1, -(p.y + 4)))
    .reverse();
  paveShape.holes.push(new THREE.Path(holePts));
  const paveGeo = new THREE.ShapeGeometry(paveShape, 4);
  paveGeo.rotateX(-Math.PI / 2);
  {
    const uv = paveGeo.attributes.uv, pp = paveGeo.attributes.position;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, pp.getX(i) / TILE.paving, pp.getZ(i) / TILE.paving);
    uv.needsUpdate = true;
  }
  const pave = new THREE.Mesh(paveGeo, MAT.paving);
  pave.position.set(0, 0, 1);
  pave.receiveShadow = true;
  site.add(pave);

  // 广场外缘的混凝土收边
  const edges = [
    [66, 0.12, 0.5, 0, 0.06, -29],
    [66, 0.12, 0.5, 0, 0.06, 27],
    [0.5, 0.12, 56, -33, 0.06, -1],
    [0.5, 0.12, 56, 33, 0.06, -1]
  ];
  edges.forEach(([w, h, d, x, y, z]) => B(site, MAT.concrete, w, h, d, x, y, z, { tile: TILE.concrete }));

  // 主楼前台阶（三级，带磨损）
  for (let i = 0; i < 3; i++) {
    B(site, MAT.stone, 9.4 - i * 0.0, 0.17, 1.1 - i * 0.28,
      0, 0.085 + i * 0.17, -12.5 + i * 0.3, { tile: TILE.stone });
  }
  // 台阶两侧抱鼓石
  B(site, MAT.stone, 0.5, 0.55, 0.9, -4.9, 0.28, -12.4, { tile: TILE.stone });
  B(site, MAT.stone, 0.5, 0.55, 0.9, 4.9, 0.28, -12.4, { tile: TILE.stone });

  // 排水沟与格栅
  for (let i = 0; i < 2; i++) {
    B(site, MAT.concrete, 64, 0.06, 0.34, 0, 0.02, 24 + i * 0.5, { tile: TILE.concrete, cast: false });
    for (let g = 0; g < 22; g++) {
      B(site, MAT.metal, 0.5, 0.05, 0.28, -30 + g * 2.85, 0.06, 24 + i * 0.5, { tile: TILE.metal, cast: false });
    }
  }

  // 井盖
  CYL(site, MAT.metal, 0.36, 0.36, 0.03, -8, 0.02, 14, { seg: 20, tile: TILE.metal, cast: false });
  CYL(site, MAT.metal, 0.36, 0.36, 0.03, 12, 0.02, 2, { seg: 20, tile: TILE.metal, cast: false });

  // 种植池（卵石 + 地被）——沿主楼前、西墙、池南
  const beds = [
    { w: 30, d: 2.0, x: 0, z: -12.9 },
    { w: 2.6, d: 24, x: -22.2, z: -6 },
    { w: 2.2, d: 15, x: 17.2, z: 12 },
    { w: 12, d: 2.2, x: -14, z: 20.5 }
  ];
  beds.forEach(b => {
    B(site, MAT.ground, b.w, 0.1, b.d, b.x, 0.06, b.z, { tile: TILE.ground, cast: false });
    // 池缘石
    B(site, MAT.stone, b.w + 0.3, 0.22, 0.22, b.x, 0.11, b.z - b.d / 2 - 0.1, { tile: TILE.stone });
    B(site, MAT.stone, b.w + 0.3, 0.22, 0.22, b.x, 0.11, b.z + b.d / 2 + 0.1, { tile: TILE.stone });
    B(site, MAT.stone, 0.22, 0.22, b.d, b.x - b.w / 2 - 0.1, 0.11, b.z, { tile: TILE.stone });
    B(site, MAT.stone, 0.22, 0.22, b.d, b.x + b.w / 2 + 0.1, 0.11, b.z, { tile: TILE.stone });
  });

  return site;
}

/* ============================================================
   主楼：石台基 + 白墙 + 木构 + 玻璃幕 + 深檐筒瓦
   ============================================================ */
function buildMainHall(root, meta) {
  const g = new THREE.Group();
  g.name = 'mainHall';
  root.add(g);

  const W = 32, D = 12, Z0 = -20;          // 中心线
  const frontZ = Z0 + D / 2;               // -14
  const backZ = Z0 - D / 2;                // -26
  const plinthY = 0.6;
  const f1 = 3.9;                          // 一层净高
  const f2 = 3.5;                          // 二层净高
  const eaveY = plinthY + f1 + 0.35 + f2 + 0.2; // ≈ 8.55
  const ridgeY = eaveY + 2.5;

  // 台基
  B(g, MAT.stone, W + 1.4, plinthY, D + 1.4, 0, plinthY / 2, Z0, { tile: TILE.stone });
  // 台基压顶石
  B(g, MAT.stone, W + 1.6, 0.1, D + 1.6, 0, plinthY + 0.05, Z0, { tile: TILE.stone });
  // 台基正面踏步
  for (let i = 0; i < 2; i++) {
    B(g, MAT.stone, 8.6, 0.2, 0.5, 0, 0.1 + i * 0.2, frontZ + 0.9 - i * 0.4, { tile: TILE.stone });
  }

  // 柱网
  const bays = 8, bayW = W / bays;
  const colX = [];
  for (let i = 0; i <= bays; i++) colX.push(-W / 2 + i * bayW);
  const colH = f1 + 0.55;
  colX.forEach(x => {
    CYL(g, MAT.woodDark, 0.19, 0.21, colH, x, plinthY + colH / 2, frontZ - 0.3, { seg: 18, tile: TILE.woodDark });
    CYL(g, MAT.woodDark, 0.19, 0.21, colH, x, plinthY + colH / 2, backZ + 0.3, { seg: 18, tile: TILE.woodDark });
  });
  // 柱础
  colX.forEach(x => {
    CYL(g, MAT.stone, 0.28, 0.3, 0.12, x, plinthY + 0.06, frontZ - 0.3, { seg: 16, tile: TILE.stone });
    CYL(g, MAT.stone, 0.28, 0.3, 0.12, x, plinthY + 0.06, backZ + 0.3, { seg: 16, tile: TILE.stone });
  });

  // 一层：中间开间玻璃幕，两端白墙 + 格栅窗
  for (let i = 0; i < bays; i++) {
    const x0 = colX[i], x1 = colX[i + 1];
    const cxm = (x0 + x1) / 2, bw = bayW - 0.42;
    if (i === 0 || i === bays - 1) {
      // 白墙
      B(g, MAT.plaster, bw, f1, 0.32, cxm, plinthY + f1 / 2, frontZ - 0.3, { tile: TILE.plaster });
      // 格栅窗洞（浅凹）
      B(g, MAT.paper, bw * 0.62, 2.0, 0.06, cxm, plinthY + 2.0, frontZ - 0.11, { tile: 1, cast: false });
      PLANE(g, MAT.lattice, bw * 0.62, 2.0, cxm, plinthY + 2.0, frontZ - 0.09, { tile: 1, cast: false });
      // 石窗套
      B(g, MAT.stone, bw * 0.7, 0.14, 0.16, cxm, plinthY + 3.02, frontZ - 0.09, { tile: TILE.stone });
      B(g, MAT.stone, bw * 0.7, 0.14, 0.16, cxm, plinthY + 0.98, frontZ - 0.09, { tile: TILE.stone });
    } else {
      // 玻璃幕墙 + 竖挺
      B(g, MAT.interior, bw, f1, 0.24, cxm, plinthY + f1 / 2, frontZ - 0.42, { tile: 1, cast: false });
      const glass = PLANE(g, MAT.glass, bw, f1 - 0.16, cxm, plinthY + f1 / 2, frontZ - 0.14, { tile: 1, cast: false });
      glass.renderOrder = 2;
      meta.glass.push(glass);
      // 分格竖挺
      const panes = 4;
      for (let k = 0; k <= panes; k++) {
        const px = x0 + 0.21 + (bw * k / panes);
        B(g, MAT.frame, 0.06, f1 - 0.1, 0.1, px, plinthY + f1 / 2, frontZ - 0.13, { tile: 1 });
      }
      B(g, MAT.frame, bw, 0.07, 0.1, cxm, plinthY + f1 - 0.12, frontZ - 0.13, { tile: 1 });
      B(g, MAT.frame, bw, 0.12, 0.1, cxm, plinthY + 0.07, frontZ - 0.13, { tile: 1 });
      // 室内可见体量（书架、桌椅的剪影）
      B(g, MAT.interior, bw * 0.8, 2.1, 0.5, cxm, plinthY + 1.05, frontZ - 2.4, { tile: 1, cast: false });
      B(g, MAT.interiorLit, bw * 0.5, 0.08, 0.4, cxm, plinthY + 2.5, frontZ - 2.2, { tile: 1, cast: false });
    }
  }
  // 山墙（两侧）
  B(g, MAT.plaster, 0.34, f1 + 0.2, D - 0.6, -W / 2, plinthY + f1 / 2, Z0, { tile: TILE.plaster });
  B(g, MAT.plaster, 0.34, f1 + 0.2, D - 0.6, W / 2, plinthY + f1 / 2, Z0, { tile: TILE.plaster });
  // 背立面
  B(g, MAT.plaster, W, f1, 0.3, 0, plinthY + f1 / 2, backZ + 0.3, { tile: TILE.plaster });

  // 一层额枋
  B(g, MAT.woodDark, W + 0.6, 0.34, 0.36, 0, plinthY + f1 + 0.17, frontZ - 0.3, { tile: TILE.woodDark });
  B(g, MAT.woodDark, W + 0.6, 0.34, 0.36, 0, plinthY + f1 + 0.17, backZ + 0.3, { tile: TILE.woodDark });
  B(g, MAT.woodDark, 0.36, 0.34, D, -W / 2, plinthY + f1 + 0.17, Z0, { tile: TILE.woodDark });
  B(g, MAT.woodDark, 0.36, 0.34, D, W / 2, plinthY + f1 + 0.17, Z0, { tile: TILE.woodDark });

  // 二层楼板
  const slabY = plinthY + f1 + 0.34;
  B(g, MAT.woodDark, W + 0.9, 0.3, D + 0.9, 0, slabY + 0.15, Z0, { tile: TILE.woodDark });
  // 挑檐板底（椽）
  for (let i = 0; i < 40; i++) {
    const x = -W / 2 + 0.4 + i * (W - 0.8) / 39;
    B(g, MAT.woodDark, 0.09, 0.13, 1.5, x, slabY - 0.02, frontZ + 0.55, { tile: TILE.woodDark, cast: false });
  }

  // 二层墙体（后退 0.7）
  const z2 = frontZ - 0.45;
  for (let i = 0; i < bays; i++) {
    const x0 = colX[i], x1 = colX[i + 1];
    const cxm = (x0 + x1) / 2, bw = bayW - 0.42;
    B(g, MAT.plaster, bw, f2, 0.3, cxm, slabY + 0.3 + f2 / 2, z2, { tile: TILE.plaster });
    // 木格栅窗
    const wh = 1.9, wy = slabY + 0.3 + f2 * 0.55;
    B(g, MAT.paper, bw * 0.74, wh, 0.05, cxm, wy, z2 + 0.17, { tile: 1, cast: false });
    PLANE(g, MAT.lattice, bw * 0.74, wh, cxm, wy, z2 + 0.20, { tile: 1, cast: false });
    B(g, MAT.woodDark, bw * 0.82, 0.1, 0.14, cxm, wy + wh / 2 + 0.06, z2 + 0.19, { tile: TILE.woodDark });
    B(g, MAT.woodDark, bw * 0.82, 0.1, 0.14, cxm, wy - wh / 2 - 0.06, z2 + 0.19, { tile: TILE.woodDark });
  }
  B(g, MAT.plaster, 0.3, f2, D - 1.2, -W / 2 + 0.1, slabY + 0.3 + f2 / 2, Z0, { tile: TILE.plaster });
  B(g, MAT.plaster, 0.3, f2, D - 1.2, W / 2 - 0.1, slabY + 0.3 + f2 / 2, Z0, { tile: TILE.plaster });
  B(g, MAT.plaster, W, f2, 0.3, 0, slabY + 0.3 + f2 / 2, backZ + 0.35, { tile: TILE.plaster });

  // 二层柱
  colX.forEach(x => {
    CYL(g, MAT.woodDark, 0.16, 0.17, f2 + 0.4, x, slabY + 0.3 + (f2 + 0.4) / 2, z2 + 0.05, { seg: 14, tile: TILE.woodDark });
  });
  // 二层额枋
  B(g, MAT.woodDark, W + 0.4, 0.3, 0.34, 0, slabY + 0.3 + f2 + 0.15, z2 + 0.05, { tile: TILE.woodDark });

  // 美人靠栏杆（外挑 0.55）
  const railY = slabY + 0.3;
  const railZ = frontZ - 0.1;
  for (let i = 0; i < 46; i++) {
    const x = -W / 2 + 0.6 + i * (W - 1.2) / 45;
    B(g, MAT.woodWarm, 0.055, 0.62, 0.055, x, railY + 0.31, railZ, { tile: TILE.woodWarm, cast: false });
  }
  B(g, MAT.woodWarm, W - 1.0, 0.09, 0.14, 0, railY + 0.66, railZ, { tile: TILE.woodWarm });
  B(g, MAT.woodWarm, W - 1.0, 0.07, 0.1, 0, railY + 0.2, railZ, { tile: TILE.woodWarm });
  // 美人靠斜靠板
  for (let i = 0; i < 24; i++) {
    const x = -W / 2 + 1 + i * (W - 2) / 23;
    const p = B(g, MAT.woodWarm, 1.1, 0.06, 0.28, x, railY + 0.92, railZ - 0.12, { tile: TILE.woodWarm, cast: false });
    p.rotation.x = -0.55;
  }
  B(g, MAT.woodWarm, W - 0.9, 0.1, 0.12, 0, railY + 1.06, railZ - 0.22, { tile: TILE.woodWarm });

  /* ---------------- 屋顶（悬山，双坡，筒瓦） ---------------- */
  const roofW = W + 3.4;
  const over = 1.45;
  const zFront = frontZ + over;   // -12.3
  const zBack = backZ - over;     // -27.7
  const halfD = (zFront - zBack) / 2;      // 7.7
  const slopeLen = Math.hypot(halfD, ridgeY - eaveY);
  const theta = Math.atan2(ridgeY - eaveY, halfD);

  const mkSlope = (sign) => {
    const gsl = boxUV(new THREE.BoxGeometry(roofW, 0.22, slopeLen), roofW, 0.22, slopeLen, TILE.roof);
    const m = new THREE.Mesh(gsl, MAT.roof);
    m.rotation.x = sign * theta;
    m.position.set(0, (eaveY + ridgeY) / 2, sign > 0 ? (zFront + Z0) / 2 : (zBack + Z0) / 2);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
    return m;
  };
  mkSlope(1);
  mkSlope(-1);

  // 筒瓦垄（实例化圆柱，沿坡向）
  const barrelGeo = new THREE.CylinderGeometry(0.085, 0.085, slopeLen, 6, 1, false);
  barrelGeo.rotateX(Math.PI / 2);
  const barrelCount = Math.floor(roofW / 0.3);
  const barrel = new THREE.InstancedMesh(barrelGeo, MAT.tileBarrel, barrelCount * 2);
  const mtx = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const scl = new THREE.Vector3(1, 1, 1);
  let bi = 0;
  for (const sign of [1, -1]) {
    q.setFromEuler(new THREE.Euler(sign * theta, 0, 0));
    for (let i = 0; i < barrelCount; i++) {
      const x = -roofW / 2 + 0.15 + i * 0.3;
      const zc = sign > 0 ? (zFront + Z0) / 2 : (zBack + Z0) / 2;
      const pos = new THREE.Vector3(x, (eaveY + ridgeY) / 2 + 0.07, zc);
      mtx.compose(pos, q, scl);
      barrel.setMatrixAt(bi++, mtx);
    }
  }
  barrel.castShadow = true; barrel.receiveShadow = true;
  g.add(barrel);

  // 瓦当（檐口圆形瓦头）+ 滴水
  const capGeo = new THREE.CircleGeometry(0.088, 12);
  const caps = new THREE.InstancedMesh(capGeo, MAT.tileCap, barrelCount * 2);
  const dropGeo = new THREE.BoxGeometry(0.17, 0.11, 0.02);
  const drops = new THREE.InstancedMesh(dropGeo, MAT.tileCap, (barrelCount - 1) * 2);
  let ci = 0, di = 0;
  for (const sign of [1, -1]) {
    const ez = sign > 0 ? zFront : zBack;
    q.setFromEuler(new THREE.Euler(sign > 0 ? 0 : Math.PI, 0, 0));
    for (let i = 0; i < barrelCount; i++) {
      const x = -roofW / 2 + 0.15 + i * 0.3;
      const pos = new THREE.Vector3(x, eaveY + 0.02, ez + sign * 0.03);
      mtx.compose(pos, q, scl);
      caps.setMatrixAt(ci++, mtx);
      if (i < barrelCount - 1) {
        const pos2 = new THREE.Vector3(x + 0.15, eaveY - 0.07, ez + sign * 0.05);
        mtx.compose(pos2, q, scl);
        drops.setMatrixAt(di++, mtx);
      }
    }
  }
  caps.castShadow = true; drops.castShadow = true;
  g.add(caps, drops);

  // 檐口封檐板 + 檐沟
  B(g, MAT.woodDark, roofW, 0.16, 0.14, 0, eaveY - 0.12, zFront + 0.04, { tile: TILE.woodDark });
  B(g, MAT.woodDark, roofW, 0.16, 0.14, 0, eaveY - 0.12, zBack - 0.04, { tile: TILE.woodDark });
  const gutter = CYL(g, MAT.metal, 0.075, 0.075, roofW, 0, eaveY - 0.22, zFront + 0.14, { seg: 8, tile: TILE.metal, rz: Math.PI / 2 });
  gutter.castShadow = false;

  // 椽子（檐下，前坡）
  for (let i = 0; i < 44; i++) {
    const x = -roofW / 2 + 0.4 + i * (roofW - 0.8) / 43;
    const r = B(g, MAT.woodDark, 0.075, 0.11, 1.35, x, eaveY - 0.18, zFront - 0.72, { tile: TILE.woodDark, cast: false });
    r.rotation.x = theta * 0.9;
  }

  // 正脊
  B(g, MAT.tileBarrel, roofW + 0.2, 0.34, 0.52, 0, ridgeY + 0.12, Z0, { tile: 1 });
  B(g, MAT.tileCap, roofW + 0.3, 0.07, 0.62, 0, ridgeY + 0.31, Z0, { tile: 1 });
  // 脊端吻兽（简化）
  for (const s of [-1, 1]) {
    const finial = CYL(g, MAT.tileCap, 0.16, 0.2, 0.75, s * (roofW / 2 + 0.05), ridgeY + 0.42, Z0, { seg: 6, tile: 1 });
    finial.rotation.z = s * 0.12;
    const tail = B(g, MAT.tileCap, 0.18, 0.42, 0.3, s * (roofW / 2 + 0.05), ridgeY + 0.78, Z0, { tile: 1 });
    tail.rotation.z = -s * 0.5;
  }

  // 山墙三角（两端）
  const triShape = new THREE.Shape();
  triShape.moveTo(-zFront, eaveY);
  triShape.lineTo(-Z0, ridgeY);
  triShape.lineTo(-zBack, eaveY);
  triShape.closePath();
  const triGeo = new THREE.ShapeGeometry(triShape);
  triGeo.rotateY(Math.PI / 2);
  for (const s of [-1, 1]) {
    const m = new THREE.Mesh(triGeo.clone(), MAT.plaster);
    m.position.x = s * (W / 2 + 0.02);
    m.rotation.y = s > 0 ? 0 : Math.PI;
    m.castShadow = true; m.receiveShadow = true;
    // UV 修正
    const uv = m.geometry.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / TILE.plaster, uv.getY(i) / TILE.plaster);
    uv.needsUpdate = true;
    g.add(m);

    // 博风板：沿两侧坡边各一根
    for (const sign of [1, -1]) {
      const bd = B(g, MAT.woodDark, 0.12, 0.26, slopeLen, s * (W / 2 + 0.06),
        (eaveY + ridgeY) / 2 - 0.02,
        sign > 0 ? (zFront + Z0) / 2 : (zBack + Z0) / 2,
        { tile: TILE.woodDark });
      bd.rotation.x = sign * theta;
    }
  }

  // 落水管
  for (const s of [-1, 1]) {
    CYL(g, MAT.metal, 0.055, 0.055, eaveY - 0.3, s * (W / 2 + 1.5), (eaveY - 0.3) / 2 + 0.2, frontZ + 1.45, { seg: 8, tile: TILE.metal });
    CYL(g, MAT.metal, 0.055, 0.055, 0.5, s * (W / 2 + 1.5), 0.25, frontZ + 1.45, { seg: 8, tile: TILE.metal });
  }

  /* ---------------- 入口弧形雨棚 ---------------- */
  const canopyW = 11.5, canopyProj = 3.4;
  const segX = 28, segZ = 12;
  const cg = new THREE.BufferGeometry();
  const pos = [], uv = [], idx = [];
  for (let j = 0; j <= segZ; j++) {
    const v = j / segZ;
    for (let i = 0; i <= segX; i++) {
      const u = i / segX;
      const x = -canopyW / 2 + canopyW * u;
      const z = frontZ - 0.05 + canopyProj * v;
      // 由墙面向外微微上翘，边缘再回落一点
      const y = plinthY + f1 + 0.55
        + 0.55 * Math.sin(v * Math.PI * 0.62)
        - 0.12 * v * v
        + 0.05 * Math.sin(u * Math.PI) * v;
      pos.push(x, y, z);
      uv.push(x / 2, z / 2);
    }
  }
  for (let j = 0; j < segZ; j++) {
    for (let i = 0; i < segX; i++) {
      const a = j * (segX + 1) + i;
      const b = a + 1;
      const c = a + segX + 1;
      const d = c + 1;
      idx.push(a, c, b, b, c, d);
    }
  }
  cg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  cg.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  cg.setIndex(idx);
  cg.computeVertexNormals();
  const canopy = new THREE.Mesh(cg, MAT.metalLight);
  canopy.castShadow = true; canopy.receiveShadow = true;
  canopy.material.side = THREE.DoubleSide;
  g.add(canopy);

  // 雨棚前缘滴水线 + 支撑拉杆
  B(g, MAT.metalLight, canopyW, 0.1, 0.08, 0, plinthY + f1 + 0.95, frontZ + canopyProj, { tile: 1 });
  for (const s of [-1, 1]) {
    const rod = CYL(g, MAT.metal, 0.02, 0.02, 3.1, s * (canopyW / 2 - 0.6), plinthY + f1 + 0.9, frontZ + 1.5, { seg: 6, tile: 1 });
    rod.rotation.x = -0.75;
    rod.rotation.z = s * 0.18;
  }
  // 雨棚下筒灯
  for (let i = -1; i <= 1; i++) {
    CYL(g, MAT.lampGlass, 0.1, 0.1, 0.04, i * 3.2, plinthY + f1 + 0.62, frontZ + 1.6, { seg: 12, tile: 1, cast: false });
    meta.lamps.push({ pos: new THREE.Vector3(i * 3.2, plinthY + f1 + 0.6, frontZ + 1.6), intensity: 0.5, color: 0xffd9a8, range: 6 });
  }

  /* ---------------- 匾额 ---------------- */
  const plaqueTex = signPlaque('崇德书院', { w: 2048, h: 600, font: '700 300px "KaiTi","STKaiti","Microsoft YaHei",serif', sub: 'ZCSD CAMPUS' });
  const plaqueMat = MAT.plaque.clone();
  plaqueMat.map = plaqueTex;
  plaqueMat.emissive = new THREE.Color(0x120c06);
  const plaque = PLANE(g, plaqueMat, 3.2, 0.94, 0, plinthY + f1 + 1.5, frontZ - 0.12, { tile: 1 });
  meta.plaque = plaque;
  B(g, MAT.woodDark, 3.4, 1.1, 0.1, 0, plinthY + f1 + 1.5, frontZ - 0.2, { tile: TILE.woodDark });

  // 门廊台阶照明
  meta.lamps.push({ pos: new THREE.Vector3(-5.2, 1.0, frontZ + 0.6), intensity: 0.35, color: 0xffd2a0, range: 5 });
  meta.lamps.push({ pos: new THREE.Vector3(5.2, 1.0, frontZ + 0.6), intensity: 0.35, color: 0xffd2a0, range: 5 });

  meta.mainHall = g;
  return g;
}

/* ============================================================
   东厢：单层带檐，白墙 + 格栅 + 空调外机
   ============================================================ */
function buildEastWing(root, meta) {
  const g = new THREE.Group();
  g.name = 'eastWing';
  root.add(g);

  const X = 22.5, Z = -8, W = 9, D = 28;
  const f1 = 3.6, plinth = 0.45;
  B(g, MAT.stone, W + 1, plinth, D + 1, X, plinth / 2, Z, { tile: TILE.stone });
  B(g, MAT.plaster, W, f1, D, X, plinth + f1 / 2, Z, { tile: TILE.plaster });

  // 面向广场的木柱 + 廊
  for (let i = 0; i <= 7; i++) {
    const z = Z - D / 2 + 1 + i * (D - 2) / 7;
    CYL(g, MAT.woodDark, 0.17, 0.19, f1, X - W / 2 - 0.9, plinth + f1 / 2, z, { seg: 14, tile: TILE.woodDark });
    CYL(g, MAT.stone, 0.26, 0.28, 0.12, X - W / 2 - 0.9, plinth + 0.06, z, { seg: 12, tile: TILE.stone });
  }
  B(g, MAT.woodDark, 0.3, 0.3, D - 1, X - W / 2 - 0.9, plinth + f1 - 0.1, Z, { tile: TILE.woodDark });

  // 廊下格栅窗
  for (let i = 0; i < 6; i++) {
    const z = Z - D / 2 + 2.5 + i * 4.2;
    B(g, MAT.interior, 3.0, 1.9, 0.06, X - W / 2 - 0.02, plinth + 2.1, z, { tile: 1, cast: false });
    PLANE(g, MAT.lattice, 3.0, 1.9, X - W / 2 - 0.05, plinth + 2.1, z, { tile: 1, ry: -Math.PI / 2, cast: false });
  }

  // 屋面：沿 Z 向双坡
  const eaveY = plinth + f1 + 0.15;
  const ridgeY = eaveY + 1.5;
  const over = 1.5;
  const xW = X - W / 2 - over, xE = X + W / 2 + over;
  const halfW = (xE - xW) / 2;
  const slopeLen = Math.hypot(halfW, ridgeY - eaveY);
  const th = Math.atan2(ridgeY - eaveY, halfW);
  for (const s of [1, -1]) {
    const gsl = boxUV(new THREE.BoxGeometry(slopeLen, 0.2, D + 2.4), slopeLen, 0.2, D + 2.4, TILE.roof);
    const m = new THREE.Mesh(gsl, MAT.roof);
    m.rotation.z = -s * th;
    m.position.set(X + s * halfW / 2, (eaveY + ridgeY) / 2, Z);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  }
  B(g, MAT.tileBarrel, 0.5, 0.3, D + 2.4, X, ridgeY + 0.1, Z, { tile: 1 });
  B(g, MAT.woodDark, 0.14, 0.16, D + 2.4, xW, eaveY - 0.1, Z, { tile: TILE.woodDark });
  B(g, MAT.woodDark, 0.14, 0.16, D + 2.4, xE, eaveY - 0.1, Z, { tile: TILE.woodDark });
  // 落水管
  for (const s of [-1, 1]) {
    CYL(g, MAT.metal, 0.05, 0.05, eaveY - 0.2, X + s * (W / 2 + 1.2), (eaveY - 0.2) / 2, Z + D / 2 - 0.6, { seg: 8, tile: TILE.metal });
  }

  // 空调外机 + 支架 + 铜管（真实校园常见）
  for (let i = 0; i < 3; i++) {
    const z = Z + 2 + i * 5.5;
    const ac = B(g, MAT.metalLight, 0.9, 0.7, 0.36, X + W / 2 + 0.2, 2.6, z, { tile: 1 });
    ac.castShadow = true;
    // 风扇格栅
    CYL(g, MAT.metal, 0.24, 0.24, 0.03, X + W / 2 + 0.39, 2.6, z, { seg: 16, rz: Math.PI / 2, tile: 1, cast: false });
    B(g, MAT.metal, 0.06, 0.06, 1.6, X + W / 2 + 0.1, 2.2, z + 0.5, { tile: 1, cast: false });
    CYL(g, MAT.metal, 0.03, 0.03, 2.2, X + W / 2 + 0.06, 1.5, z + 0.9, { seg: 6, tile: 1, cast: false });
    meta.detail.push(ac);
  }
  // 电表箱
  B(g, MAT.metal, 0.45, 0.6, 0.18, X + W / 2 + 0.12, 2.0, Z - D / 2 + 2, { tile: 1 });
  // 雨水斗
  B(g, MAT.metal, 0.3, 0.3, 0.3, X - W / 2 - 1.0, eaveY + 0.1, Z + D / 2 - 3, { tile: 1, cast: false });

  meta.eastWing = g;
  return g;
}

/* ============================================================
   西侧院墙 + 月洞门 + 瓦顶
   ============================================================ */
function buildWestWall(root, meta) {
  const g = new THREE.Group();
  g.name = 'westWall';
  root.add(g);

  const X = -24.5, Z0 = -26, Z1 = 12, H = 3.4, T = 0.5;
  const len = Z1 - Z0;
  const cz = (Z0 + Z1) / 2;

  // 带月洞门的墙体（ExtrudeGeometry + 圆孔）
  const wallShape = new THREE.Shape();
  wallShape.moveTo(0, 0);
  wallShape.lineTo(len, 0);
  wallShape.lineTo(len, H);
  wallShape.lineTo(0, H);
  wallShape.closePath();
  const gateR = 1.55;
  const hole = new THREE.Path();
  hole.absarc(len * 0.42, 0, gateR, Math.PI, 0, true);
  hole.lineTo(len * 0.42 + gateR, 0);
  hole.lineTo(len * 0.42 - gateR, 0);
  wallShape.holes.push(hole);

  const wg = new THREE.ExtrudeGeometry(wallShape, { depth: T, bevelEnabled: false, curveSegments: 24 });
  wg.rotateY(Math.PI / 2);
  wg.translate(X, 0, Z0);
  // UV：按米换算
  const uv = wg.attributes.uv;
  const pos = wg.attributes.position;
  for (let i = 0; i < uv.count; i++) {
    const px = pos.getX(i), py = pos.getY(i), pz = pos.getZ(i);
    uv.setXY(i, pz / TILE.plaster, py / TILE.plaster);
  }
  uv.needsUpdate = true;
  const wall = new THREE.Mesh(wg, MAT.plaster);
  wall.castShadow = true; wall.receiveShadow = true;
  g.add(wall);

  // 墙顶瓦（两坡小瓦顶）
  const capW = T + 0.5;
  for (const s of [1, -1]) {
    const gsl = boxUV(new THREE.BoxGeometry(capW, 0.12, len + 0.2), capW, 0.12, len + 0.2, TILE.roof);
    const m = new THREE.Mesh(gsl, MAT.roof);
    m.rotation.z = s * 0.42;
    m.position.set(X + s * 0.16, H + 0.16, cz);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  }
  B(g, MAT.tileCap, 0.34, 0.16, len + 0.2, X, H + 0.32, cz, { tile: 1 });
  // 墙帽下的叠涩线脚
  B(g, MAT.stone, T + 0.16, 0.1, len, X, H - 0.02, cz, { tile: TILE.stone });

  // 月洞门石框
  const ringGeo = new THREE.TorusGeometry(gateR + 0.06, 0.1, 8, 32, Math.PI);
  const ring = new THREE.Mesh(ringGeo, MAT.stone);
  ring.position.set(X + T / 2, 0, Z0 + len * 0.42);
  ring.rotation.y = Math.PI / 2;
  ring.castShadow = true;
  g.add(ring);

  // 漏窗（墙上开洞 + 瓦花格）
  for (let i = 0; i < 3; i++) {
    const z = Z0 + 6 + i * 8.5;
    B(g, MAT.interior, 0.1, 1.0, 1.0, X - 0.02, 2.2, z, { tile: 1, cast: false });
    PLANE(g, MAT.lattice, 1.0, 1.0, X - 0.08, 2.2, z, { tile: 1, ry: -Math.PI / 2, cast: false });
  }

  // 墙基
  B(g, MAT.stone, T + 0.12, 0.32, len, X, 0.16, cz, { tile: TILE.stone });

  meta.westWall = g;
  meta.moonGate = new THREE.Vector3(X, 1.9, Z0 + len * 0.42);
  return g;
}

/* ============================================================
   南门：门楼 + 匾额
   ============================================================ */
function buildSouthGate(root, meta) {
  const g = new THREE.Group();
  g.name = 'southGate';
  root.add(g);

  const Z = 25, H = 4.4, pierW = 2.4, openW = 5.2;
  for (const s of [-1, 1]) {
    const x = s * (openW / 2 + pierW / 2);
    B(g, MAT.stone, pierW, 0.4, 2.6, x, 0.2, Z, { tile: TILE.stone });
    B(g, MAT.plaster, pierW, H, 2.2, x, H / 2 + 0.4, Z, { tile: TILE.plaster });
    B(g, MAT.stone, pierW + 0.2, 0.22, 2.4, x, H + 0.5, Z, { tile: TILE.stone });
  }
  // 门额
  B(g, MAT.woodDark, openW + 1.2, 0.5, 0.45, 0, H + 0.05, Z, { tile: TILE.woodDark });
  // 门楼小瓦顶
  const gw = openW + pierW * 2 + 1.6;
  for (const s of [1, -1]) {
    const gsl = boxUV(new THREE.BoxGeometry(gw, 0.14, 1.6), gw, 0.14, 1.6, TILE.roof);
    const m = new THREE.Mesh(gsl, MAT.roof);
    m.rotation.x = s * 0.38;
    m.position.set(0, H + 0.95, Z + s * 0.6);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  }
  B(g, MAT.tileCap, gw, 0.2, 0.36, 0, H + 1.28, Z, { tile: 1 });
  // 匾
  const tex = signPlaque('水 庭', { w: 768, h: 256, font: '700 130px "KaiTi","STKaiti",serif' });
  const pm = MAT.plaque.clone(); pm.map = tex;
  PLANE(g, pm, 2.2, 0.72, 0, H + 0.05, Z - 0.24, { tile: 1, ry: Math.PI });
  // 门扇（半开）
  for (const s of [-1, 1]) {
    const door = B(g, MAT.woodWarm, openW / 2 - 0.05, 3.4, 0.08, s * openW / 4, 1.7, Z - 0.9, { tile: TILE.woodWarm });
    door.rotation.y = s * 0.55;
    door.position.z = Z - 0.9 + s * 0.3;
  }
  // 门灯
  for (const s of [-1, 1]) {
    const lx = s * (openW / 2 + 0.35);
    B(g, MAT.metal, 0.12, 0.12, 0.3, lx, 3.0, Z - 1.15, { tile: 1, cast: false });
    const bulb = CYL(g, MAT.lampGlass, 0.13, 0.13, 0.28, lx, 2.78, Z - 1.2, { seg: 12, tile: 1, cast: false });
    bulb.material = MAT.lampGlass;
    meta.lamps.push({ pos: new THREE.Vector3(lx, 2.8, Z - 1.3), intensity: 0.6, color: 0xffca88, range: 7 });
  }

  meta.southGate = g;
  return g;
}

/* ============================================================
   水池：驳岸 + 池底 + 水生植物
   ============================================================ */
function buildPond(root, meta) {
  const g = new THREE.Group();
  g.name = 'pond';
  root.add(g);

  const CX = 1, CZ = 4, PW = 21, PD = 12;
  const waterY = -0.38;
  const shape = pondShape(PW, PD, 1.2);

  // 池底
  const bottomGeo = new THREE.ShapeGeometry(shape, 48);
  bottomGeo.rotateX(-Math.PI / 2);
  const bottomMat = new THREE.MeshStandardMaterial({ color: 0x2c3a30, roughness: 0.95, metalness: 0 });
  const bottom = new THREE.Mesh(bottomGeo, bottomMat);
  bottom.position.set(CX, -1.15, CZ);
  bottom.receiveShadow = true;
  g.add(bottom);

  // 驳岸（外扩 0.55m，高 0.5m 的石砌）
  const outer = pondShape(PW + 1.5, PD + 1.5, 1.2);
  const ringShape = new THREE.Shape(outer.getPoints(64));
  const holePath = new THREE.Path(shape.getPoints(64).reverse());
  ringShape.holes.push(holePath);
  const ringGeo = new THREE.ExtrudeGeometry(ringShape, { depth: 0.52, bevelEnabled: false, curveSegments: 32 });
  ringGeo.rotateX(-Math.PI / 2);
  // UV 按米
  const uv = ringGeo.attributes.uv, pos = ringGeo.attributes.position;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, pos.getX(i) / TILE.stone, pos.getZ(i) / TILE.stone);
  uv.needsUpdate = true;
  const ring = new THREE.Mesh(ringGeo, MAT.stone);
  ring.position.set(CX, waterY, CZ);
  ring.castShadow = true; ring.receiveShadow = true;
  g.add(ring);

  // 驳岸压顶（一圈稍宽的沿口）
  const copingShape = new THREE.Shape(pondShape(PW + 2.2, PD + 2.2, 1.2).getPoints(64));
  copingShape.holes.push(new THREE.Path(pondShape(PW + 0.55, PD + 0.55, 1.2).getPoints(64).reverse()));
  const copGeo = new THREE.ExtrudeGeometry(copingShape, { depth: 0.14, bevelEnabled: false, curveSegments: 32 });
  copGeo.rotateX(-Math.PI / 2);
  const cuv = copGeo.attributes.uv, cpos = copGeo.attributes.position;
  for (let i = 0; i < cuv.count; i++) cuv.setXY(i, cpos.getX(i) / TILE.stone, cpos.getZ(i) / TILE.stone);
  cuv.needsUpdate = true;
  const coping = new THREE.Mesh(copGeo, MAT.stone);
  coping.position.set(CX, 0.06, CZ);
  coping.castShadow = true; coping.receiveShadow = true;
  g.add(coping);

  meta.pond = { center: new THREE.Vector3(CX, waterY, CZ), shape, waterY, size: [PW, PD] };
  return g;
}

/* ============================================================
   曲桥：木栈道 + 钢栏杆 + 水中支撑
   ============================================================ */
function buildBoardwalk(root, meta) {
  const g = new THREE.Group();
  g.name = 'boardwalk';
  root.add(g);

  const CX = 1, CZ = -2, R = 10.6;
  const a0 = THREE.MathUtils.degToRad(18), a1 = THREE.MathUtils.degToRad(162);
  const pts = [];
  const N = 44;
  for (let i = 0; i <= N; i++) {
    const t = i / N, a = a0 + (a1 - a0) * t;
    pts.push(new THREE.Vector3(CX + Math.cos(a) * R, 0, CZ + Math.sin(a) * R));
  }

  // 桥面（分段木板）
  const deck = ribbonGeometry(pts, 2.2, 0.2, 0.075);
  // 重算 UV 为米
  const duv = deck.attributes.uv, dpos = deck.attributes.position;
  for (let i = 0; i < duv.count; i++) {
    duv.setXY(i, (dpos.getX(i) + dpos.getZ(i)) / TILE.woodDeck, dpos.getY(i) / TILE.woodDeck);
  }
  duv.needsUpdate = true;
  const deckMesh = new THREE.Mesh(deck, MAT.woodDeck);
  deckMesh.castShadow = true; deckMesh.receiveShadow = true;
  g.add(deckMesh);

  // 桥面板缝（细横条，增加尺度感）
  for (let i = 2; i < pts.length - 1; i += 2) {
    const a = pts[i], b = pts[i + 1];
    const ang = Math.atan2(b.z - a.z, b.x - a.x);
    B(g, MAT.woodDeck, 0.03, 0.02, 2.2, a.x, 0.285, a.z, { tile: 0.5, ry: -ang, cast: false });
  }

  // 栏杆（临水一侧 + 内侧矮栏）
  const railMat = MAT.metal;
  for (const side of [1, -1]) {
    for (let i = 1; i < pts.length - 1; i += 2) {
      const p = pts[i];
      const a = pts[i - 1], b = pts[i + 1];
      const dir = new THREE.Vector3().subVectors(b, a).normalize();
      const nrm = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(side * 1.02);
      const px = p.x + nrm.x, pz = p.z + nrm.z;
      const postH = side > 0 ? 1.05 : 0.42;
      CYL(g, railMat, 0.028, 0.028, postH, px, 0.28 + postH / 2, pz, { seg: 8, tile: 1 });
    }
    // 扶手
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1];
      const mid = a.clone().add(b).multiplyScalar(0.5);
      const len = a.distanceTo(b);
      const ang = Math.atan2(b.z - a.z, b.x - a.x);
      const dir = new THREE.Vector3().subVectors(b, a).normalize();
      const nrm = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(side * 1.02);
      const h = side > 0 ? 1.3 : 0.68;
      B(g, railMat, len * 1.02, 0.045, 0.045, mid.x + nrm.x, 0.28 + h, mid.z + nrm.z, { tile: 1, ry: -ang, cast: false });
      if (side > 0) {
        B(g, railMat, len * 1.02, 0.03, 0.03, mid.x + nrm.x, 0.28 + 0.72, mid.z + nrm.z, { tile: 1, ry: -ang, cast: false });
      }
    }
  }

  // 水中支撑桩
  for (let i = 4; i < pts.length - 3; i += 7) {
    const p = pts[i];
    for (const s of [-1, 1]) {
      const a = pts[i - 1], b = pts[i + 1];
      const dir = new THREE.Vector3().subVectors(b, a).normalize();
      const nrm = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(s * 0.8);
      CYL(g, MAT.stone, 0.11, 0.12, 1.6, p.x + nrm.x, -0.5, p.z + nrm.z, { seg: 10, tile: TILE.stone });
    }
  }

  // 桥两端踏步
  B(g, MAT.stone, 2.6, 0.16, 0.6, pts[0].x, 0.1, pts[0].z + 0.6, { tile: TILE.stone });
  B(g, MAT.stone, 2.6, 0.16, 0.6, pts[pts.length - 1].x, 0.1, pts[pts.length - 1].z + 0.6, { tile: TILE.stone });

  meta.boardwalk = { group: g, pts };
  return g;
}

/* ============================================================
   组装整个校园
   ============================================================ */
export function buildCampus(scene) {
  const meta = { glass: [], lamps: [], detail: [], foliage: [] };
  const root = new THREE.Group();
  root.name = 'campus';
  scene.add(root);

  buildSite(root);
  buildMainHall(root, meta);
  buildEastWing(root, meta);
  buildWestWall(root, meta);
  buildSouthGate(root, meta);
  buildPond(root, meta);
  buildBoardwalk(root, meta);

  return { root, meta };
}
