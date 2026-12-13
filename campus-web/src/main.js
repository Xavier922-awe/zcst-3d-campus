import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js';
import { SSAOPass } from 'three/addons/postprocessing/SSAOPass.js';

import { buildTextures, buildMaterials, MAT, TEX } from './materials.js';
import { buildZcst } from './zcst.js';
import { optimizeStatic } from './optimize.js';
import { updateWind } from './props.js';
import { Water } from './water.js';
import { Environment, TIMES } from './sky.js';
import { pondShape } from './geo.js';

const $ = (s) => document.querySelector(s);
const nextFrame = () => new Promise(r => requestAnimationFrame(() => setTimeout(r, 0)));

// 调试/低配模式：?q=low 降低阴影与后期，便于无头浏览器或集显运行
const QS = new URLSearchParams(location.search);
const LOWQ = QS.get('q') === 'low';

const state = {
  realism: 1,
  shadows: true,
  reflect: true,
  foliage: true,
  grain: true,
  time: 'afternoon'
};

let renderer, scene, camera, controls, composer, env, water, campus, props, gradePass, bloomPass, ssaoPass;
let clock, lamps = [], windMats = [];
let camTween = null;
const matRecords = [];

/* ---------------- 启动 ---------------- */
async function boot() {
  const bar = $('#bar'), status = $('#status');
  const step = async (pct, text) => {
    if (bar) bar.style.width = pct + '%';
    if (status) status.textContent = text;
    await nextFrame();
  };

  await step(4, '初始化渲染器…');
  initRenderer();

  await step(12, '生成程序化材质：花岗岩铺装…');
  buildTextures();
  await step(38, '生成材质：瓦当 / 竹 / 木 / 灰泥…');
  buildMaterials();
  await step(52, '构建正心楼与五重塔…');
  const built = buildZcst(scene);
  campus = built.root;
  const meta = built.meta;

  await step(66, '布置竹林与地物…');
  props = { foliage: meta.foliage, detail: meta.detailGroup, props: null };
  lamps = meta.lamps;
  windMats = meta.windMats || [];

  await step(72, '合并静态几何（降低绘制调用）…');
  const opt1 = optimizeStatic(campus, {});
  const opt2 = meta.detailGroup ? optimizeStatic(meta.detailGroup, {}) : { drawCalls: 0 };
  console.log('[opt] merged groups', opt1.groups + opt2.groups, 'tris', opt1.tris);

  await step(78, '注入水体与反射…');
  buildWater(meta);

  await step(86, '烘焙天空与环境光…');
  env = new Environment(scene, renderer, { shadowSize: LOWQ ? 2048 : 4096 });
  env.setTime(state.time);

  await step(92, '配置后期与光照…');
  initLights(meta);
  initPost();
  collectMaterials();
  initUI();
  initCamera();

  await step(100, '就绪');
  document.body.classList.add('ready');
  setTimeout(() => { const l = $('#loading'); if (l) l.classList.add('hide'); }, 380);

  clock = new THREE.Clock();
  renderer.setAnimationLoop(tick);
  window.__THREE = THREE;
  window.__gridRT = () => {
    if (!water) return null;
    const rt = water.renderTarget;
    const w = rt.width, h = rt.height;
    const buf = new Uint16Array(4);
    const rows = [];
    const half2float = (h16) => {
      const s = (h16 & 0x8000) ? -1 : 1, e = (h16 >> 10) & 0x1f, m = h16 & 0x3ff;
      if (e === 0) return s * Math.pow(2, -14) * (m / 1024);
      if (e === 31) return s * Infinity;
      return s * Math.pow(2, e - 15) * (1 + m / 1024);
    };
    for (let gy = 7; gy >= 0; gy--) {
      const row = [];
      for (let gx = 0; gx < 8; gx++) {
        renderer.readRenderTargetPixels(rt, Math.floor((gx + 0.5) * w / 8), Math.floor((gy + 0.5) * h / 8), 1, 1, buf);
        const l = 0.2126 * half2float(buf[0]) + 0.7152 * half2float(buf[1]) + 0.0722 * half2float(buf[2]);
        row.push(Math.round(Math.min(1, Math.max(0, l)) * 99).toString().padStart(2, '0'));
      }
      rows.push(row.join(' '));
    }
    return rows;
  };

  window.__readWaterRT = () => {
    if (!water) return null;
    const rt = water.renderTarget;
    const w = rt.width, h = rt.height;
    const buf = new Uint16Array(4 * 9);
    const out = [];
    for (const [px, py] of [[0.5, 0.5], [0.25, 0.7], [0.75, 0.3]]) {
      try {
        renderer.readRenderTargetPixels(rt, Math.floor(px * w), Math.floor(py * h), 1, 1, buf);
        out.push(Array.from(buf.slice(0, 4)));
      } catch (e) { out.push('err:' + e.message); }
    }
    return { size: [w, h], samples: out };
  };
  window.__scene = { scene, renderer, camera, env, water, campus, props, controls, state, applyRealism, setTime, gotoView };
}

