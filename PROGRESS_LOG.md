# 珠海科技学院 3D 写实虚拟校园 · 迭代进度与验收日志

> 团队每完成一个阶段，请在此追加记录（修改内容、指标对比、渲染/浏览器验收截图路径、待用户补充事项），便于用户与总控监理快速审查。

## 基线快照（2026-11-30 接手前）
- **3D 校园模型**：`珠科校园外景精建\珠海科技学院全校园外景精建.glb`（23.8 MB / 432,910 三角面 / 892 网格 / 52 纯色无贴图材质）
- **3D 角色**：`珠小科迎新问答\game\assets\zhuxiaoke.glb`（基础几何体拼接初版）
- **网页游戏**：`珠小科迎新问答\game\game.js`（已支持基础第三人称移动、东门地球仪两步短任务、11 地标 `M` 键传送；未开启阴影/HDRI/水面/寻路/小地图）
- **问答助手**：`珠小科迎新问答\knowledge.js` + `assistant.js`（15 学院 + 15 条目本地关键词检索，未接大模型）

---

## 阶段推进记录

- [x] **Phase 0**（已完成）：已补充 24 张实地实拍照片（`实地图片\`）+ 外部 AI 3D 白海豚模型（`raw_zhuxiaoke.glb`）
- [x] **Phase 1**：写实 CC0 PBR 材质底座 + 规范米制 UV（`no_uv_meshes: 0`）+ 写实 Alpha 叶卡华南植被 + 全校 92 栋建筑立体立面翻新
- [x] **Phase 2**：8 大核心地标 1:1 精建 + 空地绿化加密（2,720 棵植被）+ Step B/C 立体树林/真草地/铝合金窗框/建筑微结构 + 24 张实地照片 1:1 挂字/蓝底双语路牌/共享单车对齐（Draco/WebP 压缩导出 `12.11 MB`）
- [x] **Phase 3**：外部 AI 3D 珠小科减面重烘焙（`0.74 MB`，`20,692` 面）、`ZCST` 胸标修正、15 根骨骼绑定与 `Idle/Walk/Run/Wave` 4 套动画接入（`84.3 FPS`）
- [x] **Phase 4**：Three.js r186 写实渲染升级 + 动态湖面修复 + 玉兰花路灯 + Step A GTAO 接触阴影/Bloom 后处理与蓝灰指数大气雾
- [x] **Phase 5**：OSM 路网 `campus-road-graph.json` + A* 步行寻路荧光引导线 + 16 地标目录 + 右下角实时小地图 + `M` 键全屏交互地图 + `N` 键防重叠 3D 悬浮名牌 + 15 学院 5 步「新生报到第一天」引导模式与 3/4 正面合影通关纪念卡
- [x] **Phase 6**：大模型 API + 校园知识库 RAG + 3D 导航/传送联动（`test_phase6_rag.mjs` 16/16 自动化测试全通过）
- [x] **Phase 7**：公网静态相对路径体检（0 硬编码 `127.0.0.1` / 0 外链 CDN）、Cloudflare Pages 部署指南与最终成果索引收口

---

## 第一批次开发与验收记录（2026-11-30）

### 1. 本批次修改与新增文件清单
- **Phase 1（Blender 写实建模与导出 — `珠科校园外景精建\`）**：
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\prepare_textures.py`（新建：CC0 1K PBR 贴图库下载与整理）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\textures\`（新建：64 个本地 CC0 PBR 贴图文件，含红砖、石材、粉刷墙、柏油、地砖、草坪、屋面瓦、玻璃等）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus.py`（修改：米制 UV、CC0 PBR 节点、92 栋立体窗洞/腰线/挑檐/女儿墙/坡屋面/雨棚/宿舍阳台护栏、Alpha 叶卡大王椰/榕树/球形灌木与 GPU 实例化）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\verify_and_export.py`（修改：校验并保留 `EXT_mesh_gpu_instancing`、UV、`osm_id` 与水体/底座结构后导出 GLB）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\珠海科技学院全校园外景精建.blend`、`珠海科技学院全校园外景精建.glb`、`模型核验.json`（更新）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-exterior.glb`（由新版 `珠海科技学院全校园外景精建.glb` 同步更新）
- **Phase 5 前置（OSM 路网提取 — `珠科校园3D初版\` & `game\assets\`）**：
  - `D:\珠海科技学院\人工智能导论\珠科校园3D初版\extract_road_graph.py`（新建：提取 `Comp 0` 连通主路网并无碰撞桥接教学楼/图书馆广场入口）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-road-graph.json`（新建：524 节点、598 边、15 地标键，Three.js XZ 米制坐标）
- **Phase 4 & M4 联调修复（Three.js r186 渲染与交互 — `珠小科迎新问答\game\`）**：
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\vendor\`（新建：本地化 Three.js `0.186.0` 核心、JSM 加载器/`Sky.js` 及 `draco/gltf/` wasm 解码器，共 16 个文件）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\env\qwantani_morning_puresky_1k.hdr`、`qwantani_sunset_puresky_1k.hdr`（新建：本地 CC0 1K HDRI 环境贴图）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\index.html`（修改：ImportMap、加载百分比进度条、3 时段切换栏、`C` 键视角切换、画质切换、移动端降档提示与导航状态栏）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.css`（修改：加载进度条、昼夜切换、导航状态、移动端 `#quality-toast` 位置调整为 `bottom: 170px` 消除与 `#touch-move` `↑` 按钮重叠）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.js`（修改：`DRACOLoader`+wasm、字节级加载进度、`PCFShadowMap` 纹素对齐动态软阴影、本地 HDRI、`6` 处湖泊动态法线+天空反射着色器、物理 `Sky`+3 时段+`300` 盏程序化路灯与窗灯夜亮、`C` 键第一人称 `1.65 m`、高画质/流畅切换、A* 步行寻路与流动荧光引导线；M4 将 `camera.near` 提升至 `0.20` 并将 `assetProgress.campus.total` 初始回退值更新为 `119153520`）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots\`（新建：5 张 Chrome 实机验收截图）

### 2. 可回滚备份清单
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus_v1_backup.py`（27,353 B）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\verify_and_export_v1_backup.py`（5,872 B）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-exterior-v1-backup.glb`（23,795,140 B，SHA256 `44d41dbb...`）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\_backup_v1\`（含初版 `index.html` 4,006 B、`game.js` 20,189 B、`game.css` 5,903 B）

### 3. 前后指标对比（实测数据）

| 指标项 | 接手前基线（v1） | 第一批次完成后（v2） | 备注 / 验证方式 |
|---|---|---|---|
| `campus-exterior.glb` 体积 | `23,795,140` B（`23.80 MB`） | `119,153,520` B（`119.15 MB` / `113.63 MiB`） | 未启用 Draco（`verify_and_export.py` 已保留兼容），`1.296 MB` JSON + `117.858 MB` BIN |
| 独立三角面数（Unique Tris） | `432,910` | `1,484,204` | `+1,051,294`（`3.43×`，含 92 栋建筑立体窗洞/腰线/挑檐/阳台） |
| 含实例化总三角面（Instanced Tris） | `432,910` | `1,558,776` | `+1,125,866`（`3.60×`） |
| GLB 节点 / 网格数（Nodes / Meshes） | `892` / `892` | `723` / `723` | 165 块旧植被合批节点收敛为 3 组 `EXT_mesh_gpu_instancing` 原型 |
| 材质 / 纹理 / 贴图图像数 | `52`（纯色无贴图） / `0` / `0` | `51`（PBR）/ `134` / `48` | 本地 CC0 PBR 贴图库，`no_uv_meshes: 0`（1,850 对象全具规范 UV） |
| 校园植被体系 | `1,040` 棵 8 边形棒棒糖树（`105,036` 面） | `1,130` 棵 GPU 实例化树（49 大王椰 + 992 榕树 + 89 球形灌木，`206` 独立面 / `74,778` 实例面） | Alpha 透明叶卡（`alphaTest: 0.5`），Three.js r186 原生透空叶影正常投射 |
| 浏览器全量加载耗时（本地 HTTP） | 未统计（旧版无进度页） | **`2.93 s`**（`1920x1080` Desktop，至 `loaded === true`） | 含 `119.15 MB` 校园、`1.52 MB` 珠小科、2 张 HDRI PMREM、6 湖岸线 SDF 与 300 路灯；`DRACOLoader` WASM 独立解码实测通过（`92.4 ms`） |
| Chrome 实测帧率（ANGLE D3D11） | 未测 | **`60.0 FPS`**（高画质，vsync `p95 = 16.7 ms`）/ **`60.0 FPS`**（流畅，vsync `p95 = 16.8 ms`）；无垂直同步 GPU 渲染耗时 `3.33 ms/帧`（高画质）/ `3.66 ms/帧`（流畅） | `gl.info.memory`: `943` geometries, `58` textures；`gl.info.render`: `1,044` calls, `1,219,994` tris；桌面与 `390x844` 移动端均 `0` error / `0` warning / `0` 外链请求 |

### 4. Blender 验收渲染图与 Chrome 实机截图路径
- **Blender 4.5.16 LTS 渲染验收图（4 张，均已目视核验）**：
  1. 全校鸟瞰：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\全校外景精建鸟瞰.png`（1760×1040）
  2. 东门大道平视：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\东门外景.png`（1440×960）
  3. 图书馆与临湖教学楼：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\图书馆和临湖教学楼.png`（1440×960）
  4. 宿舍区近景：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\宿舍区近景.png`（1440×960）
- **Chrome 实机端到端验收截图（5 张，均已目视核验，`Console 0 Error / 0 Warning`）**：
  1. 东门大道晴朗上午：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots\01_east_gate_morning.png`（1920×1080）
  2. 天鹅湖畔黄金日落远眺博文楼与图书馆：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots\02_library_lakeside_sunset.png`（1920×1080）
  3. 东门大道校园夜景（自动点亮路灯、点光源照明与建筑窗灯）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots\03_campus_night_lamps.png`（1920×1080）
  4. 第一人称 `1.65 m` 视角 + A* 步行导航荧光引导线：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots\04_first_person_astar_guide.png`（1920×1080）
  5. 移动端 `390×844` 流畅模式自动降档提示与触控布局：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots\05_mobile_smooth_hint.png`（390×844）

