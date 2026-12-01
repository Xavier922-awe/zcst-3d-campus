import * as THREE from "three";
import { GLTFLoader } from "./vendor/jsm/loaders/GLTFLoader.js";
import { DRACOLoader } from "./vendor/jsm/loaders/DRACOLoader.js";
import { HDRLoader } from "./vendor/jsm/loaders/HDRLoader.js";
import { Sky } from "./vendor/jsm/objects/Sky.js";

const $ = id => document.getElementById(id);
const viewport = $("viewport");
const pending = $("loading");
const loadingText = $("loading-text");
const loadingBar = $("loading-bar");
const loadingFill = $("loading-fill");
const loadingPct = $("loading-pct");
const dialog = $("knowledge-dialog");
const locationsDialog = $("locations-dialog");
const openLocationsButton = $("open-locations");
const questTravelButton = $("travel-quest");
const navQuestButton = $("nav-quest");
const travelError = $("travel-error");
const locationLabel = $("current-location");
const messages = $("messages");
const choices = $("choices");
const questTitle = $("quest-title");
const questDetail = $("quest-detail");
const distanceLabel = $("distance");
const navStatusBox = $("nav-status");
const navText = $("nav-text");
const cancelNavButton = $("cancel-nav");
const navNotice = $("nav-notice");
const toggleCameraButton = $("toggle-camera");
const toggleQualityButton = $("toggle-quality");
const qualityToast = $("quality-toast");
const qualityToastText = $("quality-toast-text");
const qualityToastClose = $("quality-toast-close");
const todButtons = Array.from(document.querySelectorAll("#tod-switcher button[data-tod]"));

const start = new THREE.Vector3(326, .27, 626);
const globe = new THREE.Vector3(282, .27, 610);
const welcome = new THREE.Vector3(242, .27, 595);
// Landing coordinates are on exterior paths and plazas in campus-exterior.glb.
const destinations = [
  {name:"东门", position:start, facing:globe},
  {name:"东门地球仪", position:globe, facing:{x:287,z:601}},
  {name:"图书馆", position:new THREE.Vector3(198.6,.27,92.6), facing:{x:221.1,z:105.6}},
  {name:"明德楼", position:new THREE.Vector3(-62,.27,347.7), facing:{x:-39.7,z:350.3}},
  {name:"博文楼", position:new THREE.Vector3(24,.27,66.2), facing:{x:42.6,z:73.7}},
  {name:"至善楼", position:new THREE.Vector3(212,.27,288.4), facing:{x:199,z:310.9}},
  {name:"国学院", position:new THREE.Vector3(-514,.27,362.8), facing:{x:-525.3,z:386.3}},
  {name:"五环体育馆", position:new THREE.Vector3(-166.8,.27,965.6), facing:{x:-179.8,z:988.1}},
  {name:"第一饭堂", position:new THREE.Vector3(-429,.27,760.7), facing:{x:-450.1,z:764.4}},
  {name:"梅园宿舍区", position:new THREE.Vector3(-147.6,.27,-31), facing:{x:-106.4,z:-8.7}},
  {name:"兰园宿舍区", position:new THREE.Vector3(-302.6,.27,836.8), facing:{x:-367.6,z:860.8}}
];
const welcomeDestination = {name:"迎新演示点", position:welcome, facing:{x:224,z:591}};
const stages = {
  "walk-globe": { target:globe, title:"前往东门地球仪", description:"沿标记走到地球仪旁，向珠小科查询报到材料。", interaction:"查看报到任务" },
  "ask-materials": { target:globe, title:"核对报到材料", description:"问答助手有官方材料清单，查完后完成核对卡。", interaction:"核对报到材料" },
  "walk-welcome": { target:welcome, title:"前往迎新演示点", description:"带着确认后的材料清单，继续前往任务标记。", interaction:"完成迎新报到" },
  complete: { title:"迎新任务完成", description:"你已核对报到材料。现在可以探索校园，继续询问住宿或选课。" }
};

// Built-in road/plaza anchors used for streetlamps before or alongside campus-road-graph.json
const BUILTIN_LAMP_CORRIDORS = [
  [[340, 632], [295, 615], [242, 595], [185, 572], [130, 550]],
  [[275, 608], [260, 520], [240, 420], [220, 320], [205, 210], [198, 105]],
  [[205, 290], [120, 310], [35, 330], [-55, 348], [-150, 355], [-260, 360], [-390, 362], [-505, 363]],
  [[195, 95], [115, 82], [30, 68], [-55, 40], [-145, -25]],
  [[-165, 960], [-235, 900], [-302, 838], [-375, 795], [-428, 760]]
];

const WATER_VERT = /* glsl */`
#include <fog_pars_vertex>
varying vec3 vWorldPos;

void main() {
  vec4 worldPos = modelMatrix * vec4(position, 1.0);
  vWorldPos = worldPos.xyz;
  vec4 mvPosition = viewMatrix * worldPos;
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}
`;

const WATER_FRAG = /* glsl */`
#include <fog_pars_fragment>

uniform float uTime;
uniform sampler2D uShoreSDF;
uniform vec4 uLakeBounds;
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uSkyZenith;
uniform vec3 uSkyHorizon;
uniform vec3 uShallowColor;
uniform vec3 uDeepColor;
uniform float uDetail;

varying vec3 vWorldPos;

float hash21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float vnoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
    mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

float waveHeight(vec2 xz, float t) {
  vec2 p1 = xz * 0.42 + vec2(t * 0.35, -t * 0.22);
  vec2 p2 = xz * 1.15 + vec2(-t * 0.48, t * 0.31);
  float h = (sin(p1.x * 1.7 + p1.y * 1.1) * 0.45 + vnoise(p1 * 1.6)) * 0.55;
  if (uDetail > 0.5) {
    h += (cos(p2.x * 2.1 - p2.y * 1.8) * 0.35 + vnoise(p2 * 2.4)) * 0.30;
  }
  return h;
}

vec3 computeWaterNormal(vec2 xz, float t) {
  float eps = 0.08;
  float hL = waveHeight(xz - vec2(eps, 0.0), t);
  float hR = waveHeight(xz + vec2(eps, 0.0), t);
  float hD = waveHeight(xz - vec2(0.0, eps), t);
  float hU = waveHeight(xz + vec2(0.0, eps), t);
  float strength = mix(0.06, 0.11, uDetail);
  return normalize(vec3((hL - hR) * strength / eps, 1.0, (hD - hU) * strength / eps));
}

void main() {
  vec3 N = computeWaterNormal(vWorldPos.xz, uTime);
  vec3 V = normalize(cameraPosition - vWorldPos);
  vec3 R = reflect(-V, N);
  float NdotV = max(dot(N, V), 0.001);

  vec2 sdfUv = clamp((vWorldPos.xz - uLakeBounds.xy) * uLakeBounds.zw, 0.0, 1.0);
  float shoreNorm = texture2D(uShoreSDF, sdfUv).r;
  float depthFactor = smoothstep(0.02, 0.45, shoreNorm);

  float patchNoise = vnoise(vWorldPos.xz * 0.06 + uTime * 0.03);
  vec3 waterBody = mix(uShallowColor, uDeepColor, clamp(depthFactor + (patchNoise - 0.5) * 0.14, 0.0, 1.0));

  float skyT = pow(clamp(R.y, 0.0, 1.0), 0.55);
  vec3 skyRefl = mix(uSkyHorizon, uSkyZenith, skyT);
  float sunGlow = pow(max(dot(R, normalize(uSunDir)), 0.0), 18.0);
  skyRefl += uSunColor * sunGlow * 0.35;

  float fresnel = 0.02 + 0.98 * pow(1.0 - NdotV, 5.0);
  vec3 color = mix(waterBody, skyRefl, clamp(fresnel * 0.92 + 0.08, 0.0, 1.0));

  vec3 H = normalize(normalize(uSunDir) + V);
  float specBroad = pow(max(dot(N, H), 0.0), 96.0);
  float specSharp = pow(max(dot(N, H), 0.0), 640.0);
  color += uSunColor * (specBroad * 0.18 + specSharp * 1.45);

  float shoreRipple = 0.5 + 0.5 * sin(shoreNorm * 95.0 - uTime * 2.2 + patchNoise * 3.0);
  float shoreFoam = (1.0 - smoothstep(0.0, 0.055, shoreNorm)) * mix(0.35, 0.75, shoreRipple);
  color = mix(color, mix(uSkyHorizon, vec3(0.92, 0.97, 1.0), 0.5), shoreFoam * 0.45);

  float alpha = mix(0.78, 0.96, clamp(depthFactor + fresnel * 0.5, 0.0, 1.0));
  gl_FragColor = vec4(color, alpha);

  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}
`;

const GUIDE_VERT = /* glsl */`
#include <fog_pars_vertex>
varying vec2 vUv;
void main() {
  vUv = uv;
  vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}
`;

const GUIDE_FRAG = /* glsl */`
#include <fog_pars_fragment>
uniform float uTime;
uniform float uTotalLen;
uniform vec3 uColorCore;
uniform vec3 uColorEdge;
uniform vec3 uColorPulse;
varying vec2 vUv;

void main() {
  float across = abs(vUv.y - 0.5) * 2.0;
  float softEdge = exp(-across * across * 3.8) * smoothstep(1.0, 0.72, across);
  float spine = smoothstep(0.38, 0.06, across);

  float chevPhase = fract((vUv.x - uTime * 4.4) / 3.2 + across * 0.42);
  float chevron = smoothstep(0.52, 0.80, chevPhase) * smoothstep(0.98, 0.85, chevPhase) * smoothstep(0.88, 0.15, across);

  float pulse = pow(0.5 + 0.5 * sin(vUv.x * 0.39 - uTime * 3.6), 5.0);
  float endFade = smoothstep(0.0, 1.0, vUv.x) * smoothstep(0.0, 2.2, max(0.0, uTotalLen - vUv.x));

  vec3 col = mix(uColorEdge, uColorCore, clamp(spine + chevron * 0.65, 0.0, 1.0));
  col += uColorPulse * (chevron * 0.75 + pulse * 0.55) * softEdge;
  col *= 1.35;

  float alpha = clamp((softEdge * 0.62 + spine * 0.35 + chevron * 0.45) * endFade, 0.0, 0.95);
  if (alpha < 0.01) discard;

  gl_FragColor = vec4(col, alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}
`;

