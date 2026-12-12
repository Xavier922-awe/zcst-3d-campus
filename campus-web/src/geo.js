import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/* 统一贴图密度：把 UV 换算成"米"，配合 tile（贴图覆盖米数）保证各构件纹理尺度一致 */
export function boxUV(geo, w, h, d, tile = 1) {
  const uv = geo.attributes.uv;
  // BoxGeometry 顶点顺序：+X,-X,+Y,-Y,+Z,-Z（每面 4 顶点）
  const dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
  for (let f = 0; f < 6; f++) {
    const [du, dv] = dims[f];
    for (let i = 0; i < 4; i++) {
      const idx = f * 4 + i;
      uv.setXY(idx, uv.getX(idx) * du / tile, uv.getY(idx) * dv / tile);
    }
  }
  uv.needsUpdate = true;
  return geo;
}

export function planeUV(geo, w, h, tile = 1) {
  const uv = geo.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * w / tile, uv.getY(i) * h / tile);
  uv.needsUpdate = true;
  return geo;
}

export function cylUV(geo, radius, h, tile = 1) {
  const uv = geo.attributes.uv;
  const circ = 2 * Math.PI * radius;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * circ / tile, uv.getY(i) * h / tile);
  uv.needsUpdate = true;
  return geo;
}

export function merge(geos) {
  const clean = geos.filter(Boolean);
  if (!clean.length) return null;
  const g = mergeGeometries(clean, false);
  clean.forEach(x => x.dispose());
  return g;
}

/* 圆角矩形轮廓（用于水池、铺装、种植池） */
export function roundedRectShape(w, d, r) {
  const s = new THREE.Shape();
  const hw = w / 2, hd = d / 2;
  s.moveTo(-hw + r, -hd);
  s.lineTo(hw - r, -hd);
  s.quadraticCurveTo(hw, -hd, hw, -hd + r);
  s.lineTo(hw, hd - r);
  s.quadraticCurveTo(hw, hd, hw - r, hd);
  s.lineTo(-hw + r, hd);
  s.quadraticCurveTo(-hw, hd, -hw, hd - r);
  s.lineTo(-hw, -hd + r);
  s.quadraticCurveTo(-hw, -hd, -hw + r, -hd);
  return s;
}

/* 有机曲线的水池轮廓 */
export function pondShape(w, d, seedPhase = 0) {
  const s = new THREE.Shape();
  const pts = [];
  const N = 64;
  for (let i = 0; i < N; i++) {
    const a = (i / N) * Math.PI * 2;
    const r = 1 + 0.06 * Math.sin(a * 3 + seedPhase) + 0.035 * Math.sin(a * 5 - seedPhase * 2) + 0.02 * Math.cos(a * 7);
    pts.push(new THREE.Vector2(Math.cos(a) * w / 2 * r, Math.sin(a) * d / 2 * r));
  }
  s.setFromPoints(pts);
  s.closePath();
  return s;
}

/* 让平面沿某方向轻微起伏（铺装排水、地面沉降） */
export function warpPlane(geo, amp = 0.02, freq = 0.4) {
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i);
    pos.setZ(i, Math.sin(x * freq) * Math.cos(y * freq * 1.3) * amp);
  }
  geo.computeVertexNormals();
  return geo;
}

/* 弧形桥/栈道：沿弧线生成板面，返回 {deckGeo, rails, curve} */
export function arcPath(cx, cz, radius, a0, a1, steps = 40) {
  const pts = [];
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const a = a0 + (a1 - a0) * t;
    pts.push(new THREE.Vector3(cx + Math.cos(a) * radius, 0, cz + Math.sin(a) * radius));
  }
  return pts;
}

export function ribbonGeometry(pts, width, y, thickness = 0.12) {
  const geos = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i], b = pts[i + 1];
    const len = a.distanceTo(b) * 1.08;
    const mid = a.clone().add(b).multiplyScalar(0.5);
    const ang = Math.atan2(b.z - a.z, b.x - a.x);
    const g = new THREE.BoxGeometry(len, thickness, width);
    g.rotateY(-ang);
    g.translate(mid.x, y, mid.z);
    geos.push(g);
  }
  return merge(geos);
}

export function randomRange(rnd, a, b) { return a + (b - a) * rnd(); }
