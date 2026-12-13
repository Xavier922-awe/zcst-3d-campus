import * as THREE from 'three';
import * as T from './textures.js';

/* ============================================================
   材质库：全部基于程序化 PBR 贴图，按构件区分贴图密度
   tile 单位为"米"——贴图覆盖的实际尺寸
   ============================================================ */

export const TEX = {};

export function buildTextures() {
  TEX.paving = T.granitePaving(1024);
  TEX.stone = T.stoneBlocks(512, 5);
  TEX.plaster = T.plasterWall(1024);
  TEX.roof = T.roofPanTiles(512);
  TEX.bamboo = T.bambooCulm(512);
  TEX.bambooLeaf = T.bambooLeafCard(512);
  TEX.bark = T.treeBark(512);
  TEX.canopy = T.canopyCard(512);
  TEX.woodDark = T.woodPlanks(512, { planks: 3, weathered: 0.15, dark: true });
  TEX.woodDeck = T.woodPlanks(512, { planks: 5, weathered: 0.72, dark: false });
  TEX.woodWarm = T.woodPlanks(512, { planks: 4, weathered: 0.05, dark: false });
  TEX.ground = T.groundCover(512);
  TEX.pebble = T.pebbleBed(512);
  TEX.concrete = T.concrete(512);
  TEX.waterN = T.waterNormal(512);
  TEX.metal = T.paintedMetal(512, [46, 50, 54]);
  TEX.metalLight = T.paintedMetal(512, [176, 178, 176]);
  TEX.litter = T.leafLitter(256);
  TEX.lattice = T.latticePattern(512, 4, 8);
  // 国学院园区专用
  TEX.brick = T.redBrick(1024);
  TEX.cream = T.creamPanel(512);
  TEX.greenTile = T.greenGlazedTile(512);
  TEX.whiteStone = T.whiteStone(512);
}

// 复制贴图并设置平铺（共享 image，避免重复生成）
export function rep(tex, x, y = x, rot = 0) {
  const t = tex.clone();
  t.needsUpdate = true;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(x, y);
  if (rot) { t.center.set(0.5, 0.5); t.rotation = rot; }
  return t;
}

function pbr(tex, { tile = 1, rough = 1, metal = 0, normalScale = 1, color = 0xffffff, env = 1, side = THREE.FrontSide } = {}) {
  // 贴图本身 repeat=1，纹理密度由几何体 UV（单位：米/tile）控制
  const m = new THREE.MeshStandardMaterial({
    color,
    map: tex.map,
    roughnessMap: tex.roughnessMap || null,
    normalMap: tex.normalMap || null,
    roughness: rough,
    metalness: metal,
    envMapIntensity: env,
    side
  });
  if (m.normalMap) m.normalScale.set(normalScale, normalScale);
  m.userData.tile = tile;
  return m;
}

export const MAT = {};