### 5. 待用户补充事项与验收停靠声明
- **待用户补充（Phase 0 遗留项）**：
  1. `D:\珠海科技学院\人工智能导论\珠科校园外景精建\实拍补拍\`（当前缺失，待用户补拍 3–5 处死角实景照片后用于 Phase 2 细节精修）。
  2. `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\raw_zhuxiaoke.glb`（当前缺失，待外部 AI 3D 角色生成文件就位后用于 Phase 3 清理、PBR 与绑定）。
- **其他非阻塞细节备忘**：东门大道局部柏油车道边缘存在 2–3 丛低矮灌木、个别宿舍转角楼梯塔贴近与约 410 m 处教学楼腰线/壁柱轻微共面（均属 Phase 1 `refine_campus.py` 几何细节范畴，可在 Phase 2 精建阶段一并打磨）。
- **严格停靠声明**：第一批次开发与联调已完成并汇总上述渲染图与实机截图。**当前严格停靠等待用户视觉验收与确认，在收到用户明确指令前绝不擅自推进 Phase 2 / Phase 3 / Phase 6，亦不伪造任何校方政策、校名或报到地点。**

---

## 第二批次开发与验收记录（2026-12-01）

### 1. 本批次修改与新增文件清单
- **Phase 2（Blender 核心地标 1:1 精建、瘦身与 Draco+WebP 压缩 — `珠科校园外景精建\`）**：
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\prepare_textures.py`（升级：既有 Diffuse `≤1024` / Normal·Rough `≤512–768` 尺寸优化，并新增 Pillow 标识牌贴图生成，产出 83 个活跃贴图共 `7,911.4 KB`）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\textures\signage\`（新建：`east_gate_plaque.png`、`globe_ring_slogan.png`、`east_gate_channel.png`、`clock_face.png`、`campus_wayfinding.png`、`welcome_banner.png`、`welcome_board.png` 及各楼栋/梅兰园铭牌共 19 张）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus.py`（大幅升级：图书馆 `20125294` 重构为 8 层主楼+3–4 层对称退台副翼+白色屋顶廊架+大台阶+3 旗杆+`水体 · 图书馆荷花池` 曲线荷叶岛群；东门镜面不锈钢底座+3D 金字校名+双环标语+人车分流雨棚/门卫亭/道闸/铁艺护栏；明德楼/博文楼红砖钟楼与纯白端墙/至善楼白柱廊/国学院亲水栈道与竹林/五环体育馆 3D 五环/第一饭堂斜柱宽挑檐/梅兰园门头与楼牌；清理宿舍顶突兀红砖柱并模块化减面；2D 路面清障与外移车道灌木；远山 3 轮 3×3 高斯平滑与顶点渐变着色；6 处路口校园路牌；独立集合 `10 · 迎新报到场景` 迎新棚与展板；`SignBatch` 铭牌分离 `14 cm` 消除 Draco 量化 Z-fighting）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\verify_and_export.py`（升级：启用 Blender 原生 **Draco 16-bit 几何压缩 + WebP 76 质量贴图压缩**，强校验 `≤ 25 MB`、7 处水体与 `10 · 迎新报到场景`；输出 6 张 Phase 2 近景图与 2048×2048 正交俯视小地图 `campus-minimap.webp`）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\珠海科技学院全校园外景精建.blend`、`珠海科技学院全校园外景精建.glb`、`模型核验.json`（更新）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\`（新建：6 张 Phase 2 近景图 + `campus-minimap.png`）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-exterior.glb`、`campus-minimap.webp`（`122,974 B`，2048×2048）、`campus-minimap.json`（同步更新/新建）
- **Three.js 硬伤修复 & Phase 5 完整版（`珠小科迎新问答\game\`）**：
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\index.html`（升级：右下角实时小地图 `#minimap-widget`、`N` 键 3D 名牌开关 `#toggle-labels` 与 `#labels-layer`、`M` 键全屏交互地图 `#locations-dialog`、左上角学院选择与 5 步迎新进度 `#quest`、`#college-dialog` 15 学院面板、`#card-dialog` 3D 通关纪念卡弹窗）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.css`（升级：小地图、防重叠 3D 悬浮名牌、全屏分栏地图、学院选择器与 3D 纪念卡样式及移动端自适应避让）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.js`（升级：移除晶格 `hash21/vnoise` 改用 8 组无理数角度解析正弦波 + 256×256 无缝微涟漪法线贴图 + 远景镜面衰减 + 128×128 岸线 SDF；`roadMeshes` 路面/路口 `7.5 m`/地球仪 `20 m` 净空校验并升级 300 盏为 5 头玉兰花景观灯；16 处带分类/实用卡片的校园地标；实时小地图、`M` 键缩放平移全屏地图、2D AABB 防重叠 3D 名牌；`knowledge.js` 15 学院 5 步引导流程与 `preserveDrawingBuffer` 1200×760 高清 PNG 纪念卡导出；同步 `assetProgress.campus.total = 6553752`）
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\`（新建：5 张 Chrome 实机验收截图 + `06_souvenir_card_check.png` 纪念卡验证图）

### 2. 新增可回滚备份清单（`v1` 备份继续保留）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus_v2_backup.py`（75,521 B）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\verify_and_export_v2_backup.py`（7,148 B）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\_backup_v2\`（含第一批次 `index.html` 5,420 B、`game.js` 70,882 B、`game.css` 8,970 B）

### 3. 三阶段指标对比（接手前基线 v1 vs 第一批次 v2 vs 第二批次 v3）

| 指标项 | 接手前基线（v1） | 第一批次（v2） | 第二批次完成后（v3） |
|---|---|---|---|
| `campus-exterior.glb` 体积 | `23.80 MB` | `119.15 MB` | **`6.25 MB`**（`6,553,752` B，**Draco 16-bit + WebP**，较 v2 压缩 **94.8%**，远低于 25 MB 红线） |
| 独立三角面数（Unique Tris） | `432,910` | `1,484,204` | **`301,444`**（宿舍/通用建筑模块化瘦身，预算集中至 8 大核心地标） |
| 含实例化总三角面（Instanced Tris） | `432,910` | `1,558,776` | **`375,736`**（1,110 棵 GPU 实例化透明叶卡华南植物，车道 0 穿模灌木） |
| 建筑体量与 UV 校验 | 92 栋（`no_uv: 719`） | 92 栋（`no_uv: 0`） | **92 栋闭合流形**（含重构后图书馆 `20125294` `bad=0, vol=166461.4 m³`），`no_uv_meshes: 0`，`blender_glb_reimport: passed` |
| 水体与湖面表现 | 无着色器 | 6 处（晶格噪点存在日落马赛克） | **7 处**（含新增 `水体 · 图书馆荷花池`），8 组解析波+无缝微涟漪法线贴图，**0 马赛克** |
| 路灯与道路安全 | 无 | 300 盏单球杆（存在路口/地球仪前穿帮） | **300 盏多头玉兰花景观灯**，`roadLampCollisions: 0`（路口 7.5 m / 地球仪 20 m / 路面严格净空） |
| 浏览器全量加载耗时（本地 HTTP） | 未统计 | `2.93 s` | **`3.66 s`**（首轮含完整场景+小地图初始化），`0` 外部请求 |
| Chrome 实测帧率（1920×1080 ANGLE D3D11） | 未测 | `60.0 FPS`（vsync） | **`90.4–93.8 FPS`**（高画质）/ **`113.0 FPS`**（流畅模式），**Console 0 Error / 0 Warning** |

### 4. 第二批次 Blender 近景渲染图与 Chrome 实机截图路径（均已逐张目视核验）
- **Blender 4.5.16 LTS Phase 2 近景验收渲染图（6 张 + 鸟瞰 + 正交小地图）**：
  1. 东门入口与地球仪：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\01_东门入口与地球仪.png`（1440×960）
  2. 图书馆与荷花广场全景：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\02_图书馆与荷花广场全景.png`（1440×960）
  3. 明德/博文临湖教学楼：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\03_明德博文临湖教学楼.png`（1440×960）
  4. 国学院与景观阁：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\04_国学院与景观阁.png`（1440×960）
  5. 宿舍区与饭堂：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\05_宿舍区与饭堂.png`（1440×960）
  6. 五环体育馆：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase2\06_五环体育馆.png`（1440×960）
  7. 全校最新鸟瞰：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\全校外景精建鸟瞰.png`（1760×1040）
  8. 正交写实俯视小地图底图：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-minimap.webp`（2048×2048，`122,974 B`）
- **Chrome 实机端到端验收截图（5 张 + 纪念卡核验图，均 `Console 0 Error`）**：
  1. 无马赛克天鹅湖临湖日落：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\01_lakeside_sunset_fixed.png`（1920×1080）
  2. 无遮挡东门入口与多头玉兰花景观灯：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\02_east_gate_clean_magnolia.png`（1920×1080）
  3. 图书馆荷花广场 + 实时小地图 + 防重叠 3D 名牌：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\03_minimap_and_3d_labels.png`（1920×1080）
  4. `M` 键全屏交互地图（分类筛选 + 搜索 + 实用卡片）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\04_fullscreen_map_categories.png`（1920×1080）
  5. 15 学院 5 步报到引导 + A* 荧光引导线：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\05_college_onboarding_nav.png`（1920×1080）
  6. 通关 3D 合影纪念卡实测：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch2\06_souvenir_card_check.png`（1920×1080，`data:image/png` 下载链接生成通过）

### 5. 待用户补充事项与第二批次验收停靠声明
- **待用户补充（Phase 0 遗留项）**：
  1. `D:\珠海科技学院\人工智能导论\珠科校园外景精建\实拍补拍\`（当前缺失，待用户补拍死角照片后可用于微调局部细节）。
  2. `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\raw_zhuxiaoke.glb`（当前缺失，待外部 AI 3D 角色就位后即可推进 Phase 3 减面、绑骨与 4 套循环动画）。
- **严格停靠声明**：第二批次（3 项硬伤修复 + Phase 2 核心地标 1:1 精建与 6.25 MB 压缩 + Phase 5 完整导览系统）已全部完成并逐张核验通过。**当前严格停靠等待用户视觉验收与确认，在收到用户明确指令前绝不擅自进入 Phase 3 / Phase 6 / Phase 7，亦不伪造任何校方政策、校名或错误报到地点。**

---

## 全校空地填充、地面铺装与绿化加密专项优化记录（2026-12-01）

### 1. 本专项修改与新增文件清单（分支：`feat/phase2-landmarks-and-nav`）
- **约束遵守**：图书馆（`osm_id == 20125294`）正门前方广场与荷花池区域保持原样未修改。
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus.py`（升级：新增全局 2D 净空索引 `CampusClearance`；全校建筑 2.8m 散水步道、正门花坛入口小广场与自动连路石板支路；6 处地面停车场配白线/轮挡与 73 辆 GPU 实例化简约汽车 `Proto_Car`；7 处电动车/自行车停放棚配 71 辆 GPU 实例化电动车 `Proto_EBike`；梅兰园宿舍区硬化晒衣/活动小院、快递自助柜、值班亭与石凳，并清除兰园上方遮挡物；新增 `Proto_FlowerShrub` / `Proto_Hedge` 沿主道/花坛/湖岸密植，全校空地自然簇群补种至 **2,720 棵** GPU 实例化植被；6 处湖泊连续石砌驳岸、4 处亲水平台、2 座跨水景观小桥与 19 张长椅；运动场通透围网与 64 根高杆灯柱；校区边界围墙；宣传栏/候车亭/垃圾分类亭；草坪多频顶点色 `Col` 与 16 处绿地微岛）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\verify_and_export.py`（升级：补充输出 4 张环境专项渲染图至 `renders_phase3_env\`，同步导出压缩 GLB 与 2048×2048 `campus-minimap.webp`）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\珠海科技学院全校园外景精建.blend`、`珠海科技学院全校园外景精建.glb`、`模型核验.json`（更新）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-exterior.glb`、`campus-minimap.webp`、`campus-minimap.json`（同步更新）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.js`（更新 `assetProgress.campus.total = 7311904`）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase3_env\`（新建：3 张专项近景图 + 更新鸟瞰图）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch3\`（新建：3 张 Chrome 实机截图）

### 2. 新增 `v3` 可回滚备份清单
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus_v3_backup.py`（114,110 B）
- `D:\珠海科技学院\人工智能导论\珠科校园外景精建\verify_and_export_v3_backup.py`（10,404 B）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-exterior-v3-backup.glb`（6,553,752 B）

### 3. 专项优化前后实测指标对比

| 指标项 | 第二批次（v3） | 空地填充与绿化加密后（v4） |
|---|---|---|
| `campus-exterior.glb` 体积 | `6.25 MB`（`6,553,752` B） | **`6.97 MB`**（`7,311,904` B，**Draco 16-bit + WebP**，远低于 25 MB 红线与 12 MB 目标） |
| 独立 / 含实例三角面数 | `301,444` / `375,736` | **`393,327`** / **`565,807`** |
| GPU 实例化组数 / 植被总实例 | `3` 组 / `1,110` 棵 | **`9` 组**（含车/电动车/长椅/球场灯） / **`2,720` 棵**（`0` 车道/水体穿模） |
| 建筑体量与 UV 校验 | 92 栋闭合流形，`no_uv: 0` | **92 栋闭合流形，`no_uv_meshes: 0`，`blender_glb_reimport: passed`** |
| Chrome 实测性能（1920×1080） | `90.4–93.8 FPS` | **`4.83 s` 加载，高画质 `125.7 FPS` / 流畅 `143.7 FPS`，Console `0 Error / 0 Warning / 0` 外链** |
| 路灯路面碰撞 | `roadLampCollisions: 0` | **`roadLampCollisions: 0`**（300 盏玉兰花灯） |

### 4. 本专项验收图像路径（均已逐张目视核验）
- **Blender 4.5.16 LTS 验收渲染图（4 张） + 更新后小地图**：
  1. 全校最新鸟瞰：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\全校外景精建鸟瞰.png`（1760×1040）
  2. 东门左右两侧与大道平视：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase3_env\01_东门两侧与大道平视.png`（1440×960）
  3. 宿舍生活区：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase3_env\02_宿舍生活区.png`（1440×960）
  4. 教学楼周边：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_phase3_env\03_教学楼周边.png`（1440×960）
  5. 更新后正交小地图底图：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\campus-minimap.webp`（2048×2048）
- **Chrome 实机视角截图（3 张，Console 0 Error）**：
  1. 东门大道两侧林荫加密与花灌木带：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch3\01_east_gate_woodland.png`（1920×1080）
  2. 兰园宿舍区散水步道与路网周边：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch3\02_dorm_courtyard_living.png`（1920×1080）
  3. 天鹅湖石砌驳岸、亲水平台与教学区环境：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch3\03_academic_lakeside_env.png`（1920×1080）

### 5. 停靠等待验收声明
- 本专项已全部完成并通过 Blender 与 Chrome 双端核验。**当前严格停靠等待用户对比验收，在收到用户明确指令前不进入下一阶段（Phase 3 / Phase 6 / Phase 7）。**

---

## Phase 6：珠小科 RAG 大模型问答与 3D 联动开发记录（2026-12-01）

### 1. 本阶段修改与新增文件清单（分支：`feat/phase6-rag-assistant`）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\knowledge.js`（升级：为报到、材料、宿舍、军训、食堂、交通条目补全 `relatedLocationId`，并新增覆盖全部 16 处 3D 校园地标的 `locations` 结构化条目及官方出处，未核实处明确标注“以学校官方及学院通知为准”）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\assistant.js`（升级：保留全部原版问答口径，新增 `retrieveContext` 轻量 RAG 检索、`getSuggestionsForLocation` 位置感知推荐问题、16 地标匹配与 `actions: [{ type: "navigate"|"teleport", targetId, label }]` 本地生成）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\functions\api\chat.js`（新建：Cloudflare Pages Function 后端代理，读取 `LLM_API_BASE`、`LLM_API_KEY`、`LLM_MODEL` 调用 OpenAI 兼容接口，注入当前位置/学院/4–6 条 RAG 检索片段，强制返回 `{ reply, citations, actions }` 结构化 JSON 并校验过滤非法地标，内置 300 字长度限制、12 秒超时控制与 per-IP 频率保护，无 Key 时返回 HTTP 200 兜底信号确保浏览器 Console 零报错）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\dev-server.mjs`（新建：零依赖本地 Node 调试服务器，同时托管静态页面与 `/api/chat` 路由）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\index.html`、`game.css`、`game.js`（升级：新增角落模式标识 `#ai-mode-badge`、`AI 大模型在线` / `本地知识库模式`、位置感知快捷提问 `#knowledge-examples`、问答气泡内「地面导航去…」「一键传送到…」动作按钮点击触发 3D A* 导航/传送，以及无 Key/断网/超时无感自动回退本地 `ZhuxiaokeAssistant.respond()`）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\test_phase6_rag.mjs`（新建：16 项自动化回归与 Mock LLM/兜底测试）
- `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch4\`（新建：2 张 Chrome 实机联动验收截图）

### 2. 自动化测试与 Chrome 实机核验结果
- **自动化测试（`node test_phase6_rag.mjs`）**：**16 / 16 全部通过**（覆盖原版核心新生问答全部用例、16 处 3D 地标动作生成、`retrieveContext` RAG 检索、Mock OpenAI `/api/chat` 结构化 JSON 与虚假地标过滤/Key 零泄漏、上游异常兜底、超 300 字拦截与无 Key 兜底）。
- **Chrome 实机端到端验收（1920×1080 ANGLE D3D11）**：
  - Mock 大模型在线模式：`AI 大模型在线` 正常显示，气泡内渲染「地面导航去图书馆」「一键传送到图书馆」按钮，点击导航按钮后弹窗自动关闭并在 3D 校园成功启动 A* 荧光引导线（`navActive: true`, `navTarget: "图书馆"`）；
  - 无 API Key 本地兜底模式：无任何报错弹窗，自动回退为 `本地知识库模式` 并正常生成地标导航/传送按钮，**Console 0 Error / 0 外链**。

### 3. Phase 6 Chrome 实机截图路径（均已目视核验）
1. 游戏内大模型 RAG 问答气泡与联动动作按钮：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch4\01_rag_bubble_actions.png`（1920×1080）
2. 点击气泡「地面导航去图书馆」后触发 3D A* 荧光引导线：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_batch4\02_rag_triggered_astar_nav.png`（1920×1080）

### 4. 停靠等待验收声明
- Phase 6 已在分支 `feat/phase6-rag-assistant` 完成全部开发、测试与实机截图核验。**当前停靠等待用户验收并确认合并/推送分支，未擅自推进 Phase 3 或 Phase 7。**

---

## Step A：Three.js 电影级户外光影与后处理管线精修（2026-12-01）

### 1. 本阶段修改与新增文件清单（分支：`feat/realism-overhaul-v2`，未修改 `refine_campus.py` 与 `.glb`）
- **回滚备份**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\_backup_stepA\`（`game.js`、`index.html`）
- **本地化 Three.js `0.186.0` 后处理与着色器依赖（14 个文件，0 外链）**：
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\vendor\jsm\postprocessing\`：`EffectComposer.js`、`RenderPass.js`、`GTAOPass.js`、`UnrealBloomPass.js`、`OutputPass.js`、`Pass.js`、`MaskPass.js`、`ShaderPass.js`
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\vendor\jsm\shaders\`：`CopyShader.js`、`GTAOShader.js`、`LuminosityHighPassShader.js`、`OutputShader.js`、`PoissonDenoiseShader.js`
  - `D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\vendor\jsm\math\SimplexNoise.js`
- **渲染管线与光影升级**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.js`
  - 接入 `EffectComposer`（`RenderPass` → `GTAOPass` → `UnrealBloomPass` → `OutputPass`），仅在 `OutputPass` 执行一次 ACESFilmic ToneMapping；
  - 高画质档开启 `GTAOPass` 接触阴影（复用主通道 `DepthTexture` 避免二次渲染全校网格，搭配泊松降噪与柔和接触暗部参数 `radius: 1.75`、`blendIntensity: 0.68`，消除建筑漂浮感且无树叶脏黑噪点）；
  - 开启克制 `UnrealBloomPass`（并对 `Sky` 穹顶加线性 HDR 软限幅，彻底杜绝白天泛白溢散；上午 `threshold: 1.65 / strength: 0.20`、日落 `1.10 / 0.24`、夜景 `0.92 / 0.26`，夜景路灯与窗灯柔和泛光）；
  - 流畅模式自动旁路 `EffectComposer`（`postProcessingEnabled: false`），并采用按需阴影刷新与小地图节流绘制；
  - 遍历 `campus-exterior.glb` 建筑玻璃与金属材质强化 HDRI 天空反射与低粗糙度质感（`roughness <= 0.08`、`metalness >= 0.34`、`envMapIntensity = 1.9`）；
  - 调优「晴朗上午」摄影级色温/曝光并将远景雾切换为蓝灰指数大气雾 `THREE.FogExp2`。

