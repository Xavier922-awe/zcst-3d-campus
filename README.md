<div align="center">

<img src="珠小科迎新问答/game/assets/zcst-emblem-red.png" alt="珠海科技学院校徽" width="92" />

# 珠海科技学院 1:1 写实 3D 虚拟校园与「珠小科」AI 数字迎新系统

**面向珠海科技学院（原吉林大学珠海学院）2026 级新生的免安装浏览器 3D 校园漫游、A* 步行寻路与混合 RAG 智能体综合服务**<br/>
*《人工智能导论》课程大作业 · 选题六（AI 综合应用创作——数字迎新方向） · 珠小科迎新组*

[![Live Demo](https://img.shields.io/badge/3D_虚拟校园_在线直开-Cloudflare_Pages-0F766E?style=for-the-badge)](https://zcst-campus-3d.pages.dev/game/)
[![Welcome Poster](https://img.shields.io/badge/迎新海报门户-Poster-C84F2B?style=for-the-badge)](https://zcst-campus-3d.pages.dev/poster)
[![RAG Assistant](https://img.shields.io/badge/珠小科_AI_问答-Portal-1B3B5A?style=for-the-badge)](https://zcst-campus-3d.pages.dev/)
[![GitHub Commits](https://img.shields.io/badge/主干提交-54+_Commits-24292F?style=for-the-badge&logo=github)](https://github.com/Xavier922-awe/zcst-3d-campus/commits/main)

</div>

---

## 🌐 公网在线体验（免安装 · 桌面 / 手机直开）

| 入口 | 公网 HTTPS 链接 | 说明 |
| --- | --- | --- |
| **3D 虚拟校园主游戏** | https://zcst-campus-3d.pages.dev/game/ | 1:1 写实校园漫游、3D 骨骼吉祥物「珠小科」、31 地标 A* 步行寻路、15 学院 5 步打卡与 AI 问答联动 |
| **迎新主视觉海报页** | https://zcst-campus-3d.pages.dev/poster | 3840×2160 东门实拍人机合成海报、方案 3「海风极简」视觉门户与一键进入 3D 校园 |
| **迎新问答门户页** | https://zcst-campus-3d.pages.dev/ | 基于珠科 2026 年官方公开资料的混合 RAG 迎新知识库问答首页（支持无 Key 本地降级） |

<div align="center">

<img src="珠科校园外景精建/renders_stage5/zcst_campus_3d_qrcode.png" alt="扫码直达 3D 虚拟校园" width="180" />

*微信 / 手机浏览器扫码直达 `https://zcst-campus-3d.pages.dev/game/`（自动适配 `390×844` 竖屏虚拟摇杆与紧凑雷达，零重叠）*

</div>

---

## ✨ 核心硬指标一览（Stage 5 封板实测）

| 维度 | 实测指标 |
| --- | --- |
| **1:1 实景建筑覆盖** | OpenStreetMap 真实经纬度底座 + **95 栋校园建筑** + **22 栋独立高精度 Hero GLB**（图书馆 360° 玻璃中庭与西立面、国学院正心楼/七层阁/328 棵竹林、五环体育馆、二楼架空露天双泳池、田径场拱顶看台、研究生院、西门绿瓦合院酒店、39 栋宿舍群、雅韵楼井字格广场、南二门混凝土快递大院等） |
| **实景采集与几何门禁** | 对标 **135 张实地实拍 + 5 段视频 + 官方 28 点位 720° 云全景 + 19 级卫星图**；`[RoadGate] = 0`、`asphalt_coplanar_faces = 0`、`bare_trees_on_hardscape = 0`、`trees_too_close_to_wall = 0`、`blue_wayfinding_gantries = 0` |
| **3D 骨骼吉祥物「珠小科」** | 原创“猪豚混合”IP → 混元 3D 多视图重建（`65.7 MiB` / 199 万面）→ Blender 重拓扑减面 + 1K PBR 重烘焙 + 15 骨骼 4 套动作（`Idle / Walk / Run / Wave`）压至 **`0.74 MiB`**（89 倍瘦身） |
| **轻量化压制与纯静态包** | 全校 **25 个活跃 GLB** 经 16-bit Draco + 分层 WebP 压制由 **`301.93 MiB → 66.36 MiB`（瘦身 `78.02%`）**，最大 Hero 仅 **`7.23 MiB`**，底座 `24.69 MiB < 25 MiB`；纯净包 `dist_pages/` **72 个文件共 `77.91 MiB`**，**零外部 CDN 依赖** |
| **AI 混合 RAG × 3D 联动** | 100% 珠科官网口径：**15 学院两批选课 + 26 类入学生活主题 + 36 张地标卡（映射 31 个 3D 寻路地标）**；`549` 节点 / `623` 边 A* 全校 `465/465` 对全连通；`test_phase6_rag.mjs` **24/24 全通过**；Cloudflare Function `/api/chat` 启用同源防刷（`403`）、`15 req/60s` 限流、`max_tokens: 450` 与无 Key 自动降级 |
| **双端压测稳定性** | 桌面 `1920×1080`（`309` 请求、`GTAO` 缩放 bug 根治）与手机 `390×844`（`321` 请求、`hud_overlap = 0`）连续传送 10 站实测 **`0` 报错、`0` OOM、`0` WebGL Context Lost** |

---

## 📸 实机成果预览

### 1. Stage 5 终版 3D 校园核心地标实机巡检（10 站连续传送压测）
![Stage 5 全校 8 核心地标实机预览](珠科校园外景精建/renders_stage5/dist_stress_8sites_sm.png)

### 2. 方案 3「海风极简 · 晴朗上午」桌面端 UI、AI 问答联动 A* 导航与通关合影纪念卡
![方案 3 海风极简桌面 UI 与 AI 导航联动](珠科校园外景精建/renders_stage4_11/ui_desktop_1920_sm.png)

### 3. 全校 25 个 GLB 16-bit Draco + WebP 压制前后 6 组同机位画质对比（瘦身 78.02%，肉眼无损）
![Stage 5 压制前后 6 组同机位画质对比](珠科校园外景精建/renders_stage5/before_after_6pairs_sm.png)

### 4. 桌面端、手机端 `390×844` 零重叠触控布局与迎新门户页实机联调
![桌面手机双端与门户页实机合集](珠科校园外景精建/renders_stage5/dist_mobile_portal_sm.png)

### 5. 3840×2160 东门实拍人机合成迎新主视觉海报
![珠海科技学院珠小科迎新主视觉海报](珠小科迎新问答/welcome-poster.png)

---

## 🧩 项目架构与目录结构

```text
zcst-3d-campus/
├── README.md                          # 项目总览、公网入口、预览图与完整更新日志
├── PROGRESS_LOG.md                    # 21 天完整阶段研发台账与五维验收门禁记录
├── PROJECT_MASTER_PLAN.md             # 项目总体架构、坐标系基准与开发规范
├── 珠小科迎新问答/                     # Web 端 3D 校园游戏 + 迎新门户 + Cloudflare Function
│   ├── index.html / poster.html       # 迎新问答首页与海风极简海报门户页
│   ├── knowledge.js / assistant.js    # 珠科官方结构化知识库（26 条目 + 36 地标 + 15 学院）与检索引擎
│   ├── functions/api/chat.js          # Cloudflare Pages Function（混合 RAG + 同源防刷 + 15 req/60s 限流）
│   ├── build_dist_pages.mjs           # 纯净白名单构建脚本（25 MiB 单文件校验 + 精确进度条校准）
│   ├── test_phase6_rag.mjs            # 24 项自动化 RAG 与 API 安全回归测试套件
│   ├── dev-server.mjs                 # 本地 HTTP + /api/chat 联调开发服务器（默认 8788 端口）
│   └── game/
│       ├── index.html / game.js / game.css  # Three.js r186 渲染管线、GTAO、A* 寻路、方案 3 UI 与纪念卡导出
│       ├── vendor/                    # 本地打包的 Three.js r186 + Draco WASM 解码器（零外链 CDN）
│       └── assets/                    # 压缩后的 25 个活跃 GLB（66.36 MiB）、晴朗上午 HDR 与官网红校徽
├── 珠科校园外景精建/                   # Blender 4.5.16 LTS Python 程序化建模工程与验收归档
│   ├── refine_campus.py               # 全校底座程序化建模与四层地面/路缘石/植被脚本
│   ├── build_extra_hero.py / ...      # 22 栋独立 Hero GLB 1:1 精建脚本与 [RoadGate] 净空校验
│   └── renders_stage4_10d ~ stage5/   # 各阶段 JSON 门禁报告与轻量化高清验收拼图
├── 珠科校园3D初版/                     # OSM 原始矢量底图与 A* 步行路网提取脚本
└── 珠小科视觉初稿/                     # 吉祥物「珠小科」6 轮文生图设定与海报合成素材
```

---

## 🚀 本地运行与公网部署

### 1. 本地预览与回归测试（需 Node.js ≥ 18）
```powershell
cd 珠小科迎新问答

# 启动本地预览服（支持 3D 校园、海报页、问答门户及 /api/chat 本地降级）
node dev-server.mjs
# 浏览器打开：
#   3D 校园：http://127.0.0.1:8788/game/index.html
#   海报页： http://127.0.0.1:8788/poster.html
#   问答页： http://127.0.0.1:8788/index.html

# 运行 24 项自动化 RAG 回归测试
node test_phase6_rag.mjs
```

### 2. 构建纯净公网包并部署到 Cloudflare Pages
```powershell
cd 珠小科迎新问答

# 按白名单构建 dist_pages/（自动校验 < 25 MiB 上限与零外链）
node build_dist_pages.mjs

# 在 dist_pages/ 内通过 Wrangler 部署（同步编译 functions/api/chat.js）
cd dist_pages
npx wrangler pages deploy . --project-name zcst-campus-3d
```
> **可选启用云端大模型增强（支持 DeepSeek / OpenAI 兼容接口）**：在 Cloudflare Pages 项目 `Settings → Variables and Secrets` 中配置 `LLM_API_BASE`（如 `https://api.deepseek.com/v1`）、`LLM_API_KEY`（加密 Secret）与 `LLM_MODEL`（如 `deepseek-chat`）即可无缝切换为云端大模型润色；未配置 Key 时自动保持 24/24 本地官方知识库零报错降级运行。

---

## 📜 版本更新日志（GitHub `main` 分支完整演进）

> 自 **2026-12-01**（`4bbf6e5`）初始化至 **2026-12-21**（`8dc694f`）终版上线，21 天累计 **53+ 次主干提交**，全部经过实景核验与门禁审计（完整逐条记录见 [Commits](https://github.com/Xavier922-awe/zcst-3d-campus/commits/main) 与 [PROGRESS_LOG.md](PROGRESS_LOG.md)）：

| 日期 | 提交哈希 | 里程碑阶段 | 核心更新内容 |
| --- | --- | --- | --- |
| 2026-12-01 | `4bbf6e5` | **Phase 1 & 4 初始化** | 初始化 3D 写实虚拟校园仓库，建立 64 套 1K PBR 底座与 Three.js 渲染基线 |
| 2026-12-01 | `1a60c99` / `61a85ee` | **Phase 2 & 5 导览上线** | 核心地标首轮 1:1 精建与 Draco/WebP 压制（6.25 MiB），上线 A* 寻路、小地图与绿化加密 |
| 2026-12-01 | `aa50a39` / `d3da846` | **Phase 6 RAG 联动** | 上线「珠小科」大模型 RAG 问答与 3D 导航/传送动作联动，首版 16/16 测试通过 |
| 2026-12-02 | `ba3a322` / `3ef425b` | **Phase 3 角色绑骨 + 写实 v2** | 完成 0.74 MiB 白海豚「珠小科」绑骨（ZCST 胸标 + 15 骨骼 + 4 套 NLA 动画），接入 GTAO/Bloom 与写实窗框 |
| 2026-12-02 | `8fcc392` / `5a7644c` | **实拍首轮对齐与 Phase 7** | 对照 24 张校园实拍精修东门景石、三大教学楼挂字与共享单车，完成首轮部署体检 |
| 2026-12-03 | `180e478` / `c681dc3` | **核心地标二轮精建** | 升级国学院、学术交流中心、五环体育馆、田径场看台、怀德楼与弘毅楼，裁剪穿建筑道路 |
| 2026-12-04 | `f05d5a5` / `ac727c4` | **构件与材质深度重构** | 重构真凹窗洞、实体栏杆与 F 键共享单车弯曲管架，升级玻璃幕墙反射与草坪宏尺度纹理 |
| 2026-12-06 | `6422eb6` / `79f6cf1` | **食堂重构与清零白盒** | 清零全校 16 栋通用白盒建筑，1:1 重构膳香园（新饭）与知味园（一饭）商铺灯箱、外摆与沿湖步道 |
| 2026-12-07 | `a9fffce` / `29a23d1` | **SSOT 对齐与弘毅楼扩建** | 对齐单一事实来源实拍档案，按 1:1 实景比例扩建弘毅楼（六教）并校准宿舍 POI 坐标 |
| 2026-12-08 | `b01758c` / `7323bdb` | **独立 Hero 与 RoadGate** | 拆分独立 Hero GLB 架构，引入 `[RoadGate]` 路网净空硬门禁与露天泳池恢复，合并协作者 PR #1 |
| 2026-12-15 | `8c2d1c1` | **路网、球场与风雨场对齐** | 对齐全校主干道路网、吉林大路西北侧 3 片蓝篮球场、正交小地图与露天风雨足球场 |
| 2026-12-18 | `f5c517c` → `77fa0eb` | **Stage 1 – Stage 3 精建** | 逐片完成图书馆/膳香园、四栋临湖教学楼（清零黑顶）、东门中轴广场与国学院/体育馆 Hero |
| 2026-12-19 | `fd76ea0` → `3bdb923` | **Stage 4 – Stage 4.8 深化** | 建成 39 栋宿舍群、图书馆 360° 玻璃中庭、五环拱顶、知味园薄荷青弧顶、四层地面反差与花岗岩路缘石 |
| 2026-12-20 | `13450f4` | **Stage 4.9 – 4.10b-fix** | 落地 3D 风吹草簇、二楼露天双泳池、南一门与知行楼、田径场 P0、国学院竹径明珠，根治 4 类穿帮 |
| 2026-12-20 | `94d145b` | **Stage 4.10c 检查点** | 建成东南运动大区、南二门、天鹅湖莲花桥、高尔夫 16 打位，同步 31 地标 A* 路网与 220m 名牌限流 |
| 2026-12-21 | `2faf6a2` | **Stage 4.10c-fix 专项精修** | 消除草坪格仔布平铺、清零贴墙/压人行道树，重构雅韵楼井字格广场与南二门混凝土快递大院 |
| 2026-12-21 | `1f1a6fa` | **Stage 4.10d 建模封板** | 清零 6 块虚假高速蓝路牌、修复东门绿篱与图书馆西立面；建成研究生院、绿瓦合院酒店与 328 棵竹林 |
| 2026-12-21 | `17e7a3a` | **Stage 4.11 UI 与 RAG** | 落地方案 3「海风极简」UI、固定晴朗上午、官网红校徽加载页、根治 GTAO 缩放纯天空 Bug，RAG 扩至 24/24 |
| 2026-12-21 | `8dc694f` | **Stage 5 压制与公网封板** | 25 个活跃 GLB 压减 78.02% 至 66.36 MiB，构建 `dist_pages/`（77.91 MiB），加固 `/api/chat` 同源防刷并正式上线 Cloudflare Pages |

---

## 👥 团队成员（珠小科迎新组）

| 成员 | 学号 | 主要职责 |
| --- | --- | --- |
| **丁湘泽**（组长） | `05260425` | 3D 总控与核心开发（总体架构、OSM/Blender 程序化建模总控、Three.js 渲染与 GTAO 修复、方案 3 UI、Stage 5 压制与公网部署） |
| **肖创铭** | `05260524` | 迎新问答与知识库（珠科 2026 官方政策核查、26 类事务与 36 张地标卡整理、混合 RAG 与 24/24 回归测试） |
| **梁子源** | `05260422` | 3D 吉祥物与视觉制作（「珠小科」IP 设定、6 轮文生图、4K 实拍合成海报、2 秒图生视频、混元 3D 重建与 0.74 MiB 骨骼绑定） |
| **杨子翀** | `05260423` | 校园 3D 实景采集与核验（135 张实地实拍与 5 段视频取证、28 点位 720° 全景与 19 级卫星图对标、地标还原度核查） |
| **吴宇泽** | `05260424` | 作品演示与报告整理（双端实机测试、纪念卡与演示动线编排、课程大作业报告统稿排版与答辩材料准备） |

---

## 📄 开源与数据声明

- 本项目为珠海科技学院《人工智能导论》课程实践作品，校园招生、选课与后勤信息均整理自珠海科技学院官方网站公开页面并附原文出处链接；具体年度入学政策请以学校最新正式通知为准。
- 校园矢量建筑与道路地理基底源自 OpenStreetMap Contributors（ODbL）；Web 端采用本地化 Three.js r186 与 Google Draco 解码器，零第三方追踪与外链依赖。
