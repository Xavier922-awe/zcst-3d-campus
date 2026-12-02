# 珠海科技学院 3D 写实虚拟校园 · 公网部署与大模型 Key 配置指南

> 经静态体检，`珠小科迎新问答/` 目录下全部页面与 Three.js/Draco/HDRI 资产均为 **100% 相对路径、0 硬编码 `127.0.0.1`、0 外部 CDN 依赖**；最大单文件 `game/assets/campus-exterior.glb` 仅 `12.11 MB`（远低于 Cloudflare Pages 25 MiB 单文件限制），且自带 `functions/api/chat.js` Serverless 大模型代理。

---

## 一、推荐方案：Cloudflare Pages 一键免费公网部署（绑定 GitHub）

1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com/) → 左侧菜单 **Workers & Pages** → **Create** → **Pages** → **Connect to Git**。
2. 选择 GitHub 仓库：**`Xavier922-awe/zcst-3d-campus`**，生产分支选择 **`main`**。
3. **构建配置（Build settings）** 按下表填写：
   - **Framework preset**：`None`
   - **Build command**：留空（无需编译）
   - **Build output directory（或 Root directory）**：`珠小科迎新问答`
4. 点击 **Save and Deploy**，等待约 1 分钟即可获得公网链接（`https://zcst-3d-campus.pages.dev`）：
   - 迎新海报入口：`https://<你的域名>/poster.html`
   - 3D 写实校园漫游：`https://<你的域名>/game/`
   - 独立知识库问答：`https://<你的域名>/index.html`

> **注意**：因为本仓库使用 Git LFS 托管 `.glb` 模型文件，如果在 Cloudflare Pages 构建后发现模型 404，请确认 Cloudflare Pages 构建设置中已启用或支持 LFS 拉取；最简单的零配置替代方案也可直接用 Wrangler CLI 本地推送（详见方案二）。

---

## 二、开启「AI 大模型在线」对话（可选环境变量配置）

默认不配置任何 Key 时，系统会自动静默运行在**「本地知识库模式」**（同样支持 16 地标地面导航与一键传送）。如需启用真实大模型自然语言追问：

1. 在 Cloudflare Pages 项目页进入 **Settings → Environment variables**（Production）。
2. 添加以下 3 个环境变量（支持任意 OpenAI 兼容接口，如 DeepSeek / 通义千问 / Kimi / OpenAI）：
   - `LLM_API_BASE`：例如 `https://api.deepseek.com/v1`（不要带 `/chat/completions`）
   - `LLM_API_KEY`：你的 API 密钥（仅存于服务端，前端代码零暴露）
   - `LLM_MODEL`：例如 `deepseek-chat`
3. 保存后触发一次 **Retry deployment** 生效，进入游戏按 `Q` 打开问答，左上角即会显示绿色 **`AI 大模型在线`**。

---

## 三、本机调试（含 `/api/chat` 与本地知识库）

```powershell
cd D:\珠海科技学院\人工智能导论\珠小科迎新问答
# 1. 本地模式（无 Key 自动兜底）
node dev-server.mjs

# 2. 携带大模型 Key 本地实测
$env:LLM_API_BASE="https://api.deepseek.com/v1"
$env:LLM_API_KEY="sk-你的密钥"
$env:LLM_MODEL="deepseek-chat"
node dev-server.mjs
# 浏览器访问 http://127.0.0.1:8768/game/
```