const TOD_PRESETS = {
  morning: {
    label: "晴朗上午",
    skyVisible: true,
    sunElev: 38,
    sunAzim: 145,
    sky: { turbidity: 2.4, rayleigh: 1.35, mieCoefficient: 0.004, mieDirectionalG: 0.80, cloudCoverage: 0.32, cloudDensity: 0.42, showSunDisc: 1 },
    sunColor: "#fff4dc",
    sunIntensity: 2.35,
    hemiSky: "#dff2ff",
    hemiGround: "#728c6e",
    hemiIntensity: 1.55,
    fogColor: "#b8d7eb",
    fogNear: 180,
    fogFar: 2400,
    bgColor: "#a5cde4",
    exposure: 0.96,
    envKey: "morning",
    envIntensity: 0.68,
    water: { skyZenith: "#3b83c9", skyHorizon: "#b8d7eb", shallow: "#298a88", deep: "#0d3c52", sun: "#fff3d6" },
    windowGlow: 0,
    lampGlow: 0,
    pointIntensity: 0
  },
  sunset: {
    label: "黄金日落",
    skyVisible: true,
    sunElev: 6.5,
    sunAzim: 245,
    sky: { turbidity: 8.5, rayleigh: 3.1, mieCoefficient: 0.008, mieDirectionalG: 0.86, cloudCoverage: 0.42, cloudDensity: 0.46, showSunDisc: 1 },
    sunColor: "#ff9e58",
    sunIntensity: 2.55,
    hemiSky: "#ffd3a8",
    hemiGround: "#594f47",
    hemiIntensity: 1.15,
    fogColor: "#dba37c",
    fogNear: 140,
    fogFar: 2100,
    bgColor: "#d69d78",
    exposure: 0.92,
    envKey: "sunset",
    envIntensity: 0.58,
    water: { skyZenith: "#5a6ea8", skyHorizon: "#efaa78", shallow: "#266e72", deep: "#102e42", sun: "#ffb06a" },
    windowGlow: 0.35,
    lampGlow: 0.75,
    pointIntensity: 6
  },
  night: {
    label: "校园夜景",
    skyVisible: false,
    sunElev: 32,
    sunAzim: 210,
    sky: { turbidity: 2.0, rayleigh: 0.5, mieCoefficient: 0.002, mieDirectionalG: 0.70, cloudCoverage: 0, cloudDensity: 0, showSunDisc: 0 },
    sunColor: "#7ea6e0",
    sunIntensity: 0.55,
    hemiSky: "#263c66",
    hemiGround: "#131b26",
    hemiIntensity: 0.55,
    fogColor: "#0b1628",
    fogNear: 95,
    fogFar: 1550,
    bgColor: "#08111f",
    exposure: 1.12,
    envKey: "morning",
    envIntensity: 0.14,
    water: { skyZenith: "#0c1c36", skyHorizon: "#1c3356", shallow: "#113745", deep: "#061624", sun: "#9cbfff" },
    windowGlow: 1.45,
    lampGlow: 2.4,
    pointIntensity: 22
  }
};

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
} catch {
  pending.textContent = "此浏览器暂时无法打开 3D 场景，可先使用问答助手。";
}
if (renderer) startGame(renderer);
else $("ask").addEventListener("click", () => { location.href = "../index.html"; });

