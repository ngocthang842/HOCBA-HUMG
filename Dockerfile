FROM python:3.11-slim

# Cài đặt thư viện hệ thống cần thiết cho OpenCV, PaddlePaddle và PostgreSQL trên Debian Linux
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gcc libpq-dev libjpeg62-turbo-dev zlib1g-dev \
    libgomp1 libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Tạo user UID 1000 theo đúng chuẩn bảo mật của Hugging Face Spaces
RUN useradd -m -u 1000 user
WORKDIR /workspace

COPY --chown=user:user backend/requirements.txt /workspace/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /workspace/backend/requirements.txt

COPY --chown=user:user seed /workspace/seed
COPY --chown=user:user assets /workspace/assets
COPY --chown=user:user backend /workspace/backend

RUN mkdir -p /workspace/backend/storage_data && chown -R user:user /workspace

USER user
WORKDIR /workspace/backend

ENV PYTHONUNBUFFERED=1 \
    APP_ENV=development \
    OCR_PROVIDER=paddle \
    OCR_MODEL_VERSION=picodet-6cls-paddle-v1.0 \
    OCR_DET_MODEL_DIR=./models/picodet_6cls \
    OCR_REC_MODEL_DIR=./models \
    OCR_DEVICE=cpu \
    STORAGE_BACKEND=local \
    LOCAL_STORAGE_DIR=/workspace/backend/storage_data \
    AUTO_SEED_CLOUD=true

EXPOSE 7860

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