### 2. Chrome 1920×1080 实机压测与验收指标
- **测试环境**：Chrome ANGLE D3D11（`Intel(R) Arc(TM) 130T GPU`，`1920×1080`，`devicePixelRatio: 1`）
- **高画质模式（GTAO + Bloom + PCF 2048 阴影 + FogExp2）**：**`65.9 FPS`**（达标 ≥ 60 FPS）
- **流畅模式（自动旁路后处理）**：**`86.3 FPS`**（`postProcessingEnabled: false`、`gtaoEnabled: false`、`bloomEnabled: false`）
- **运行健康度**：`Console 0 Error` / `0 Warning` / `0 Page Error` / `0 外部网络请求`、`node --check game.js` 通过。

### 3. Step A 三机位对比截图路径（1920×1080，均已目视核验）
1. 东门大道（接触阴影、蓝灰大气透视、零泛白）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepA\01_east_gate_avenue.png`
2. 图书馆与临湖广场（玻璃幕墙天空反射与柱脚/墙根接触暗部）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepA\02_library_lakeside.png`
3. 梅园宿舍林荫道（建筑散水底座接触暗部、洁净树叶无脏黑噪点）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepA\03_dorm_shaded_avenue.png`

### 4. 停靠等待验收声明
- Step A 已在分支 `feat/realism-overhaul-v2` 全部完成并通过 1920×1080 实机压测与三机位目视核验，未改动 `refine_campus.py` 与任何 `.glb` 模型。**当前严格停靠等待用户视觉验收，确认通过后再进入 Step B。**

---

## Step B：地面去“假绿”、远山纹理化与立体树木升级（2026-12-01）

### 1. 本阶段修改与新增文件清单（分支：`feat/realism-overhaul-v2`，未修改图书馆正前方冻结区域，未涉及 Phase 3 角色替换）
- **回滚备份**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\_backup_stepB\`（`refine_campus.py`、`verify_and_export.py`）
- **新增自然地貌与树池 PBR 贴图**：
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\textures\grass\campus_lawn_natural_diff.jpg`（1024×1024 无缝低饱和亚热带草坪贴图，融合真实草叶、微黄草茎与泥土基底斑块）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\textures\terrain\mountain_forest_rock_diff.jpg`、`mountain_forest_rock_nor_gl.jpg`（1024×1024 多尺度华南林冠+花岗岩裸岩漫反射与法线贴图）
  - `D:\珠海科技学院\人工智能导论\珠科校园外景精建\textures\terrain\treepit_soil_diff.jpg`（512×512 行道树池湿润泥土+碎石贴图）
- **核心建模与材质升级**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus.py`
  - **草坪去荧光绿**：将 `华南草坪`、`花坛草`、`草坪底` 与基础 `grass` 材质切换为 `campus_lawn_natural_diff.jpg`（粗糙度 `0.94–0.95`、低镜面反射），升级 `apply_lawn_vertex_colors()` 多尺度宏观明暗+冷暖地被斑块；
  - **远山 DEM 纹理化**：`平滑地形` 绑定 `mountain_forest_rock_diff.jpg` + `mountain_forest_rock_nor_gl.jpg`（法线强度 `0.72`，78m 山体尺度平铺），并为每个 DEM 顶点引入坡度裸岩混合与海拔森林渐变；
  - **立体树木与行道树池（GPU Instancing 控体积）**：
    - `Proto_Banyan`（榕树）：弯曲板根主干 + 4 根 3D 管状一级弯枝 + 4 根二级分叉 + 14 组多角度弯折兜形立体叶簇；
    - `Proto_RoyalPalm`（大王椰）：自然微弯环纹树干 + 3 层 13 羽 V 形折面 3D 拱形羽叶；
    - 新增实例化 `Proto_TreePit`（花岗岩路缘框 + 凹陷泥土碎石床），在非草地硬质路侧行道树底部自动生成 **420 处行道树池**（严格避开图书馆正前方冻结区域）。

### 2. 导出体积、面数与 Chrome 1920×1080 实机压测数据
- **GLB 导出与核验（`模型核验.json`）**：
  - `campus-exterior.glb` 体积：**`7.07 MB`**（远低于 20 MB 红线与 12 MB 目标，仅比 Step A 前增加 `0.10 MB`）；
  - GPU Instancing 组数：**`10`**，植被实例数：**`2,720`**，行道树池实例：**`420`**，实例化总面数：**`775,483` 三角面**，`bad_building_solids: []`、`no_uv_meshes: 0`、`blender_glb_reimport: "passed"`。
- **Chrome 1920×1080 实机压测（叠加 Step A GTAO + Bloom + PCF 2048 阴影 + FogExp2）**：
  - **高画质模式**：**`70.7 FPS`**（达标 ≥ 60 FPS）
  - **流畅模式**：**`92.1 FPS`**
  - **运行健康度**：`Console 0 Error` / `0 Warning` / `0 Page Error` / `0 外部网络请求`。

### 3. Step B 验收图像路径（均已逐张目视核验）
- **Blender 4.5.16 LTS 近景验收图（2 张，1440×960）**：
  1. 立体树林近景（弯曲分叉榕树 + 多层 V 折大王椰 + 行道树池 + 远山森林纹理）：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_stepB\01_volumetric_trees_closeup.png`
  2. 远山与草地过渡（低饱和亚热带草坪宏观明暗 + 金湾林地远山）：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_stepB\02_mountain_grass_transition.png`
- **Chrome 1920×1080 实机对比截图（3 张，Console 0 Error）**：
  1. 东门林荫大道与远山：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepB\01_east_gate_trees.png`
  2. 图书馆与远山草地过渡：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepB\02_library_mountain.png`
  3. 梅园宿舍区草地与行道树林：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepB\03_dorm_grass_treepits.png`

### 4. 停靠等待验收声明
- Step B 已在分支 `feat/realism-overhaul-v2` 全部完成并通过 Blender 与 Chrome 1920×1080 双端核验，未改动图书馆正前方冻结区域，未做 Phase 3 角色替换。**当前严格停靠等待用户视觉验收，确认通过后再进入 Step C（建筑微结构去积木感）。**

---

## Step C：建筑“去积木感”微结构与外墙真实化（2026-12-02）

### 1. 本阶段修改与新增文件清单（分支：`feat/realism-overhaul-v2`，未修改图书馆正前方冻结区域，未做 Phase 3 角色替换）
- **回滚备份**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\_backup_stepC\refine_campus.py`
- **核心建筑微结构与外墙真实化升级**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus.py`
  - **铝合金窗框、中挺与外凸窗台挑板**：为宿舍楼端墙窗补齐暗色铝合金外框、竖向中挺、横向亮子、外凸花岗岩窗台挑板与顶部滴水挑檐；为教学楼与宿舍长立面补齐通高连续铝合金竖向中挺、水平亮子横框、楼层外凸遮阳板与石材窗台线，彻底告别“墙上抠黑洞”；玻璃保持低粗糙度强天空反射（`roughness = 0.08–0.10`）；
  - **大学建筑微结构批量注入（GPU Instancing 控体积）**：
    - 宿舍楼：双层不锈钢水平阳台栏杆、**520 处实例化空调外机金属百叶格栅**（`Proto_AC_Louver`）、单元门头**钢拉杆玻璃金属雨棚**、女儿墙花岗岩压顶线条；
    - 教学楼与核心地标：入口柱廊**阶梯式花岗岩柱基与外扩柱头**、楼层外凸遮阳板、外墙转角**竖向金属雨水落水管**、屋顶楼梯/设备机房箱体，以及 **131 台屋顶空调机组（`Proto_HVAC_Unit`）+ 7 座圆柱屋顶冷却塔（`Proto_CoolingTower`）**；
  - **外墙去重复贴图感**：适度降低红砖与白墙的高饱和 CG 感，并为 258 个建筑主体与立面网格烘焙宏观风化顶点色（墙根 0–1.45m 轻微水渍暗部 + 水平/层间微妙冷暖色调差）。

### 2. 导出体积、面数与 Chrome 1920×1080 实机压测数据
- **GLB 导出与核验（`模型核验.json`）**：
  - `campus-exterior.glb` 体积：**`11.84 MB`**（远低于 20 MB 红线且优于 12–15 MB 目标）；
  - GPU Instancing 组数：**`13`**（植被 `2,720` + 行道树池 `420` + 空调外机格栅 `520` + 屋顶空调机组 `131` + 屋顶冷却塔 `7` + 车辆/设施），独立三角面 `720,183`、实例化总面数 `1,162,115`，`bad_building_solids: []`、`no_uv_meshes: 0`、`blender_glb_reimport: "passed"`。
- **Chrome 1920×1080 实机压测（叠加 Step A GTAO + Bloom + PCF 2048 阴影 + FogExp2）**：
  - **高画质模式（着色器预热后稳态）**：**`69.3 FPS`**（达标 ≥ 60 FPS）
  - **流畅模式**：**`70.8–77.0 FPS`**
  - **运行健康度**：`Console 0 Error` / `0 Warning` / `0 Page Error` / `0 外部网络请求`。

### 3. Step C 验收图像路径（均已逐张目视核验）
- **Blender 4.5.16 LTS 建筑微结构特写图（3 张，1440×960）**：
  1. 宿舍铝合金窗框、石材窗台、滴水檐与落水管特写：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_stepC\01_dorm_balcony_ac_frames.png`
  2. 教学楼入口柱廊柱基柱头、外凸遮阳板与铝合金中挺窗框：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_stepC\02_academic_colonnade_sunshades.png`
  3. 屋顶设备机房、女儿墙压顶与风化立面质感：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\renders_stepC\03_rooftop_hvac_facade.png`
- **Chrome 1920×1080 近景实机截图（3 张，Console 0 Error）**：
  1. 梅园宿舍区近景（铝合金窗框中挺、石材窗台挑板、风化白墙）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepC\01_dorm_microdetail.png`
  2. 博文楼近景（柱廊柱基柱头、外凸遮阳板、多格铝合金窗与红砖质感）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepC\02_academic_microdetail.png`
  3. 至善楼立面近景（柱廊细部、多层铝合金窗框与自然草坪）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_stepC\03_campus_facade_overview.png`

### 4. 停靠等待验收声明
- Step C 已在分支 `feat/realism-overhaul-v2` 全部完成并通过 Blender 与 Chrome 1920×1080 双端核验（Step A + Step B + Step C 全套画质升级已闭环）。

---

## Phase 3：新版高精度白海豚“珠小科”角色精修、绑骨与骨骼动画接入（2026-12-02）

### 1. 本阶段修改与新增文件清单（分支：`feat/phase3-zhuxiaoke-rig`）
- **回滚备份**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\_backup_phase3\`（旧版 `zhuxiaoke.glb`、`game.js`）
- **可复现角色精修流水线脚本**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\build_zhuxiaoke_phase3.py`
- **Blender 源工程文件**：`D:\珠海科技学院\人工智能导论\珠小科3D角色精修.blend`
- **1024×1024 重烘焙 PBR 贴图**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\textures_zhuxiaoke\`（`zhuxiaoke_diff_1k.png`、`zhuxiaoke_rough_1k.png`、`zhuxiaoke_nor_1k.png`）
- **最终导出角色资产**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\assets\zhuxiaoke.glb`（Draco + WebP 压缩）
- **Three.js 骨骼动画与合影升级**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.js`
  - 接入 `THREE.AnimationMixer` 替代旧版硬编码 `Leg_L/Arm_L` 枢轴摆动，实现 `Idle / Walk / Run / Wave` 平滑 `crossFadeTo` 过渡；
  - 在打卡互动（`interact`）与提问（`askQuestion`）时自动触发 `Wave` 招手动画；
  - 优化 `renderSouvenirCard()`：生成通关纪念卡时自动临时切至角色正面 3/4 合影视角（`fov: 44°`），截图后无缝恢复游戏相机。

### 2. 角色规格、减面与 Chrome 1920×1080 实机压测数据
- **几何与材质规范**：
  - 原始 `raw_zhuxiaoke.glb`（`65.7 MB` / `1,988,712` 三角面 / 3×4K 贴图）→ 经全网格接缝顶点焊接（`1,158,659 → 947,860` 顶点）+ 保轮廓减面 + 全新连续 UV Cycles 高模烘焙（Diffuse / Roughness / Normal）→ **`20,692` 三角面**（身体 `19,916` + 立体 `ZCST` 胸标 `776`，达标 `15,000–25,000` 面）；
  - 蓝马甲右胸口原模糊字母区域已平滑并用采样的马甲纯蓝纹理修补干净，正面贴合立体白色 **`ZCST`** 胸标并 100% 绑定 `Chest` 骨随动（零穿模、正面特写清晰可读）；
  - 规范姿态：面向 `+Y`、脚底归零 `Z = 0.0`、身高 **`1.52 m`**（达标 `1.48–1.55 m`）；柔和磨砂潮玩 PBR（Roughness `0.24–0.65`，眼瞳与金星保留适度高光）；
  - 最终 `zhuxiaoke.glb` 体积：**`0.74 MB`**（`772,236` 字节，压缩比 89×，远低于 `≤ 3 MB` 目标），内含 `1` 套人形+海豚尾骨架（15 根骨骼，分区平滑权重防马甲/书包/尾鳍撕裂）与 **`Idle / Walk / Run / Wave` 4 条循环 NLA 轨道**。
- **Chrome 1920×1080 实机压测（高画质 GTAO + Bloom + PCF 2048 + FogExp2）**：
  - **高画质帧率**：**`84.3 FPS`**（达标 ≥ 60 FPS）
  - **动画状态机实测**：`heroAnimNames: ["Idle", "Run", "Walk", "Wave"]`，站立 `Idle` → 行走 `Walk` → 奔跑 `Run` → 打卡/提问 `Wave` 全部实时切换通过；
  - **运行健康度**：`Console 0 Error` / `0 Warning` / `0 Page Error` / `0 外部网络请求`。

### 3. Phase 3 验收图像路径（均已逐张目视核验）
- **Blender 4.5.16 LTS 三视图 + `ZCST` 胸标特写（4 张，1024×1024）**：
  1. 正视图：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\renders_phase3\01_front_view.png`
  2. 侧视图：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\renders_phase3\02_side_view.png`
  3. 背视图：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\renders_phase3\03_back_view.png`
  4. 右胸口 `ZCST` 胸标特写：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\renders_phase3\04_zcst_chest_closeup.png`
- **Chrome 1920×1080 实机截图（3 张，Console 0 Error）**：
  1. 东门大道第三人称视角：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_phase3\01_third_person_east_gate.png`
  2. 打卡触发招手正面视角：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_phase3\02_front_wave_closeup.png`
  3. 3/4 正面合影通关纪念卡：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_phase3\03_souvenir_card_portrait.png`

### 4. 停靠等待验收声明
- Phase 3 已在分支 `feat/phase3-zhuxiaoke-rig` 全部完成并通过 Blender 与 Chrome 1920×1080 双端核验，已与 Step C 合并至 `main`。

---

## 实地照片 1:1 真实珠科对齐精修（2026-12-02）

