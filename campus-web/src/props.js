import * as THREE from 'three';
import { MAT, TEX, rep } from './materials.js';
import { boxUV, planeUV, cylUV, merge } from './geo.js';
import { B, CYL, PLANE, TILE } from './campus.js';
import { signPlaque } from './textures.js';
import { mulberry32 } from './noise.js';

/* 风摆动：向材质注入顶点位移 */
export function addWind(mat, amp = 0.12, freq = 1.1, heightRef = 8) {
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = { value: 0 };
    shader.uniforms.uWindAmp = { value: amp };
    shader.uniforms.uWindFreq = { value: freq };
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        uniform float uTime; uniform float uWindAmp; uniform float uWindFreq;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        {
          float h = clamp(transformed.y / ${heightRef.toFixed(1)}, 0.0, 1.0);
          float ph = transformed.x * 0.55 + transformed.z * 0.42;
          float sway = sin(uTime * uWindFreq + ph) * 0.7 + sin(uTime * uWindFreq * 2.3 + ph * 1.7) * 0.3;
          transformed.x += sway * uWindAmp * h * h;
          transformed.z += sway * uWindAmp * 0.45 * h * h;
        }`);
    mat.userData.windShader = shader;
  };
  mat.needsUpdate = true;
  return mat;
}

export function updateWind(materials, t) {
  materials.forEach(m => {
    if (m.userData.windShader) m.userData.windShader.uniforms.uTime.value = t;
  });
}

/* ------------------------------------------------------------
   竹子：竹竿（合并）+ 竹叶卡片
------------------------------------------------------------ */
export function buildBambooCluster(x, z, count, rnd, culms, leaves, opts = {}) {
  const baseR = opts.baseR ?? 2.4;
  const hMin = opts.hMin ?? 5.2, hMax = opts.hMax ?? 8.6;
  for (let i = 0; i < count; i++) {
    const a = rnd() * Math.PI * 2;
    const r = Math.pow(rnd(), 0.7) * baseR;
    const px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r;
    const h = hMin + rnd() * (hMax - hMin);
    const rad = 0.026 + rnd() * 0.016;
    const lean = (rnd() - 0.5) * 0.1;
    const leanZ = (rnd() - 0.5) * 0.1;

    // 竹竿（分 3 段，带轻微弯曲）
    const segs = 3;
    for (let s = 0; s < segs; s++) {
      const hh = h / segs;
      const geo = new THREE.CylinderGeometry(rad * (1 - s * 0.09), rad * (1 - (s + 0.5) * 0.09), hh, 7, 1, false);
      cylUV(geo, rad, hh, TILE.bamboo);
      geo.translate(0, hh / 2 + s * hh, 0);
      geo.rotateX(lean * s * 0.5);
      geo.rotateZ(leanZ * s * 0.5);
      geo.translate(px, 0, pz);
      culms.push(geo);
    }

    // 竹叶：沿上部 5-7 张交叉卡片
    const nLeaf = 5 + Math.floor(rnd() * 3);
    for (let k = 0; k < nLeaf; k++) {
      const s = 0.55 + rnd() * 0.75;
      const lg = new THREE.PlaneGeometry(1.5 * s, 1.5 * s);
      lg.rotateX((rnd() - 0.5) * 0.7);
      lg.rotateY(rnd() * Math.PI * 2);
      lg.rotateZ((rnd() - 0.5) * 0.5);
      lg.translate(
        px + (rnd() - 0.5) * 0.9,
        h * (0.5 + rnd() * 0.5),
        pz + (rnd() - 0.5) * 0.9
      );
      leaves.push(lg);
    }
  }
}

/* ------------------------------------------------------------
   香樟：树干 + 主枝 + 树冠卡片
------------------------------------------------------------ */
export function buildTree(x, z, rnd, barkGeos, canopyGeos, opts = {}) {
  const h = opts.h ?? 7.5;
  const r0 = opts.r ?? 0.3;
  // 主干（略微倾斜，带根部扩张）
  const trunk = new THREE.CylinderGeometry(r0 * 0.62, r0, h * 0.62, 10, 3);
  cylUV(trunk, r0, h * 0.62, TILE.bark);
  trunk.translate(x, h * 0.31, z);
  barkGeos.push(trunk);
  // 根部隆起
  for (let i = 0; i < 5; i++) {
    const a = rnd() * Math.PI * 2;
    const rg = new THREE.SphereGeometry(r0 * (0.5 + rnd() * 0.4), 6, 5);
    rg.scale(1, 0.5, 1);
    rg.translate(x + Math.cos(a) * r0 * 0.9, 0.08, z + Math.sin(a) * r0 * 0.9);
    barkGeos.push(rg);
  }
  // 主枝
  const branches = 4 + Math.floor(rnd() * 2);
  for (let i = 0; i < branches; i++) {
    const a = (i / branches) * Math.PI * 2 + rnd() * 0.6;
    const len = h * (0.3 + rnd() * 0.18);
    const g = new THREE.CylinderGeometry(r0 * 0.18, r0 * 0.42, len, 6, 1);
    cylUV(g, r0 * 0.3, len, TILE.bark);
    g.translate(0, len / 2, 0);
    g.rotateZ(0.6 + rnd() * 0.25);
    g.rotateY(a);
    g.translate(x, h * 0.55, z);
    barkGeos.push(g);
  }

  // 树冠：交叉叶片卡片成簇
  const clusters = 14 + Math.floor(rnd() * 5);
  for (let i = 0; i < clusters; i++) {
    const a = rnd() * Math.PI * 2;
    const rr = Math.pow(rnd(), 0.6) * h * 0.34;
    const cx = x + Math.cos(a) * rr;
    const cz = z + Math.sin(a) * rr;
    const cy = h * (0.56 + rnd() * 0.4);
    const s = 1.7 + rnd() * 1.5;
    for (let k = 0; k < 3; k++) {
      const g = new THREE.PlaneGeometry(s, s);
      g.rotateX((rnd() - 0.5) * 0.6);
      g.rotateY(k * Math.PI / 3 + rnd() * 0.4);
      g.rotateZ((rnd() - 0.5) * 0.4);
      g.translate(cx, cy, cz);
      canopyGeos.push(g);
    }
  }
}

/* ------------------------------------------------------------
   灌木 / 地被
------------------------------------------------------------ */
export function buildShrub(x, z, rnd, geos, scale = 1) {
  const n = 3 + Math.floor(rnd() * 3);
  for (let i = 0; i < n; i++) {
    const s = (0.8 + rnd() * 0.9) * scale;
    const g = new THREE.PlaneGeometry(s, s * 0.8);
    g.rotateX((rnd() - 0.5) * 0.5);
    g.rotateY(rnd() * Math.PI);
    g.translate(x + (rnd() - 0.5) * 0.8 * scale, 0.35 * scale + rnd() * 0.3, z + (rnd() - 0.5) * 0.8 * scale);
    geos.push(g);
  }
}

/* ------------------------------------------------------------
   荷叶 / 荷花
------------------------------------------------------------ */
function buildLotus(meta, rnd) {
  const g = new THREE.Group();
  g.name = 'lotus';
  const { center, size } = meta.pond;
  const padGeo = new THREE.CircleGeometry(0.42, 16);
  const pads = [];
  const flowers = [];
  const padMat = new THREE.MeshStandardMaterial({ color: 0x3f6b3a, roughness: 0.55, metalness: 0.02, side: THREE.DoubleSide });
  const flowerMat = new THREE.MeshStandardMaterial({ color: 0xe8b6c4, roughness: 0.6, side: THREE.DoubleSide });
  for (let i = 0; i < 26; i++) {
    const a = rnd() * Math.PI * 2;
    const r = Math.pow(rnd(), 0.6);
    const px = center.x + Math.cos(a) * r * size[0] * 0.42;
    const pz = center.z + Math.sin(a) * r * size[1] * 0.42;
    const pg = padGeo.clone();
    pg.rotateX(-Math.PI / 2 + (rnd() - 0.5) * 0.12);
    pg.rotateY(rnd() * Math.PI);
    pg.scale(0.8 + rnd() * 0.7, 0.8 + rnd() * 0.7, 1);
    pg.translate(px, center.y + 0.03, pz);
    pads.push(pg);
    if (i % 5 === 0) {
      const fg = new THREE.ConeGeometry(0.13, 0.26, 6, 1, true);
      fg.rotateX(Math.PI);
      fg.translate(px + 0.1, center.y + 0.16, pz + 0.1);
      flowers.push(fg);
    }
  }
  const padMesh = new THREE.Mesh(merge(pads), padMat);
  padMesh.receiveShadow = true;
  const flMesh = new THREE.Mesh(merge(flowers), flowerMat);
  flMesh.castShadow = true;
  g.add(padMesh, flMesh);
  return g;
}

/* ------------------------------------------------------------
   石灯笼
------------------------------------------------------------ */
export function buildLantern(parent, x, z, meta) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  CYL(g, MAT.stone, 0.32, 0.4, 0.18, 0, 0.09, 0, { seg: 8, tile: TILE.stone });
  CYL(g, MAT.stone, 0.1, 0.13, 0.85, 0, 0.6, 0, { seg: 8, tile: TILE.stone });
  B(g, MAT.stone, 0.46, 0.1, 0.46, 0, 1.07, 0, { tile: TILE.stone });
  // 灯室（四柱 + 玻璃）
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    B(g, MAT.stone, 0.07, 0.42, 0.07, sx * 0.16, 1.33, sz * 0.16, { tile: TILE.stone, cast: false });
  }
  const glass = B(g, MAT.lampGlass, 0.3, 0.36, 0.3, 0, 1.32, 0, { tile: 1, cast: false });
  glass.material = MAT.lampGlass;
  // 灯顶（四坡）
  const roof = new THREE.ConeGeometry(0.36, 0.26, 4);
  const rm = new THREE.Mesh(roof, MAT.tileCap);
  rm.position.y = 1.66; rm.rotation.y = Math.PI / 4;
  rm.castShadow = true;
  g.add(rm);
  CYL(g, MAT.tileCap, 0.04, 0.04, 0.12, 0, 1.82, 0, { seg: 6, tile: 1, cast: false });
  parent.add(g);
  meta.lamps.push({ pos: new THREE.Vector3(x, 1.35, z), intensity: 0.5, color: 0xffc27a, range: 5.5 });
  return g;
}

/* ------------------------------------------------------------
   长凳 / 垃圾桶 / 指示牌 / 自行车 / 消防栓 / 监控
------------------------------------------------------------ */
export function buildBench(parent, x, z, ry) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = ry;
  B(g, MAT.woodWarm, 1.9, 0.09, 0.46, 0, 0.44, 0, { tile: TILE.woodWarm });
  for (const s of [-1, 1]) {
    B(g, MAT.stone, 0.16, 0.4, 0.42, s * 0.72, 0.2, 0, { tile: TILE.stone });
  }
  B(g, MAT.woodWarm, 1.9, 0.08, 0.12, 0, 0.44, -0.18, { tile: TILE.woodWarm, cast: false });
  parent.add(g);
  return g;
}

export function buildBin(parent, x, z) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  CYL(g, MAT.metal, 0.26, 0.23, 0.72, 0, 0.36, 0, { seg: 16, tile: 1 });
  CYL(g, MAT.metal, 0.28, 0.28, 0.06, 0, 0.75, 0, { seg: 16, tile: 1 });
  CYL(g, MAT.metal, 0.1, 0.1, 0.05, 0, 0.79, 0, { seg: 10, tile: 1, cast: false });
  parent.add(g);
  return g;
}

export function buildSign(parent, x, z, ry, text) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = ry;
  CYL(g, MAT.metal, 0.04, 0.045, 1.5, 0, 0.75, 0, { seg: 8, tile: 1 });
  const tex = signPlaque(text, { w: 640, h: 320, bg: '#1e2422', fg: '#d8d2c4', font: '600 84px "Microsoft YaHei",sans-serif' });
  const m = MAT.plaque.clone(); m.map = tex;
  B(g, MAT.metal, 0.92, 0.5, 0.05, 0, 1.62, 0, { tile: 1 });
  PLANE(g, m, 0.86, 0.44, 0, 1.62, 0.031, { tile: 1, cast: false });
  parent.add(g);
  return g;
}

export function buildBike(parent, x, z, ry, rnd) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = ry;
  const wheel = new THREE.TorusGeometry(0.33, 0.028, 6, 18);
  for (const s of [-1, 1]) {
    const w = new THREE.Mesh(wheel, MAT.metal);
    w.position.set(s * 0.52, 0.33, 0);
    w.castShadow = true;
    g.add(w);
  }
  const tube = (x1, y1, x2, y2, r = 0.022) => {
    const len = Math.hypot(x2 - x1, y2 - y1);
    const c = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 6), MAT.metal);
    c.position.set((x1 + x2) / 2, (y1 + y2) / 2, 0);
    c.rotation.z = Math.atan2(x2 - x1, y2 - y1);
    c.castShadow = true;
    g.add(c);
  };
  tube(-0.52, 0.33, 0.05, 0.33);
  tube(0.05, 0.33, -0.12, 0.62);
  tube(-0.12, 0.62, 0.38, 0.66);
  tube(0.38, 0.66, 0.52, 0.33);
  tube(0.05, 0.33, 0.38, 0.66);
  tube(0.38, 0.66, 0.42, 0.86, 0.018);
  tube(0.42, 0.86, 0.32, 0.9, 0.018);
  tube(0.42, 0.86, 0.54, 0.9, 0.018);
  // 车座
  B(g, MAT.interior, 0.24, 0.06, 0.12, -0.16, 0.72, 0, { tile: 1, cast: false });
  parent.add(g);
  return g;
}

function buildHydrant(parent, x, z) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const red = new THREE.MeshStandardMaterial({ color: 0x8e2b24, roughness: 0.55, metalness: 0.35 });
  CYL(g, red, 0.13, 0.15, 0.62, 0, 0.31, 0, { seg: 12, tile: 1 });
  CYL(g, red, 0.16, 0.13, 0.1, 0, 0.66, 0, { seg: 12, tile: 1 });
  CYL(g, red, 0.05, 0.05, 0.34, 0, 0.45, 0, { seg: 8, tile: 1, rz: Math.PI / 2 });
  parent.add(g);
  return g;
}

/* ------------------------------------------------------------
   落叶（地面 + 水面）
------------------------------------------------------------ */
export function buildLitter(parent, rnd, meta) {
  const geo = new THREE.PlaneGeometry(0.5, 0.5);
  geo.rotateX(-Math.PI / 2);
  const count = 420;
  const im = new THREE.InstancedMesh(geo, MAT.litter, count);
  const m = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const s = new THREE.Vector3();
  const p = new THREE.Vector3();
  for (let i = 0; i < count; i++) {
    let px, pz, py = 0.012;
    if (i < 300) {
      // 树下、池边、墙角堆积
      const cluster = i % 3;
      if (cluster === 0) { px = -14 + (rnd() - 0.5) * 12; pz = 14 + (rnd() - 0.5) * 12; }
      else if (cluster === 1) { px = 14 + (rnd() - 0.5) * 12; pz = 10 + (rnd() - 0.5) * 12; }
      else { px = (rnd() - 0.5) * 50; pz = -12 + rnd() * 4; }
    } else {
      // 水面漂浮
      const { center, size } = meta.pond;
      const a = rnd() * Math.PI * 2, r = Math.pow(rnd(), 0.5);
      px = center.x + Math.cos(a) * r * size[0] * 0.42;
      pz = center.z + Math.sin(a) * r * size[1] * 0.4;
      py = meta.pond.waterY + 0.02;
    }
    p.set(px, py, pz);
    q.setFromEuler(new THREE.Euler(0, rnd() * Math.PI * 2, 0));
    const sc = 0.5 + rnd() * 0.9;
    s.set(sc, 1, sc);
    m.compose(p, q, s);
    im.setMatrixAt(i, m);
  }
  im.castShadow = false;
  im.receiveShadow = true;
  im.name = 'litter';
  parent.add(im);
  return im;
}

/* ============================================================
   组装植被与地物
   ============================================================ */
export function buildProps(scene, meta) {
  const rnd = mulberry32(20261211);
  const foliage = new THREE.Group(); foliage.name = 'foliage';
  const detail = new THREE.Group(); detail.name = 'detail';
  const props = new THREE.Group(); props.name = 'props';
  scene.add(foliage, detail, props);

  /* ---- 竹子（西墙后 + 池东 + 门内）---- */
  const culms = [], leaves = [];
  buildBambooCluster(-26.5, -6, 34, rnd, culms, leaves, { baseR: 3.0, hMin: 5.5, hMax: 8.8 });
  buildBambooCluster(-25.5, 4, 18, rnd, culms, leaves, { baseR: 1.8, hMin: 4.8, hMax: 7.4 });
  buildBambooCluster(19.5, 18.5, 14, rnd, culms, leaves, { baseR: 1.7, hMin: 4.6, hMax: 7.2 });
  buildBambooCluster(23.5, 22, 9, rnd, culms, leaves, { baseR: 1.3, hMin: 4.2, hMax: 6.4 });

  const culmMat = addWind(MAT.bamboo.clone(), 0.1, 0.9, 8);
  const leafMat = addWind(MAT.bambooLeaf.clone(), 0.34, 1.25, 8);
  const culmMesh = new THREE.Mesh(merge(culms), culmMat);
  culmMesh.castShadow = true; culmMesh.receiveShadow = true;
  const leafMesh = new THREE.Mesh(merge(leaves), leafMat);
  leafMesh.castShadow = true; leafMesh.receiveShadow = true;
  foliage.add(culmMesh, leafMesh);
  meta.windMats = [culmMat, leafMat];

  /* ---- 乔木 ---- */
  const barkGeos = [], canopyGeos = [];
  buildTree(-15.5, 17.5, rnd, barkGeos, canopyGeos, { h: 8.2, r: 0.34 });
  buildTree(16.5, 8.5, rnd, barkGeos, canopyGeos, { h: 7.4, r: 0.3 });
  buildTree(-20.5, -14.5, rnd, barkGeos, canopyGeos, { h: 6.8, r: 0.26 });
  const barkMesh = new THREE.Mesh(merge(barkGeos), MAT.bark);
  barkMesh.castShadow = true; barkMesh.receiveShadow = true;
  const canopyMat = addWind(MAT.canopy.clone(), 0.16, 0.7, 9);
  const canopyMesh = new THREE.Mesh(merge(canopyGeos), canopyMat);
  canopyMesh.castShadow = true; canopyMesh.receiveShadow = true;
  foliage.add(barkMesh, canopyMesh);
  meta.windMats.push(canopyMat);

  /* ---- 灌木（沿墙基、池岸）---- */
  const shrubGeos = [];
  for (let i = 0; i < 26; i++) {
    const x = -14 + rnd() * 28;
    buildShrub(x, -12.6 + (rnd() - 0.5) * 0.7, rnd, shrubGeos, 1.0);
  }
  for (let i = 0; i < 18; i++) {
    const a = rnd() * Math.PI * 2;
    const x = 1 + Math.cos(a) * (11.5 + rnd() * 2.2);
    const z = 4 + Math.sin(a) * (7.2 + rnd() * 1.4);
    buildShrub(x, z, rnd, shrubGeos, 0.8);
  }
  for (let i = 0; i < 14; i++) {
    buildShrub(-22.4 + (rnd() - 0.5) * 1.2, -14 + rnd() * 22, rnd, shrubGeos, 0.9);
  }
  const shrubMesh = new THREE.Mesh(merge(shrubGeos), canopyMat);
  shrubMesh.castShadow = true; shrubMesh.receiveShadow = true;
  foliage.add(shrubMesh);

  /* ---- 荷叶 ---- */
  foliage.add(buildLotus(meta, rnd));

  /* ---- 石灯笼 ---- */
  const lanternPos = [
    [-8.5, 12.6], [9.5, 12.4], [-6.2, -10.8], [6.2, -10.8]
  ];
  lanternPos.forEach(([x, z]) => buildLantern(detail, x, z, meta));

  /* ---- 长凳 / 垃圾桶 / 指示牌 ---- */
  buildBench(detail, -12.5, 9.5, 0.4);
  buildBench(detail, 12.8, 9.0, -0.4);
  buildBench(detail, -18.5, -8, Math.PI / 2);
  buildBench(detail, 15.5, -12, -Math.PI / 2);
  buildBin(detail, -10.5, 11.2);
  buildBin(detail, 11.6, 10.6);
  buildSign(detail, -3.2, 14.2, 0.2, '水庭 · 静思');
  buildSign(detail, 8.2, -11.2, Math.PI, '崇德书院 · 讲堂');

  /* ---- 自行车 ---- */
  for (let i = 0; i < 3; i++) buildBike(detail, 13.2 + i * 0.62, 3.6 + i * 0.2, 0.12 + i * 0.05, rnd);

  /* ---- 消防栓 / 监控 / 配电箱 ---- */
  buildHydrant(detail, -19.8, 3.2);
  // 监控（主楼檐下）
  const camG = new THREE.Group();
  B(camG, MAT.metalLight, 0.1, 0.1, 0.28, 0, 0, 0, { tile: 1 });
  CYL(camG, MAT.frame, 0.05, 0.05, 0.08, 0, 0, 0.16, { seg: 10, tile: 1, rx: Math.PI / 2, cast: false });
  camG.position.set(-8.5, 6.4, -12.9);
  camG.rotation.y = -0.5;
  detail.add(camG);

  /* ---- 接触阴影（物体落地感） ---- */
  {
    const spots = [
      [-15.5, 17.5, 3.4], [16.5, 8.5, 3.0], [-20.5, -14.5, 2.6],
      [-8.5, 12.6, 1.1], [9.5, 12.4, 1.1], [-6.2, -10.8, 1.1], [6.2, -10.8, 1.1],
      [-12.5, 9.5, 1.5], [12.8, 9.0, 1.5], [-18.5, -8, 1.5], [15.5, -12, 1.5],
      [-10.5, 11.2, 0.9], [11.6, 10.6, 0.9], [13.8, 3.8, 1.6], [-19.8, 3.2, 0.7],
      [19.5, 18.5, 2.6], [23.5, 22, 2.2], [-26.5, -6, 4.0], [-25.5, 4, 3.0]
    ];
    const geo = new THREE.PlaneGeometry(1, 1);
    geo.rotateX(-Math.PI / 2);
    const im = new THREE.InstancedMesh(geo, MAT.contact, spots.length);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), pv = new THREE.Vector3();
    spots.forEach(([x, z, r], i) => {
      pv.set(x, 0.012, z);
      sc.set(r * 2, 1, r * 2);
      m.compose(pv, q, sc);
      im.setMatrixAt(i, m);
    });
    im.renderOrder = 1;
    im.castShadow = false;
    im.receiveShadow = false;
    detail.add(im);
  }

  /* ---- 落叶 ---- */
  const litter = buildLitter(detail, rnd, meta);

  meta.foliage = foliage;
  meta.detailGroup = detail;
  meta.props = props;
  meta.litter = litter;

  return { foliage, detail, props };
}
