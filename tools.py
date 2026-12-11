from datetime import datetime
import json
import math
import os
import urllib.request
import urllib.error


def get_current_time() -> str:
    """Hozirgi sana va vaqtni qaytaradi."""
    now = datetime.now()
    return now.strftime("%Y-%m-%d %H:%M:%S")


def calculate(expression: str) -> str:
    """Matematik ifodani hisoblaydi (masalan: '2 + 2 * 5' yoki 'sqrt(16)')."""
    allowed_names = {
        k: v for k, v in math.__dict__.items() if not k.startswith("__")
    }
    allowed_names.update({"abs": abs, "round": round})
    try:
        result = eval(expression, {"__builtins__": {}}, allowed_names)
        return str(result)
    except Exception as exc:
        return f"Xatolik: {exc}"


def send_to_zapier(event_name: str, payload: str) -> str:
    """Zapier Webhook orqali tashqi ilovalarga (Google Sheets, Gmail, Notion va h.k.) ma'lumot yuboradi.

    Args:
        event_name: Hodisa nomi (masalan: 'yangi_buyurtma', 'eslatma').
        payload: Yuboriladigan matn yoki JSON ma'lumot.
    """
    webhook_url = os.getenv("ZAPIER_WEBHOOK_URL")
    if not webhook_url:
        return "Zapier ulanmagan: .env faylida ZAPIER_WEBHOOK_URL ko'rsatilmagan."

    data = json.dumps({"event": event_name, "payload": payload}).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return f"Zapier'ga yuborildi (status: {resp.status})."
    except urllib.error.URLError as exc:
        return f"Zapier'ga yuborishda xatolik: {exc}"


from gmail_tools import get_recent_emails, send_email

# Agent foydalanishi mumkin bo'lgan vositalar ro'yxati
AGENT_TOOLS = [get_current_time, calculate, send_to_zapier, get_recent_emails, send_email]
