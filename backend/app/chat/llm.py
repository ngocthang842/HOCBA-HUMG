from typing import Optional
import httpx

from app.core.config import settings


async def generate_staff_ai_text(prompt: str, context_data: str) -> Optional[str]:
    """Optional Gemini call strictly for staff advanced AI mode (text-only, no PII/CCCD/images)."""
    if not settings.GEMINI_API_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={settings.GEMINI_API_KEY}"
    body = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Bạn là trợ lý nghiệp vụ tuyển sinh Đại học Mỏ - Địa chất (MDA). "
                            "Chỉ sử dụng số liệu trong ngữ cảnh sau, viết bằng tiếng Việt trang trọng, ngắn gọn.\n\n"
                            f"DỮ LIỆU ĐỐI CHIẾU:\n{context_data}\n\nYÊU CẦU:\n{prompt}"
                        )
                    }
                ]
            }
        ]
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=body)
            if resp.status_code == 200:
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None
    return None
