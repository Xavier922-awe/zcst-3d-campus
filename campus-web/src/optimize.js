import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/* ============================================================
   静态几何合并：把同材质的静态 mesh 合并成一个 draw call
   —— 1700+ 次绘制 → 数十次，帧率提升一个量级
   ============================================================ */
export function optimizeStatic(root, { keep = [] } = {}) {
  const keepSet = new Set(keep);
  const groups = new Map();
  const remove = [];

  root.updateMatrixWorld(true);

  root.traverse((o) => {
    if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh) return;
    if (keepSet.has(o)) return;
    const m = o.material;
    if (!m || m.transparent || m.isShaderMaterial) return;
    if (o.userData.noMerge) return;
    // 文本/贴图唯一材质不合并（匾额等）
    if (m.userData.unique) return;

    let g = o.geometry.clone();
    g.applyMatrix4(o.matrixWorld);
    // 统一属性，避免 merge 失败
    for (const name of Object.keys(g.attributes)) {
      if (!['position', 'normal', 'uv'].includes(name)) g.deleteAttribute(name);
    }
    if (!g.attributes.normal) g.computeVertexNormals();
    if (!g.attributes.uv) {
      const count = g.attributes.position.count;
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
    }
    if (g.index) g = g.toNonIndexed();

    const key = m.uuid;
    if (!groups.has(key)) groups.set(key, { mat: m, geos: [] });
    groups.get(key).geos.push(g);
    remove.push(o);
  });

  remove.forEach((o) => o.parent && o.parent.remove(o));

  const merged = new THREE.Group();
  merged.name = 'staticMerged';
  root.add(merged);

  let drawCalls = 0, tris = 0;
  groups.forEach(({ mat, geos }) => {
    if (!geos.length) return;
    let g = null;
    try {
      g = mergeGeometries(geos, false);
    } catch (e) {
      // 单个失败则退回逐块添加
      geos.forEach((gg) => {
        const mesh = new THREE.Mesh(gg, mat);
        mesh.castShadow = true; mesh.receiveShadow = true;
        merged.add(mesh);
        drawCalls++;
      });
      return;
    }
    geos.forEach((gg) => gg.dispose());
    if (!g) return;
    g.computeBoundingSphere();
    const mesh = new THREE.Mesh(g, mat);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    merged.add(mesh);
    drawCalls++;
    tris += (g.attributes.position.count / 3) | 0;
  });

  return { drawCalls, tris, groups: groups.size };
}