### 1. 本阶段修改与新增文件清单（分支：`feat/field-photos-1to1-align`，对照 `实地图片/` 全部 24 张实拍照片）
- **回滚备份**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\_backup_field_align\`（`refine_campus.py`、`prepare_textures.py`、`game.js`）
- **1:1 实拍标识与路牌贴图生成**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\prepare_textures.py`
  - 新增教学楼与宿舍立面挂字贴图：`wall_sign_mingde.png`（明德楼 5 行排版）、`wall_sign_bowen.png`（博文楼红砖塔双列排版）、`wall_sign_zhishan.png`（至善楼右翼 5 行排版）、`sign_foreign_lang.png`（酒红 `外国语学院 / SCHOOL OF FOREIGN LANGUAGES`）、`wall_sign_songyuan3.png`（松园 3 栋）；
  - 新增 3 套真实 `#0b4da2` 交通蓝底双语校园路牌贴图：`road_sign_yefeng.png`（西▲ 翠榕路/紫荆路/椰风路）、`road_sign_dangui.png`（北▲ 珠科大路/丹桂路/紫薇路）、`road_sign_cuirong.png`（南▲ 珠科大路/翠榕路），并同步升级 `campus_wayfinding.png`；
  - 新增东门翠绿底校园导览图贴图：`campus_map_green.png`。
- **Blender 1:1 实拍几何与场景对齐**：`D:\珠海科技学院\人工智能导论\珠科校园外景精建\refine_campus.py`
  - **东门、地球仪花坛与珠科大道（图01–08, 16）**：花坛前方替换为 **4 块三角形花岗岩景石阵列**，外围补齐花岗岩球形车挡石柱与实拍质感修剪绿篱环；东门大道入口旁新增 **红色圆徽/齿轮文化雕塑墙**（6 枚双排圆徽 + 左侧竖牌 + 红色梯形底座）与 **红柱绿底校园导览牌**；珠科大道两侧加密为连续厚实修剪绿篱灌木带；
  - **三大教学楼 1:1 挂字、立面与共享单车（图10–15, 17–19）**：
    - 明德楼（`9241371`）：主立面切换为浅米白瓷砖+红砖横带，左上端墙挂载 5 行 `明德楼 / MINGDE BUILDING / (第一教学楼) / THE FIRST / TEACHING BUILDING`，并沿窗位增补空调外机；
    - 博文楼（`633679400`）：精修高耸红砖楼梯塔（左侧通高凹阳台玻璃+水平金属栏杆、右侧 3 列小方窗），塔顶挂载双列 `博文楼 / BOWEN BUILDING | (第二教学楼) / THE SECOND / TEACHING BUILDING`；
    - 至善楼（`1306620026`）：补齐右翼赭红砖楼梯体块并挂载 5 行 `至善楼 / ZHISHAN BUILDING / (第三教学楼)`，底层左入口上方挂载酒红 `外国语学院 / SCHOOL OF FOREIGN LANGUAGES`；
    - 新增 GPU 实例化共享单车原型 `Proto_SharedBike`，在明德楼、博文楼、至善楼与宿舍区路侧成排停放 **160 辆**青白色共享单车；
  - **蓝底双语校园交通路牌龙门架（图09, 20, 24）**：将 6 处路口路牌升级为镀锌钢悬臂式龙门架 + 防反白哑光蓝底双语交通牌（横杆置于牌背零穿模）；
  - **松园 3 栋与图书馆入口微调（图21–23）**：为松园 3 栋补齐淡粉红砖楼梯塔、顶字、玻璃雨棚与白色斜顶单车棚；图书馆入口大台阶材质升级为深灰花岗岩（`水岸石`）并强化中央蓝绿玻璃幕墙框线与 3 根不锈钢旗杆（未扰动远处荷花池冻结区）；
  - **历史遗留修复 1**：将 `水磨石` 与 `trim` 粗糙度统一提升至 `0.78`，消除图书馆/博文楼前广场正午反白刺眼光斑。
- **前端路灯道旗与全屏地图修复**：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\game.js`
  - 为多头玉兰花路灯柱新增双面**红色迎新宣传道旗**实例化网格（仅 +1 DrawCall）；
  - 为全屏地图 `drawFullmap()` 新增自动标签防碰撞布局，彻底消除 `东门`、`东门地球仪` 与 `迎新报到服务区` 标签重叠。

### 2. 导出体积、面数与 Chrome 1920×1080 实机压测数据
- **GLB 导出与核验（`模型核验.json`）**：
  - `campus-exterior.glb` 体积：**`12.1 MB`**（严格满足 ≤ 25 MB 红线，较 Step C 仅增 `0.26 MB`）；
  - GPU Instancing 组数：**`14`**，植被实例数：**`2,720`**，共享单车实例：**`160`**，`bad_building_solids: []`、`no_uv_meshes: 0`、`blender_glb_reimport: "passed"`。
- **Chrome 1920×1080 实机压测（高画质档：GTAO + Bloom + PCF 2048 阴影 + FogExp2）**：
  - **高画质稳态帧率**：**`60.4 FPS`**（`16.54 ms/frame`，达标 ≥ 60 FPS）；
  - **运行健康度**：`Console 0 Error` / `0 Warning` / `0 Page Error` / `0 外部网络请求`、`node --check game.js` 通过。

### 3. 5 张同机位对比截图与全屏地图校验路径（1920×1080，均已逐张目视核验）
1. 东门地球仪三角花岗岩景石 + 红色路灯道旗 + 红色圆徽文化墙与绿底导览牌：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_field_align\01_east_gate_globe_stones_banners.png`
2. 明德楼浅米白左上端墙 5 行挂字 + 共享单车：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_field_align\02_mingde_endwall_signage.png`
3. 博文楼红砖楼梯塔双列挂字 + 小方窗 + 共享单车 + 无反光广场：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_field_align\03_bowen_brick_tower_signage.png`
4. 至善楼右翼挂字 + 酒红外国语学院 + 共享单车：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_field_align\04_zhishan_signage_bikes.png`
5. 真实蓝底双语校园交通路牌悬臂龙门架（珠科大路 / 丹桂路 / 紫薇路）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_field_align\05_blue_bilingual_road_sign.png`
6. 全屏地图标签防重叠校验（东门 / 东门地球仪 / 迎新报到服务区零重叠）：`D:\珠海科技学院\人工智能导论\珠小科迎新问答\game\screenshots_field_align\06_fullmap_label_check.png`

### 4. 停靠等待验收声明
- 24 张实地照片 1:1 对齐精修已在分支 `feat/field-photos-1to1-align` 全部完成，GLB 体积、帧率、零报错及 5 张同机位对比截图均已逐张目视验收通过。**当前严格停靠等待用户最终视觉验收，确认通过后再安排后续合并。**

---

## 观海亭精建、实验楼/教学楼立面补强、湖畔石凳护栏与夜景暖光灯带（2026-12-04）

### 1. 核心改造清单（分支：`main`）
- **`珠科校园外景精建\refine_campus.py`**：
  - **两座“观海亭”（`1306711852`、`1306711853`）**：由 `generic` 升级为 `"pavilion"` 样式，收拢原始 OSM 棱柱体，精建为三阶石质基座 + 8 根石鼓底暖木橙（`"暖木橙"`）立柱 + 周圈石栏杆与向内木长凳 + 双层翘角中式青瓦（`"中式青瓦"`）攒尖顶与金色宝顶；
  - **通用实验/教学楼补强**：将 `1306711839`（实验楼）升级为 `"lecture"`（红砖立面、水平挑檐、底层柱廊），将 `20125196`、`1469350840`、`1469350841` 升级为 `"lightlecture"`（浅色石材立面、水平遮阳挑檐、底层柱廊）；
  - **湖景亲水平台与石凳收口**：为天鹅湖/水滴湖/莲花湖木栈道护栏端部补齐 `"水岸石"` 收口柱墩，并在避让道路与建筑的前提下补充 18 座湖畔花岗岩休闲石凳；
  - **夜景暖光材质（`外景 · 夜景暖光灯带_Emissive_Night`）**：白昼保持低饱和米白/浅暖米灰外观（Blender 零自发光），为图书馆玻璃中庭、国学院景观阁飞檐（`1469345056`）、国学院飞檐（`20125195`/`20125186`）、五环体育馆及一饭/新饭门头增加细长灯带线条。
- **`珠小科迎新问答\game\game.js`**：
  - `TOD_PRESETS` 新增 `accentGlow`（上午 `0`、日落 `0.6`、夜景 `2.2`），自动识别 `emissive_night` 材质并在夜间模式点亮暖光灯带、白天恢复原始无发光外观。

### 2. 导出核验与 `http://127.0.0.1:8788/game/` 实机检查
- `python -m py_compile` 与 `node --check game.js` 通过；
- `模型核验.json`：`no_uv_meshes == 0`、`bad_building_solids == []`、`blender_glb_reimport == "passed"`、`glb_mb == 12.61`（≤ 20 MB 红线），`campus-exterior.glb` 已同步至 `13,217,576` 字节；
- Chrome 访问 `http://127.0.0.1:8788/game/`：`console_errors == []`、`page_errors == []`；目视检查 `screenshots_pavilion_night/`（两座观海亭日间形态、图书馆夜景与日间对照、国学院景观阁夜景飞檐灯带）全部达标。

---

## 全校不压路门禁、独立高精 GLB 按需流式加载管线与游泳馆露天双泳池重构（2026-12-07 ~ 2026-12-09）

### 1. 核心架构升级与改造清单（分支：`main`，最新基线提交 `b01758c`）
- **全校 SSOT 地图/实拍对齐与片区纠偏（`a9fffce`, `29a23d1`）**：
  - 建立全校 95 栋建筑 / 135 张实拍图 / 26 个 POI 的单一事实来源（`全校地图与实拍对齐总表.json`、`全校地图与实拍对齐报告.md`、`全校楼栋编号与朝向标注图.png`）；
  - 修正怀德楼点位至 `1469350840/41`、宿舍 POI、田径场西看台仅中央主席台 `1469350846` 白色张拉膜、东侧北 3+南 5 球场群，以及将 `1306711839` 更名为`吉林大学研究生院（卓越工程师学院）`。
- **全校不压路自动退让与硬校验门禁（`refine_campus.py` & `verify_and_export.py`）**：
  - 修复 `refine_campus.py` 中全局投影变量 `sx` 被后续循环覆写的问题，新增 `clamp_buildings_off_roads()` 对全校楼栋与外构沿最近侵入道路法向迭代退让；
  - `verify_and_export.py` 新增 `[RoadGate]` 导出门禁，强制校验 `03 ·`、`06 ·`、`07 ·`、`08 ·` 距 `campus-osm.json` 道路边缘净距（`0` 处越界压路）。
- **独立高精 GLB 建模管线与 `game.js` 按需流式加载（`heroZones`）**：
  - 放弃全校单文件方块堆叠，改用 `bmesh` 实体凹凸窗框、镂空走廊/中庭、合成 PBR 贴图（BaseColor / Normal / Roughness）与 BVH 射线追踪顶点 AO（`COLOR_0`），并在 `game.js` 中按玩家距离异步拉取、自动隐藏底座低模并切换碰撞盒：
    1. **弘毅楼（第六教学楼）**（`build_hongyi_hero.py` → `game/assets/buildings/hongyi_building.glb`）：`0.759 MB`，`29,208` 顶点 / `24,778` 面 / `10` 材质，距最近道路中心线 `11.03 m`（`0` 越界）；
    2. **珠海科技学院图书馆**（`build_library_hero.py` → `game/assets/buildings/library_building.glb`）：`0.395 MB`，`9,360` 顶点 / `9,676` 面 / `9` 材质，含 1.8m 镂空中央玻璃中庭与迎新红毯台阶，距最近道路边缘 `52.78 m`（`0` 越界）；
    3. **国学院片区（正心楼 + 国际交流中心 + 叶片卡翠竹林）**（`build_guoxue_hero.py` → `game/assets/buildings/guoxue_building.glb`）：`0.44 MB`，`23,942` 顶点 / `14,752` 面，距最近道路边缘 `0.55 m`（`0` 越界）。
- **游泳馆露天双蓝泳池重构（`refine_campus.py` & `campus-exterior.glb`）**：
  - 将风雨足球场南侧 `1469350849` 由封闭棕顶场馆重构为实景露天双蓝泳池 + 北侧配套建筑（同步更新 `campus-minimap.webp`）。

### 2. 最新导出核验数据（`珠科校园外景精建\模型核验.json`）
- `campus-exterior.glb` 体积：**`16.42 MB`**（`17,218,936` 字节，满足 ≤ 25 MB 红线）；
- 网格与实例：`5,083` 网格对象、`19` 组 GPU Instancing、`2,855` 植被实例、`1,260,749` 独立三角面（含实例 `2,363,609`）；
- 完整性：`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`。

---

## 选择性合并 PR #1 全校 Hero 资产与实拍对比取舍（2026-12-13）

### 1. 合入内容（基于 `quark838-debug:main` PR #1）
- **新增 19 个独立 `.glb` 资产**（均通过 `glTF` 二进制头与体积校验）：
  - 教学楼群（3）：`mingde_building.glb`（明德楼）、`bowen_building.glb`（博文楼）、`zhishan_building.glb`（至善楼）；
  - 核心单体与运动场（10）：`minxue_building.glb`（敏学楼）、`yayun_building.glb`（雅韵楼）、`wuhuan_gym.glb`（五环体育馆）、`jiufan_canteen.glb`（知味园/旧饭堂）、`shanxiang_canteen.glb`（膳香园/新饭堂）、`huide_west.glb` & `huide_east.glb`（怀德楼东西翼）、`youyong_guan.glb`（游泳馆露天泳池配套）、`fengyu_pitch.glb`（风雨足球场）、`golf_center.glb`（高尔夫教学中心）；
  - 宿舍群（5，共 39 栋）：`meiyuan_dorms.glb`、`guiyuan_dorms.glb`、`rongyuan_west_dorms.glb`、`rongyuan_east_dorms.glb`、`zhuyuan_dorms.glb`；
  - 街道家具（1）：`street_furniture.glb`（树撑、蓝灯杆、红砖步道、德园广场等）。
- **新增 4 个构建脚本与前端流式挂载**：
  - `build_teach_hero.py`、`build_extra_hero.py`、`build_street_furniture.py`、`fix_bench_orientation.py`；
  - `game.js` `heroZones` 扩充至 `21` 条按需流式加载，并随底盘加载 `street_furniture.glb`。

### 2. 重叠建筑实拍还原度对比取舍
- **图书馆（`library_building.glb`）**：**保留本地版**（`414 KB`，完整保留 1.8m 镂空中央 8 层玻璃中庭、屋顶白色花架、门廊与迎新红毯台阶；PR #1 版丢失中庭与花架且左翼内院上方存在异常 `65.8m` 灰色高薄板）。
- **弘毅楼/六教（`hongyi_building.glb`）**：**采纳 PR #1 版**（在本地版主立面基础上新增屋顶绿化草坪、端部玻璃楼梯塔、双庭院草坪与 2 座白色花架桥，已同步合入 `build_hongyi_hero.py`）。
- **国学院片区（`guoxue_building.glb`）**：**保留本地版**（`feat/guoxue-campus-web` 为独立单页 Demo，不做分支覆盖）。
- **全校底座（`campus-exterior.glb`）**：**采纳 PR #1 版**（`17.49 MB`，修复 32 个 `Proto_Bench` 长椅朝向，各绕自身中心旋转 180°）。

