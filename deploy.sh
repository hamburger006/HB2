#!/usr/bin/env bash
# ============================================================
# AI 自动修图软件 —— 服务器一键部署脚本
#
# 用法（在 Ubuntu 服务器上执行）：
#   bash deploy.sh
#
# 说明：
#   1. 自动安装 Docker（如未安装）
#   2. 从 GitHub 克隆代码（若当前目录无代码）
#   3. docker compose 一键构建并启动（含用户数据库）
# ============================================================
set -e

echo "==> [1/4] 安装 Docker（如未安装）..."
if ! command -v docker &>/dev/null; then
  curl -fsSL https://get.docker.com | sh
  systemctl enable docker && systemctl start docker
fi

if ! docker compose version &>/dev/null 2>&1; then
  echo "❌ Docker Compose 不可用，请先完成 Docker 安装后重试"
  exit 1
fi

echo "==> [2/4] 获取代码..."
if [ -f "docker-compose.yml" ]; then
  echo "    当前目录已有代码，跳过克隆"
else
  git clone https://github.com/hamburger006/HB2.git .
fi

echo "==> [3/4] 启动应用（构建 + 后台运行）..."
docker compose up -d --build

echo "==> [4/4] 检查服务状态..."
sleep 5
docker compose ps

IP=$(hostname -I 2>/dev/null | awk '{print $1}')

echo ""
echo "==========================================================="
echo "✅ 部署完成！"
echo "   本地访问：http://127.0.0.1:8000"
echo "   公网访问：http://${IP}:8000"
echo "   默认管理员：13800000000 / admin123"
echo ""
echo "⚠️  强烈建议修改默认管理员密码："
echo "   编辑 docker-compose.yml 中的 AI_RETOUCH_ADMIN_PASSWORD 后执行："
echo "   docker compose up -d"
echo ""
echo "   如需绑定域名 + HTTPS，请执行：bash setup-nginx.sh 你的域名"
echo "==========================================================="
