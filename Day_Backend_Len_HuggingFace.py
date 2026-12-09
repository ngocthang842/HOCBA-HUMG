"""
Công cụ đẩy trọn bộ Backend + 3 Model OCR (38MB) + 25 Ảnh thật lên Hugging Face Spaces (Gradio Free 16GB RAM)
chỉ bằng 1 lệnh (tự động xử lý file lớn >10MB không cần cài Git LFS thủ công).
"""
import subprocess
import sys
from pathlib import Path

try:
    from huggingface_hub import HfApi
except ImportError:
    print("Đang cài thư viện huggingface_hub...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "huggingface_hub"])
    from huggingface_hub import HfApi


def main():
    root = Path(__file__).resolve().parent
    print("=" * 70)
    print("  ĐẨY BACKEND + 3 MODEL OCR LÊN HUGGING FACE SPACES (GRADIO FREE 16GB)")
    print("=" * 70)
    default_repo = "thangwinai66/humg-ocr-backend"
    raw_repo = input(f"1. Nhập ID Space (Nhấn Enter để dùng mặc định [{default_repo}]): ").strip()
    repo_id = raw_repo or default_repo
    token = input("2. Dán Hugging Face Access Token (quyền Write, bắt đầu bằng hf_...): ").strip()

    if not repo_id or "/" not in repo_id or not token:
        print("Lỗi: Vui lòng nhập đúng định dạng username/space-name và token hf_...")
        return

    api = HfApi(token=token)

    # Tạo file README.md chuẩn cấu hình Gradio Space (Free 16GB RAM, port 7860)
    hf_readme = (
        "---\n"
        "title: HUMG Transcript OCR Backend\n"
        "emoji: 🎓\n"
        "colorFrom: blue\n"
        "colorTo: indigo\n"
        "sdk: gradio\n"
        "sdk_version: 5.29.0\n"
        "app_file: app.py\n"
        "---\n\n"
        "# HUMG Transcript 6-Class OCR & Admission API\n"
    )
    api.upload_file(
        path_or_fileobj=hf_readme.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="space",
    )

    print("Đang tải mã nguồn Backend + 3 Model + 25 ảnh thật lên Hugging Face Space...")
    api.upload_folder(
        folder_path=str(root),
        repo_id=repo_id,
        repo_type="space",
        allow_patterns=[
            "app.py",
            "packages.txt",
            "requirements.txt",
            "seed/**",
            "assets/**",
            "backend/app/**",
            "backend/models/**",
            "backend/models_artifacts/**",
            "backend/scripts/**",
            "backend/seed_images_25/**",
            "backend/alembic/**",
            "backend/alembic.ini",
            "backend/requirements.txt",
        ],
        ignore_patterns=[
            "**/__pycache__/**",
            "**/*.pyc",
            "**/*.db",
            "backend/.venv/**",
            "backend/storage_data/**",
            "README.md",
        ],
    )
    slug = repo_id.replace("/", "-").lower()
    print("\n" + "=" * 70)
    print("ĐẨY LÊN HUGGING FACE THÀNH CÔNG!")
    print(f"-> Trang quản lý Space: https://huggingface.co/spaces/{repo_id}")
    print(f"-> URL Backend điền vào Vercel (BACKEND_INTERNAL_URL): https://{slug}.hf.space")
    print("=" * 70)


if __name__ == "__main__":
    main()