### 3. 验收结果
- `node --check game.js` 与 `python -m py_compile`（6 个 Hero/街道脚本）全部通过；
- 浏览器实机验收（`http://127.0.0.1:8788/game/?v=compare_local_1`，晴朗上午 + 高画质）：`50` 次网络请求、`0` 失败、`0` 控制台报错，已实机核验图书馆、弘毅楼、国学院、明德楼与膳香园正面全景。

---

## 全校路网骨架首轮纠偏与风雨足球场遮盖修复（2026-12-14 ~ 2026-12-15）

### 1. 本轮修改清单
- **全校路网、停车场与球场纠偏（`珠科校园外景精建\refine_campus.py`）**：
  - **新饭堂（膳香园 `1306711848`）门前停车场与支路**：将原浮空于西北草地的 `新饭北侧停车场` 迁至膳香园东南门与吉林大路之间（`新饭门前停车场`），并补齐通往榕园 11–14 栋与榕园 5–10 栋的连通支路；
  - **3 个蓝色篮球全场纠偏**：从原六教（弘毅楼）东南侧草坪整体移回**吉林大路西北侧（新饭/敏学楼一侧）**，与最新高德卫星图及实拍位置对齐；
  - **全校浮空停车场连通与残留线框清理**：为各地面停车场补齐连接最近道路的车道；挪正五环体育馆旁与第一饭堂兰园旁停车场；清理五环体育馆周边残留 `场地边线 ·` 线框；补齐紫荆路—图书馆—风荷湖中轴连接步道。
- **风雨足球场错置大棚移除（`珠小科迎新问答\game\game.js`）**：
  - 从 `heroZones` 中移除 PR #1 合入的 `fengyu-pitch`（`fengyu_pitch.glb` 误将露天球场整场加盖平顶大棚与灰白矮墙），恢复使用 `campus-exterior.glb` 自带的 1:1 露天草坪条纹、蓝色 D 区、球门、红色跑道与西侧看台白色张拉膜顶棚。

### 2. 导出核验与收尾结果（v2 最终交差）
- **细节清理与对齐（`refine_campus.py` & `build_street_furniture.py`）**：
  - `CampusClearance` 新增 `add_sports_box` 登记 3 个蓝色篮球全场（`19.0m × 34.0m`），彻底清除压场树木；
  - `新饭门前停车场` 微调至 `(327.0, 446.5)`（`42.0 × 15.5m`），避开膳香园东南台阶与转弯段，顺畅衔接吉林大路；
  - 扩展清理 `场地中线 ·` 残留线框，并导出 `tree_positions.json` 让 `build_street_furniture.py` 仅在 3.2m 内存在真实树干时生成护树木桩（同步重导 `street_furniture.glb`，`482,640 B`）；
- **完整校验与小地图同步（`verify_and_export.py`）**：
  - `[RoadGate]` 全校不压路硬校验通过（`0 violations`）；
  - `模型核验.json`：`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`、`glb_mb: 16.4`（`17,197,872` 字节），已同步至 `珠小科迎新问答\game\assets\campus-exterior.glb`；
  - `campus-minimap.webp`（`506,498 B`）与 `campus-minimap.json` 已重新导出，正交俯视 `audit_xinfan_v2.png`、`audit_west_v2.png` 已目视确认通过；
  - `node --check game.js` 与 `python -m py_compile`（`refine_campus.py`、`build_street_furniture.py`、`verify_and_export.py`）全部通过。

### 3. 待跟进项（下一阶段：路线 A 实拍立面贴图精建）
1. **待补拍实景视频**：`01_新饭堂与周边道路.mp4`、`02_东门至图书馆中轴.mp4`、`03_体育区与西南角.mp4` 等（存入 `珠科校园外景精建\参考资料\实景视频\`）。
2. **路线 A 样板启动**：优先以**图书馆**或**新饭堂（膳香园）**做第一批「实拍立面透视裁正 + PBR 贴皮」样板。

---

## Stage 0 全量 Hero 体检与 Stage 1 路线 A 首战样板验收（2026-12-17 ~ 2026-12-18）

> 采用「总控规划与五维验收 + codex 6.3astra 本地 3D 执行」双端闸门模式，Stage 1–4 采取**本地极致还原优先、不卡单文件体积上限**策略，Stage 5 统一做 Web 轻量化压缩。

### 1. Stage 0：17 栋 PR #1 Hero 只读体检与在线补查
- **体检结论（`renders_audit_hero\阶段0交接.md`、`table.md`、`hero_audit.json`）**：
  - 检出 `youyong_guan.glb` 为 `REJECT`（3 层封闭体量 100% 遮盖露天双泳池），16 栋为 `FIX`；
  - 精准定位 `game.js` 名称正则导致雅韵、怀德两翼及 5 个宿舍群共 43 栋低模未隐藏重影、`榕园西` 跨度超触发半径，以及五环体育馆西南角残留细白线实为 `refine_campus.py` 4599–4633 行合批的旧球场金属围栏；
  - 检出 `shanxiang_canteen.glb`（`-2.45m`）与 `wuhuan_gym.glb`（`-0.93m`）两处上部挑檐越路，以及多栋凹多边形教学楼屋顶跨院黑三角问题。
- **在线补查归档（`参考资料\在线补查\`）**：合规归档 18 张公开实拍与航拍参考图（含 `15.86 MB` 沿海纵向航拍、图书馆正面广场与侧翼、膳香园 `1080×607` 高清同视角图、高尔夫打位四视图、露天泳池比赛实拍及 2024 宿舍标注航拍），附 `sources.json` 来源登记。

### 2. Stage 1：止血修复与路线 A 首批极致样板（图书馆 + 膳香园）
- **底座与前端止血**：
  - `game.js`：从 `heroZones` 摘除 `youyong_guan.glb` 恢复露天双蓝泳池；升级低模隐藏逻辑为按 `osm_id` 精确匹配消除 43 栋重影，修复远近碰撞恢复与 `榕园西` 覆盖拆分；
  - `refine_campus.py`：按包围盒精准过滤五环体育馆西南角两圈旧围栏（`west_comparison.png` 差分确认 100% 剔除、零误伤）；
  - `build_street_furniture.py`：Principled BSDF 改为按 `node.type` 查找，兼容中文界面 Blender 无参运行。
- **路线 A 管线与样板落盘**：
  - 新建 `prepare_hero_facades.py`（实拍透视裁正与 BaseColor/Normal/Roughness/AO/ORM 分离）与独立门禁脚本 `verify_hero_clearance.py`；
  - **图书馆**（`build_library_hero.py` → `library_building.glb`，`8.51 MB` / `36,260` 三角）：实拍红砖与 8 层镂空玻璃中庭/室内楼板、左右行政翼、白色屋顶花架与红毯大台阶，最近道路净距 `52.78m`（`library_building_gate.json` `pass: true`）；
  - **膳香园/新饭堂**（`build_extra_hero.py` → `shanxiang_canteen.glb`，`11.06 MB` / `22,604` 三角）：消除 `-2.45m` 越路违例至 **`+9.75m` 净空**（距停车场 `23.20m`、距支路 `14.03m`），宽体白色贴砖斜柱外廊、深红砖黑框凹窗与「膳香园」门头（`shanxiang_canteen_gate.json` `pass: true`）。

### 3. 总控五维验收结果
- **语法与门禁**：7 个 Python 脚本 `py_compile` 与 `node --check game.js` 全通过；`模型核验.json`：`[RoadGate]` 0 违例、`glb_mb: 16.38`（`17,180,204 B`）、`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`。
- **浏览器实机验收（`http://127.0.0.1:8788/game/?v=stage1_qa`）**：`49` 次请求 `0` 失败、`0` 控制台报错；实机确认图书馆无闪面、膳香园外廊招牌清晰、双蓝泳池完全恢复露天。
- **带入 Stage 2 的遗留项**：① 膳香园屋顶上方底座旧牌匾与 Hero 门头重复（上下两块「膳香园」）；② `build_teach_hero.py` 凹角黑三角封院；③ 抖音同款电影级光影大气雾、地面大尺度斑驳粗糙度与 8 大地标一键自动巡游模式。

---

## Stage 2 临湖教学群路线 A 精修、东门中轴广场与电影漫游渲染升级（2026-12-18）

### 1. 本阶段交付内容（由 `codex 6.3astra` 施工，总控五维验收通过）
- **5 段最新实地实拍视频落地（`实地图片\*.mp4` → `renders_stage2\视频识别与落地.md`）**：
  - 共抽帧 60 张（配套 24 张微信现场照），直接校准了东门地球仪花坛（96 段浅灰路缘 + 12 球头柱 + 白色斜向导流线）、椰林大道红砖步道、博文楼红砖塔楼/双语楼名及路面色调。
- **4 栋临湖教学楼根治屋顶黑三角并升级路线 A 实拍质感（`build_teach_hero.py`、`prepare_hero_facades.py`）**：
  - 全部 4 栋通过 `verify_hero_clearance.py`（`renders_stage2\gates.json` 全员 `pass: true`，`reversed_roof: 0`、`cross_void_area_m2: 0.0`、`no_uv_meshes: 0`）：
    - `mingde_building.glb`（明德楼/一教，`15.76 MB` / `52,628` 三角，路缘净距 `27.27m`）：强化米白端墙与暖橙外廊反差；
    - `bowen_building.glb`（博文楼/二教，`12.87 MB` / `46,936` 三角，路缘净距 `28.40m`）：补齐高出屋面的标志性红砖塔楼、白塔与实拍双语楼名；
    - `zhishan_building.glb`（至善楼/三教，`7.42 MB` / `22,892` 三角，路缘净距 `15.92m`）：强化白色竖向遮阳鳍与斜向主入口；
    - `minxue_building.glb`（敏学楼/实验楼，`11.11 MB` / `27,644` 三角，路缘净距 `24.28m`）：替换失真橙带为真实红砖分段与玻璃连接体。
- **东门—风荷湖—图书馆中轴广场打通与膳香园重复招牌清除（`refine_campus.py`）**：
  - 东门地球仪至图书馆大台阶补全连续石板步道、红砖侧带、低绿篱与路缘，彻底消除中轴绿地割裂感；同步移除膳香园底座旧屋顶牌匾。
- **电影级海滨光影、地面粗糙度与「电影漫游」模式（`game.js`、`index.html`、`game.css`）**：
  - 升级低角度柔和暖阳、分层大气海雾 `FogExp2`、克制 Bloom 与大尺度草坪/广场斑驳粗糙度；
  - 新增顶部 `电影漫游 V` 一键纯享模式（隐藏迎新任务框与小地图，支持 8 大黄金地标机位胶囊切换、`暂停/继续巡游` 与一键恢复原 HUD）。

### 2. 总控五维验收结果
- **语法与底座门禁**：5 个 Python 脚本 `py_compile` 与 `node --check game.js` 全通过；`模型核验.json`：`[RoadGate]` 0 违例、`glb_mb: 16.46`（`17,257,780 B`）、`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`。
- **独立浏览器实机验收（`http://127.0.0.1:8788/game/?v=stage2_qa`）**：`50` 次网络请求 `0` 失败、`0` 控制台报错；实机验证 `电影漫游` 进入/切换/退出完整无回归，确认图书馆、博文楼、膳香园（仅单招牌）与海滨大气雾效果达标。
- **带入 Stage 3 的 UI 细节**：`1280×800` 窄屏下电影漫游底部 8 机位胶囊条初始略溢出裁切 `08 国学院天鹅湖` 尾字，Stage 3 顺手用自适应间距/缩放收齐。

---

## Stage 3 体育文体区、国学院特色区精建与窄屏机位条收口（2026-12-18）

### 1. 本阶段交付内容（由 `codex 6.3astra` 施工，总控五维验收通过）
- **8 个体育/文体/特色建筑 Hero 全面升级路线 A 实拍与去黑面纠偏（`build_extra_hero.py`、`build_guoxue_hero.py`、`prepare_hero_facades.py`、`verify_hero_clearance.py`）**：
  - 全部 8 个资产通过 `verify_hero_clearance.py`（`renders_stage3\gates.json` 全员 `pass: true`，`reversed_roof: 0`、`cross_void_area_m2: 0.0`、`no_uv_meshes: 0`）：
    - `wuhuan_gym.glb`（五环体育馆，`9.02 MB` / `13,868` 三角）：修复 `-0.93m` 越路违例至 **`+2.40m` 净距**（距路 `170646996` `4.80m`），补齐东南短立面交叠五环标志与橙色斜撑立柱；
    - `youyong_guan.glb`（游泳馆北附楼与池边构件，`4.55 MB` / `10,100` 三角，路缘净距 `12.96m`）：彻底废弃旧版 3 层封闭盖顶，改为单层玻璃附楼+泳道出发台，实测双池覆盖 **`pool_all_m2: [0.0, 0.0]`、`pool_roof_m2: [0.0, 0.0]`、`pool_gap_m: [3.60, 3.60]`**，并重新干净挂载至 `game.js`；
    - `jiufan_canteen.glb`（知味园/旧饭堂，`4.96 MB` / `8,424` 三角，净距 `25.81m`）：深挑透空格梁廊架、玻璃幕墙柱廊与「知味园」转角店招；
    - `yayun_building.glb`（雅韵楼/音乐舞蹈学院，`6.48 MB` / `15,444` 三角，净距 `8.77m`）：红墙白带立面、转角高窗与竖向黄色「音乐舞蹈学院」院名；
    - `huide_west.glb` / `huide_east.glb`（怀德楼东西翼，`4.63 MB` 净距 `1.74m` / `4.99 MB` 净距 `1.56m`）：去凹口黑面，补齐高实墙、集中玻璃入口与弧段结构；
    - `golf_center.glb`（高尔夫教学中心，`3.69 MB` / `2,068` 三角，净距 `1.23m`）：9 组开放打位与实拍校徽入口景墙（主动避让西段越路风险区）；
    - `guoxue_building.glb`（国学院/正心楼+国际交流中心+健康学院+七层观海阁，`27.42 MB` 本地高精原版 / `144,020` 三角，净距 `1.11m`，距木栈道 `0.68m`、距竹林 `1.50m`；Stage 5 统一 Web 压缩至 `< 5 MB`）。
- **窄屏电影漫游机位条修复（`game.css`、`game.js`）**：
  - 优化 `1280×800` 下底部胶囊条排布（实测总宽 `799px`），8 个机位含 `08 国学院天鹅湖` 全部完整显示无裁切，右侧保留安全间距。

### 2. 总控五维验收结果
- **代码与范围审计**：`git status` 仅命中授权的 8 个 GLB、4 个 Python 脚本与 `game.js`/`game.css`，`py_compile` 与 `node --check game.js` 全通过；
- **独立浏览器实机验收（`http://127.0.0.1:8788/game/?v=stage3_qa`，`1280×800`）**：`50` 次网络请求 `0` 失败、`0` 控制台报错；实机确认 `08 国学院天鹅湖` 胶囊条完整、国学院古建塔楼正常、双蓝露天泳池与北附楼清晰无遮盖、五环体育馆外立面与路网净空达标。

---

## Stage 4 八大宿舍园区精建、边角补盲与 Stage 4.5 道路/FIBA 球场升级（2026-12-18 ~ 2026-12-19）

