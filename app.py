import os
import sys
from pathlib import Path

# Tối ưu luồng OpenBLAS cho PaddlePaddle trên container Linux (tránh cảnh báo OMP_NUM_THREADS=16)
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Cấu hình mặc định khi chạy trên Hugging Face ZeroGPU Space (16GB RAM)
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("OCR_PROVIDER", "paddle")
os.environ.setdefault("OCR_MODEL_VERSION", "picodet-6cls-paddle-v1.0")
os.environ.setdefault("OCR_DET_MODEL_DIR", str(BACKEND_DIR / "models" / "picodet_6cls"))
os.environ.setdefault("OCR_REC_MODEL_DIR", str(BACKEND_DIR / "models"))
os.environ.setdefault("OCR_DEVICE", "cpu")
os.environ.setdefault("STORAGE_BACKEND", "local")
os.environ.setdefault("LOCAL_STORAGE_DIR", str(BACKEND_DIR / "storage_data"))
os.environ.setdefault("AUTO_SEED_CLOUD", "true")

import gradio as gr
import spaces
import uvicorn

from app.main import app as fastapi_app


@spaces.GPU
def zerogpu_status() -> str:
    return "HUMG Transcript OCR Backend is Running"


with gr.Blocks(title="HUMG Transcript OCR Backend") as demo:
    gr.Markdown("## Hệ thống API & 3 Model OCR Học bạ (PP-PicoDet-L + PPLCNetV3)")
    out = gr.Textbox(label="Trạng thái", value="Đang hoạt động (Port 7860)")
    btn = gr.Button("Kiểm tra")
    btn.click(fn=zerogpu_status, outputs=out)

app = gr.mount_gradio_app(fastapi_app, demo, path="/")

if __name__ == "__main__":
    # LƯU Ý QUAN TRỌNG TRÊN ZEROGPU:
    # ZeroGPU tự đặt biến môi trường PORT=7861 cho worker nội bộ của nó (đã chiếm cổng 7861),
    # trong khi cổng HTTP công khai của Hugging Face Space bắt buộc là 7860!
    uvicorn.run(app, host="0.0.0.0", port=7860)
