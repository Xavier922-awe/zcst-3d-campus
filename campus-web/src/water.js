import * as THREE from 'three';

/* ============================================================
   写实水面：平面反射 + 双层涟漪法线 + 菲涅尔 + 太阳高光
   （反射相机逻辑参照 three.js Reflector，加入法线扰动与水体吸收）
   ============================================================ */
export class Water extends THREE.Mesh {
  constructor(geometry, { normalMap, color = 0x1b3a3a, deep = 0x0c1c1e, distortion = 0.03, size = 1024 } = {}) {
    const rt = new THREE.WebGLRenderTarget(size, size, {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      type: THREE.HalfFloatType
    });
    rt.texture.colorSpace = THREE.NoColorSpace;

    const material = new THREE.ShaderMaterial({
      uniforms: {
        tReflection: { value: rt.texture },
        tNormal: { value: normalMap },
        uTextureMatrix: { value: new THREE.Matrix4() },
        uTime: { value: 0 },
        uColor: { value: new THREE.Color(color) },
        uDeep: { value: new THREE.Color(deep) },
        uScatter: { value: new THREE.Color(0x2f5b4e) },
        uSky: { value: new THREE.Color(0xcfe2ee) },
        uDistortion: { value: 0.05 },
        uSunDir: { value: new THREE.Vector3(0.4, 0.8, 0.3).normalize() },
        uSunColor: { value: new THREE.Color(0xfff0d8) },
        uSunIntensity: { value: 1.0 },
        uReflectivity: { value: 1.0 },
        uRipple: { value: 1.0 },
        uExposure: { value: 1.0 }
      },
      vertexShader: /* glsl */`
        uniform mat4 uTextureMatrix;
        varying vec4 vReflectCoord;
        varying vec3 vWorldPos;
        varying vec3 vViewDir;
        varying vec2 vUv;
        void main() {
          vUv = uv;
          vec4 worldPos = modelMatrix * vec4(position, 1.0);
          vWorldPos = worldPos.xyz;
          vReflectCoord = uTextureMatrix * vec4(position, 1.0);
          vViewDir = normalize(cameraPosition - worldPos.xyz);
          gl_Position = projectionMatrix * viewMatrix * worldPos;
        }
      `,
      fragmentShader: /* glsl */`
        uniform sampler2D tReflection;
        uniform sampler2D tNormal;
        uniform float uTime;
        uniform vec3 uColor;
        uniform vec3 uDeep;
        uniform vec3 uScatter;
        uniform vec3 uSky;
        uniform float uDistortion;
        uniform vec3 uSunDir;
        uniform vec3 uSunColor;
        uniform float uSunIntensity;
        uniform float uReflectivity;
        uniform float uRipple;
        uniform float uExposure;

        varying vec4 vReflectCoord;
        varying vec3 vWorldPos;
        varying vec3 vViewDir;
        varying vec2 vUv;

        vec3 sampleNormal(vec2 uv) {
          return texture2D(tNormal, uv).xyz * 2.0 - 1.0;
        }

        void main() {
          vec2 uv1 = vUv * 0.16 + vec2(uTime * 0.010, uTime * 0.016);
          vec2 uv2 = vUv * 0.34 - vec2(uTime * 0.021, uTime * 0.008);
          vec2 uv3 = vUv * 0.47 + vec2(-uTime * 0.026, uTime * 0.021);
          vec3 n1 = sampleNormal(uv1);
          vec3 n2 = sampleNormal(uv2);
          vec3 n3 = sampleNormal(uv3);
          vec3 nrm = normalize(vec3(
            (n1.xy * 0.6 + n2.xy * 0.3 + n3.xy * 0.15) * uRipple,
            1.0
          ));
          // 远处波纹衰减，避免高频闪烁
          float dist = length(cameraPosition - vWorldPos);
          float atten = clamp(1.0 - dist / 60.0, 0.15, 1.0);
          nrm = normalize(mix(vec3(0.0, 0.0, 1.0), nrm, atten));

          // 局部法线 → 世界法线（水面绕 X 轴 -90°，local(x,y,z) → world(x,z,-y)）
          vec3 nW = normalize(vec3(nrm.x, nrm.z, -nrm.y));

          // 菲涅尔（Schlick）
          vec3 V = normalize(vViewDir);
          float cosT = clamp(dot(V, nW), 0.0, 1.0);
          float fres = 0.06 + 0.94 * pow(1.0 - cosT, 2.4);
          fres = clamp(fres * 1.45, 0.10, 0.99);

          // 投影反射 + 法线扰动
          vec2 proj = vReflectCoord.xy / max(vReflectCoord.w, 0.0001);
          proj += nrm.xy * uDistortion * atten;
          vec3 refl = texture2D(tReflection, proj).rgb * 1.18;

          // 水体吸收色（近岸更透，深处更暗）
          vec3 base = mix(uDeep, uColor, clamp(fres + 0.25, 0.0, 1.0));

          // 太阳镜面高光
          vec3 H = normalize(uSunDir + V);
          float spec = pow(max(dot(nW, H), 0.0), 620.0);
          float glint = pow(max(dot(nW, H), 0.0), 48.0) * 0.10;

          // 反射 = 天空色 + 场景镜像（避免建筑背光时水面发黑）
          vec3 mirror = uSky * 0.60 + refl * uReflectivity * 0.55;
          vec3 col = mix(base, mirror, clamp(fres * 1.08, 0.0, 0.99));
          // 水体散射（避免俯视时像沥青）
          float scatter = 0.06 + 0.14 * pow(1.0 - cosT, 1.6);
          col = mix(col, uScatter * 0.6, scatter * 0.5);
          col += uSunColor * (spec * 2.8 + glint * 1.4) * uSunIntensity;
          col *= vec3(0.94, 1.02, 1.0);
          col *= uExposure;

          gl_FragColor = vec4(col, 1.0);
        }
      `,
      side: THREE.DoubleSide
    });

    super(geometry, material);
    this.isWater = true;
    this.renderTarget = rt;
    this.receiveShadow = false;

    // 反射相机
    this.virtualCamera = new THREE.PerspectiveCamera();
    this._plane = new THREE.Plane();
    this._normal = new THREE.Vector3();
    this._worldPos = new THREE.Vector3();
    this._camPos = new THREE.Vector3();
    this._rot = new THREE.Matrix4();
    this._lookAt = new THREE.Vector3();
    this._target = new THREE.Vector3();
    this._view = new THREE.Vector3();
    this._q = new THREE.Vector4();
    this._clipPlane = new THREE.Vector4();
    this._enabled = true;

    this.onBeforeRender = (renderer, scene, camera) => {
      if (!this._enabled) return;
      this._renderReflection(renderer, scene, camera);
    };
  }

