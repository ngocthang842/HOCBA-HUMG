import io
from PIL import Image, ImageOps


def normalize_document_to_jpeg(raw_bytes: bytes, max_dim: int = 2500) -> bytes:
    """
    Convert uploaded PDF (first page via pypdfium2) or image (JPG/PNG/WebP) into
    an EXIF-transposed RGB JPEG so OCR and frontend <canvas> mini-crops share exact coordinates.
    """
    if raw_bytes[:4] == b"%PDF":
        import pypdfium2 as pdfium  # type: ignore

        pdf = pdfium.PdfDocument(raw_bytes)
        if len(pdf) == 0:
            raise ValueError("Tệp PDF không có trang nào")
        page = pdf[0]
        bitmap = page.render(scale=2.0)
        pil_img = bitmap.to_pil().convert("RGB")
    else:
        pil_img = Image.open(io.BytesIO(raw_bytes))
        pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")

    w, h = pil_img.size
    if max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        pil_img = pil_img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    pil_img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()