function startGame(gl) {
  const mobile = matchMedia("(pointer:coarse)").matches;
  let qualityMode = mobile ? "smooth" : "high";
  let cameraMode = "third"; // "third" | "first"
  let currentTod = "morning";

  gl.outputColorSpace = THREE.SRGBColorSpace;
  gl.toneMapping = THREE.ACESFilmicToneMapping;
  gl.toneMappingExposure = TOD_PRESETS.morning.exposure;
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = THREE.PCFShadowMap;
  gl.domElement.setAttribute("aria-label", "第三人称校园探索画面");
  viewport.append(gl.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(TOD_PRESETS.morning.bgColor);
  scene.fog = new THREE.Fog(TOD_PRESETS.morning.fogColor, TOD_PRESETS.morning.fogNear, TOD_PRESETS.morning.fogFar);

  const camera = new THREE.PerspectiveCamera(61, 1, .2, 5500);
  const sky = new Sky();
  sky.scale.setScalar(8000);
  sky.frustumCulled = false;
  scene.add(sky);

  const sun = new THREE.DirectionalLight(TOD_PRESETS.morning.sunColor, TOD_PRESETS.morning.sunIntensity);
  sun.castShadow = true;
  sun.shadow.camera.near = 10;
  sun.shadow.camera.far = 650;
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.04;
  sun.shadow.mapSize.set(2048, 2048);
  const hemi = new THREE.HemisphereLight(TOD_PRESETS.morning.hemiSky, TOD_PRESETS.morning.hemiGround, TOD_PRESETS.morning.hemiIntensity);
  scene.add(sun, sun.target, hemi);

  const player = new THREE.Group();
  player.position.copy(start);
  scene.add(player);
  const marker = makeMarker();
  scene.add(marker);

  const keys = new Set();
  const timer = new THREE.Timer();
  timer.connect(document);
  const dracoLoader = new DRACOLoader();
  dracoLoader.setDecoderPath("./vendor/jsm/libs/draco/gltf/");
  const loader = new GLTFLoader();
  loader.setDRACOLoader(dracoLoader);
  const hdrLoader = new HDRLoader();

  const bodies = [];
  const water = [];
  const waterMaterials = [];
  const windowMaterials = [];
  const lampMaterials = [];
  const envMaps = { morning: null, sunset: null };
  let floor, rig;
  let stage = "walk-globe";
  let activeTopic = "";
  let loaded = false;
  let readyForChoice = false;
  let yaw = heading(start, globe);
  let pitch = .30;
  let fpPitch = -0.04;
  let cameraDistance = 5.65;
  let walkPhase = 0;
  let time = 0;
  let drag = null;
  let lastLanding = destinations[0];

  // Shadow snapping state
  let shadowHalfExtent = 90;
  let shadowMapRes = 2048;
  const sunDir = new THREE.Vector3();
  const _sunRight = new THREE.Vector3();
  const _sunUp = new THREE.Vector3();
  const _sunRef = new THREE.Vector3();
  const _snappedTarget = new THREE.Vector3();

  // Streetlamp system
  let lampPositions = [];
  let lampGroup = new THREE.Group();
  lampGroup.name = "ProceduralStreetlamps";
  scene.add(lampGroup);
  let lampGlobeMat = null;
  const lampPool = [];
  for (let i = 0; i < 6; i++) {
    const pt = new THREE.PointLight("#ffb86c", 0, 28, 1.5);
    pt.castShadow = false;
    scene.add(pt);
    lampPool.push(pt);
  }
  let activeLampPoolLimit = qualityMode === "high" ? 6 : 2;
  const _lampRankScratch = [];

  // A* Road Graph & Guide Ribbon state
  let navGraph = null;
  let navNoticeTimer = null;
  let toastTimer = null;
  const navState = {
    active: false,
    name: "",
    goal: new THREE.Vector3(),
    points: [], // [{x, z}]
    mesh: null,
    material: null
  };

  // Reusable math/raycast scratch
  const ray = new THREE.Raycaster();
  const down = new THREE.Vector3(0, -1, 0);
  const origin = new THREE.Vector3();
  const direction = new THREE.Vector3();
  const desired = new THREE.Vector3();
  const aim = new THREE.Vector3();
  const cameraGoal = new THREE.Vector3();
  const probe = new THREE.Vector3();
  const previous = new THREE.Vector3();
  const cameraPosition = new THREE.Vector3();
  const bbox = new THREE.Box3();

  function heading(from, to) { return Math.atan2(to.x - from.x, to.z - from.z); }

  function makeMarker() {
    const group = new THREE.Group();
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(1.12, 1.37, 40),
      new THREE.MeshBasicMaterial({ color: "#5ff1bd", side: THREE.DoubleSide, transparent: true, opacity: .9, depthWrite: false })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = .02;
    const arrow = new THREE.Mesh(
      new THREE.ConeGeometry(.29, .48, 4),
      new THREE.MeshBasicMaterial({ color: "#ffe5a1" })
    );
    arrow.rotation.x = Math.PI;
    arrow.position.y = 1.48;
    group.add(ring, arrow);
    group.userData.arrow = arrow;
    return group;
  }

  // --- Byte-level Asset Loading Progress ---
  const assetProgress = {
    campus: { loaded: 0, total: 119153520, done: false },
    hero: { loaded: 0, total: 1523000, done: false },
    hdrMorning: { loaded: 0, total: 1118343, done: false },
    hdrSunset: { loaded: 0, total: 1061624, done: false }
  };
  let maxReportedPct = 0;

  function refreshLoadProgress(label) {
    let sumL = 0;
    let sumT = 0;
    let allDone = true;
    for (const item of Object.values(assetProgress)) {
      sumT += item.total;
      sumL += item.done ? item.total : Math.min(item.loaded, item.total);
      if (!item.done) allDone = false;
    }
    const rawPct = allDone ? 100 : Math.min(99, Math.round((sumL / Math.max(1, sumT)) * 100));
    maxReportedPct = Math.max(maxReportedPct, rawPct);
    loadingFill.style.width = maxReportedPct + "%";
    loadingPct.textContent = maxReportedPct + "%";
    loadingBar.setAttribute("aria-valuenow", String(maxReportedPct));
    if (label) loadingText.textContent = label;
  }

  function trackProgress(key) {
    return xhr => {
      if (!xhr) return;
      const entry = assetProgress[key];
      if (xhr.lengthComputable && xhr.total > 0) entry.total = xhr.total;
      entry.loaded = xhr.loaded;
      refreshLoadProgress();
    };
  }

  function markAssetDone(key) {
    assetProgress[key].done = true;
    assetProgress[key].loaded = assetProgress[key].total;
    refreshLoadProgress();
  }

  // --- Water Shoreline SDF & ShaderMaterial ---
  function distPointToSegSq2D(px, pz, ax, az, bx, bz) {
    const abx = bx - ax;
    const abz = bz - az;
    const lenSq = abx * abx + abz * abz;
    if (lenSq < 1e-8) return (px - ax) * (px - ax) + (pz - az) * (pz - az);
    const t = Math.max(0, Math.min(1, ((px - ax) * abx + (pz - az) * abz) / lenSq));
    const dx = px - (ax + t * abx);
    const dz = pz - (az + t * abz);
    return dx * dx + dz * dz;
  }

  function createShoreSDF(mesh, texSize = 64, maxDistMeters = 18) {
    const geom = mesh.geometry;
    const posAttr = geom.attributes.position;
    const idxAttr = geom.index;
    const matWorld = mesh.matrixWorld;
    const v = new THREE.Vector3();
    const worldXZ = new Float32Array(posAttr.count * 2);
    const keysArr = new Array(posAttr.count);
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;

    for (let i = 0; i < posAttr.count; i++) {
      v.fromBufferAttribute(posAttr, i).applyMatrix4(matWorld);
      worldXZ[i * 2] = v.x;
      worldXZ[i * 2 + 1] = v.z;
      keysArr[i] = `${Math.round(v.x * 100)},${Math.round(v.z * 100)}`;
      if (v.x < minX) minX = v.x;
      if (v.x > maxX) maxX = v.x;
      if (v.z < minZ) minZ = v.z;
      if (v.z > maxZ) maxZ = v.z;
    }

    if (maxX - minX < 1) { maxX = minX + 1; }
    if (maxZ - minZ < 1) { maxZ = minZ + 1; }

    const edgeCount = new Map();
    const triCount = idxAttr ? idxAttr.count / 3 : posAttr.count / 3;
    function addEdge(ia, ib) {
      const ka = keysArr[ia];
      const kb = keysArr[ib];
      if (ka === kb) return;
      const edgeKey = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
      const prev = edgeCount.get(edgeKey);
      if (prev) prev.count++;
      else edgeCount.set(edgeKey, { ia, ib, count: 1 });
    }
    for (let t = 0; t < triCount; t++) {
      const i0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
      const i1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
      const i2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;
      addEdge(i0, i1);
      addEdge(i1, i2);
      addEdge(i2, i0);
    }

    const segments = [];
    for (const entry of edgeCount.values()) {
      if (entry.count === 1) {
        segments.push([
          worldXZ[entry.ia * 2], worldXZ[entry.ia * 2 + 1],
          worldXZ[entry.ib * 2], worldXZ[entry.ib * 2 + 1]
        ]);
      }
    }

    const data = new Uint8Array(texSize * texSize);
    const spanX = maxX - minX;
    const spanZ = maxZ - minZ;
    for (let row = 0; row < texSize; row++) {
      const pz = minZ + ((row + 0.5) / texSize) * spanZ;
      for (let col = 0; col < texSize; col++) {
        const px = minX + ((col + 0.5) / texSize) * spanX;
        let bestSq = maxDistMeters * maxDistMeters;
        for (let s = 0; s < segments.length; s++) {
          const seg = segments[s];
          const dSq = distPointToSegSq2D(px, pz, seg[0], seg[1], seg[2], seg[3]);
          if (dSq < bestSq) bestSq = dSq;
        }
        const d = Math.sqrt(bestSq);
        data[row * texSize + col] = Math.min(255, Math.round((d / maxDistMeters) * 255));
      }
    }

    const tex = new THREE.DataTexture(data, texSize, texSize, THREE.RedFormat, THREE.UnsignedByteType);
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    tex.unpackAlignment = 1;
    tex.needsUpdate = true;

    return { tex, bounds: new THREE.Vector4(minX, minZ, 1 / spanX, 1 / spanZ) };
  }

  function createWaterMaterial(mesh) {
    const { tex, bounds } = createShoreSDF(mesh, 64, 18);
    const preset = TOD_PRESETS[currentTod];
    const mat = new THREE.ShaderMaterial({
      fog: true,
      transparent: true,
      side: THREE.DoubleSide,
      uniforms: THREE.UniformsUtils.merge([
        THREE.UniformsLib.fog,
        {
          uTime: { value: 0 },
          uShoreSDF: { value: tex },
          uLakeBounds: { value: bounds },
          uSunDir: { value: sunDir.clone() },
          uSunColor: { value: new THREE.Color(preset.water.sun) },
          uSkyZenith: { value: new THREE.Color(preset.water.skyZenith) },
          uSkyHorizon: { value: new THREE.Color(preset.water.skyHorizon) },
          uShallowColor: { value: new THREE.Color(preset.water.shallow) },
          uDeepColor: { value: new THREE.Color(preset.water.deep) },
          uDetail: { value: qualityMode === "high" ? 1.0 : 0.0 }
        }
      ]),
      vertexShader: WATER_VERT,
      fragmentShader: WATER_FRAG
    });
    return mat;
  }

  // --- Streetlamp Network (InstancedMesh + Pooled PointLights) ---
  function sampleCorridorLamps(corridors, minSpacing = 32, maxLamps = 300) {
    const pts = [];
    const exclusions = [...destinations, welcomeDestination];
    function tryAdd(x, z) {
      if (pts.length >= maxLamps) return;
      for (let i = 0; i < exclusions.length; i++) {
        const ep = exclusions[i].position;
        const dx = ep.x - x;
        const dz = ep.z - z;
        if (dx * dx + dz * dz < 10.5 * 10.5) return;
      }
      if (floor && !walkable({ x, z })) return;
      if (bodies.length) {
        origin.set(x, 80, z);
        ray.set(origin, down);
        ray.far = 82;
        for (let i = 0; i < bodies.length; i++) {
          const b = bodies[i].box;
          if (x >= b.min.x - 0.5 && x <= b.max.x + 0.5 && z >= b.min.z - 0.5 && z <= b.max.z + 0.5) {
            if (ray.intersectObject(bodies[i].mesh, true).length > 0) return;
          }
        }
      }
      if (water.length) {
        const margin = 1.2;
        const probes = [
          [x, z],
          [x - margin, z],
          [x + margin, z],
          [x, z - margin],
          [x, z + margin]
        ];
        for (let i = 0; i < water.length; i++) {
          const wb = water[i].box;
          if (x < wb.min.x - margin || x > wb.max.x + margin || z < wb.min.z - margin || z > wb.max.z + margin) continue;
          for (let p = 0; p < probes.length; p++) {
            const px = probes[p][0];
            const pz = probes[p][1];
            if (px >= wb.min.x && px <= wb.max.x && pz >= wb.min.z && pz <= wb.max.z) {
              origin.set(px, 80, pz);
              ray.set(origin, down);
              ray.far = 82;
              if (ray.intersectObject(water[i].mesh, true).length > 0) return;
            }
          }
        }
      }
      for (let i = 0; i < pts.length; i++) {
        const dx = pts[i].x - x;
        const dz = pts[i].z - z;
        if (dx * dx + dz * dz < minSpacing * minSpacing * 0.65) return;
      }
      pts.push({ x, z });
    }
    for (const line of corridors) {
      for (let i = 0; i < line.length - 1; i++) {
        const [ax, az] = line[i];
        const [bx, bz] = line[i + 1];
        const segLen = Math.hypot(bx - ax, bz - az);
        const steps = Math.max(1, Math.round(segLen / minSpacing));
        const nx = -(bz - az) / (segLen || 1);
        const nz = (bx - ax) / (segLen || 1);
        for (let s = 0; s <= steps; s++) {
          const t = s / steps;
          const side = (s % 2 === 0 ? 1 : -1) * 6.2;
          tryAdd(ax + (bx - ax) * t + nx * side, az + (bz - az) * t + nz * side);
        }
      }
    }
    return pts;
  }

  function rebuildStreetlamps(graph) {
    while (lampGroup.children.length) {
      const child = lampGroup.children[0];
      child.geometry?.dispose();
      if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
      else child.material?.dispose();
      lampGroup.remove(child);
    }

    const prioritizedCorridors = [...BUILTIN_LAMP_CORRIDORS];
    if (graph?.nodes?.length && graph?.edges?.length) {
      const nodeMap = new Map(graph.nodes.map(n => [n.id, n]));
      const coreAnchors = [...destinations, welcomeDestination];
      const edgeItems = [];
      for (const edge of graph.edges) {
        if (edge.kind === "plaza_connector") continue;
        const a = nodeMap.get(edge.from);
        const b = nodeMap.get(edge.to);
        if (!a || !b) continue;
        const mx = (a.x + b.x) * 0.5;
        const mz = (a.z + b.z) * 0.5;
        let minSq = Infinity;
        for (let i = 0; i < coreAnchors.length; i++) {
          const p = coreAnchors[i].position;
          const dMid = (p.x - mx) ** 2 + (p.z - mz) ** 2;
          const dA = (p.x - a.x) ** 2 + (p.z - a.z) ** 2;
          const dB = (p.x - b.x) ** 2 + (p.z - b.z) ** 2;
          const d = Math.min(dMid, dA, dB);
          if (d < minSq) minSq = d;
        }
        edgeItems.push({ line: [[a.x, a.z], [b.x, b.z]], minSq });
      }
      edgeItems.sort((u, v) => u.minSq - v.minSq);
      for (let i = 0; i < edgeItems.length; i++) {
        prioritizedCorridors.push(edgeItems[i].line);
      }
    }
    lampPositions = sampleCorridorLamps(prioritizedCorridors, 32, 300);
    if (!lampPositions.length) return;

    const poleGeo = new THREE.CylinderGeometry(0.08, 0.12, 5.2, 8);
    const poleMat = new THREE.MeshStandardMaterial({ color: "#2b3742", metalness: 0.72, roughness: 0.42 });
    const poles = new THREE.InstancedMesh(poleGeo, poleMat, lampPositions.length);
    poles.castShadow = false;
    poles.receiveShadow = true;

    const globeGeo = new THREE.SphereGeometry(0.28, 12, 10);
    lampGlobeMat = new THREE.MeshStandardMaterial({
      color: "#eaeff5",
      emissive: new THREE.Color("#ffcf86"),
      emissiveIntensity: TOD_PRESETS[currentTod].lampGlow,
      roughness: 0.25,
      metalness: 0.1
    });
    const globes = new THREE.InstancedMesh(globeGeo, lampGlobeMat, lampPositions.length);
    globes.castShadow = false;
    globes.receiveShadow = false;

    const dummy = new THREE.Object3D();
    for (let i = 0; i < lampPositions.length; i++) {
      const { x, z } = lampPositions[i];
      dummy.position.set(x, 2.6, z);
      dummy.updateMatrix();
      poles.setMatrixAt(i, dummy.matrix);

      dummy.position.set(x, 5.35, z);
      dummy.updateMatrix();
      globes.setMatrixAt(i, dummy.matrix);
    }
    poles.instanceMatrix.needsUpdate = true;
    globes.instanceMatrix.needsUpdate = true;
    lampGroup.add(poles, globes);
    updateLampPointLights();
  }

  function updateLampPointLights() {
    const preset = TOD_PRESETS[currentTod];
    const targetIntensity = preset.pointIntensity;
    if (targetIntensity <= 0 || !lampPositions.length) {
      for (let i = 0; i < lampPool.length; i++) lampPool[i].intensity = 0;
      return;
    }
    _lampRankScratch.length = 0;
    const px = player.position.x;
    const pz = player.position.z;
    for (let i = 0; i < lampPositions.length; i++) {
      const lp = lampPositions[i];
      const dx = lp.x - px;
      const dz = lp.z - pz;
      _lampRankScratch.push({ idx: i, dSq: dx * dx + dz * dz });
    }
    _lampRankScratch.sort((a, b) => a.dSq - b.dSq);
    for (let i = 0; i < lampPool.length; i++) {
      if (i < activeLampPoolLimit && i < _lampRankScratch.length) {
        const lp = lampPositions[_lampRankScratch[i].idx];
        lampPool[i].position.set(lp.x, 5.1, lp.z);
        lampPool[i].intensity = targetIntensity;
      } else {
        lampPool[i].intensity = 0;
      }
    }
  }

  // --- Texel-Snapped Hero-Following Directional Shadow ---
  function updateSunShadow() {
    if (!gl.shadowMap.enabled || !sun.castShadow) return;
    const S = shadowHalfExtent;
    const texel = (2 * S) / shadowMapRes;
    const ref = Math.abs(sunDir.y) > 0.99 ? _sunRef.set(1, 0, 0) : _sunRef.set(0, 1, 0);
    _sunRight.crossVectors(ref, sunDir).normalize();
    _sunUp.crossVectors(sunDir, _sunRight).normalize();

    const rx = Math.round(player.position.dot(_sunRight) / texel) * texel;
    const ry = Math.round(player.position.dot(_sunUp) / texel) * texel;
    const rz = player.position.dot(sunDir);

    _snappedTarget.copy(_sunRight).multiplyScalar(rx)
      .addScaledVector(_sunUp, ry)
      .addScaledVector(sunDir, rz);

    sun.target.position.copy(_snappedTarget);
    sun.position.copy(_snappedTarget).addScaledVector(sunDir, 260);
    sun.target.updateMatrixWorld();

    if (sun.shadow.camera.right !== S) {
      sun.shadow.camera.left = -S;
      sun.shadow.camera.right = S;
      sun.shadow.camera.top = S;
      sun.shadow.camera.bottom = -S;
      sun.shadow.camera.updateProjectionMatrix();
    }
  }

  // --- Time-of-Day & Quality Modes ---
  function applyTimeOfDay(presetKey) {
    const preset = TOD_PRESETS[presetKey] || TOD_PRESETS.morning;
    currentTod = presetKey;

    for (const btn of todButtons) {
      btn.setAttribute("aria-pressed", btn.dataset.tod === presetKey ? "true" : "false");
    }

    const phi = THREE.MathUtils.degToRad(90 - preset.sunElev);
    const theta = THREE.MathUtils.degToRad(preset.sunAzim);
    sunDir.setFromSphericalCoords(1, phi, theta).normalize();

    sky.visible = preset.skyVisible;
    const su = sky.material.uniforms;
    su.turbidity.value = preset.sky.turbidity;
    su.rayleigh.value = preset.sky.rayleigh;
    su.mieCoefficient.value = preset.sky.mieCoefficient;
    su.mieDirectionalG.value = preset.sky.mieDirectionalG;
    su.cloudCoverage.value = qualityMode === "high" ? preset.sky.cloudCoverage : 0;
    su.cloudDensity.value = preset.sky.cloudDensity;
    su.showSunDisc.value = preset.sky.showSunDisc;
    su.sunPosition.value.copy(sunDir).multiplyScalar(450000);

    sun.color.set(preset.sunColor);
    sun.intensity = preset.sunIntensity;
    hemi.color.set(preset.hemiSky);
    hemi.groundColor.set(preset.hemiGround);
    hemi.intensity = preset.hemiIntensity;

    scene.background = new THREE.Color(preset.bgColor);
    scene.fog.color.set(preset.fogColor);
    scene.fog.near = preset.fogNear;
    scene.fog.far = preset.fogFar;
    gl.toneMappingExposure = preset.exposure;

    const envRT = envMaps[preset.envKey] || envMaps.morning;
    if (envRT) scene.environment = envRT.texture;
    scene.environmentIntensity = preset.envIntensity;

    for (const wMat of waterMaterials) {
      wMat.uniforms.uSunDir.value.copy(sunDir);
      wMat.uniforms.uSunColor.value.set(preset.water.sun);
      wMat.uniforms.uSkyZenith.value.set(preset.water.skyZenith);
      wMat.uniforms.uSkyHorizon.value.set(preset.water.skyHorizon);
      wMat.uniforms.uShallowColor.value.set(preset.water.shallow);
      wMat.uniforms.uDeepColor.value.set(preset.water.deep);
    }

    for (const entry of windowMaterials) {
      if (preset.windowGlow > 0) {
        entry.mat.emissive.set("#ffd280");
        entry.mat.emissiveIntensity = preset.windowGlow;
      } else {
        entry.mat.emissive.copy(entry.origEmissive);
        entry.mat.emissiveIntensity = entry.origIntensity;
      }
    }

    for (const entry of lampMaterials) {
      if (preset.lampGlow > 0) {
        entry.mat.emissive.set("#ffc678");
        entry.mat.emissiveIntensity = preset.lampGlow;
      } else {
        entry.mat.emissive.copy(entry.origEmissive);
        entry.mat.emissiveIntensity = entry.origIntensity;
      }
    }

    if (lampGlobeMat) {
      lampGlobeMat.emissiveIntensity = preset.lampGlow;
    }

    updateSunShadow();
    updateLampPointLights();
  }

  function applyQuality(mode) {
    qualityMode = mode === "smooth" ? "smooth" : "high";
    const isHigh = qualityMode === "high";

    toggleQualityButton.setAttribute("aria-pressed", isHigh ? "true" : "false");
    toggleQualityButton.textContent = isHigh ? "画质: 高画质" : "画质: 流畅";

    gl.setPixelRatio(Math.min(devicePixelRatio, isHigh ? 1.6 : 1.0));
    resize();

    const targetShadows = isHigh || !mobile;
    gl.shadowMap.enabled = targetShadows;
    sun.castShadow = targetShadows;
    const targetRes = isHigh ? 2048 : 1024;
    shadowHalfExtent = isHigh ? 90 : 65;
    if (sun.shadow.mapSize.width !== targetRes) {
      shadowMapRes = targetRes;
      sun.shadow.mapSize.set(targetRes, targetRes);
      sun.shadow.map?.dispose();
      sun.shadow.map = null;
      sun.shadow.needsUpdate = true;
    } else {
      shadowMapRes = targetRes;
    }

    for (const wMat of waterMaterials) {
      wMat.uniforms.uDetail.value = isHigh ? 1.0 : 0.0;
    }

    sky.material.uniforms.cloudCoverage.value = isHigh ? TOD_PRESETS[currentTod].sky.cloudCoverage : 0;
    activeLampPoolLimit = isHigh ? 6 : 2;
    updateSunShadow();
    updateLampPointLights();
  }

  function showQualityToast(msg) {
    qualityToastText.textContent = msg;
    qualityToast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { qualityToast.hidden = true; }, 7000);
  }

  // --- Camera Mode (3rd-person vs 1st-person 1.65 m) ---
  function setCameraMode(mode) {
    cameraMode = mode === "first" ? "first" : "third";
    const isFirst = cameraMode === "first";
    if (rig?.mesh) rig.mesh.visible = !isFirst;
    if (isFirst) fpPitch = THREE.MathUtils.clamp(fpPitch, -1.05, 1.05);
    toggleCameraButton.setAttribute("aria-pressed", isFirst ? "true" : "false");
    toggleCameraButton.innerHTML = isFirst ? '第一人称 <kbd>C</kbd>' : '视角 <kbd>C</kbd>';
    gl.domElement.setAttribute("aria-label", isFirst ? "第一人称校园漫游画面" : "第三人称校园探索画面");
    updateCamera(1);
  }

  // --- A* Road Graph & Glowing Guide Line ---
  async function loadRoadGraph() {
    try {
      const res = await fetch("./assets/campus-road-graph.json", { cache: "no-store" });
      if (!res.ok) return null;
      const data = await res.json();
      if (!data || !Array.isArray(data.nodes) || !Array.isArray(data.edges) || !data.nodes.length) return null;

      const nodesById = new Map();
      const adj = new Map();
      for (const n of data.nodes) {
        nodesById.set(n.id, n);
        adj.set(n.id, []);
      }
      for (const e of data.edges) {
        const na = nodesById.get(e.from);
        const nb = nodesById.get(e.to);
        if (!na || !nb) continue;
        const w = typeof e.weight === "number" && e.weight > 0 ? e.weight : Math.hypot(nb.x - na.x, nb.z - na.z);
        adj.get(e.from).push({ to: e.to, weight: w });
        adj.get(e.to).push({ to: e.from, weight: w });
      }

      // Compute connected components so snapping always picks a reachable node
      const compOf = new Map();
      let compIdx = 0;
      for (const n of data.nodes) {
        if (compOf.has(n.id)) continue;
        const queue = [n.id];
        compOf.set(n.id, compIdx);
        for (let q = 0; q < queue.length; q++) {
          const cur = queue[q];
          for (const edge of adj.get(cur)) {
            if (!compOf.has(edge.to)) {
              compOf.set(edge.to, compIdx);
              queue.push(edge.to);
            }
          }
        }
        compIdx++;
      }

      navGraph = {
        nodes: data.nodes,
        edges: data.edges,
        landmarks: data.landmarks || {},
        nodesById,
        adj,
        compOf
      };
      rebuildStreetlamps(navGraph);
      return navGraph;
    } catch {
      return null;
    }
  }

  function findNearestNode(x, z, requiredComp = null) {
    if (!navGraph) return null;
    let best = null;
    let bestSq = Infinity;
    for (const n of navGraph.nodes) {
      if (requiredComp !== null && navGraph.compOf.get(n.id) !== requiredComp) continue;
      const dx = n.x - x;
      const dz = n.z - z;
      const dSq = dx * dx + dz * dz;
      if (dSq < bestSq) {
        bestSq = dSq;
        best = n;
      }
    }
    return best;
  }

  function runAStar(startId, goalId) {
    if (startId === goalId) return [startId];
    const { nodesById, adj } = navGraph;
    const goalNode = nodesById.get(goalId);
    const gScore = new Map([[startId, 0]]);
    const cameFrom = new Map();
    const closed = new Set();

    // Min-heap of { id, f }
    const heap = [{ id: startId, f: Math.hypot(goalNode.x - nodesById.get(startId).x, goalNode.z - nodesById.get(startId).z) }];
    function push(item) {
      heap.push(item);
      let idx = heap.length - 1;
      while (idx > 0) {
        const parent = (idx - 1) >> 1;
        if (heap[parent].f <= heap[idx].f) break;
        [heap[parent], heap[idx]] = [heap[idx], heap[parent]];
        idx = parent;
      }
    }
    function pop() {
      const top = heap[0];
      const last = heap.pop();
      if (heap.length) {
        heap[0] = last;
        let idx = 0;
        while (true) {
          let smallest = idx;
          const l = idx * 2 + 1;
          const r = idx * 2 + 2;
          if (l < heap.length && heap[l].f < heap[smallest].f) smallest = l;
          if (r < heap.length && heap[r].f < heap[smallest].f) smallest = r;
          if (smallest === idx) break;
          [heap[idx], heap[smallest]] = [heap[smallest], heap[idx]];
          idx = smallest;
        }
      }
      return top;
    }

    while (heap.length) {
      const { id: cur } = pop();
      if (cur === goalId) {
        const path = [cur];
        let step = cur;
        while (cameFrom.has(step)) {
          step = cameFrom.get(step);
          path.push(step);
        }
        path.reverse();
        return path;
      }
      if (closed.has(cur)) continue;
      closed.add(cur);
      const curG = gScore.get(cur);
      for (const edge of adj.get(cur)) {
        if (closed.has(edge.to)) continue;
        const tentative = curG + edge.weight;
        if (tentative < (gScore.get(edge.to) ?? Infinity)) {
          cameFrom.set(edge.to, cur);
          gScore.set(edge.to, tentative);
          const nb = nodesById.get(edge.to);
          const h = Math.hypot(goalNode.x - nb.x, goalNode.z - nb.z);
          push({ id: edge.to, f: tentative + h });
        }
      }
    }
    return null;
  }

  function smoothCornerPoints(pts) {
    if (pts.length <= 2) return pts;
    const out = [pts[0]];
    for (let i = 1; i < pts.length - 1; i++) {
      const a = pts[i - 1];
      const b = pts[i];
      const c = pts[i + 1];
      const d1 = Math.hypot(b.x - a.x, b.z - a.z);
      const d2 = Math.hypot(c.x - b.x, c.z - b.z);
      if (d1 > 2.5 && d2 > 2.5) {
        const cut1 = Math.min(2.2, d1 * 0.25) / d1;
        const cut2 = Math.min(2.2, d2 * 0.25) / d2;
        out.push({ x: b.x - (b.x - a.x) * cut1, z: b.z - (b.z - a.z) * cut1 });
        out.push({ x: b.x + (c.x - b.x) * cut2, z: b.z + (c.z - b.z) * cut2 });
      } else {
        out.push(b);
      }
    }
    out.push(pts[pts.length - 1]);
    return out;
  }

  function buildGuideRibbonGeometry(rawPoints, y = 0.29, halfWidth = 0.55) {
    const dedup = [];
    for (const pt of rawPoints) {
      if (!dedup.length || Math.hypot(pt.x - dedup[dedup.length - 1].x, pt.z - dedup[dedup.length - 1].z) > 0.15) {
        dedup.push(pt);
      }
    }
    if (dedup.length < 2) {
      const base = dedup[0] || { x: 0, z: 0 };
      dedup.push({ x: base.x + 0.5, z: base.z });
    }
    const pts = smoothCornerPoints(dedup);
    const n = pts.length;
    const dist = new Float32Array(n);
    for (let i = 1; i < n; i++) {
      dist[i] = dist[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z);
    }
    const totalLen = dist[n - 1];
    const positions = new Float32Array(n * 2 * 3);
    const uvs = new Float32Array(n * 2 * 2);
    const indices = [];

    for (let i = 0; i < n; i++) {
      const pPrev = pts[Math.max(0, i - 1)];
      const pCurr = pts[i];
      const pNext = pts[Math.min(n - 1, i + 1)];

      let t1x = pCurr.x - pPrev.x, t1z = pCurr.z - pPrev.z;
      const l1 = Math.hypot(t1x, t1z);
      if (l1 > 1e-4) { t1x /= l1; t1z /= l1; }

      let t2x = pNext.x - pCurr.x, t2z = pNext.z - pCurr.z;
      const l2 = Math.hypot(t2x, t2z);
      if (l2 > 1e-4) { t2x /= l2; t2z /= l2; }

      let tx = i === 0 ? t2x : (i === n - 1 ? t1x : t1x + t2x);
      let tz = i === 0 ? t2z : (i === n - 1 ? t1z : t1z + t2z);
      const tl = Math.hypot(tx, tz) || 1;
      tx /= tl; tz /= tl;

      const nx = -tz;
      const nz = tx;
      let miter = 1;
      if (i > 0 && i < n - 1 && l1 > 1e-4 && l2 > 1e-4) {
        const segNx = -t2z;
        const segNz = t2x;
        const denom = Math.max(0.42, nx * segNx + nz * segNz);
        miter = Math.min(2.1, 1 / denom);
      }
      const w = halfWidth * miter;
      const vi = i * 2;
      positions[vi * 3] = pCurr.x + nx * w;
      positions[vi * 3 + 1] = y;
      positions[vi * 3 + 2] = pCurr.z + nz * w;
      positions[(vi + 1) * 3] = pCurr.x - nx * w;
      positions[(vi + 1) * 3 + 1] = y;
      positions[(vi + 1) * 3 + 2] = pCurr.z - nz * w;

      uvs[vi * 2] = dist[i];
      uvs[vi * 2 + 1] = 0;
      uvs[(vi + 1) * 2] = dist[i];
      uvs[(vi + 1) * 2 + 1] = 1;

      if (i < n - 1) {
        const a = vi, b = vi + 1, c = vi + 2, d = vi + 3;
        indices.push(a, b, c, b, d, c);
      }
    }

    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geom.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
    geom.setIndex(indices);
    geom.computeVertexNormals();
    return { geom, totalLen };
  }

  function showNavNotice(text) {
    navNotice.textContent = text;
    navNotice.hidden = false;
    clearTimeout(navNoticeTimer);
    navNoticeTimer = setTimeout(() => { navNotice.hidden = true; }, 5000);
  }

  function stopNavigation(arrived = false) {
    const prevName = navState.name;
    navState.active = false;
    navState.name = "";
    navState.points = [];
    if (navState.mesh) {
      scene.remove(navState.mesh);
      navState.mesh.geometry.dispose();
      navState.material.dispose();
      navState.mesh = null;
      navState.material = null;
    }
    navStatusBox.hidden = true;
    navText.textContent = "";
    if (arrived && prevName) {
      showNavNotice(`已抵达「${prevName}」`);
      const status = $("travel-status");
      status.textContent = "";
      requestAnimationFrame(() => { status.textContent = `已抵达${prevName}`; });
    }
  }

  function formatEta(meters) {
    const sec = Math.max(1, Math.ceil(meters / 6.1));
    if (sec < 60) return `约 ${sec} 秒`;
    const min = Math.floor(sec / 60);
    const rem = sec % 60;
    return rem ? `约 ${min} 分 ${rem} 秒` : `约 ${min} 分钟`;
  }

  function remainingDistanceAlongPath(px, pz) {
    const pts = navState.points;
    if (pts.length < 2) return Math.hypot(navState.goal.x - px, navState.goal.z - pz);
    let bestSeg = 0;
    let bestSq = Infinity;
    let bestProjX = pts[0].x;
    let bestProjZ = pts[0].z;
    for (let i = 0; i < pts.length - 1; i++) {
      const ax = pts[i].x, az = pts[i].z;
      const bx = pts[i + 1].x, bz = pts[i + 1].z;
      const abx = bx - ax, abz = bz - az;
      const lenSq = abx * abx + abz * abz;
      const t = lenSq > 1e-6 ? Math.max(0, Math.min(1, ((px - ax) * abx + (pz - az) * abz) / lenSq)) : 0;
      const qx = ax + t * abx;
      const qz = az + t * abz;
      const dSq = (px - qx) * (px - qx) + (pz - qz) * (pz - qz);
      if (dSq < bestSq) {
        bestSq = dSq;
        bestSeg = i;
        bestProjX = qx;
        bestProjZ = qz;
      }
    }
    let rem = Math.hypot(pts[bestSeg + 1].x - bestProjX, pts[bestSeg + 1].z - bestProjZ);
    for (let i = bestSeg + 1; i < pts.length - 1; i++) {
      rem += Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].z - pts[i].z);
    }
    return rem;
  }

  function updateNavigationProgress() {
    if (!navState.active) return;
    const distGoal = Math.hypot(player.position.x - navState.goal.x, player.position.z - navState.goal.z);
    if (distGoal < 6.0) {
      stopNavigation(true);
      return;
    }
    const rem = remainingDistanceAlongPath(player.position.x, player.position.z);
    const label = `导航至 ${navState.name} · 剩余 ${Math.round(rem)} 米 · ${formatEta(rem)}`;
    if (navText.textContent !== label) navText.textContent = label;
  }

  function startNavigation(destination) {
    if (!loaded) return;
    if (!navGraph) {
      showNavNotice("路网数据暂未就绪，可先使用「传送」快速前往。");
      if (locationsDialog.open) {
        travelError.textContent = "路网导航数据（campus-road-graph.json）暂未就绪，可先点击「传送」前往该地标。";
        travelError.hidden = false;
      }
      return;
    }

    const landmarkId = navGraph.landmarks?.[destination.name];
    let goalNode = landmarkId && navGraph.nodesById.get(landmarkId);
    if (!goalNode) goalNode = findNearestNode(destination.position.x, destination.position.z);
    if (!goalNode) {
      showNavNotice("未找到可用路网节点。");
      return;
    }
    const goalComp = navGraph.compOf.get(goalNode.id);
    const startNode = findNearestNode(player.position.x, player.position.z, goalComp);
    if (!startNode) {
      showNavNotice("当前位置附近暂无连通路径。");
      return;
    }

    const nodeIds = runAStar(startNode.id, goalNode.id);
    if (!nodeIds || !nodeIds.length) {
      showNavNotice(`暂未规划出前往「${destination.name}」的路线。`);
      return;
    }

    stopNavigation(false);
    navNotice.hidden = true;

    const rawPts = nodeIds.map(id => {
      const n = navGraph.nodesById.get(id);
      return { x: n.x, z: n.z };
    });

    // Prepend player XZ cleanly without backtracking past node 0 -> node 1
    if (rawPts.length >= 2) {
      const d01 = Math.hypot(rawPts[1].x - rawPts[0].x, rawPts[1].z - rawPts[0].z);
      const dp1 = Math.hypot(rawPts[1].x - player.position.x, rawPts[1].z - player.position.z);
      if (dp1 < d01 && Math.hypot(rawPts[0].x - player.position.x, rawPts[0].z - player.position.z) < 25) {
        rawPts.shift();
      }
    }
    if (Math.hypot(rawPts[0].x - player.position.x, rawPts[0].z - player.position.z) > 1.2) {
      rawPts.unshift({ x: player.position.x, z: player.position.z });
    }
    const lastPt = rawPts[rawPts.length - 1];
    if (Math.hypot(lastPt.x - destination.position.x, lastPt.z - destination.position.z) > 1.5) {
      rawPts.push({ x: destination.position.x, z: destination.position.z });
    }

    const { geom, totalLen } = buildGuideRibbonGeometry(rawPts, 0.29, 0.55);
    const mat = new THREE.ShaderMaterial({
      fog: true,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -4,
      uniforms: THREE.UniformsUtils.merge([
        THREE.UniformsLib.fog,
        {
          uTime: { value: time },
          uTotalLen: { value: totalLen },
          uColorCore: { value: new THREE.Color("#7cffdf") },
          uColorEdge: { value: new THREE.Color("#1098f7") },
          uColorPulse: { value: new THREE.Color("#fff3a8") }
        }
      ]),
      vertexShader: GUIDE_VERT,
      fragmentShader: GUIDE_FRAG
    });

    const mesh = new THREE.Mesh(geom, mat);
    mesh.renderOrder = 3;
    mesh.frustumCulled = false;
    scene.add(mesh);

    navState.active = true;
    navState.name = destination.name;
    navState.goal.copy(destination.position);
    navState.points = rawPts;
    navState.mesh = mesh;
    navState.material = mat;

    navStatusBox.hidden = false;
    updateNavigationProgress();

    if (locationsDialog.open) locationsDialog.close();
    gl.domElement.focus();
    const status = $("travel-status");
    status.textContent = "";
    requestAnimationFrame(() => { status.textContent = `已开始步行导航至${destination.name}`; });
  }

  // --- Quest & Interaction ---
  function updateHud() {
    const spec = stages[stage];
    questTitle.textContent = spec.title;
    questDetail.textContent = spec.description;
    marker.visible = Boolean(spec.target);
    if (spec.target) marker.position.copy(spec.target);
    $("quest").dataset.stage = stage;
    refreshProximity();
  }

  function refreshProximity() {
    const spec = stages[stage];
    const close = nearby();
    $("interact").hidden = !close;
    $("touch-interact").hidden = !close || !mobile;
    if (close) {
      $("interact").textContent = "E · " + spec.interaction;
      $("touch-interact").textContent = spec.interaction;
    }
    const distance = spec.target ? Math.round(player.position.distanceTo(spec.target)) : 0;
    const label = spec.target ? (close ? "已到达任务点" : "距离任务点 " + distance + " 米") : "";
    if (distanceLabel.textContent !== label) distanceLabel.textContent = label;
    const location = player.position.distanceToSquared(lastLanding.position) < 35 ** 2
      ? "珠科校园 · " + lastLanding.name : "珠科校园";
    if (locationLabel.textContent !== location) locationLabel.textContent = location;
    updateNavigationProgress();
  }

  function setStage(next) {
    stage = next;
    readyForChoice = false;
    updateHud();
    showChoices();
  }

  function resetPlayer() {
    activeTopic = "";
    messages.replaceChildren();
    stopNavigation(false);
    movePlayerTo(destinations[0]);
    setStage("walk-globe");
    gl.domElement.focus();
  }

  function movePlayerTo(destination) {
    lastLanding = destination;
    player.position.copy(destination.position);
    yaw = heading(destination.position, destination.facing);
    player.rotation.y = yaw;
    pitch = .30;
    fpPitch = -0.04;
    keys.clear();
    drag = null;
    updateSunShadow();
    updateLampPointLights();
    updateCamera(1);
    refreshProximity();
  }

  function openLocations() {
    if (!loaded || locationsDialog.open || dialog.open) return;
    keys.clear();
    travelError.hidden = true;
    const hasQuestTarget = Boolean(stages[stage].target);
    questTravelButton.hidden = !hasQuestTarget;
    navQuestButton.hidden = !hasQuestTarget;
    locationsDialog.showModal();
  }

  function teleport(destination) {
    const { position } = destination;
    if (!walkable(position) || bodies.some(({ mesh, box }) =>
      position.x >= box.min.x && position.x <= box.max.x &&
      position.z >= box.min.z && position.z <= box.max.z &&
      ray.intersectObject(mesh, true).length > 0)) {
      travelError.textContent = "这个地点暂时无法传送，请选择其他地点。";
      travelError.hidden = false;
      return;
    }
    stopNavigation(false);
    movePlayerTo(destination);
    locationsDialog.close();
    gl.domElement.focus();
    const status = $("travel-status");
    status.textContent = "";
    requestAnimationFrame(() => { status.textContent = "已传送至" + destination.name; });
  }

  function paragraph(parent, text, tag = "p") {
    if (!text) return;
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  }

  function message(text, kind = "answer") {
    const el = document.createElement("article");
    el.className = "message " + kind;
    paragraph(el, text);
    messages.append(el);
    return el;
  }

  function openKnowledge() {
    keys.clear();
    if (dialog.open) return;
    $("guide").textContent = stage === "ask-materials"
      ? "先问报到需要携带哪些材料，再根据答复完成核对卡。"
      : "输入问题，查看学校官方出处。";
    if (!messages.childElementCount) message("你好，我是珠小科。可以问我报到、宿舍、军训、选课或资助事项。");
    showChoices();
    dialog.showModal();
    $("input").focus();
  }

  function askQuestion(raw) {
    const question = raw.trim();
    if (!question) return;
    message(question, "question");
    const answer = window.ZhuxiaokeAssistant.respond(question, activeTopic);
    activeTopic = answer.id;
    const article = message(answer.summary);
    if (answer.state !== "answer") {
      const status = document.createElement("strong");
      status.textContent = answer.state === "partial" ? "部分信息待核实" : "资料范围外";
      article.prepend(status);
    }
    if (answer.details.length) {
      const list = paragraph(article, " ", "ul");
      for (const line of answer.details) paragraph(list, line, "li");
    }
    for (const source of answer.sources) {
      const link = paragraph(article, source.title + " · " + source.detail, "a");
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noopener";
    }
    if (stage === "ask-materials" && answer.id === "materials" && answer.state === "answer") {
      readyForChoice = true;
      showChoices();
    }
    $("input").value = "";
    messages.scrollTop = article.offsetTop - messages.offsetTop - 4;
  }

  function showChoices() {
    const active = stage === "ask-materials" && readyForChoice;
    choices.hidden = !active;
    choices.replaceChildren();
    if (!active) return;
    paragraph(choices, "核对卡：按入学须知，你该带什么？");
    const options = [
      { label: "录取通知书和同版白底证件照", correct: true },
      { label: "只带校园卡", correct: false },
      { label: "一张蓝底照片就够", correct: false }
    ];
    for (const { label, correct } of options) {
      const button = paragraph(choices, label, "button");
      button.type = "button";
      button.addEventListener("click", () => {
        if (!correct) {
          message("再看看刚才的答复。入学须知对通知书和照片有明确要求。");
          messages.scrollTop = messages.scrollHeight;
          return;
        }
        setStage("walk-welcome");
        dialog.close();
      });
    }
  }

  function nearby() {
    return loaded && stages[stage].target && player.position.distanceTo(stages[stage].target) < 7.5;
  }

  function interact() {
    if (!nearby() || dialog.open) return;
    if (stage === "walk-globe") setStage("ask-materials");
    if (stage === "ask-materials") openKnowledge();
    else if (stage === "walk-welcome") setStage("complete");
  }

  // --- Collision & Movement ---
  function walkable(location) {
    origin.set(location.x, 60, location.z);
    ray.set(origin, down);
    ray.far = 63;
    return ray.intersectObject(floor, false).length > 0 &&
      !water.some(({ mesh, box }) => location.x >= box.min.x && location.x <= box.max.x && location.z >= box.min.z && location.z <= box.max.z && ray.intersectObject(mesh, false).length > 0);
  }

  function clearStep(from, to) {
    direction.copy(to).sub(from);
    const distance = direction.length();
    if (distance < .001 || !walkable(to)) return false;
    direction.multiplyScalar(1 / distance);
    bbox.setFromPoints([from, to]);
    bbox.expandByScalar(.58);
    const close = bodies.filter(o => o.box.intersectsBox(bbox));
    ray.far = distance + .48;
    for (const side of [0, -.36, .36]) {
      origin.set(from.x - direction.z * side, 1.1, from.z + direction.x * side);
      ray.set(origin, direction);
      if (close.some(o => ray.intersectObject(o.mesh, true).length > 0)) return false;
    }
    if (Math.hypot(to.x - 287, to.z - 601) < 3.6) return false;
    return true;
  }

  function walk(dt) {
    const vertical = Number(keys.has("KeyW") || keys.has("ArrowUp")) - Number(keys.has("KeyS") || keys.has("ArrowDown"));
    const lateral = Number(keys.has("KeyD") || keys.has("ArrowRight")) - Number(keys.has("KeyA") || keys.has("ArrowLeft"));
    const running = keys.has("ShiftLeft") || keys.has("ShiftRight");
    const amount = dt * (running ? 10.2 : 6.1);
    desired.set(Math.sin(yaw) * vertical - Math.cos(yaw) * lateral, 0, Math.cos(yaw) * vertical + Math.sin(yaw) * lateral).normalize().multiplyScalar(amount);
    const p = player.position;
    previous.copy(p);
    if (desired.lengthSq() > 0) {
      probe.copy(p).add(desired);
      if (clearStep(p, probe)) p.copy(probe);
      else {
        probe.set(p.x + desired.x, p.y, p.z);
        if (clearStep(p, probe)) p.copy(probe);
        probe.set(p.x, p.y, p.z + desired.z);
        if (clearStep(p, probe)) p.copy(probe);
      }
    }
    const moving = p.distanceToSquared(previous) > 1e-7;
    if (moving) {
      const angle = heading(previous, p);
      const difference = Math.atan2(Math.sin(angle - player.rotation.y), Math.cos(angle - player.rotation.y));
      player.rotation.y += difference * Math.min(1, dt * 14);
      walkPhase += dt * (running ? 15 : 10.5);
    }
    const swing = moving ? Math.sin(walkPhase) * .57 : 0;
    const smooth = Math.min(1, dt * 13);
    for (const [name, motion] of [["Leg_L", swing], ["Leg_R", -swing], ["Arm_L", -swing * .66], ["Arm_R", swing * .66]]) {
      const limb = rig.limbs.get(name);
      limb.rotation.x = THREE.MathUtils.lerp(limb.rotation.x, motion, smooth);
    }
    rig.mesh.position.y = moving ? Math.abs(Math.sin(walkPhase)) * .075 : Math.sin(time * 3.3) * .014;
    if (moving) {
      updateSunShadow();
      updateLampPointLights();
    }
  }

  function updateCamera(alpha) {
    if (cameraMode === "first") {
      aim.set(player.position.x, player.position.y + 1.65, player.position.z);
      const cosP = Math.cos(fpPitch);
      direction.set(Math.sin(yaw) * cosP, Math.sin(fpPitch), Math.cos(yaw) * cosP);
      if (alpha >= 0.999) cameraPosition.copy(aim);
      else cameraPosition.lerp(aim, Math.min(1, alpha * 2.2));
      camera.position.copy(cameraPosition);
      cameraGoal.copy(cameraPosition).add(direction);
      camera.lookAt(cameraGoal);
      return;
    }

    const anglePitch = Math.cos(pitch) * cameraDistance;
    aim.set(player.position.x, player.position.y + 1.28, player.position.z);
    cameraGoal.set(aim.x - Math.sin(yaw) * anglePitch, aim.y + Math.sin(pitch) * cameraDistance, aim.z - Math.cos(yaw) * anglePitch);
    direction.copy(cameraGoal).sub(aim);
    const length = direction.length();
    direction.divideScalar(length);
    ray.set(aim, direction);
    ray.far = length;
    let closest = length;
    bbox.setFromPoints([aim, cameraGoal]);
    for (const entry of bodies) {
      if (!entry.box.intersectsBox(bbox)) continue;
      const hits = ray.intersectObject(entry.mesh, true);
      if (hits.length) closest = Math.min(closest, Math.max(1.25, hits[0].distance - .28));
    }
    if (closest < length) cameraGoal.copy(aim).addScaledVector(direction, closest);
    cameraPosition.lerp(cameraGoal, alpha);
    camera.position.copy(cameraPosition);
    camera.lookAt(aim);
  }

  function resize() {
    const { clientWidth: w, clientHeight: h } = viewport;
    if (!w || !h) return;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    gl.setSize(w, h, false);
  }

  // --- Input & UI Events ---
  const permitted = new Set(["KeyW", "KeyA", "KeyS", "KeyD", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "ShiftLeft", "ShiftRight"]);
  addEventListener("keydown", event => {
    if (dialog.open || locationsDialog.open || event.altKey || event.ctrlKey || event.metaKey || event.target instanceof HTMLInputElement) return;
    if (permitted.has(event.code)) { event.preventDefault(); keys.add(event.code); }
    if (event.repeat) return;
    if (event.code === "KeyE") interact();
    if (event.code === "KeyQ") openKnowledge();
    if (event.code === "KeyM") openLocations();
    if (event.code === "KeyV" && loaded) yaw += Math.PI;
    if (event.code === "KeyC" && loaded) setCameraMode(cameraMode === "third" ? "first" : "third");
  });
  addEventListener("keyup", event => keys.delete(event.code));
  addEventListener("blur", () => keys.clear());
  addEventListener("resize", resize);

  for (const button of $("touch-move").querySelectorAll("button")) {
    const code = button.dataset.move;
    button.addEventListener("pointerdown", event => { button.setPointerCapture(event.pointerId); keys.add(code); });
    for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) button.addEventListener(ev, () => keys.delete(code));
  }
  $("touch-interact").addEventListener("click", interact);

  gl.domElement.tabIndex = 0;
  gl.domElement.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    gl.domElement.setPointerCapture(event.pointerId);
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
  });
  gl.domElement.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    yaw -= dx * .005;
    if (cameraMode === "first") {
      fpPitch = THREE.MathUtils.clamp(fpPitch - dy * .004, -1.05, 1.05);
    } else {
      pitch = THREE.MathUtils.clamp(pitch + dy * .004, .065, 1.04);
    }
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
  });
  for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) {
    gl.domElement.addEventListener(ev, () => { drag = null; });
  }
  gl.domElement.addEventListener("wheel", event => {
    event.preventDefault();
    if (cameraMode === "first") {
      if (event.deltaY > 0) setCameraMode("third");
      return;
    }
    cameraDistance = THREE.MathUtils.clamp(cameraDistance + Math.sign(event.deltaY) * .5, 3.7, 10);
  }, { passive: false });

  for (const btn of todButtons) {
    btn.addEventListener("click", () => applyTimeOfDay(btn.dataset.tod));
  }
  toggleCameraButton.addEventListener("click", () => {
    if (loaded) setCameraMode(cameraMode === "third" ? "first" : "third");
  });
  toggleQualityButton.addEventListener("click", () => {
    applyQuality(qualityMode === "high" ? "smooth" : "high");
  });
  qualityToastClose.addEventListener("click", () => { qualityToast.hidden = true; });
  cancelNavButton.addEventListener("click", () => stopNavigation(false));

  $("ask").addEventListener("click", openKnowledge);
  openLocationsButton.addEventListener("click", openLocations);

  for (const destination of destinations) {
    const item = document.createElement("div");
    item.className = "destination-item";

    const label = document.createElement("span");
    label.className = "destination-name";
    label.textContent = destination.name;

    const btns = document.createElement("div");
    btns.className = "destination-btns";

    const tpBtn = document.createElement("button");
    tpBtn.type = "button";
    tpBtn.className = "dest-teleport";
    tpBtn.textContent = "传送";
    tpBtn.setAttribute("aria-label", `传送至${destination.name}`);
    tpBtn.addEventListener("click", () => teleport(destination));

    const navBtn = document.createElement("button");
    navBtn.type = "button";
    navBtn.className = "dest-nav";
    navBtn.textContent = "导航前往";
    navBtn.setAttribute("aria-label", `导航前往${destination.name}`);
    navBtn.addEventListener("click", () => startNavigation(destination));

    btns.append(tpBtn, navBtn);
    item.append(label, btns);
    $("destination-list").append(item);
  }

  questTravelButton.addEventListener("click", () => {
    if (stages[stage].target) {
      teleport(stage === "walk-welcome" ? welcomeDestination : destinations[1]);
    }
  });
  navQuestButton.addEventListener("click", () => {
    if (stages[stage].target) {
      startNavigation(stage === "walk-welcome" ? welcomeDestination : destinations[1]);
    }
  });

  $("close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => gl.domElement.focus());
  $("reset").addEventListener("click", () => { if (loaded) resetPlayer(); });
  $("form").addEventListener("submit", event => { event.preventDefault(); askQuestion($("input").value); });
  for (const button of dialog.querySelectorAll(".examples button")) {
    button.addEventListener("click", () => askQuestion(button.textContent));
  }

  // --- Initial Setup & Async Asset Loading ---
  resize();
  updateHud();
  applyQuality(qualityMode);
  applyTimeOfDay(currentTod);
  rebuildStreetlamps(null);
  if (mobile) {
    showQualityToast("检测到移动端设备，已自动启用流畅模式，可随时点击顶部切换高画质。");
  }

  // Non-blocking road graph fetch
  loadRoadGraph();

  const pmrem = new THREE.PMREMGenerator(gl);
  pmrem.compileEquirectangularShader();

  const groundPattern = /(场景底座|公开地图校区边界|珠科周边公开高程|道路|步道|路肩|斑马线|场地|标线|水体|湖岸|树地)/;
  const windowPattern = /(窗|玻璃|glass|window|emissive_window)/i;
  const lampPattern = /(路灯|streetlamp|emissive_streetlamp)/i;

  Promise.all([
    loader.loadAsync("assets/campus-exterior.glb", trackProgress("campus")).then(r => { markAssetDone("campus"); return r; }),
    loader.loadAsync("assets/zhuxiaoke.glb", trackProgress("hero")).then(r => { markAssetDone("hero"); return r; }),
    hdrLoader.loadAsync("assets/env/qwantani_morning_puresky_1k.hdr", trackProgress("hdrMorning")).then(t => { markAssetDone("hdrMorning"); return t; }),
    hdrLoader.loadAsync("assets/env/qwantani_sunset_puresky_1k.hdr", trackProgress("hdrSunset")).then(t => { markAssetDone("hdrSunset"); return t; })
  ]).then(([campus, hero, hdrMorning, hdrSunset]) => {
    refreshLoadProgress("正在构建校园光影与水体…");

    hdrMorning.mapping = THREE.EquirectangularReflectionMapping;
    hdrSunset.mapping = THREE.EquirectangularReflectionMapping;
    envMaps.morning = pmrem.fromEquirectangular(hdrMorning);
    envMaps.sunset = pmrem.fromEquirectangular(hdrSunset);
    hdrMorning.dispose();
    hdrSunset.dispose();
    pmrem.dispose();
    dracoLoader.dispose();

    scene.add(campus.scene);
    campus.scene.updateMatrixWorld(true);

    const seenWindowMats = new Set();
    const seenLampMats = new Set();

    campus.scene.traverse(node => {
      if (!node.isMesh && !node.userData.osm_id) return;
      if (node.name.includes("场景底座")) floor = node;
      if (node.name.includes("水体")) {
        water.push({ mesh: node, box: new THREE.Box3().setFromObject(node) });
        const wMat = createWaterMaterial(node);
        node.material = wMat;
        waterMaterials.push(wMat);
        node.castShadow = false;
        node.receiveShadow = true;
        return;
      }
      if (node.userData.osm_id) {
        bodies.push({ mesh: node, box: new THREE.Box3().setFromObject(node) });
      }

      if (node.isMesh) {
        const isGround = groundPattern.test(node.name);
        node.castShadow = !isGround;
        node.receiveShadow = true;

        const mats = Array.isArray(node.material) ? node.material : [node.material];
        for (const mat of mats) {
          if (!mat) continue;
          if (mat.transparent && mat.map && !mat.alphaTest) {
            mat.alphaTest = 0.35;
            mat.side = THREE.DoubleSide;
          }
          if (mat.name && windowPattern.test(mat.name) && !seenWindowMats.has(mat) && "emissive" in mat) {
            seenWindowMats.add(mat);
            windowMaterials.push({
              mat,
              origEmissive: mat.emissive.clone(),
              origIntensity: mat.emissiveIntensity ?? 1
            });
          } else if (mat.name && lampPattern.test(mat.name) && !seenLampMats.has(mat) && "emissive" in mat) {
            seenLampMats.add(mat);
            lampMaterials.push({
              mat,
              origEmissive: mat.emissive.clone(),
              origIntensity: mat.emissiveIntensity ?? 1
            });
          }
        }
      }
    });

    if (!floor || bodies.length < 80) throw new Error("校园地面或建筑碰撞数据缺失");

    const limbs = new Map();
    hero.scene.traverse(node => {
      if (node.isMesh) {
        node.castShadow = true;
        node.receiveShadow = true;
      }
      if (["Leg_L", "Leg_R", "Arm_L", "Arm_R"].includes(node.name)) limbs.set(node.name, node);
    });
    if (limbs.size !== 4) throw new Error("角色运动节点缺失");
    rig = { mesh: hero.scene, limbs };
    player.add(hero.scene);

    loaded = true;
    openLocationsButton.disabled = false;
    rebuildStreetlamps(navGraph);
    applyTimeOfDay(currentTod);
    applyQuality(qualityMode);
    player.rotation.y = yaw;
    updateCamera(1);
    pending.hidden = true;
  }).catch(error => {
    console.error(error);
    loadingText.textContent = "未能载入 3D 资产。可以从顶部继续打开问答助手。";
    loadingBar.hidden = true;
    loadingPct.hidden = true;
  });

  // Expose light inspection hooks for diagnostics without mutating gameplay
  window.__campusApp = {
    get state() {
      return {
        loaded,
        tod: currentTod,
        qualityMode,
        cameraMode,
        bodiesCount: bodies.length,
        waterCount: water.length,
        waterCenters: water.map(w => {
          const c = new THREE.Vector3();
          w.box.getCenter(c);
          return { name: w.mesh.name, x: Math.round(c.x * 10) / 10, z: Math.round(c.z * 10) / 10 };
        }),
        windowMatCount: windowMaterials.length,
        lampCount: lampPositions.length,
        hasNavGraph: Boolean(navGraph),
        navActive: navState.active,
        navTarget: navState.name,
        playerPos: [player.position.x, player.position.y, player.position.z],
        cameraPos: [camera.position.x, camera.position.y, camera.position.z],
        heroVisible: rig?.mesh?.visible ?? null,
        pixelRatio: gl.getPixelRatio(),
        shadowEnabled: gl.shadowMap.enabled,
        shadowMapRes
      };
    },
    get lamps() {
      return lampPositions.map(p => ({ x: Math.round(p.x * 10) / 10, z: Math.round(p.z * 10) / 10 }));
    }
  };

  gl.setAnimationLoop(timestamp => {
    timer.update(timestamp);
    const dt = Math.min(timer.getDelta(), .042);
    time += dt;
    sky.material.uniforms.time.value = time;
    for (let i = 0; i < waterMaterials.length; i++) {
      waterMaterials[i].uniforms.uTime.value = time;
    }
    if (navState.material) {
      navState.material.uniforms.uTime.value = time;
    }
    if (loaded) {
      if (!dialog.open && !locationsDialog.open) walk(dt);
      refreshProximity();
      marker.userData.arrow.position.y = 1.52 + Math.sin(time * 4) * .19;
      updateCamera(1 - Math.exp(-dt * 10));
    }
    gl.render(scene, camera);
  });
}
