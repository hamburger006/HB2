#!/usr/bin/env bash
# ============================================================
# 配置 Nginx 反向代理 + HTTPS（需先运行 deploy.sh）
#
# 用法（在 Ubuntu 服务器上执行）：
#   bash setup-nginx.sh 你的域名.com
#
# 前提：域名已解析到本服务器公网 IP（A 记录），且备案已通过。
# ============================================================
set -e

DOMAIN="${1:?用法: bash setup-nginx.sh 你的域名.com}"

echo "==> [1/4] 安装 Nginx 与 Certbot..."
apt-get update
apt-get install -y nginx certbot python3-certbot-nginx

echo "==> [2/4] 写入 Nginx 反向代理配置..."
cat > /etc/nginx/sites-available/ai-retouch <<EOF
server {
    listen 80;
    server_name ${DOMAIN};
    client_max_body_size 50m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
EOF

ln -sf /etc/nginx/sites-available/ai-retouch /etc/nginx/sites-enabled/ai-retouch
rm -f /etc/nginx/sites-enabled/default

echo "==> [3/4] 校验并重载 Nginx..."
nginx -t
systemctl reload nginx

echo "==> [4/4] 申请 HTTPS 证书（Let's Encrypt）..."
certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos --register-unsafely-without-email --redirect

echo ""
echo "==========================================================="
echo "✅ 完成！现在可通过 https://${DOMAIN} 访问"
echo "==========================================================="
