import io
from pathlib import Path

from fpdf import FPDF

from app.core.security import decrypt_pii, mask_cccd
from app.core.vn_text import remove_accents
from app.models.admission import AdmissionProfile, ApplicationWish


def _ascii_vn(text: str) -> str:
    """Fallback ASCII-safe Vietnamese if Unicode TTF font is unavailable."""
    # FPDF built-in Helvetica only supports latin-1; replace Vietnamese diacritics cleanly if no TTF font
    repl = (
        ("đ", "d"), ("Đ", "D"),
    )
    out = remove_accents(text)
    for a, b in repl:
        out = out.replace(a, b)
    # Preserve casing roughly by mapping word-by-word or returning latin-1 safe
    return text.encode("latin-1", "ignore").decode("latin-1") or out


def _find_unicode_font() -> str | None:
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\tahoma.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    return None


def generate_registration_pdf(profile: AdmissionProfile, wishes: list[ApplicationWish], major_names: dict[str, str]) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    font_path = _find_unicode_font()
    use_unicode = font_path is not None
    if font_path:
        pdf.add_font("UniFont", "", font_path, uni=True)
        pdf.set_font("UniFont", "", 13)
    else:
        pdf.set_font("Helvetica", "B", 13)

    def txt(s: str) -> str:
        return s if use_unicode else remove_accents(s).upper()

    pdf.cell(0, 8, txt("TRƯỜNG ĐẠI HỌC MỎ - ĐỊA CHẤT (MDA)"), ln=1, align="C")
    if use_unicode:
        pdf.set_font("UniFont", "", 11)
    else:
        pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, txt("PHIẾU ĐĂNG KÝ XÉT TUYỂN HỌC BẠ NĂM 2026"), ln=1, align="C")
    pdf.ln(4)

    cccd_plain = decrypt_pii(profile.cccd_encrypted) or ""
    phone_plain = decrypt_pii(profile.phone_encrypted) or ""

    rows = [
        f"Mã hồ sơ: {profile.profile_code or 'Nháp'}",
        f"Họ và tên: {profile.full_name}",
        f"Ngày sinh: {profile.dob}  |  Giới tính: {profile.gender}",
        f"CCCD: {mask_cccd(cccd_plain)}  |  SĐT: {phone_plain}",
        f"Email: {profile.email}",
        f"Địa chỉ: {profile.address_detail}, {profile.commune_name}, {profile.province_name}",
        f"Trường THPT lớp 12: {profile.high_school_12_name}",
        f"Khu vực ưu tiên: {profile.priority_area}  |  Đối tượng ưu tiên: {profile.priority_group}",
        f"Hạnh kiểm (10/11/12): {profile.conduct_10} / {profile.conduct_11} / {profile.conduct_12}",
        f"Trạng thái hồ sơ: {profile.status}",
    ]
    for r in rows:
        pdf.cell(0, 7, txt(r) if not use_unicode else r, ln=1)

    pdf.ln(4)
    pdf.cell(0, 8, "DANH SÁCH NGUYỆN VỌNG:" if use_unicode else "DANH SACH NGUYEN VONG:", ln=1)
    for w in wishes:
        m_name = major_names.get(w.major_code, w.major_code)
        line = f"NV{w.priority_order}: [{w.major_code}] {m_name} - Tổ hợp {w.combo_code} - Tổng: {w.total_score:.2f} ({w.probability_label})"
        pdf.cell(0, 7, line if use_unicode else remove_accents(line), ln=1)

    pdf.ln(6)
    note = "Lưu ý: Thí sinh cần đăng ký nguyện vọng trên Cổng tuyển sinh của Bộ GD&ĐT với mã trường MDA."
    pdf.multi_cell(0, 6, note if use_unicode else remove_accents(note))

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def generate_admission_letter_pdf(profile: AdmissionProfile, major_name: str) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    font_path = _find_unicode_font()
    use_unicode = font_path is not None
    if font_path:
        pdf.add_font("UniFont", "", font_path, uni=True)
        pdf.set_font("UniFont", "", 14)
    else:
        pdf.set_font("Helvetica", "B", 14)

    lines = [
        "TRƯỜNG ĐẠI HỌC MỎ - ĐỊA CHẤT (MÃ TRƯỜNG: MDA)",
        "GIẤY BÁO KẾT QUẢ SƠ TUYỂN HỌC BẠ NĂM 2026",
        "",
        f"Chúc mừng thí sinh: {profile.full_name}",
        f"Mã hồ sơ: {profile.profile_code}",
        f"Ngành đủ điều kiện trúng tuyển sớm: {major_name} ({profile.admitted_major_code})",
        f"Tổ hợp xét tuyển: {profile.admitted_combo_code} - Điểm xét tuyển: {profile.admitted_score or 0:.2f}",
        "",
        "Vui lòng xác nhận nhập học và đăng ký nguyện vọng chính thức trên Cổng Bộ GD&ĐT theo đúng thời gian quy định.",
    ]
    for line in lines:
        pdf.multi_cell(0, 8, line if use_unicode else remove_accents(line))

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()
