import json
import os
from datetime import datetime

JOURNAL_PATH = os.getenv("ERROR_JOURNAL_PATH", "error_journal.json")


def _load_journal() -> list[dict]:
    if not os.path.exists(JOURNAL_PATH):
        return []
    try:
        with open(JOURNAL_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def log_mistake(
    subject: str,
    topic: str,
    reason: str,
    question_snippet: str = "",
) -> str:
    """Foydalanuvchi tuzatgan test xatosini jurnalga saqlaydi."""
    entries = _load_journal()
    entries.append(
        {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "subject": subject.strip() or "Umumiy",
            "topic": topic.strip() or "Noma'lum",
            "reason": reason.strip(),
            "question_snippet": question_snippet[:200].strip(),
        }
    )
    # Oxirgi 50 ta xatoni saqlab qolamiz
    entries = entries[-50:]
    with open(JOURNAL_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
    return "Xato jurnalga saqlandi. Keyingi testlarda bu tuzoqdan ehtiyot bo'laman."


def get_recent_mistakes_context(limit: int = 5) -> str:
    """Oxirgi xatolarni promptga qo'shish uchun matn ko'rinishida qaytaradi."""
    entries = _load_journal()[-limit:]
    if not entries:
        return ""
    lines = ["Oldingi testlarda uchragan xatolar (takrorlama!):"]
    for item in entries:
        lines.append(
            f"- [{item.get('subject')}] {item.get('topic')}: {item.get('reason')}"
        )
    return "\n".join(lines)