### 1. Stage 4：5 个宿舍群（39 栋）路线 A 精建与底座边角补盲
- **5 个宿舍群 Hero GLB 全员通过门禁（`build_extra_hero.py`、`prepare_hero_facades.py` → `renders_stage4\gates.json`）**：
  - 全部满足 `pass: true`、`reversed_roof: 0`、`cross_void_area_m2: 0.0`、`no_uv_meshes: 0`（本地不限体积阶段，Stage 5 统一 WebP/Draco 轻量化）：
    - `meiyuan_dorms.glb`（梅园 1–6 栋，`14.28 MB` / `98,040` 三角，最近道路净距 `9.03m`）
    - `guiyuan_dorms.glb`（桂园 1–7 栋，`12.83 MB` / `113,340` 三角，净距 `15.41m`）
    - `rongyuan_west_dorms.glb`（榕园 1–4 栋 + 5–10 栋，`30.59 MB` / `238,828` 三角，净距 `1.15m`）
    - `rongyuan_east_dorms.glb`（榕园 11–14 栋，`9.82 MB` / `65,408` 三角，净距 `2.37m`）
    - `zhuyuan_dorms.glb`（竹园 1–10 栋 + 康园 1–2 栋，`24.75 MB` / `233,340` 三角，净距 `2.78m`）
- **底座边角补盲与 39 栋流式隐藏回归（`refine_campus.py`、`game.js`）**：
  - 清理桂园/松园周边错置绿块，改为灰色曲折连廊（`桂松南连廊 / 桂松北连廊`）；核实东北教师公寓（教③–教⑫）、教工宿舍 A/B、教师公寓①②、松园 1–3 栋及观海亭南/北无缺 UV 与无压路违例（`renders_stage4\corner_check.json`、`corners_overview_sm.png`）；
  - 39/39 栋宿舍流式加载、低模隐藏与碰撞切换全部通过（`renders_stage4\runtime.json`，`55` 请求 `0` 失败 `0` 报错）。
- **在线补查归档**：新增公开实拍与航拍参考图归档至 `参考资料\在线补查\宿舍片区\`、`边角建筑\` 与 `道路与运动场\`（附 `sources.json`）。

### 2. Stage 4.5 + 4.5b：道路标线/人行道、11 片 FIBA 篮球场升级与新旧街具去重
- **道路与球场精细化（`refine_campus.py` → `campus-exterior.glb` `20.30 MB`）**：
  - 主干道（吉林大路、翠榕路等）升级花岗岩人行道、路缘石、车道线、导向箭头、17 处斑马线、减速带与统一现代单侧路灯；
  - 保留原有 8 片田径场东侧绿红场 + 3 片吉林大路西北侧蓝场中心坐标，依据 FIBA 规则重绘三分弧、禁区、罚球圈、中圈及边界线，并补全玻璃篮板、橙色篮筐、白网、防撞底座、墨绿围网出入口、高杆灯与长椅（`renders_stage4_5\blue_compare.jpg`、`east_compare.jpg`）；
  - `[RoadGate]` 0 违例、`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`，同步更新 2048×2048 `campus-minimap.webp`。
- **Stage 4.5b 总控实机检出修复（`build_street_furniture.py`、`game.js`）**：
  - **新旧街具去重**：剔除旧版 `street_furniture.glb` 中与新版主干道重叠并横穿十字路口的灰白人行道、粉红步道带与天蓝路灯（重导 `street_furniture.glb` 后实测 `street_overlap_m2 = 0.0`、`street_lamps = 0`、`base_junction = 0`、`procedural_within_12m = 0`）；
  - **榕园传送坐标修复**：调整 `game.js` `rongyuan-dorm` 传送落点至 `(543.0, 0.27, -679.6)` 门前空阔路面，消除「这个地点暂时无法传送」碰撞拦截。

### 3. 总控五维验收结果
- **语法与范围审计**：全部 9 个 Python 脚本 `py_compile` 与 `node --check game.js` 通过；Stage 1–3 已验收 12 个 Hero GLB 字节级未改动。
- **独立浏览器实机验收（`?v=stage4_5_qa` & `?v=stage4_5b_qa`，`1280×800`）**：`43–48` 次请求 `0` 失败、`0` 控制台报错；实机确认十字路口零横穿步道与零双套路灯（`webjunction_fixed.png`、`webmain_fixed.png`）、3 片蓝球场与 8 片绿红球场 FIBA 细部完整、梅园与榕园 `地点导览 M` 一键传送成功、`电影漫游 V` 8 机位条正常无回归。
- **下一轮待办（Stage 4.6 精准返工精修）**：按用户验收意见，将先对 **图书馆 360° 全立面（重点精修面向博文楼的西背面与南北侧翼）** 及用户补充的其他不满意楼栋/道路集中精修，满意后再进入 Stage 5 统一压制与公网发布。

---

## Stage 4.6 + Stage 4.6b：P0 四大核心地标 1:1 实拍重塑与严审放行（2026-12-19）

> 自本阶段起执行总控升级版「接近 1:1 实景还原」硬审标准，结合总控实看的 **官方 28 点位 720° 云全景漫游**（`720yun.com/t/ddvksl2e5fb`）与官网 31 张高精实拍逐栋核验；Stage 4.6 初版中五环屋盖曲率反向与国学院正心楼/交流中心造型失真经驳回，于 Stage 4.6b 返工达标后统一放行。

### 1. 本阶段重塑交付的 4 大核心地标（均通过 `verify_hero_clearance.py`：`pass: true`、`reversed_roof: 0`、`cross_void_area_m2: 0.0`、`no_uv_meshes: 0`）
- **图书馆 360° 全立面重做（`build_library_hero.py` → `library_building.glb`，`10.66 MB` / `58,716` 三角，最近路距 `52.78m`）**：
  - 彻底移除面向博文楼（西背面）的错误实心砖柱，补齐与正面呼应的 **8 层通高深凹蓝灰玻璃幕墙中庭**；
  - 360° 八方位全面重构细密深陶红砖竖向格栅肋柱、压暗退进水平窗台、强化第 8 层玻璃天窗与南北双翼屋顶花架（`renders_stage4_6\library_360_compare_sm.png`、`renders_stage4_6b\library_tuned_sm.png`）。
- **弘毅楼 / 六教路线 A 补齐升级（`build_hongyi_hero.py` → `hongyi_building.glb`，由旧版 `0.78 MB` 升级至 `15.18 MB` / `106,656` 三角，路距 `12.78m`）**：
  - 1:1 还原阶梯退台红砖立体大框、大跨度通高白色竖向遮阳格栅、四重嵌套退台红砖侧向门廊与白石外框、屋顶白钢廊架及「弘毅楼 HONGYI BUILDING」双语楼名（`renders_stage4_6\hongyi_compare_sm.png`）。
- **五环体育馆弧面深挑檐大屋盖重建（`build_extra_hero.py` → `wuhuan_gym.glb`，`9.58 MB` / `61,028` 三角，路距由 `2.40m` 提升至 `3.79m`，距路 `170646996` `6.12m`）**：
  - 纠正 4.6 初版中凹马鞍顶错误，按 `28.jpg` 与航拍图重构**中间微拱起脊、四周深挑檐阴影的银灰大屋盖**，补齐两端立体鲜橙斜切墙墩（带白色运动剪影）与交叠五环标志（`renders_stage4_6b\wuhuan_fixed_sm.png`）。
- **国学院建筑群重塑（`build_guoxue_hero.py` → `guoxue_building.glb`，`25.99 MB` / `130,596` 三角，路距 `1.11m`、木栈道 `0.68m`、竹林 `1.03m`）**：
  - **正心楼**：打破等高通长板楼，重建 **5 段真实 1–2 层高低错落屋脊**与独立深青瓦硬山/歇山坡顶、米白山花与外露深棕木桁架；
  - **学术交流中心**：恢复高耸厚重深红砖双山墙主体（左圆徽、右竖写「学术交流中心」）、宽厚暖橙木构大悬山门廊与白石圆柱；
  - **七层景观阁**：色系校准为暖红木构+暖深褐瓦檐（`renders_stage4_6b\guoxue_fixed_sm.png`）。

### 2. 总控五维验收结果
- **语法与范围审计**：6 个授权脚本 `py_compile` 通过；非授权 17 个 Hero GLB、底座与前端零改动。
- **独立浏览器实机验收（`http://127.0.0.1:8788/game/?v=stage4_6b_qa`，`1280×800`）**：4 个更新 Hero 均 HTTP 200 正常流式加载，`0` 请求失败、`0` 控制台/页面报错（实机拼图 `renders_stage4_6b\web_fixed_sm.png`）。
- **下一阶段（Stage 4.7）**：基于官方 28 点位 720° 全景视觉校准档案，集中收口全校人行道质感柔和化、东门大道高大刷白大王椰与中央绿篱、图书馆背面广场/停车位/白钢管护栏、知味园深挑柱廊+中央薄荷青弧顶+麦当劳、明德楼强双色体块与怀德东翼薄荷绿墙段。

---

## Stage 4.7：全校道路人行道柔和化、图书馆西背面广场与 P1 地标 1:1 精修（2026-12-19）

> 严格依据总控实看的 **官方 28 点位 720° 云全景漫游**（`720yun.com/t/ddvksl2e5fb`）与官网 31 张高精校园风光原图，完成道路绿化、图书馆西广场与知味园/明德楼/怀德东翼 1:1 收口。

### 1. 本阶段交付内容（`refine_campus.py`、`build_extra_hero.py`、`build_teach_hero.py`、`prepare_hero_facades.py`）
- **道路人行道与东门大道 1:1 校准（`campus-exterior.glb`，`20.40 MB`）**：
  - 消除全校人行道高频黑白碎石麻点，改为柔和浅暖灰方砖（主干道）与暖红砖人行道（湖心路口/运动场/宿舍片区）；
  - 东门大道升级 **28 棵 `11.86–13.39m` 高大王椰 + 底部 `1.13–1.27m` 白色防虫涂白环带** + 红灰路缘连续中央绿篱带（`street_overlap_m2: 0.0`、`median_road_intersection_m2: 0.0`、`base_junction: 0`）；
  - **图书馆西背面（面向博文楼）广场与正面细部**：西背面补齐浅灰石板广场、白色停车位划线、阶梯绿篱草坡与白蓝竖条金属护栏（`plaza_road_intersection_m2: 0.0`）；东正面补齐红花岗岩升旗台基座与对称方形灰石树池。
- **3 栋 P1 地标 1:1 升级（`renders_stage4_7\gates.json` 全绿 `pass: true`、`reversed_roof: 0`、`cross_void_area_m2: 0.0`）**：
  - **知味园 / 旧饭堂（`jiufan_canteen.glb`，`5.79 MB` / `16,512` 三角，路距 `29.95m`）**：双翼每翼 7 根粗壮深棕红方柱 + 深挑井字格梁大顶棚 + **两翼中央弧形薄荷青半透明采光顶棚** + 右翼底层黑底白字「McDonald's」与金色「M」店招；
  - **明德楼 / 一教（`mingde_building.glb`，`12.30 MB` / `37,052` 三角，路距 `27.13m`）**：重塑临湖面“左半段高饱和砖橙凸出外廊 + 右半段高耸米白实墙”双色体块对比；
  - **怀德楼东翼（`huide_east.glb`，`5.09 MB` / `6,256` 三角，路距 `1.56m`）**：补齐中右侧标志性浅薄荷绿墙段与入口，压沉暖砖橙主体色温。

### 2. 总控验收结果
- **代码与门禁**：4 个脚本 `py_compile` 通过；`[RoadGate]` 0 违例、`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`；其余 19 个 Hero GLB 与 `street_furniture.glb` 字节级未变；Chrome D3D11 13 机位回归 `54` 请求 `0` 失败、`0` 控制台报错（`renders_stage4_7\web_stage4_7_sm.png`）。
- **下一阶段（Stage 4.8）**：针对全校俯视与平视检出的「道路/广场/台阶/草坪区分度不足」及「图书馆西广场/知味园/五环/泳池/东门中轴局部道路衔接断口」做最终美学立体收口，通过后直接进入 Stage 5 WebP/Draco 轻量化压缩与公网发布。

---

## Stage 4.8：地面四层明度反差、实体路缘石、阶梯立体化与 5 处道路广场衔接收口（2026-12-19）

> 针对实机与小地图俯视中「道路/台阶/草坪区分度不足」及「多处广场与路网衔接断口」做全校级美学与路网收口，经总控五维严审与独立浏览器实机复验（`50` 请求 `0` 失败、`0` Console Error）全部通过。

### 1. 本阶段交付内容（`refine_campus.py`、`build_library_hero.py`、`build_extra_hero.py`、`prepare_hero_facades.py`）
- **四层地面明度与质感立体拉开（`campus-exterior.glb`，`22.88 MB`，`renders_stage4_8\palette.json`）**：
  - 深炭灰沥青主/支干道（`L* = 35.32`）vs 实体抬高浅花岗岩路缘石（顶面 `L* = 86.99` / 侧面 `L* = 61.92`）vs 暖灰方砖/陶红步砖人行道（`L* = 50.68–50.86`）vs 暗色土缝排水边（`L* = 30.66`）vs 自然晴天翠绿草坪（`L* = 57.88`）。
- **核心建筑阶梯立体清晰化（`renders_stage4_8\body_compare.json` 证实三栋建筑主体零改动，仅升级阶梯与栏杆）**：
  - 图书馆东/西阶梯（`library_building.glb`，`10.92 MB`，路距 `52.78m`）、升旗台、膳香园四级踏步与无障碍坡道（`shanxiang_canteen.glb`，`10.63 MB`，路距 `9.75m`）、知味园入口阶梯（`jiufan_canteen.glb`，`5.84 MB`，路距 `29.95m`）全部采用浅灰踏面（`L* = 80.65`）+ 深灰踢面（`L* = 55.33`）+ 深色防滑条（`L* = 25.39`）+ 拉丝钢扶手，远近逐级清晰可读。
- **全校 5 处道路—广场衔接断口全线贯通（`renders_stage4_8\connections_overview_sm.png`、`campus-minimap.webp`）**：
  - 图书馆西广场双口平滑接博文楼侧主路；知味园前石板集散广场齐平接主干道；五环体育馆 SE 广场接主路、双泳池西侧铺石连廊穿栅栏接西路；东门—风荷湖—至善楼中轴路缘顺滑转角；新饭停车场、三片蓝球场与弘毅楼侧路路口倒角与降坡收口。

### 2. 总控五维验收结果
- **代码与门禁**：4 个脚本 `py_compile` 与 `git diff --check` 通过；`[RoadGate]` 0 违例、`no_uv_meshes: 0`、`bad_building_solids: []`、`blender_glb_reimport: "passed"`、`street_overlap_m2 = 0.0`、`base_junction = 0`、`plaza_road_intersection_m2 = 0.0`、`landing_overlap_m2 = 0.0`、`curb_overlap_m2 = 0.0`；其余 18 栋受保护 Hero GLB + `street_furniture.glb` 字节级未变。
- **双路实机验证**：Codex 50 机位定点 + 正常动画页（`live.json` `136` 请求 `0` 失败 `0` 错）及总控独立浏览器实机复验（`50` 请求 `0` 失败、`0` 外链、`0` Console Error）。
- **下一阶段（Stage 4.9 专项精修，然后再入 Stage 5）**：响应用户最新实景反馈，将集中攻克：① **方案 B 真实草坪升级**（缩回 `3–4m` 高清草皮 UV、恢复微纹理反差 + 双尺度 Shader + 树下/路缘暗影 + `game.js` GPU `InstancedMesh` 镜头周边 3D 风吹立体草簇）；② **游泳馆二楼架空露天双泳池 1:1 重建**；③ **南 1 门及西南片区未建完细节补齐**。

---