export function buildMaterials() {
  // 广场铺装（花岗岩，湿痕明显 → 粗糙度贴图带低值区）
  MAT.paving = pbr(TEX.paving, { tile: 3.2, rough: 1.0, env: 0.8 });
  MAT.paving.color.setHex(0xd2d2ce);
  MAT.paving.normalScale.set(0.85, 0.85);

  // 台基 / 驳岸石材
  MAT.stone = pbr(TEX.stone, { tile: 2.6, rough: 1.0, env: 0.55 });
  MAT.stone.normalScale.set(1.25, 1.25);

  // 白灰泥墙
  MAT.plaster = pbr(TEX.plaster, { tile: 4.2, rough: 1.0, env: 0.5 });
  MAT.plaster.normalScale.set(0.55, 0.55);

  // 屋面（板瓦）
  MAT.roof = pbr(TEX.roof, { tile: 2.2, rough: 1.0, env: 0.85 });
  MAT.roof.normalScale.set(1.5, 1.5);

  // 筒瓦（瓦垄圆柱）
  MAT.tileBarrel = new THREE.MeshStandardMaterial({
    color: 0x525a60, roughness: 0.62, metalness: 0.03, envMapIntensity: 0.9,
    normalMap: rep(TEX.roof.normalMap, 3, 1)
  });
  MAT.tileBarrel.normalScale.set(0.35, 0.35);

  // 瓦当 / 滴水（陶质，稍亮）
  MAT.tileCap = new THREE.MeshStandardMaterial({
    color: 0x5c6469, roughness: 0.52, metalness: 0.02, envMapIntensity: 1.0
  });

  // 竹竿
  MAT.bamboo = pbr(TEX.bamboo, { tile: 1.0, rough: 0.72, env: 0.45 });
  MAT.bamboo.normalScale.set(1.0, 1.0);

  // 竹叶
  MAT.bambooLeaf = new THREE.MeshStandardMaterial({
    map: TEX.bambooLeaf, transparent: false, alphaTest: 0.42,
    side: THREE.DoubleSide, roughness: 0.62, metalness: 0,
    color: 0xffffff, envMapIntensity: 0.35
  });

  // 树皮
  MAT.bark = pbr(TEX.bark, { tile: 1.6, rough: 1.0, env: 0.3 });
  MAT.bark.normalScale.set(1.6, 1.6);

  // 树冠叶片
  MAT.canopy = new THREE.MeshStandardMaterial({
    map: TEX.canopy, alphaTest: 0.4, side: THREE.DoubleSide,
    roughness: 0.7, metalness: 0, envMapIntensity: 0.3
  });

  // 深色木构（柱、梁、椽）
  MAT.woodDark = pbr(TEX.woodDark, { tile: 1.2, rough: 0.85, env: 0.35 });
  MAT.woodDark.color.set(0x9a8a76);

  // 栈道木地板
  MAT.woodDeck = pbr(TEX.woodDeck, { tile: 1.4, rough: 0.9, env: 0.3 });
  MAT.woodDeck.normalScale.set(1.1, 1.1);

  // 暖色木（美人靠、家具）
  MAT.woodWarm = pbr(TEX.woodWarm, { tile: 1.1, rough: 0.7, env: 0.4 });

  // 地被
  MAT.ground = pbr(TEX.ground, { tile: 2.4, rough: 1.0, env: 0.25 });
  MAT.ground.normalScale.set(1.0, 1.0);

  // 卵石
  MAT.pebble = pbr(TEX.pebble, { tile: 1.6, rough: 1.0, env: 0.35 });
  MAT.pebble.normalScale.set(1.2, 1.2);

  // 混凝土
  MAT.concrete = pbr(TEX.concrete, { tile: 2.0, rough: 1.0, env: 0.4 });

  // 金属
  MAT.metal = new THREE.MeshStandardMaterial({
    color: 0x53585c, roughness: 0.42, metalness: 0.72, envMapIntensity: 1.1,
    map: rep(TEX.metal.map, 2, 2), roughnessMap: rep(TEX.metal.roughnessMap, 2, 2)
  });
  MAT.metalLight = new THREE.MeshStandardMaterial({
    color: 0xd9d6cd, roughness: 0.62, metalness: 0.15, envMapIntensity: 0.55
  });

  // 玻璃（幕墙）
  MAT.glass = new THREE.MeshPhysicalMaterial({
    color: 0x33474d, metalness: 0.05, roughness: 0.06,
    transparent: true, opacity: 0.72, envMapIntensity: 1.6,
    side: THREE.DoubleSide, clearcoat: 1, clearcoatRoughness: 0.03,
    depthWrite: false
  });

  // 深色窗框
  MAT.frame = new THREE.MeshStandardMaterial({
    color: 0x2a2c2e, roughness: 0.44, metalness: 0.6, envMapIntensity: 1.0
  });

  // 格栅
  MAT.lattice = new THREE.MeshStandardMaterial({
    map: TEX.lattice, alphaTest: 0.5, side: THREE.DoubleSide,
    color: 0xffffff, roughness: 0.72, metalness: 0.05, envMapIntensity: 0.45
  });

  // 落叶
  MAT.litter = new THREE.MeshStandardMaterial({
    map: TEX.litter, alphaTest: 0.35, side: THREE.DoubleSide,
    roughness: 0.85, metalness: 0, envMapIntensity: 0.2
  });

  // 室内（暗部体积 + 夜间暖光）
  MAT.interior = new THREE.MeshStandardMaterial({ color: 0x554d42, roughness: 0.9, metalness: 0 });
  MAT.interiorLit = new THREE.MeshStandardMaterial({
    color: 0x8a7659, roughness: 0.9, emissive: 0xffc37a, emissiveIntensity: 0
  });

  // 灯罩 / 发光体
  MAT.lampGlass = new THREE.MeshStandardMaterial({
    color: 0xfff2d8, roughness: 0.3, metalness: 0, transparent: true, opacity: 0.85,
    emissive: 0xffd9a0, emissiveIntensity: 0
  });

  // 窗纸 / 内衬（格栅窗后的浅色底面）
  MAT.paper = new THREE.MeshStandardMaterial({
    color: 0xcfc7b4, roughness: 0.92, metalness: 0, envMapIntensity: 0.35,
    emissive: 0xffd9a0, emissiveIntensity: 0
  });

  // 接触阴影
  MAT.contact = new THREE.MeshBasicMaterial({
    map: T.contactShadow(256), transparent: true, depthWrite: false,
    opacity: 0.85, side: THREE.DoubleSide, blending: THREE.NormalBlending
  });

  // 赤陶红砖
  MAT.brick = pbr(TEX.brick, { tile: 1.44, rough: 1.0, env: 0.35 });
  MAT.brick.normalScale.set(0.9, 0.9);

  // 米色山花
  MAT.cream = pbr(TEX.cream, { tile: 3.0, rough: 1.0, env: 0.3 });
  MAT.cream.normalScale.set(0.5, 0.5);

  // 绿琉璃瓦
  MAT.roofGreen = pbr(TEX.greenTile, { tile: 1.45, rough: 0.9, env: 1.25 });
  MAT.roofGreen.normalScale.set(2.2, 2.2);
  // 屋面用双面（自建曲面，避免个别三角面背面剔除）
  MAT.roofGreenDS = MAT.roofGreen.clone();
  MAT.roofGreenDS.side = THREE.DoubleSide;

  // 红色花岗岩（广场分隔带）
  MAT.stoneRed = pbr(TEX.stone, { tile: 2.6, rough: 1.0, env: 0.55 });
  MAT.stoneRed.color.setHex(0xb4624a);

  // 汉白玉栏板
  MAT.whiteStone = pbr(TEX.whiteStone, { tile: 2.0, rough: 0.85, env: 0.5 });

  // 深色木构（檐下、门廊）
  MAT.timber = new THREE.MeshStandardMaterial({
    color: 0x5b3d2a, roughness: 0.78, metalness: 0.03, envMapIntensity: 0.4,
    map: TEX.woodDark.map, normalMap: TEX.woodDark.normalMap
  });

  // 橙木（学术交流中心斗拱/梁架）
  MAT.timberOrange = new THREE.MeshStandardMaterial({
    color: 0xb96a30, roughness: 0.62, metalness: 0.05, envMapIntensity: 0.6
  });

  // 木匾
  MAT.plaque = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.72, metalness: 0.05 });

  // 水面（由 water.js 替换）
  MAT.water = new THREE.MeshStandardMaterial({ color: 0x1d3b3c, roughness: 0.05, metalness: 0.2 });

  return MAT;
}

/* 低模对照材质（写实度滑杆拉到 0 时的观感） */
export function flatMaterial(color) {
  return new THREE.MeshLambertMaterial({ color, flatShading: true });
}