  _renderReflection(renderer, scene, camera) {
    const scope = this;
    const normal = this._normal;
    const worldPos = this._worldPos;
    const camPos = this._camPos;
    const rot = this._rot;
    const view = this._view;

    worldPos.setFromMatrixPosition(scope.matrixWorld);
    camPos.setFromMatrixPosition(camera.matrixWorld);
    rot.extractRotation(scope.matrixWorld);
    normal.set(0, 0, 1).applyMatrix4(rot);

    view.subVectors(worldPos, camPos);
    if (view.dot(normal) > 0) return;

    view.reflect(normal).negate().add(worldPos);

    rot.extractRotation(camera.matrixWorld);
    this._lookAt.set(0, 0, -1).applyMatrix4(rot).add(camPos);
    this._target.subVectors(worldPos, this._lookAt).reflect(normal).negate().add(worldPos);

    const vc = this.virtualCamera;
    vc.position.copy(view);
    vc.up.set(0, 1, 0).applyMatrix4(rot).reflect(normal);
    vc.lookAt(this._target);
    vc.far = camera.far;
    vc.updateMatrixWorld();
    vc.projectionMatrix.copy(camera.projectionMatrix);

    const tm = this.material.uniforms.uTextureMatrix.value;
    tm.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
    tm.multiply(vc.projectionMatrix).multiply(vc.matrixWorldInverse).multiply(scope.matrixWorld);

    // 斜裁剪平面，避免水面以下几何被反射进来
    this._plane.setFromNormalAndCoplanarPoint(normal, worldPos);
    this._plane.applyMatrix4(vc.matrixWorldInverse);
    const cp = this._clipPlane.set(this._plane.normal.x, this._plane.normal.y, this._plane.normal.z, this._plane.constant);
    const pm = vc.projectionMatrix;
    const q = this._q;
    q.x = (Math.sign(cp.x) + pm.elements[8]) / pm.elements[0];
    q.y = (Math.sign(cp.y) + pm.elements[9]) / pm.elements[5];
    q.z = -1.0;
    q.w = (1.0 + pm.elements[10]) / pm.elements[14];
    cp.multiplyScalar(2.0 / cp.dot(q));
    pm.elements[2] = cp.x;
    pm.elements[6] = cp.y;
    pm.elements[10] = cp.z + 1.0 - 0.003;
    pm.elements[14] = cp.w;

    scope.visible = false;
    const currentRT = renderer.getRenderTarget();
    const currentXr = renderer.xr.enabled;
    const currentShadow = renderer.shadowMap.autoUpdate;
    renderer.xr.enabled = false;
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(this.renderTarget);
    renderer.state.buffers.depth.setMask(true);
    if (renderer.autoClear === false) renderer.clear();
    renderer.render(scene, vc);
    renderer.xr.enabled = currentXr;
    renderer.shadowMap.autoUpdate = currentShadow;
    renderer.setRenderTarget(currentRT);
    if (camera.viewport !== undefined) renderer.state.viewport(camera.viewport);
    scope.visible = true;
  }

  setSize(w, h) {
    this.renderTarget.setSize(w, h);
  }
}
