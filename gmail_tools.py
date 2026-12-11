import email
from email.header import decode_header
from email.mime.text import MIMEText
import imaplib
import os
import smtplib


def _decode_str(value: str | None) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    decoded = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return "".join(decoded)


def _get_gmail_creds() -> tuple[str, str]:
    addr = os.getenv("GMAIL_ADDRESS", "").strip()
    pwd = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    if not addr or not pwd:
        raise ValueError(
            "Gmail ulanmagan: .env faylida GMAIL_ADDRESS va GMAIL_APP_PASSWORD ko'rsatilmagan."
        )
    return addr, pwd


def get_recent_emails(limit: int = 5, unread_only: bool = True) -> str:
    """Gmail'dagi oxirgi xatlarni o'qiydi.

    Args:
        limit: Nechta xatni o'qish (standart: 5).
        unread_only: Faqat o'qilmagan xatlarni olish (standart: True).
    """
    try:
        addr, pwd = _get_gmail_creds()
        with imaplib.IMAP4_SSL("imap.gmail.com") as mail:
            mail.login(addr, pwd)
            mail.select("inbox")
            criteria = "UNSEEN" if unread_only else "ALL"
            status, messages = mail.search(None, criteria)
            if status != "OK" or not messages[0]:
                return "Yangi xatlar topilmadi."

            msg_ids = messages[0].split()[-limit:]
            results = []
            for msg_id in reversed(msg_ids):
                _, data = mail.fetch(msg_id, "(RFC822)")
                raw = data[0][1]
                msg = email.message_from_bytes(raw)
                subject = _decode_str(msg.get("Subject"))
                sender = _decode_str(msg.get("From"))
                date = msg.get("Date", "")
                results.append(f"• Kimdan: {sender}\n  Mavzu: {subject}\n  Sana: {date}")
            return "\n\n".join(results)
    except Exception as exc:
        return f"Gmail o'qishda xatolik: {exc}"


def send_email(to_address: str, subject: str, body: str) -> str:
    """Gmail orqali xat yuboradi.

    Args:
        to_address: Qabul qiluvchining email manzili.
        subject: Xat mavzusi.
        body: Xat matni.
    """
    try:
        addr, pwd = _get_gmail_creds()
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = addr
        msg["To"] = to_address

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(addr, pwd)
            server.send_message(msg)
        return f"Xat muvaffaqiyatli yuborildi: {to_address}"
    except Exception as exc:
        return f"Xat yuborishda xatolik: {exc}"