function initRenderer() {
  const canvas = $('#view');
  renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: false,
    powerPreference: 'high-performance',
    stencil: false
  });
  renderer.setPixelRatio(LOWQ ? 1 : Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.9;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x101820);

  camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.5, 12000);
  camera.position.set(17, 8.5, 27);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 3.2, -6);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 3;
  controls.maxDistance = 95;
  controls.maxPolarAngle = Math.PI * 0.495;
  controls.minPolarAngle = 0.12;
  controls.update();

  window.addEventListener('resize', onResize);
}

function buildWater(meta) {
  const { center, shape, waterY, size } = meta.pond;
  const geo = new THREE.ShapeGeometry(shape, 64);
  geo.rotateX(-Math.PI / 2);
  water = new Water(geo, {
    normalMap: TEX.waterN, size: LOWQ ? 384 : 1024,
    color: 0x2f5a60,
    deep: 0x122b31,
    distortion: 0.028
  });
  water.position.set(center.x, waterY, center.z);
  water.name = 'water';
  scene.add(water);
  meta.water = water;
}

function initLights(meta) {
  meta.lampLights = [];
  // 只保留前 10 个灯位，避免过多点光源
  lamps.slice(0, 10).forEach((l) => {
    const pl = new THREE.PointLight(l.color || 0xffc27a, 0, (l.range || 6) * 2.2, 2);
    pl.position.copy(l.pos);
    pl.castShadow = false;
    pl.userData.isLamp = true;
    scene.add(pl);
    meta.lampLights.push(pl);
  });
  // 主楼入口重点照明（黄昏/夜间）
  const entry = new THREE.SpotLight(0xffd9a8, 0, 20, Math.PI * 0.3, 0.6, 2);
  entry.position.set(0, 7.4, -8);
  entry.target.position.set(0, 1.2, -13);
  entry.userData.isEntry = true;
  scene.add(entry, entry.target);
  meta.entrySpot = entry;
  // 水面反光补光
  const fill = new THREE.PointLight(0x8fb8c8, 0, 30, 2);
  fill.position.set(1, 1.5, 4);
  scene.add(fill);
  meta.waterFill = fill;
}

function initPost() {
  const w = window.innerWidth, h = window.innerHeight;
  const rt = new THREE.WebGLRenderTarget(w, h, {
    type: THREE.HalfFloatType,
    samples: 0
  });
  composer = new EffectComposer(renderer, rt);
  composer.setPixelRatio(LOWQ ? 1 : Math.min(window.devicePixelRatio, 2));
  composer.setSize(w, h);

  composer.addPass(new RenderPass(scene, camera));

  if (!LOWQ) {
    ssaoPass = new SSAOPass(scene, camera, w, h);
    ssaoPass.kernelRadius = 0.55;
    ssaoPass.minDistance = 0.0015;
    ssaoPass.maxDistance = 0.16;
    ssaoPass.kernelSize = 24;
    ssaoPass.enabled = false;
    composer.addPass(ssaoPass);
  }

  bloomPass = new UnrealBloomPass(new THREE.Vector2(w, h), 0.12, 0.45, 1.05);
  bloomPass.enabled = !LOWQ;
  composer.addPass(bloomPass);

  composer.addPass(new OutputPass());

  // 胶片质感：暗角 + 颗粒 + 轻微色散
  gradePass = new ShaderPass({
    uniforms: {
      tDiffuse: { value: null },
      uTime: { value: 0 },
      uGrain: { value: 0.03 },
      uVignette: { value: 0.42 },
      uCA: { value: 0.0012 }
    },
    vertexShader: /* glsl */`
      varying vec2 vUv;
      void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
    `,
    fragmentShader: /* glsl */`
      uniform sampler2D tDiffuse;
      uniform float uTime, uGrain, uVignette, uCA;
      varying vec2 vUv;
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123); }
      void main() {
        vec2 uv = vUv;
        vec2 d = uv - 0.5;
        float r2 = dot(d, d);
        vec3 col;
        col.r = texture2D(tDiffuse, uv + d * uCA * r2 * 6.0).r;
        col.g = texture2D(tDiffuse, uv).g;
        col.b = texture2D(tDiffuse, uv - d * uCA * r2 * 6.0).b;
        // 暗角
        float vig = smoothstep(0.98, 0.28, length(d) * 1.22);
        col *= mix(1.0, vig, uVignette);
        // 颗粒
        float n = hash(uv * vec2(1920.0, 1080.0) + fract(uTime) * 91.7);
        col += (n - 0.5) * uGrain;
        gl_FragColor = vec4(col, 1.0);
      }
    `
  });
  composer.addPass(gradePass);

  if (!LOWQ) {
    const smaa = new SMAAPass(w * renderer.getPixelRatio(), h * renderer.getPixelRatio());
    composer.addPass(smaa);
  }
}

