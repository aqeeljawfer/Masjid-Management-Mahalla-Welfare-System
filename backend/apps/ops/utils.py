import base64
import io
from zoneinfo import ZoneInfo

import qrcode
from django.conf import settings
from django.utils import timezone

COLOMBO_TZ = ZoneInfo("Asia/Colombo")


def colombo_now():
    return timezone.now().astimezone(COLOMBO_TZ)


def colombo_today():
    return colombo_now().date()


def generate_qr_png_bytes(payload: str, box_size: int = 6, border: int = 2) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_qr_data_uri(payload: str, box_size: int = 5, border: int = 2) -> str:
    encoded = base64.b64encode(generate_qr_png_bytes(payload, box_size=box_size, border=border)).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def get_mosque_metadata() -> dict[str, str]:
    return {
        "name": settings.MOSQUE_NAME,
        "address": settings.MOSQUE_ADDRESS,
        "phone": settings.MOSQUE_PHONE,
        "reg_no": settings.MOSQUE_REG_NO,
        "email": settings.MOSQUE_EMAIL,
    }
