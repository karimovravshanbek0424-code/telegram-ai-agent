# Telegram AI Agent (Python + Gemini)

Bu loyiha `python-telegram-bot` va Google `google-genai` SDK yordamida yaratilgan AI agentdir. Agent suhbat tarixini eslab qoladi va vositalardan (tools) foydalana oladi.

## Imkoniyatlari
- Gemini (`gemini-2.5-flash`) asosida aqlli suhbat
- Har bir foydalanuvchi uchun alohida suhbat tarixi (`/reset` bilan tozalash mumkin)
- Ichki vositalar (`tools.py`):
  - `get_current_time` — hozirgi sana va vaqtni aniqlash
  - `calculate` — matematik ifodalarni hisoblash

## O'rnatish va ishga tushirish

1. Virtual muhit yarating va kutubxonalarni o'rnating:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. `.env.example` faylidan nusxa olib `.env` yarating va kalitlarni kiriting:
   - `TELEGRAM_BOT_TOKEN` — Telegramda `@BotFather` orqali olinadi
   - `GEMINI_API_KEY` — [Google AI Studio](https://aistudio.google.com/) dan olinadi

3. Botni ishga tushiring:
   ```powershell
   python bot.py
   ```
