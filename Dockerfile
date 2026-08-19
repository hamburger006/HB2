FROM python:3.11-slim

# 基础系统依赖（Pillow 等）
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先装依赖，利用 Docker 层缓存
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY backend/ backend/
COPY frontend/ frontend/

WORKDIR /app/backend

# 数据/模型目录挂载点
VOLUME ["/app/backend/data", "/app/backend/models"]

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