## Stage 4.9 + Stage 4.10a + Stage 4.10b & 4.10b-fix：草坪立体草簇、二楼游泳馆、南 1 门与知行楼、田径场 P0 重塑、国学院竹林小道/交流中心广场/西门及全校穿帮根治（2026-12-20）

> 本阶段连续完成四轮高密度 1:1 实景重塑，新增归档 31 张高清实拍/720° 全景/19 级卫星参考图（`参考资料\在线补查\南一门与游泳馆\`、`田径场与全校补查\`、`国学院与外围角落\`、`实验楼与收口补查\`），并针对用户复审检出的 4 类路面/树池/玉兰灯穿帮执行 `Stage 4.10b-fix` 根治，经五维严审与独立浏览器实机复验（`48` 请求 `0` 失败、`0` Console Error）全部通过。

### 1. Stage 4.9：方案 B 真实草坪、二楼架空游泳馆、南 1 门与 7 层知行楼
- **方案 B 真实草坪 + GPU 3D 风吹立体草簇（`refine_campus.py`、`game.js`）**：草坪 UV 周期缩回 `3.55–3.82m`、恢复微纹理反差与树下/路缘 Contact AO，并在 `game.js` 注入双尺度防平铺 Shader 与镜头周边 GPU `InstancedMesh` 3D 风吹立体草簇（`+0 MB` 包体增量，实测 `64.23 FPS`，`webgl_context_lost: 0`）。
- **游泳馆 1:1 二楼架空露天双泳池（`build_extra_hero.py` → `youyong_guan.glb` `1.24 MB`，路距 `7.14m`）**：重建一楼陶红砖连窗基座（`z=0→4.3m`）、四角白色混凝土 A 字室外楼梯灯塔、二楼露天双 50m 蓝泳池（`water_z = 4.55m`、`pool_roof_m2 = [0, 0]`）与北侧 2 层陶红砖更衣楼（`renders_stage4_9\pool_2f_compare_sm.png`）。
- **南 1 门 & 7 层知行楼（继续教育学院，`1314976476`）**：在 `安基东路 × 玉兰路` 建全中国红竖向校名碑（翠绿边+金莲花校徽）、白弧张拉膜雨棚与闸机、弧形红砖圆球门柱围墙、斑马线/黄网格/石墩/岗亭，并将东侧大楼由 `8.5m` 纠偏重建为 7 层 `24.5m` 白框知行楼 + `7-ELEVEN` / `LAWSON` 底商（`south_gate_solid_overlap_m2 = 0.0`、`renders_stage4_9\south_gate1_compare_sm.png`）。

### 2. Stage 4.10a（P0 专项）：田径场 / 风雨足球场 & 东侧运动场群 1:1 重塑
- **西侧看台与 8 根高杆灯塔**：重塑跨度中央主席台的**白色双层空间管桁架半圆大拱顶（顶高 `14.74m`）**、12 级对称宝蓝/砖红/灰白观众席（`1.38→5.56m`）、陶红砖前挡墙+白护栏、4 西+4 东共 8 根 `25m` 夜景可亮泛光灯塔与东侧铁丝围网（`renders_stage4_10a\track_grandstand_compare_sm.png`）。
- **8 道跑道与东侧运动场群**：补齐 9 条闭合白跑道线（8 道标准砖红跑道）、14 道双色草皮+黄 7 人线；将东侧南区纠偏为卫星图真实的 **2+4=6 片红框湖蓝内场全围网篮球场**（`trees_on_courts = 0`）、暖棕红运动广场 + 3 条对称绿岛花坛 + 北侧 3 片红蓝排球场（`renders_stage4_10a\track_east_courts_compare_sm.png`）。

### 3. Stage 4.10b + Stage 4.10b-fix：国学院竹林小道/莲花明珠、交流中心广场与西门、全校 4 类穿帮彻底根治
- **国学院与学术交流中心**：补齐 349 块草坪汀步石板、仿竹护栏、叠石池岸与卵石浅溪、深棕折线亲水木栈桥、昼夜自发光「莲花明珠」水景雕塑；补齐学术交流中心浅灰方石大广场+砖红饰带+蓝毯花岗岩台阶+造型松花坛+合院内庭伞座与西门岗亭道闸；全校 1,076 棵主路乔木统一树干刷白 `1.11–1.19m`（`renders_stage4_10b\guoxue_paths_compare_sm.png`、`exchange_westgate_compare_sm.png`）。
- **Stage 4.10b-fix 四类几何穿帮根治（`campus-exterior.glb` `23.95 MB`，`renders_stage4_10b_fix\measure.json`）**：
  - 彻底清除吉林大路沥青 Z-fighting 闪片与研究生院路口灰板吞车道问题（`hard_on_asphalt_m2 = 0.0`、`asphalt_coplanar_faces = 0`、`asphalt_overlap_m2 = 0.0`）；
  - 全校 94 棵落入硬质石板/广场内的树木 100% 补齐抬高方形花岗岩树池与暗色泥土（`bare_trees_on_hardscape = 0`）；
  - 收敛 `game.js` 程序化白玉兰灯仅留东门礼仪大道 10 根，彻底消灭堵人行道拐角与混插黑路灯问题（`procedural_lamp_on_sidewalk = 0`、`procedural_lamp_near_base_lamp = 0`、`min_lamp_gap_m = 13.18m`）；
  - `[RoadGate]` **0 违例**、`no_uv_meshes = 0`、全部 20 栋 Hero GLB + `street_furniture.glb` 完整无损；独立浏览器实机复验 `48` 请求 `0` 失败、`0` Console Error。
- **下一阶段（由新施工窗口接棒，总控持续严审）**：
  - **Stage 4.10c**：东南大运动区（五环西南 2 网+6 篮+3 足）、音乐舞蹈学院红砖大广场、南二门与快递站围院、东门假山跌水、天鹅湖莲花望柱白 X 栏杆石桥、高尔夫 16 打位与肾形白沙坑，以及 A* 路网同步全 29+ 地标 & 3D 名牌防透墙遮脸；
  - **Stage 4.10d**：研究生院（`1306711839`）、西门旁国际交流中心酒店（`20125196`）、实验楼与康园/松园/教师公寓高精补齐；
  - **Stage 4.11**：游戏场景画风调色升级 + 前端 UI 重新设计；
  - **Stage 5**：全校 WebP/Draco 轻量化压制 + Cloudflare Pages 公网发布。

---

## Stage 4.10c（检查点提交）：东南大运动区、南二门、天鹅湖白 X 石桥、高尔夫 16 打位与全校 31 地标 A* 路网（2026-12-20）

> 本阶段完成全校 31 地标 A* 路网全连通、3D 名牌防透墙遮脸及东南运动大区/南二门/天鹅湖石桥/高尔夫球场主体落地，所有几何硬门禁与独立浏览器实机回归全绿。经总控与用户对照 `Stage 4.10a/4.10b` 精建水准复审，按**方案一**先将本阶段洁净门禁基线安全归档提交，并把复审检出的**全校路/草坪/树木穿帮专项根治、雅韵楼广场地砖与格局重塑、南二门快递站实景重建、东门假山/水云间木屋/高尔夫沙坑精细化**正式转交 `gpt6.3astra` 施工窗口在下一阶段集中拉满。

### 1. 本阶段交付内容（`refine_campus.py`、`extract_road_graph.py`、`game.js`）
- **东南运动大区与南二门主体框架（`campus-exterior.glb` `24.43 MB`、`campus-minimap.webp`）**：
  - 五环体育馆西南侧落地 **2 片亮蓝全围网网球场 + 6 片红绿全围网篮球场 + 1 大 2 小条纹人造草足球场**（`trees_on_se_courts = 0`）；
  - 落地 **南二门**（深红石柱圆球、道闸、斑马线、棕榈中分带）与东侧快递站初版围院、雅韵楼北侧暖红砖大广场与树池、东门大道西转角假山初版、**天鹅湖暖砖白 X 栏杆莲花望柱石桥**与青瓦重檐亭初版、高尔夫 16 打位隔板与下沉白沙坑初版（`renders_stage4_10c\se_sports_south2_compare_sm.png`、`landmarks_detail_compare_sm.png`）。
- **A* 路网全校 31 地标 100% 连通 & 3D 名牌限流（`extract_road_graph.py`、`campus-road-graph.json`、`game.js`）**：
  - `nav_check.json` 实测 `549` 节点 / `623` 边，**31/31 地标（新增 `南二门`、`高尔夫球场`）、465/465 对全连通**，`single_component: true`、`zero_building_crossings: true`、`zero_water_crossings: true`；
  - `game.js` 落地常规 3D 名牌 `≤ 220m` 距离限流（`150–220m` 平滑淡出）、最多 `7` 枚、中心主角/建筑立面避让区（`centerKeepout`），激活导航目标全距离保持高亮可读。
- **官方视觉档案补齐**：从珠海科技学院官网（`zcst.edu.cn/xxbs/list.htm`）10K 官方原图提取 512×512 透明底红/白双色正版校徽归档至 `参考资料\在线补查\学校标识\`（为 Stage 4.11 加载页定稿就绪）。

### 2. 总控五维验收结果与转交下阶段精细化清单
- **代码、哈希与门禁全绿**：9 个授权文件变更，`py_compile` / `node --check` / `git diff --check` 全过；**22/22 个受保护 Hero GLB（含 `street_furniture.glb`）SHA-256 零变动**；`[RoadGate] = 0`、`no_uv_meshes = 0`、`hard_on_asphalt_m2 = 0.0`、`asphalt_coplanar_faces = 0`、`bare_trees_on_hardscape = 0`（114 棵硬地乔木全配树池）、`procedural_lamp_on_sidewalk = 0`、`procedural_lamp_near_base_lamp = 0`；独立 `browser` 子代理实机复验 `48` 请求 `0` 失败、`0` Console Error、`0` WebGL Context Lost。
- **已登记转交 `gpt6.3astra` 专项攻坚（下一棒优先级 P0）**：
  1. **全校道路、草坪与树木穿帮彻底整治**：消除草坪中远景高频格仔平铺感、整治宿舍区/教学区路口红砖人行道截断与尖角碎面、清理贴墙/蹭路缘/插在裸草坪上的孤立低模小树并补全自然树冠与林下收口；
  2. **音乐舞蹈学院（雅韵楼）地砖与格局 1:1 纠偏**：对照 720° 与 19 级卫星图重构浅灰白 6m 井字格饰带陶红广场砖、北侧成排白线停车位、绿岛树带与楼前细叶榄仁；
  3. **南二门快递站围院 1:1 重建**：对照 19 级卫星图改回浅灰混凝土硬地大院、西侧 3–4 排彩钢雨棚快递驿站（菜鸟/申通等）与东侧蓝色车棚校巴/停车区；
  4. **三处细部精细化拉齐**：东门林下自然假山跌水（去掉正圆红砖甜甜圈玩具感）、天鹅湖水云间横纹原木雕花木屋与格栅窗、高尔夫柔边下凹自然草坡白沙坑。
  5. 同步或接续推进 **Stage 4.10d 剩余建筑 1:1 封板**（研究生院、西门旁国际交流中心绿瓦合院、实验楼、康园/松园/东北教师公寓内收避让与国学院竹林加密）。

---

## Stage 4.10c-fix（GPT-6.3 Astra 专项精修）：全校草坪去格仔/道路树阵清障、雅韵楼井字格广场、南二门混凝土快递大院与水云间/假山/沙坑 1:1 精细化（2026-12-20）

> 针对 Stage 4.10c 复审检出的草坪高频平铺、路口树阵穿帮、雅韵楼广场与快递站失真及三处低模感细部，交由 `gpt6.3astra` 执行专项精修，经总控五维逐像素严审（含高清单图与独立浏览器高画质 WebGL 实机验看）全部高质量通过。

### 1. 本阶段交付内容（`refine_campus.py`、`game.js`、`textures/fine_sand.jpg`、`textures/parcel_0..3.png`）
- **全校道路、草坪与树木穿帮根治（`campus-exterior.glb` `24.83 MB`，`renders_stage4_10c_fix\roads_lawn_trees_fix_sm.png`）**：
  - 彻底消除中远景草坪高频“格仔布”重复平铺感，柔化为自然滨海橄榄绿—翠绿过渡；
  - 整治宿舍区/教学区路口人行道截断与路缘接缝，重迁并清障贴墙/蹭人行道穿帮乔木，实现 **`trees_too_close_to_wall = 0`**（最小树墙距 `3.08 m`）、**`trees_on_sidewalk_corridor = 0`**、`bare_trees_on_hardscape = 0`（69 棵硬地树全配树池）。
- **雅韵楼广场 & 南二门快递站 1:1 重建（`renders_stage4_10c_fix\yayun_courier_1to1_sm.png`）**：
  - **雅韵楼（音乐舞蹈学院）**：重构柔和暖陶红砖 + 清晰 `6m × 6m` 浅灰白石材井字分割带、北侧 18–20 个白线停车位与黑黄挡车器、中央路缘树岛及楼前成排细叶榄仁；
  - **南二门快递站围院**：彻底替换错误草地底块与光板盒，重建浅灰分缝混凝土大院 + 西侧 4 排彩钢雨棚快递驿站（含极兔/申通/菜鸟取件窗口、卷帘门与清晰招牌）+ 东侧 2 排深蓝顶棚校巴/停车棚。
- **三处细部 1:1 建筑级精修（`renders_stage4_10c_fix\details_polish_1to1_sm.png`）**：
  - **天鹅湖水云间青瓦重檐木屋**：重塑横纹原木板墙、雕花朱红对开木门、多格细木格栅大窗、翘角青灰筒瓦重檐与木椽屋脊；
  - **东门大道西转角假山跌水**：移除正圆红砖甜甜圈玩具花坛，改为林下自然多层次深青灰叠石瀑布与灌木乔木群；
  - **高尔夫双下沉肾形白沙坑**：重构三维柔顺下凹地形曲面、草坡自然过渡与暖白细沙质感纹理。

### 2. 总控五维验收结果与下一阶段（Stage 4.10d 建模最终封板）
- **代码、哈希与门禁全绿**：7 个授权文件 + 5 张新贴图，`py_compile` / `node --check` / `git diff --check` 全绿；**22/22 个受保护 Hero GLB SHA-256 零变动**；`RoadGate = 0`、`no_uv_meshes = 0`、`hard_on_asphalt_m2 = 0.0`、`asphalt_coplanar_faces = 0`、`trees_on_se_courts = 0`、`procedural_lamp_on_sidewalk = 0`、`nav_check.json` 31/31 地标 465/465 对全连通；独立 `browser` 子代理高画质 WebGL 实机验看 `50` 请求 `0` 失败、`0` Console Error、`0` WebGL Context Lost。
- **下一阶段（Stage 4.10d · 交 `gpt6.3astra` 一次性建模封板）**：
  - **P0 穿帮与还原度清零**：彻底删除全校 6 块蓝底高速龙门路牌（`refine_campus.py` L4792–4827）、根治东门迎新拱门/米黄板插穿绿篱与黑白杂点水磨石穿帮、对照实拍彻底重塑 **图书馆面向博文楼（西立面）及楼前白蓝竖管护栏/水泥车位/草坡**；
  - **P1 剩余 4 组建筑 1:1 封板**：吉林大学研究生院（`1306711839`）、西门旁国际交流中心绿瓦合院酒店（`20125196`）、实验楼（`1306620025`）、康园 1–2 / 松园 1–3 / 东北教师公寓（严格内收避让）+ 加密国学院竹林。

---

## Stage 4.10d（全校 1:1 3D 建模正式封板）：三大 P0 穿帮与图书馆西立面重塑、研究生院/绿瓦合院酒店/敏学楼/康松教师公寓全覆盖与竹林加密（2026-12-21）

> 本阶段由 `gpt6.3astra` 完成全校最后一批 3D 穿帮清零与剩余建筑高精 1:1 补齐，经总控五维逐像素严审（放大验看高清单图 + 独立 `browser` 子代理 Chrome WebGL 实机 5 处人眼机位复验，0 报错）及用户拍板确认，**全校 1:1 3D 建模至此正式封板**，后续仅进入 Stage 4.11（前端 UI/光影/知识库）与 Stage 5（WebP+Draco 轻量化压制与公网发布）。

### 1. 本阶段交付内容（`refine_campus.py`、`build_library_hero.py`、`build_extra_hero.py`、`game.js`）
- **P0 三大实景穿帮彻底根治 + 图书馆西立面 1:1 重塑（`renders_stage4_10d\p0_cleanup_library_west_sm.png`）**：
  - **清零 6 块虚假高速龙门蓝路牌**：彻底移除全校 6 处路口蓝底高速悬臂路牌（`blue_wayfinding_gantries = 0`）；
  - **东门迎新服务区彻底清理**：消除迎新龙门与米黄板插穿绿篱问题（`welcome_arch_hedge_overlap = 0.0`、`welcome_arch_clear_m = 10.23m`），棚下地面由刺眼杂点水磨石替换为浅暖灰方砖，绿篱平滑连续无探出碎块；
  - **图书馆面向博文楼（西立面）1:1 重建（`library_building.glb` `12.01 MB`）**：对照实拍补齐暖陶红砖竖肋与内凹浅灰楼层带、8 层通长玻璃回廊、深凹细格栅蓝灰中庭及点缀蓝釉方块、北侧副翼雨棚红毯台阶，以及楼前白色带蓝横条竖管护栏、水泥停车位、自行车架与自然草坡。
- **P1 剩余 4 组建筑 1:1 全覆盖 & 国学院竹林加密（`renders_stage4_10d\grad_hotel_minxue_1to1_sm.png`、`dorms_bamboo_1to1_sm.png`）**：
  - **吉林大学研究生院（`1306711839` → 新建 `grad_school.glb` `12.35 MB`，路距 `33.83m`）**：深棕红砖主体 + 西南弧形外廊与白色辐射屋顶花架 + 高耸蓝玻璃楼梯塔；
  - **西门旁国际交流中心酒店 / 素食馆（`20125196` → 新建 `intl_hotel.glb` `17.36 MB`，路距 `8.42m`）**：多翼青绿琉璃瓦坡顶岭南合院酒店建筑群；
  - **敏学楼 / 实验楼（`1306620025` → `minxue_building.glb` `13.66 MB`，路距 `24.28m`）**：青蓝玻璃角塔、红砖翼楼与分格采光中庭；
  - **康园 1–2 / 松园 1–3 / 东北教师公寓（`zhuyuan_dorms.glb` `33.69 MB`，康园 2 栋净距 `2.78m`；教师公寓严格内收退让，吉林大路侧净距 `2.82m`）**：补齐阳台、窗洞与屋顶太阳能棚架细部；
  - **国学院竹林小道加密**：竹丛增至 **`guoxue_bamboo = 328`**，沿汀步石板与木栈桥形成茂密竹林氛围。

### 2. 总控五维验收结果与下一阶段（Stage 4.11 UI/光影/知识库）
- **代码、哈希与门禁全绿**：13 个授权修改文件 + 2 个新增 Hero GLB（`grad_school.glb`、`intl_hotel.glb`），`py_compile` / `node --check` / `git diff --check` 全绿；**19/19 栋锁定 Hero GLB SHA-256 零变动**；5 栋新建/更新 Hero 100% 通过 `verify_hero_clearance.py`（`gates.json` 全 `pass: true`）；`RoadGate = 0`、`no_uv_meshes = 0`、`hard_on_asphalt_m2 = 0.0`、`asphalt_coplanar_faces = 0`、`bare_trees_on_hardscape = 0`、`trees_too_close_to_wall = 0`（最小树墙距 `3.08 m`）、`trees_on_sidewalk_corridor = 0`、`procedural_lamp_on_sidewalk = 0`、`nav_check.json` 31/31 地标 465/465 对全连通。
- **独立实机验证**：独立 `browser` 子代理 Chrome WebGL 实机加载全部新旧 Hero HTTP 200，`0` 控制台/页面/网络报错，5 个核心人眼视角截图逐张核验通过。
- **下一阶段（Stage 4.11 · 纯前端 UI/光影/知识库升级，锁定全部 25 个 `.glb` 与 Blender 源码零改动）**：
  - 按用户定稿落地 **方案 3「海风极简」UI**（参考 `ui_proposals_stage4_11.html`）、**固定「晴朗上午 · 滨海日光」**（移除三时段切换与 `hdrSunset` 预加载）、**官方正版红校徽加载页**（`zcst_emblem_red_badge_512.png`）；
  - 根治 `game.js` `EffectComposer`/`GTAOPass` 在 `画质: 高画质` 首帧加载及窗口缩放时偶发纯天空黑屏 Bug；
  - 同步改色入口落地页（`index.html` + `style.css`）并合并 `knowledge.js` / `assistant.js` 迎新知识库纠偏与扩容补丁（`test_phase6_rag.mjs` 100% 通过）。

---

## Stage 4.11 + 4.11-fix：方案 3「海风极简」UI 重构、固定晴朗上午光影、GTAO 首帧 Bug 根治与迎新知识库纠偏扩容（2026-12-21）

> 本阶段为纯前端 UI/渲染管线/迎新知识库全面升级，**零 3D 模型改动（25/25 活跃 GLB SHA-256 零变动）**。初版经总控五维逐像素严审与独立 `browser` 子代理实机复验，核心渲染与功能 100% 通过并精准抓出 4 处 CSS 对比度/重叠微瑕；`gpt6.3astra` 2 分钟极速完成 `Stage 4.11-fix` 后经 5 张高清单图复审全部 PASS。

### 1. 本阶段交付内容（`game/index.html`、`game/game.css`、`game/game.js`、`index.html`、`style.css`、`knowledge.js`、`assistant.js`、`test_phase6_rag.mjs`、`game/assets/zcst-emblem-red.png`）
- **根治 `画质: 高画质` 首帧 & 动态缩放纯天空 Bug（`game/game.js`）**：
  - 修复 `EffectComposer` 帧间目标切换导致的 `GTAOPass` 深度纹理失步（逐帧同步 `composer.readBuffer.depthTexture` 至 `gtaoPass.setGBuffer(...)` 并统一缩放尺寸），实测 `639×818` 首帧及 `1920×1080 ↔ 639×818 ↔ 1366×768` 动态缩放全程完整渲染全校建筑与地表（`gtaoEnabled: true`、`gtaoDepthBound: true`）。
- **固定「晴朗上午 · 滨海日光」氛围（移除三时段切换）**：
  - 删除 `#tod-switcher` 三时段按钮，彻底移除 `qwantani_sunset_puresky_1k.hdr` 预加载与夜景动态点光源开销（实机 `sunset_requests = 0`）；应用定稿晴朗上午摄影级参数（`exposure 1.00`、太阳 `#fff2da / 2.45`、半球光 `#bddfff / #7a6f62 / 1.10`、蓝灰指数大气雾 `#c2d8e8 / 0.00055`、克制 Bloom `1.68 / 0.11`）。
