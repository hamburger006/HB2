# AI 自动修图软件（MVP）

一款「一键自动修图」**多用户网页应用**：手机号注册登录后，即可智能擦除、抠图、放大、增强、文生图，或用自然语言指令修改图片。分**客户端**（普通用户）与**管理员端**（用户管理）。

基于开源项目二次改造：核心能力复用 `rembg`（MIT）、`Real-ESRGAN`（BSD-3）、`diffusers`（Apache-2.0）等，以自研的**统一模型接口层**把这些能力解耦注册，实现懒加载与优雅降级。

---

## 用户认证

- **手机号注册 / 登录**：所有修图功能需登录后才能使用（未登录调用 API 返回 401）。
- **短信验证码**：MVP 阶段为**模拟验证码**——点「获取验证码」后，验证码直接显示在页面上（开发模式），接入真实短信服务时只需替换 `auth.send_code` 的实现。
- **两种角色**：
  - 客户端（普通用户）：注册登录后使用全部修图功能；
  - 管理员端：登录后可见「用户管理」入口，可查看用户列表、删除用户、查看统计。
- **模型管理权限**：管理员可在「模型管理」里添加 API 模型（**Base URL / API Key / 模型名称**）；普通用户只能查看并**选择**已有模型，无法添加/删除。
- **默认管理员**（首次启动自动创建）：
  - 手机号：`13800000000`　密码：`admin123`
  - 可用环境变量 `AI_RETOUCH_ADMIN_PHONE` / `AI_RETOUCH_ADMIN_PASSWORD` 修改。
- 用户数据存于 SQLite（`data/users.db`），密码 pbkdf2 加盐哈希存储。

---

## 功能清单（MVP）

| 能力 | 说明 | 依赖 | GPU | 处理方式 |
|---|---|---|---|---|
| 🎞 滤镜预设 | 9 款（日系清新/胶片/黑白/暖阳等） | 无 | 否 | **纯前端本地（Canvas）** |
| 🌄 场景预设 | 6 款（美食/夜景/人像/风景/逆光等） | 无 | 否 | **纯前端本地（Canvas）** |
| 👤 人像美化 | 祛除瑕疵/皮肤调整（可用），面部重塑等预留 | Pillow | 否 | 后端（支持框选局部） |
| ✨ 画质增强 | 亮度/对比度/饱和度/锐化 | Pillow | 否 | 后端 |
| 🫥 一键抠图 | 主体识别去背景 | rembg | 否 | 后端 |
| 🔍 超分放大 | 2x/4x 放大增强清晰度 | realesrgan + torch | 推荐 | 后端 |
| 🧽 智能擦除 | 涂抹/框选水印、路人、瑕疵，AI 补全 | diffusers + torch | 是 | 后端 |
| 🎨 文生图 | 文字生成图片（SD1.5，可切 SDXL） | diffusers + torch | 是 | 后端 |
| 💬 指令编辑 | 自然语言改图（可框选局部 + 指令） | diffusers + torch | 是 | 后端 |
| 🧩 模型管理 | API 模型接入：管理员添加（Base URL / API Key / 模型名），用户选择 | — | — | 后端 |

> **本地化说明**：滤镜预设、场景预设为**纯前端本地实现**（Canvas 像素处理），选中即实时预览，完全不走后端、不依赖任何 AI 模型。点「应用效果并继续」可把滤镜结果固化为当前图，之后可继续做 AI 局部调整（框选 + 指令），形成完整工作流。

> **框选说明**：矩形框选用于 **AI 模型工具**（指令编辑、人像美化）——框选图片某区域 + 输入指令，AI 只对框内做局部调整，结果自动贴回原图。工具栏「🖌 框选重绘」按钮可一键进入框选重绘模式（拖矩形松开即选定，点「生成预览」重绘框内）；擦除另支持涂抹蒙版。

> **视图操作**：图片支持放大/缩小/移动——滚轮缩放（以鼠标为中心）、`+`/`−`/`重置` 按钮缩放、按住 `空格`+左键 或 鼠标中键 拖拽平移。

## 目录结构

```
ai-retouch/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # 路径/设备配置
│   │   ├── model_registry.py    # 模型接口层（核心抽象）
│   │   ├── engines/             # 7 个能力实现
│   │   │   ├── enhance.py
│   │   │   ├── remove_bg.py
│   │   │   ├── upscale.py
│   │   │   ├── inpaint.py
│   │   │   ├── text2img.py
│   │   │   └── instruct_edit.py
│   │   └── routes/              # HTTP 接口
│   │       ├── models.py        # /api/models 状态查询
│   │       └── tasks.py         # 各功能执行端点
│   └── requirements.txt
└── frontend/                    # 单页 Web UI
    ├── index.html
    ├── style.css
    └── app.js
```

