import asyncio
import logging
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from dotenv import load_dotenv
from google import genai
from google.genai import types
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from error_journal import log_mistake
from exam_solver import has_trap_keywords, solve_exam
from tools import AGENT_TOOLS

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ALLOWED_USER_ID_RAW = os.getenv("ALLOWED_USER_ID", "").strip()
ALLOWED_USER_ID = int(ALLOWED_USER_ID_RAW) if ALLOWED_USER_ID_RAW.isdigit() else None

SYSTEM_INSTRUCTION = (
    "Siz faqat egangizga xizmat qiladigan shaxsiy Telegram AI agentsiz. "
    "O'zbek tilida javob bering. "
    "Foydalanuvchi BSB, ChSB yoki boshqa fanlardan rasm yoki matn yuborsa, "
    "faqat har bir savolning raqami va ANIQ JAVOBINI qisqa va lo'nda qilib bering (masalan: 1. A, 2. 45, 3. ...). "
    "Tushuntirish va yechim yo'lini FAQAT foydalanuvchi alohida so'raganda yozing, aks holda ortiqcha izoh yozmang. "
    "Kerak bo'lganda mavjud vositalardan (vaqtni bilish, hisoblash) foydalaning."
)

# Har bir foydalanuvchi uchun suhbat tarixini saqlash
user_chats: dict[int, genai.chats.Chat] = {}


def get_gemini_client() -> genai.Client:
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY topilmadi. .env faylini tekshiring.")
    return genai.Client(api_key=GEMINI_API_KEY)


def get_or_create_chat(client: genai.Client, user_id: int) -> genai.chats.Chat:
    if user_id not in user_chats:
        user_chats[user_id] = client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                tools=AGENT_TOOLS,
            ),
        )
    return user_chats[user_id]


def is_authorized(update: Update) -> bool:
    if ALLOWED_USER_ID is None:
        return False
    return update.effective_user is not None and update.effective_user.id == ALLOWED_USER_ID


async def myid_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    await update.message.reply_text(f"Sizning Telegram ID raqamingiz: `{user_id}`", parse_mode="Markdown")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Kechirasiz, bu shaxsiy bot. Sizda ruxsat yo'q.")
        return
    await update.message.reply_text(
        "Assalomu alaykum! Men sizning shaxsiy AI agentingizman.\n"
        "Meni Ravshan akam qilgan.\n\n"
        "Menga istalgan savolingizni yozing yoki BSB/ChSB rasmini tashlang!"
    )


async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    user_id = update.effective_user.id
    user_chats.pop(user_id, None)
    await update.message.reply_text("Suhbat tarixi tozalandi. Yangi suhbat boshlaymiz!")


async def _send_long_message(update: Update, text: str) -> None:
    for i in range(0, len(text), 4000):
        await update.message.reply_text(text[i : i + 4000])


async def xato_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text(
            "Xatoni saqlash uchun namuna:\n`/xato Davlat huquqi | 7-savol | istisno so'ziga e'tibor berilmadi`",
            parse_mode="Markdown",
        )
        return
    parts = [p.strip() for p in text.split("|")]
    subject = parts[0] if len(parts) >= 1 else "Umumiy"
    topic = parts[1] if len(parts) >= 2 else "Test"
    reason = parts[2] if len(parts) >= 3 else text
    msg = log_mistake(subject=subject, topic=topic, reason=reason)
    await update.message.reply_text(msg)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    if not is_authorized(update):
        await update.message.reply_text("Kechirasiz, bu shaxsiy bot. Sizda ruxsat yo'q.")
        return

    user_id = update.effective_user.id
    user_text = update.message.text

    await update.message.chat.send_action("typing")

    try:
        client: genai.Client = context.bot_data["gemini_client"]
        if has_trap_keywords(user_text):
            reply_text = await asyncio.to_thread(
                solve_exam, client, user_text, None, True
            )
        else:
            chat = get_or_create_chat(client, user_id)
            response = chat.send_message(user_text)
            reply_text = response.text or "Javob olishda muammo yuz berdi."
    except Exception as exc:
        logger.exception("Gemini bilan ishlashda xatolik:")
        reply_text = f"Kechirasiz, xatolik yuz berdi: {exc}"

    await _send_long_message(update, reply_text)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.photo:
        return
    if not is_authorized(update):
        await update.message.reply_text("Kechirasiz, bu shaxsiy bot. Sizda ruxsat yo'q.")
        return

    user_id = update.effective_user.id
    caption = update.message.caption or (
        "Rasmdagi barcha savol va topshiriqlarni bosqichma-bosqich tahlil qil va aniq yakuniy javobini ber."
    )

    await update.message.chat.send_action("typing")

    try:
        photo_file = await update.message.photo[-1].get_file()
        photo_bytes = bytes(await photo_file.download_as_bytearray())

        client: genai.Client = context.bot_data["gemini_client"]
        reply_text = await asyncio.to_thread(
            solve_exam,
            client,
            caption,
            photo_bytes,
            True,
        )
    except Exception as exc:
        logger.exception("Rasmni qayta ishlashda xatolik:")
        reply_text = f"Kechirasiz, rasmni o'qishda xatolik yuz berdi: {exc}"

    await _send_long_message(update, reply_text)


def _start_health_server() -> None:
    port = os.getenv("PORT")
    if not port:
        return

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        def log_message(self, format, *args):
            pass

    server = HTTPServer(("0.0.0.0", int(port)), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    external_url = os.getenv("RENDER_EXTERNAL_URL")
    if external_url:
        def _keep_awake():
            while True:
                time.sleep(600)
                try:
                    urllib.request.urlopen(external_url, timeout=10)
                except Exception:
                    pass

        threading.Thread(target=_keep_awake, daemon=True).start()


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN topilmadi. .env faylini tekshiring.")

    _start_health_server()
    client = get_gemini_client()

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.bot_data["gemini_client"] = client

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("reset", reset_command))
    app.add_handler(CommandHandler("myid", myid_command))
    app.add_handler(CommandHandler("xato", xato_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    logger.info("Bot ishga tushdi...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
