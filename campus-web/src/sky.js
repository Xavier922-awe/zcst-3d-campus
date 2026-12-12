import * as THREE from 'three';
import { fbm2D, mulberry32, clamp, smoothstep } from './noise.js';
import { toTexture } from './textures.js';

/* ============================================================
   天穹：自定义渐变 + 太阳光晕 + 地平线雾带
   （可精确控制亮度，避免物理散射模型在 ACES 下过曝）
   ============================================================ */
const SKY_VERT = /* glsl */`
  varying vec3 vDir;
  void main() {
    vDir = normalize(position);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const SKY_FRAG = /* glsl */`
  uniform vec3 uTop;
  uniform vec3 uHorizon;
  uniform vec3 uGround;
  uniform vec3 uSunDir;
  uniform vec3 uSunColor;
  uniform float uSunGlow;
  uniform float uSunDisc;
  uniform float uHaze;
  varying vec3 vDir;

  void main() {
    vec3 d = normalize(vDir);
    float h = d.y;

    float t = pow(clamp(h, 0.0, 1.0), 0.40);
    vec3 col = mix(uHorizon, uTop, t);

    float hazeBand = exp(-max(h, 0.0) * 11.0) * uHaze;
    col = mix(col, uHorizon * 1.06, hazeBand);

    col = mix(uGround, col, smoothstep(-0.06, 0.015, h));

    float sd = max(dot(d, normalize(uSunDir)), 0.0);
    float disc = smoothstep(0.99965, 0.99985, sd) * uSunDisc;
    float glow1 = pow(sd, 900.0) * 0.55;
    float glow2 = pow(sd, 40.0) * 0.30;
    float glow3 = pow(sd, 5.0) * 0.10;
    col += uSunColor * (disc * 6.0 + (glow1 + glow2 + glow3) * uSunGlow);

    gl_FragColor = vec4(col, 1.0);
  }