## 快速开始

### 1. 安装核心依赖（必装）

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. 启动

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

浏览器打开 <http://localhost:8000> 即可使用。

> **不装任何 AI 依赖也能启动**：画质增强立即可用；其余能力会在顶部「模型状态」栏显示「缺依赖」，调用时返回清晰提示。

### 3. 按需安装 AI 能力

```bash
# 抠图（CPU 可跑）
pip install rembg onnxruntime

# 超分（推荐 GPU，需先装 torch）
pip install torch --index-url https://download.pytorch.org/whl/cu121
pip install realesrgan basicsr

# 文生图 / 擦除 / 指令编辑（需 GPU）
pip install diffusers transformers accelerate safetensors
```

各模型会在**首次调用时自动下载**到 `models/` 目录（可用环境变量 `AI_RETOUCH_MODELS_DIR` 改路径）。

## 硬件要求

| 能力 | 最低 | 推荐 |
|---|---|---|
| 增强 / 抠图 | CPU | CPU |
| 超分 | CPU（慢） | NVIDIA 6GB+ |
| 擦除 / 文生图 / 指令编辑 | NVIDIA 6GB | NVIDIA 8–12GB |

## API 一览

> **鉴权**：除 `/api/health`、`/api/auth/*` 外，其余接口均需登录（请求头 `Authorization: Bearer <token>`）；`/api/admin/*` 需管理员权限。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查（公开） |
| POST | `/api/auth/send-code` | 发送验证码（公开，dev 模式返回 code） |
| POST | `/api/auth/register` | 注册（phone + code + password） |
| POST | `/api/auth/login` | 登录（phone + password） |
| GET | `/api/auth/me` | 当前用户信息 |
| POST | `/api/auth/logout` | 退出登录 |
| GET | `/api/admin/users` | 管理员：用户列表 |
| DELETE | `/api/admin/users/{id}` | 管理员：删除用户 |
| GET | `/api/admin/stats` | 管理员：统计 |
| GET | `/api/models` | 列出所有能力状态 |
| POST | `/api/models/{id}/load` | 预加载模型 |
| POST | `/api/models/{id}/unload` | 卸载模型释放显存 |
| POST | `/api/enhance` | 画质增强 |
| POST | `/api/remove-bg` | 抠图 |
| POST | `/api/upscale` | 超分 |
| POST | `/api/inpaint` | 智能擦除（image + mask 涂抹，或 x/y/w/h 框选） |
| POST | `/api/text2img` | 文生图 |
| POST | `/api/instruct-edit` | 指令编辑（image + prompt，可选 x/y/w/h 框选局部） |
| POST | `/api/portrait` | 人像美化（image + action，可选 x/y/w/h 框选局部） |
| POST | `/api/filter` | 滤镜（后端备用 API；前端已本地化，不调用） |
| POST | `/api/scene` | 场景（后端备用 API；前端已本地化，不调用） |
| GET | `/api/filters` / `/api/scenes` / `/api/portrait/actions` | 预设/子项列表 |
| GET/POST/DELETE | `/api/custom-models` | 自定义模型增删查 |

> **框选局部处理**：`inpaint`、`instruct-edit`、`portrait` 三个接口支持可选 `x/y/w/h` 参数，传入即只对框内区域做 AI 处理、结果自动贴回原图。

## 二次开发说明

新增一个 AI 能力只需三步（以「抠图」为例）：

1. 在 `engines/` 下新建模块，定义 `_load()` 和 `_run()`；
2. 用 `Engine(...)` 描述依赖与硬件需求，`ModelRegistry.register(...)` 注册；
3. 在 `routes/tasks.py` 的 `_dispatch` 里加一行映射。

模型接口层已统一处理懒加载、线程安全、依赖检测与状态查询，新增能力无需改动核心框架。

## 已知取舍（对应调研结论）

- 人脸修复未纳入：GFPGAN/CodeFormer 为非商用协议，商用需另授权。
- 指令编辑 MVP 用 InstructPix2Pix（轻量）；Step1X-Edit（SOTA，需 48GB+ 显存）通过环境变量 `AI_RETOUCH_EDIT_BACKEND` 预留切换接口。
- 文生图默认 SD1.5，可用 `AI_RETOUCH_T2I_MODEL` 切 SDXL。
