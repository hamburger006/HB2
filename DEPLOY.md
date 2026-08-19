# 部署说明（网页联网版）

本项目是一个多用户网页应用（手机号注册登录 + 客户端/管理员端），可本地运行或部署到服务器/云平台。

## 一、本地运行（开发）

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

浏览器打开 `http://localhost:8000`。默认管理员：`13800000000` / `admin123`。

## 二、Docker 部署（推荐，生产环境）

### 1. 构建并启动

```bash
docker compose up -d --build
```

服务监听 `8000` 端口。`data/` 挂载持久化用户库，`models/` 挂载模型缓存。

### 2. 常用命令

```bash
docker compose logs -f          # 查看日志
docker compose restart          # 重启
docker compose down             # 停止
docker compose pull && docker compose up -d   # 更新
```

## 三、环境变量

| 变量 | 说明 | 默认值 |
|---|---|---|
| `AI_RETOUCH_ADMIN_PHONE` | 管理员手机号 | 13800000000 |
| `AI_RETOUCH_ADMIN_PASSWORD` | 管理员密码 | admin123 |
| `AI_RETOUCH_MODELS_DIR` | AI 模型缓存目录 | models/ |
| `AI_RETOUCH_T2I_MODEL` | 文生图模型（HF repo） | runwayml/stable-diffusion-v1-5 |
| `AI_RETOUCH_EDIT_BACKEND` | 指令编辑后端 | instruct-pix2pix |

## 四、关于 AI 能力与 GPU

- **轻量能力**（滤镜/场景/增强/人像磨皮）：纯 CPU，Docker 镜像默认即可用；
- **重能力**（抠图 rembg / 超分 / 文生图 / 擦除 / 指令编辑）：需额外安装依赖与模型，且部分需 GPU。生产环境建议使用带 NVIDIA 显卡的机器，并基于 `nvidia/cuda` 基础镜像定制 Dockerfile（按 `requirements.txt` 注释安装 torch/diffusers 等）。

## 五、上线前必改项（安全）

1. **更换管理员默认密码**：通过环境变量 `AI_RETOUCH_ADMIN_PASSWORD` 设置强密码；
2. **接入真实短信验证码**：替换 `backend/app/auth.py` 中的 `send_code()`，接入阿里云/腾讯云短信；
3. **会话持久化**：当前 token 存内存，服务重启后用户需重新登录；多实例部署时建议改为 Redis/JWT；
4. **HTTPS**：正式环境用 Nginx/Caddy 反向代理并启用 HTTPS；
5. **密钥安全**：API Key 等敏感信息建议加密存储或接入密钥管理服务。