`;

// THREE.Color 构造时已按 sRGB→线性工作空间转换，这里不再二次转换
function srgb(hex) { return new THREE.Color(hex); }

/* 云层 alpha 贴图（等距圆柱投影） */
function cloudTexture(w = 1024, h = 512) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const ctx = c.getContext('2d');
  const img = ctx.createImageData(w, h);
  for (let y = 0; y < h; y++) {
    const v = y / h;
    const band = smoothstep(0.02, 0.2, v) * (1 - smoothstep(0.4, 0.62, v));
    for (let x = 0; x < w; x++) {
      const u = x / w;
      const n = fbm2D(u * 7, v * 14, 7, 6, 17);
      const n2 = fbm2D(u * 21 + 3.1, v * 34, 21, 4, 71);
      let a = smoothstep(0.66, 0.9, n * 0.72 + n2 * 0.28);
      a *= band;
      const i = (y * w + x) * 4;
      const shade = 240 + (n2 - 0.5) * 22;
      img.data[i] = shade;
      img.data[i + 1] = shade - 1;
      img.data[i + 2] = shade - 4;
      img.data[i + 3] = clamp(a) * 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const t = toTexture(c, { srgb: true });
  t.wrapS = THREE.RepeatWrapping;
  t.wrapT = THREE.ClampToEdgeWrapping;
  return t;
}

function starField(count = 1600) {
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(count * 3);
  const rnd = mulberry32(99);
  for (let i = 0; i < count; i++) {
    const a = rnd() * Math.PI * 2;
    const b = Math.acos(rnd() * 0.9 + 0.05);
    const r = 700;
    pos[i * 3] = Math.sin(b) * Math.cos(a) * r;
    pos[i * 3 + 1] = Math.cos(b) * r * 0.92 + 40;
    pos[i * 3 + 2] = Math.sin(b) * Math.sin(a) * r;
  }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({
    color: 0xdfe8ff, size: 1.5, sizeAttenuation: true, transparent: true,
    opacity: 0, depthWrite: false, fog: false
  });
  return new THREE.Points(geo, mat);
}

export const TIMES = {
  morning: {
    label: '清晨 07:20', elevation: 17, azimuth: 76,
    top: 0x4a86c8, horizon: 0xdfe7ea, ground: 0x5b5a52, haze: 0.42,
    sunColor: 0xffd6a8, sunGlow: 1.15, sunDisc: 0.9,
    exposure: 0.6, sunIntensity: 3.0,
    ambient: 0.26, hemiSky: 0xa9c6e4, hemiGround: 0x6a6355,
    fog: 0xc3d2dd, fogDensity: 0.0034, envInt: 0.5,
    cloudTint: 0xfff0e0, cloudOpacity: 0.5, lamps: 0.25, stars: 0
  },
  noon: {
    label: '正午 12:30', elevation: 64, azimuth: 12,
    top: 0x2b6ab8, horizon: 0xcfdfec, ground: 0x62605a, haze: 0.36,
    sunColor: 0xfff6e4, sunGlow: 0.85, sunDisc: 0.8,
    exposure: 0.5, sunIntensity: 3.8,
    ambient: 0.3, hemiSky: 0xc2dcf2, hemiGround: 0x7b7466,
    fog: 0xcbdbe8, fogDensity: 0.003, envInt: 0.55,
    cloudTint: 0xffffff, cloudOpacity: 0.42, lamps: 0, stars: 0
  },
  afternoon: {
    label: '午后 16:10', elevation: 32, azimuth: 26,
    top: 0x3d7ec9, horizon: 0xd9e2e8, ground: 0x5b5a52, haze: 0.34,
    sunColor: 0xffdcb0, sunGlow: 1.35, sunDisc: 1.0,
    exposure: 0.62, sunIntensity: 4.0,
    ambient: 0.22, hemiSky: 0xa9c6e4, hemiGround: 0x6a6152,
    fog: 0xc2ccd4, fogDensity: 0.0030, envInt: 0.55,
    cloudTint: 0xfff2df, cloudOpacity: 0.46, lamps: 0.08, stars: 0
  },
  dusk: {
    label: '黄昏 17:50', elevation: 8, azimuth: 104,
    top: 0x39608f, horizon: 0xefb488, ground: 0x4d463c, haze: 0.55,
    sunColor: 0xff9c58, sunGlow: 1.9, sunDisc: 1.0,
    exposure: 0.78, sunIntensity: 2.0,
    ambient: 0.24, hemiSky: 0x9fb2cf, hemiGround: 0x5f5648,
    fog: 0xc9ae96, fogDensity: 0.0042, envInt: 0.46,
    cloudTint: 0xffc49a, cloudOpacity: 0.55, lamps: 0.9, stars: 0.03
  },
  night: {
    label: '夜 20:40', elevation: -9, azimuth: 20,
    top: 0x091221, horizon: 0x1c2a3c, ground: 0x101216, haze: 0.3,
    sunColor: 0x9fb4dc, sunGlow: 0.3, sunDisc: 0.35,
    exposure: 0.95, sunIntensity: 0.05,
    ambient: 0.1, hemiSky: 0x2b3a52, hemiGround: 0x1a1a1c,
    fog: 0x0d141d, fogDensity: 0.005, envInt: 0.3,
    cloudTint: 0x33415c, cloudOpacity: 0.3, lamps: 1.0, stars: 1
  }
};

export class Environment {
  constructor(scene, renderer, opts = {}) {
    this.scene = scene;
    this.renderer = renderer;
    this.shadowSize = opts.shadowSize || 4096;
    this.pmrem = new THREE.PMREMGenerator(renderer);

    // 天穹（主场景 + 烘焙用）
    this.skyMat = new THREE.ShaderMaterial({
      uniforms: {
        uTop: { value: srgb(0x4a86cd) },
        uHorizon: { value: srgb(0xe8e3d6) },
        uGround: { value: srgb(0x6f6656) },
        uSunDir: { value: new THREE.Vector3(0.4, 0.5, 0.6).normalize() },
        uSunColor: { value: srgb(0xffdfb4) },
        uSunGlow: { value: 1.2 },
        uSunDisc: { value: 0.9 },
        uHaze: { value: 0.5 }
      },
      vertexShader: SKY_VERT,
      fragmentShader: SKY_FRAG,
      side: THREE.BackSide,
      depthWrite: false,
      fog: false
    });
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(4200, 48, 32), this.skyMat);
    this.sky.name = 'skyDome';
    this.sky.frustumCulled = false;
    scene.add(this.sky);

    this.skyBakeMat = this.skyMat.clone();
    this.skyBakeMat.uniforms = THREE.UniformsUtils.clone(this.skyMat.uniforms);
    this.bakeScene = new THREE.Scene();
    const bakeDome = new THREE.Mesh(new THREE.SphereGeometry(100, 32, 24), this.skyBakeMat);
    this.bakeScene.add(bakeDome);

    // 云层
    this.cloudMat = new THREE.MeshBasicMaterial({
      map: cloudTexture(),
      transparent: true,
      depthWrite: false,
      side: THREE.BackSide,
      opacity: 0.46,
      color: 0xfff2df,
      fog: false
    });
    this.clouds = new THREE.Mesh(new THREE.SphereGeometry(3600, 48, 32), this.cloudMat);
    this.clouds.rotation.y = 0.6;
    this.clouds.name = 'clouds';
    scene.add(this.clouds);

    // 星空
    this.stars = starField();
    scene.add(this.stars);

    // 太阳光
    this.sun = new THREE.DirectionalLight(0xfff3e0, 3);
    this.sun.castShadow = true;
    const s = 48;
    this.sun.shadow.camera.left = -s;
    this.sun.shadow.camera.right = s;
    this.sun.shadow.camera.top = s;
    this.sun.shadow.camera.bottom = -s;
    this.sun.shadow.camera.near = 1;
    this.sun.shadow.camera.far = 220;
    this.sun.shadow.mapSize.set(this.shadowSize, this.shadowSize);
    this.sun.shadow.camera.updateProjectionMatrix();
    this.sun.shadow.bias = -0.0004;
    this.sun.shadow.normalBias = 0.02;
    this.sun.shadow.radius = 1.4;
    this.sun.target.position.set(0, 2, -6);
    scene.add(this.sun, this.sun.target);

    // 地面反弹补光（模拟庭院石板反射，抬亮背光面）
    this.bounce = new THREE.DirectionalLight(0xffe9d2, 0.5);
    this.bounce.position.set(6, 6, 42);
    this.bounce.target.position.set(0, 4, -14);
    this.bounce.castShadow = false;
    scene.add(this.bounce, this.bounce.target);

    this.hemi = new THREE.HemisphereLight(0xcfe3f5, 0x7b7466, 0.3);
    scene.add(this.hemi);
    this.ambient = new THREE.AmbientLight(0xffffff, 0.15);
    scene.add(this.ambient);

    this.scene.fog = new THREE.FogExp2(0xd6e2ec, 0.0032);

    this.time = 'afternoon';
    this.envMap = null;
    this.setTime('afternoon');
  }

  setTime(name) {
    const t = TIMES[name] || TIMES.afternoon;
    this.time = name;
    this.cfg = t;

    const phi = THREE.MathUtils.degToRad(90 - t.elevation);
    const theta = THREE.MathUtils.degToRad(t.azimuth);
    const sunPos = new THREE.Vector3().setFromSphericalCoords(1, phi, theta);

    for (const m of [this.skyMat, this.skyBakeMat]) {
      const u = m.uniforms;
      u.uTop.value.copy(srgb(t.top));
      u.uHorizon.value.copy(srgb(t.horizon));
      u.uGround.value.copy(srgb(t.ground));
      u.uSunDir.value.copy(sunPos);
      u.uSunColor.value.copy(srgb(t.sunColor));
      u.uSunGlow.value = t.sunGlow;
      u.uSunDisc.value = t.sunDisc;
      u.uHaze.value = t.haze;
    }

    this.sun.position.copy(sunPos).multiplyScalar(110).add(new THREE.Vector3(0, 8, -6));
    this.sun.color.copy(srgb(t.sunColor));
    this.sun.intensity = t.sunIntensity;
    this.sun.castShadow = t.elevation > 0;
    this.bounce.intensity = 0.32 + 0.2 * (1 - Math.min(1, Math.max(0, t.elevation) / 45));
    this.bounce.color.copy(srgb(t.sunColor));

    this.hemi.color.copy(srgb(t.hemiSky));
    this.hemi.groundColor.copy(srgb(t.hemiGround));
    this.hemi.intensity = t.ambient;
    this.ambient.intensity = t.ambient * 0.55;

    this.scene.fog.color.copy(srgb(t.fog));
    this.scene.fog.density = t.fogDensity;
    this.scene.background = srgb(t.horizon).multiplyScalar(0.9);

    this.cloudMat.color.copy(srgb(t.cloudTint));
    this.cloudMat.opacity = t.cloudOpacity;
    this.stars.material.opacity = t.stars;

    this.renderer.toneMappingExposure = t.exposure;
    this.bakeEnv();
    return t;
  }

  bakeEnv() {
    const rt = this.pmrem.fromScene(this.bakeScene, 0.02, 0.1, 500);
    if (this.envMap) this.envMap.dispose();
    this.envMap = rt.texture;
    this.scene.environment = this.envMap;
    return this.envMap;
  }

  update(dt) {
    this.clouds.rotation.y += dt * 0.0015;
    this.stars.rotation.y += dt * 0.0005;
  }
}
