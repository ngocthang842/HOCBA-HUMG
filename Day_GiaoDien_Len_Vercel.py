"""
Công cụ đẩy Giao diện Next.js lên Vercel từ thư mục ASCII sạch (tránh hoàn toàn lỗi font/đường dẫn tiếng Việt của cmd.exe & Node).
Tự động lưu liên kết project .vercel để những lần chạy sau cập nhật đúng vào 1 link cố định vĩnh viễn.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent
    frontend_src = root / "frontend"
    saved_vercel_dir = frontend_src / ".vercel"

    stage_dir = Path(tempfile.gettempdir()) / "humg-xet-tuyen-hocba"
    stage_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print("  ĐẨY GIAO DIỆN WEB XÉT TUYỂN HUMG LÊN VERCEL (LINK CỐ ĐỊNH 24/7)")
    print("=" * 72)
    print("Đang chuẩn bị mã nguồn giao diện sạch...")

    # Xóa code cũ trong thư mục tạm (giữ lại .vercel nếu đã liên kết)
    for item in stage_dir.iterdir():
        if item.name == ".vercel":
            continue
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            item.unlink(missing_ok=True)

    # Khôi phục cấu hình .vercel từ thư mục gốc nếu có
    if saved_vercel_dir.exists() and not (stage_dir / ".vercel").exists():
        shutil.copytree(saved_vercel_dir, stage_dir / ".vercel", dirs_exist_ok=True)

    skip_names = {"node_modules", ".next", ".vercel", "tsconfig.tsbuildinfo"}
    for item in frontend_src.iterdir():
        if item.name in skip_names:
            continue
        dest = stage_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest)

    npx_bin = shutil.which("npx.cmd") or shutil.which("npx") or "npx.cmd"

    # 1. Tự động kiểm tra đăng nhập Vercel; nếu chưa có tài khoản trên máy thì tự mở trình duyệt đăng nhập
    who = subprocess.run(
        [npx_bin, "--yes", "vercel", "whoami"],
        cwd=str(stage_dir),
        capture_output=True,
        text=True,
    )
    if who.returncode != 0:
        print("\n[BƯỚC 1/2] Chưa đăng nhập Vercel trên máy này -> Đang mở trình duyệt đăng nhập...")
        print(" -> Chọn 'Continue with GitHub' (hoặc Google/Email) bằng phím mũi tên + Enter,")
        print("    sau đó bấm Confirm / Authorize trên trình duyệt web nhé!\n")
        login_ret = subprocess.call([npx_bin, "--yes", "vercel", "login"], cwd=str(stage_dir))
        if login_ret != 0:
            print("Chưa hoàn tất đăng nhập Vercel. Hãy chạy lại file này sau khi đăng nhập.")
            return

    print("\n[BƯỚC 2/2] Đang tự động đóng gói & triển khai lên Vercel Production (--yes)...")
    ret = subprocess.call([npx_bin, "--yes", "vercel", "--prod", "--yes"], cwd=str(stage_dir))

    # Đồng bộ ngược thư mục .vercel về project gốc để lần sau đẩy 1 chạm không hỏi lại
    if (stage_dir / ".vercel").exists():
        shutil.copytree(stage_dir / ".vercel", saved_vercel_dir, dirs_exist_ok=True)

    print("\n" + "=" * 72)
    if ret == 0:
        print("HOÀN TẤT! Hãy copy đường link Production: https://...vercel.app ở dòng trên.")
        print("Link đó mở 24/7 kể cả khi bạn tắt máy — gửi thầy & in vào báo cáo được ngay!")
    else:
        print(f"Lệnh Vercel kết thúc với mã {ret}. Nếu chưa đăng nhập xong, hãy chạy lại file này.")
    print("=" * 72)


if __name__ == "__main__":
    main()