- **方案 3「海风极简」全套 UI 与门户页翻新（`renders_stage4_11\ui_desktop_1920_sm.png`、`ui_mobile_portal_sm.png`）**：
  - **正版红校徽加载页**：接入官网提取的 `game/assets/zcst-emblem-red.png`（512×512），彻底替换旧海豚 Emoji；
  - **游戏主 HUD & 弹窗**：单行深海玻璃胶囊顶栏、可折叠 15 学院 5 步迎新任务卡、右下圆形雷达小地图（`N` 标位于裁剪容器外正 12 点位零裁切）、右侧滑入 AI 问答抽屉与 3D 导航联动、翻新全屏地图/15 学院/3D 通关纪念卡（`Stage 4.11-fix` 修复 `#retake-card` 次按钮与 `.college-batch h3` 对比度）；移动端 `390×844` 与 `639×818` 窄窗采用 `◎ 雷达` 紧凑悬浮钮与单一打卡提示（`overlap = 0`、底部控制条 0 残影）；
  - **门户与海报同源翻新**：`index.html` 与 `poster.html` 全面切换至同源海风极简深色玻璃体系，新增「进入 3D 虚拟校园 ↗」醒目直达入口并修复海报顶栏砖红 CTA 按钮白字高对比度。
- **迎新知识库纠偏扩容与 31 地标防漏链修复（`knowledge.js`、`assistant.js`、`test_phase6_rag.mjs`）**：
  - 修复 `assistant.js` `locationByName` 双键索引（解决“第一饭堂/知味园”导航按钮静默丢失）与 `"兰园宿舍区" → "康园"`；
  - 修复 `knowledge.js` `military-clothes` 旧校名域名（`cgzx.jluzh.edu.cn → cgzx.zcst.edu.cn`）、补全 `campus-card` 电子校园卡口径与 `course-time` 静态摘要、清理 `yayun`/`shanxiangyuan`/`gym`/`zhixing`/`express-and-services`/`huaide` 别名串台与调试坐标泄露；新增 7 条新生高频问答与 6 个实景地标卡；`node test_phase6_rag.mjs` **24/24 全通过**。

### 2. 总控五维验收结果与下一阶段（Stage 5 终极压制与 Cloudflare Pages 公网发布）
- **代码、哈希与实机全绿**：8 个前端文件 + 1 张正版红校徽，`node --check` 与 `git diff --check` 全绿，**25/25 活跃 GLB SHA-256 零变动**；独立 `browser` 子代理实机核验 `639×818` 首帧与 `1280×720` 缩放高画质全正常、`0` Console/Page/Network Error、`0` 外链、`0` 次 `sunset` HDR 请求；`Stage 4.11-fix` 5 张高清单图复核零瑕疵。
- **下一阶段（Stage 5 · 终极收官）**：全校 25 个活跃 GLB 高保真 WebP（`q=82–88`，招牌贴图 `≥1024–2048px`）+ Draco 14–16 bit 轻量化压制（单文件严格 `< 25 MiB`、总盘减重 ~65–70% 彻底消除连续传送显存压力）、6 组压制前后无损画质对比、构建纯净发布目录 `珠小科迎新问答\dist_pages\`（剥离 `>200 MiB` 临时备份/截图/旧 HDR）、同步 `assetProgress` 真实字节数、桌面/移动端全量实机压测与 Cloudflare Pages 公网部署准备。

---

## Stage 5（终极压制、纯净包构建与 Cloudflare Pages 公网发布）：全校 25 GLB 瘦身 78%、10 站连续传送零 OOM 与公网防刷加固（2026-12-21）

> 本阶段由 `gpt6.3astra` 完成全校 25 个活跃 GLB 高保真 16-bit Draco + WebP 压制、`dist_pages/` 白名单构建与 10 站双端实机压测，由并行 Gemini 完成最后 2% 汇总与验收拼图，总控补齐 `poster.html` 卡片内边距留白与 `functions/api/chat.js` 公网同源防盗刷加固，并完成最终五维逐像素严审 + 独立 `browser` 子代理直连 `dist_pages/` 实机核验全部 PASS。

### 1. 本阶段交付内容（23 个压缩活跃 GLB、`game/game.js`、`style.css`、`functions/api/chat.js`、`build_dist_pages.mjs`）
- **全校 25 个活跃 GLB 高保真压制（总盘 `301.93 MiB → 66.36 MiB`，瘦身 `78.02%`，`renders_stage5\compression_report.json`）**：
  - 22 栋 Hero 全部采用 16-bit Draco + WebP、均通过 Blender 重新导入校验（`no_uv_meshes: 0`），最大 Hero 仅 **`7.23 MiB`**（`zhuyuan_dorms.glb` `33.69→7.23 MiB`、`rongyuan_west_dorms.glb` `30.59→6.14 MiB`、`guoxue_building.glb` `25.99→3.34 MiB`、`intl_hotel.glb` `17.36→1.87 MiB`、`library_building.glb` `12.01→2.23 MiB`、`grad_school.glb` `12.35→1.25 MiB`）；
  - `campus-exterior.glb` 保持 **`24.69 MiB < 25 MiB`**（`45` 实例节点 / `4,813` 实例 / 全部非图片缓冲区逐字节一致）；豁免的 `zhuxiaoke.glb`（`0.74 MiB`）与 `street_furniture.glb`（`0.05 MiB`）SHA-256 零变动；
  - 6 组同机位压制前后高清对比（`renders_stage5\before_after_6pairs_sm.png`）放大盲审确认招牌/校名碑/门牌/窗框/红砖/绿瓦肉眼无损清晰、零 Z-fighting。
- **纯净公网包 `dist_pages\` 构建与体检（`build_dist_pages.mjs`、`renders_stage5\dist_audit.json`）**：
  - 严格白名单打包 **72 个活跃文件共 `77.91 MiB`**，最大单文件 **`24.69 MiB < 25 MiB`**，彻底剥离 `> 200 MiB` 备份/截图/旧 HDR/开发测试脚本；`case_issues: 0`、`missing_refs: 0`、`hardcoded_localhost: 0`、`external_cdn: 0`、`redundant: 0`；
  - 同步校准 `game/game.js` `assetProgress` 精确压后字节数；精修 `style.css` 海报页 `.poster-header` / `.poster-main` / `.character-design` 圆角留白；为 `functions/api/chat.js` 补强公网 `Origin / Referer` 同源防盗刷拦截、单 IP `15 req / 60s` 限流与 `max_tokens: 450` 输出封顶。

### 2. 总控五维验收结果与公网部署
- **双端连续传送压测零 OOM（`renders_stage5\runtime.json`）**：桌面 `1920×1080` 高画质连续传送 10 站（`309` 请求、`gtao_enabled: true`）与手机 `390×844` 连续传送 10 站（`321` 请求、`hud_overlap_count: 0`）均 `0` Console/Page Error、`0` 纹理/请求失败、`0` WebGL Context Lost、`0` `sunset` HDR 请求；`node test_phase6_rag.mjs` **24/24 全通过**；`nav_check.json` 31/31 地标 465/465 对全连通。
- **独立 `browser` 子代理直连 `dist_pages/` 核验**：实测高画质加载、图书馆/国学院/南一门/东门连续传送（13 个压缩 GLB + 1 个 HDR 全部 HTTP 200）、AI 抽屉“快递在哪”触发南二门 A* 导航及 `poster.html` 留白与对比度，全程 `0` 报错。
- **公网发布（✅ 已上线 Cloudflare Pages HTTPS）**：已通过 `wrangler pages deploy` 将 `dist_pages/`（71 静态资产）与 `functions/api/chat.js` 编译部署至项目 `zcst-campus-3d`，公网直达入口：`https://zcst-campus-3d.pages.dev/game/`（海报页 `/poster`、问答页 `/`），边缘实弹核验静态/GLB HTTP 200 及 `/api/chat` 跨源 `403 forbidden_origin` 防刷生效；同步生成 `574×574` 高容错体验二维码（`renders_stage5\zcst_campus_3d_qrcode.png`）、课程最终报告与更新版 `README.md`。