function collectMaterials() {
  const seen = new Set();
  scene.traverse((o) => {
    if (!o.isMesh && !o.isInstancedMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    mats.forEach((m) => {
      if (!m || seen.has(m)) return;
      seen.add(m);
      if (m.isShaderMaterial) return;
      m.userData.baseEnv = m.envMapIntensity ?? 1;
      matRecords.push({
        mat: m,
        map: m.map || null,
        normalMap: m.normalMap || null,
        roughnessMap: m.roughnessMap || null,
        aoMap: m.aoMap || null,
        baseRough: m.roughness,
        baseMetal: m.metalness
      });
    });
  });
}

/* ---------------- 写实度 ---------------- */
let lastRealismState = {};
function applyRealism(v) {
  state.realism = v;
  const mapsOn = v > 0.2;
  const normalOn = v > 0.45;
  const roughOn = v > 0.35;
  const flat = v < 0.15;

  const key = `${mapsOn}${normalOn}${roughOn}${flat}`;
  const changed = key !== lastRealismState.key;
  lastRealismState.key = key;

  if (changed) {
    matRecords.forEach((r) => {
      const m = r.mat;
      m.map = mapsOn ? r.map : null;
      m.normalMap = normalOn ? r.normalMap : null;
      m.roughnessMap = roughOn ? r.roughnessMap : null;
      m.flatShading = flat;
      m.roughness = mapsOn ? r.baseRough : 0.85;
      m.metalness = mapsOn ? r.baseMetal : 0.05;
      m.needsUpdate = true;
    });
  }

  // 环境光强度
  const envScale = 0.15 + 0.85 * v;
  matRecords.forEach((r) => {
    if (r.mat.envMapIntensity !== undefined) r.mat.envMapIntensity = r.mat.userData.baseEnv * envScale;
  });

  // 阴影
  renderer.shadowMap.enabled = state.shadows && v > 0.28;
  renderer.shadowMap.needsUpdate = true;

  // 水面
  if (water) {
    water.material.uniforms.uRipple.value = 0.25 + v * 1.0;
    water.material.uniforms.uReflectivity.value = v > 0.4 ? 1 : 0.15;
    water._enabled = state.reflect && v > 0.4;
  }

  // 细节层级
  if (props) {
    props.detail.visible = v > 0.5;
    props.foliage.visible = state.foliage && v > 0.32;
  }
  if (bloomPass) bloomPass.enabled = v > 0.75;
  if (gradePass) {
    gradePass.uniforms.uGrain.value = state.grain && v > 0.7 ? 0.032 : 0;
    gradePass.uniforms.uVignette.value = 0.2 + 0.3 * v;
    gradePass.uniforms.uCA.value = v > 0.85 ? 0.0012 : 0;
  }
  const sl = $('#realismVal');
  if (sl) sl.textContent = Math.round(v * 100) + '%';
}

/* ---------------- 时段 ---------------- */
function setTime(name) {
  state.time = name;
  const t = env.setTime(name);
  document.querySelectorAll('[data-time]').forEach(b => b.classList.toggle('on', b.dataset.time === name));
  const lampOn = t.lamps;
  MAT.lampGlass.emissiveIntensity = 0.15 + lampOn * 3.2;
  MAT.interiorLit.emissiveIntensity = lampOn * 1.6;
  if (MAT.paper) MAT.paper.emissiveIntensity = lampOn * 0.75;
  scene.traverse((o) => {
    if (o.isPointLight && o.userData.isLamp) o.intensity = lampOn * 9;
    if (o.isSpotLight && o.userData.isEntry) o.intensity = lampOn * 40;
  });
}

/* ---------------- 相机预设 ---------------- */
const VIEWS = {
  entry: { pos: [2, 6, 74], target: [-10, 13, -22] },
  pond: { pos: [-8, 2.0, 34], target: [6, 1.0, 2] },
  eave: { pos: [16, 3.4, -6], target: [-6, 10, -22] },
  balcony: { pos: [-34, 12, 4], target: [-55, 26, -28] },
  bamboo: { pos: [-14, 2.2, 30], target: [-30, 7, 8] },
  aerial: { pos: [66, 58, 76], target: [-6, 6, -14] }
};

function gotoView(name) {
  const v = VIEWS[name];
  if (!v) return;
  camTween = {
    t: 0,
    fromPos: camera.position.clone(),
    toPos: new THREE.Vector3(...v.pos),
    fromTarget: controls.target.clone(),
    toTarget: new THREE.Vector3(...v.target)
  };
  document.querySelectorAll('[data-view]').forEach(b => b.classList.toggle('on', b.dataset.view === name));
}

function initCamera() {
  document.querySelectorAll('[data-view]').forEach(b => {
    b.addEventListener('click', () => gotoView(b.dataset.view));
  });
}

/* ---------------- UI ---------------- */
function initUI() {
  document.querySelectorAll('[data-time]').forEach(b => {
    b.addEventListener('click', () => setTime(b.dataset.time));
  });

  const slider = $('#realism');
  if (slider) {
    const paint = () => slider.style.setProperty('--p', slider.value + '%');
    paint();
    slider.addEventListener('input', () => {
      paint();
      applyRealism(parseInt(slider.value, 10) / 100);
    });
    applyRealism(parseInt(slider.value, 10) / 100);
  }

  const bind = (id, key, after) => {
    const el = $(id);
    if (!el) return;
    el.addEventListener('change', () => {
      state[key] = el.checked;
      applyRealism(state.realism);
      if (after) after();
    });
  };
  bind('#tgShadow', 'shadows');
  bind('#tgReflect', 'reflect');
  bind('#tgFoliage', 'foliage');
  bind('#tgGrain', 'grain');

  // 启动即进入入口机位
  const v0 = VIEWS.entry;
  camera.position.set(...v0.pos);
  controls.target.set(...v0.target);
  controls.update();
  document.querySelectorAll('[data-view]').forEach(b => b.classList.toggle('on', b.dataset.view === 'entry'));
  document.querySelectorAll('[data-time]').forEach(b => b.classList.toggle('on', b.dataset.time === state.time));
}

/* ---------------- 主循环 ---------------- */
let frames = 0, fpsT = 0;
function tick() {
  const dt = Math.min(clock.getDelta(), 0.05);
  const t = clock.elapsedTime;

  if (camTween) {
    camTween.t = Math.min(1, camTween.t + dt / 1.25);
    const e = camTween.t < 0.5 ? 4 * camTween.t ** 3 : 1 - Math.pow(-2 * camTween.t + 2, 3) / 2;
    camera.position.lerpVectors(camTween.fromPos, camTween.toPos, e);
    controls.target.lerpVectors(camTween.fromTarget, camTween.toTarget, e);
    if (camTween.t >= 1) camTween = null;
  }
  controls.update();

  if (env) env.update(dt, t);
  if (water) {
    water.material.uniforms.uTime.value = t;
    if (env) {
      const sp = env.sun.position.clone().normalize();
      water.material.uniforms.uSunDir.value.copy(sp);
      water.material.uniforms.uSunColor.value.copy(env.sun.color);
      water.material.uniforms.uSunIntensity.value = Math.min(env.sun.intensity / 3, 1.2);
      water.material.uniforms.uExposure.value = 0.85 + (env.cfg.exposure - 0.8) * 0.4;
      water.material.uniforms.uSky.value.copy(env.skyMat.uniforms.uHorizon.value).lerp(env.skyMat.uniforms.uTop.value, 0.35);
    }
  }
  updateWind(windMats, t);
  if (gradePass) gradePass.uniforms.uTime.value = t;

  // 灯
  const lampOn = env ? env.cfg.lamps : 0;
  scene.traverse((o) => {
    if (o.isPointLight && o.userData.isLamp) o.intensity = lampOn * 9;
    if (o.isSpotLight && o.userData.isEntry) o.intensity = lampOn * 40;
  });

  composer.render();

  frames++; fpsT += dt;
  if (fpsT > 0.5) {
    const fps = Math.round(frames / fpsT);
    const el = $('#fps');
    if (el) el.textContent = fps + ' FPS';
    frames = 0; fpsT = 0;
  }
}

function onResize() {
  const w = window.innerWidth, h = window.innerHeight;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
  composer.setSize(w, h);
  if (water) water.setSize(Math.min(1024, w), Math.min(1024, h));
}

boot().catch(err => {
  console.error(err);
  const s = document.getElementById('status');
  if (s) s.textContent = '初始化失败：' + err.message;
});
