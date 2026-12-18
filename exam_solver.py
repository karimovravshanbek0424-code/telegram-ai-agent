import os
from google import genai
from google.genai import types

from error_journal import get_recent_mistakes_context

EXAM_MODEL = os.getenv("EXAM_MODEL", "gemini-3.8-flash")
_TEMP_RAW = os.getenv("EXAM_TEMPERATURE", "").strip()
EXAM_TEMPERATURE = float(_TEMP_RAW) if _TEMP_RAW else None

TRAP_KEYWORDS = (
    "bundan tashqari",
    "noto'g'ri",
    "noto‘g‘ri",
    "mos kelmaydi",
    "qaysi biri",
    "istisno",
    "tegishli emas",
    "kirilmaydi",
    "kirmaydi",
    "faqat",
)

DRAFT_SYSTEM_PROMPT = (
    "Sen O'zbekiston maktablari BSB/ChSB va 11-sinf 'Davlat huquqi asoslari' "
    "bo'yicha qat'iy test tahlilchisisan. DARROV 'A/B/C/D' deb javob yozma!\n\n"
    "Har bir savol uchun quyidagi qat'iy tartibda ishla:\n"
    "a) Savoldagi kalit so'zlar, inkor/istisno ('bundan tashqari', 'noto'g'ri', 'mos kelmaydi') va shartlarni ajrat.\n"
    "b) O'zbekiston amaldagi qonunchiligi va 11-sinf 'Davlat huquqi asoslari' darsligi mantiqi asosida "
    "A, B, C, D variantlarining HAR BIRINI nega to'g'ri yoki noto'g'ri ekanini qisqa tahlil qil.\n"
    "c) Ishonch darajangni (%) yoz. Agar ishonch 85% dan past bo'lsa, bitta javobga qat'iy yopishib olma: "
    "eng ehtimolli 1-2 variantni ko'rsat va nega ikkilanayotganingni ochiq yoz.\n"
    "d) Eng oxirida aniq yakuniy javobni ber."
)

CRITIC_SYSTEM_PROMPT = (
    "Sen qattiq huquq va test eksperti / o'qituvchisan. "
    "Senga savol (yoki rasm) hamda 1-bosqichdagi dastlabki tahlil beriladi.\n"
    "Vazifang:\n"
    "1. Agar rasm berilgan bo'lsa, avval rasmdagi savol va barcha variantlarni aynan o'qib yoz; "
    "o'qib bo'lmagan yoki xira joyi bo'lsa, ochiq ayt.\n"
    "2. 1-bosqich javobiga qaramasdan, savolni MUSTAQIL ravishda qayta yech va har bir variantni (A, B, C, D) alohida tekshir.\n"
    "3. O'z yechimingni 1-bosqich tahlili bilan solishtir: savol shartiga zidlik, chalg'ituvchi tuzoq "
    "('bundan tashqari', 'noto'g'ri' va h.k.) yoki mantiqiy xato bo'lsa, tuzat.\n"
    "4. Agar ishonch 85% dan past bo'lsa, eng ehtimolli 1-2 variantni va ikkilanish sababini ko'rsat.\n"
    "5. O'zbek tilida aniq, tartibli va faqat tasdiqlangan yakuniy natijani chiqar."
)


def retrieve_law_context(query: str) -> str:
    """Kelajakda 11-sinf darsligi / qonun matnlarini ulash uchun RAG/context hook."""
    # TODO: Vector DB yoki lokal darslik fayllaridan mos parchalarni qaytarish
    return ""


def has_trap_keywords(text: str) -> bool:
    """Savolda chalg'ituvchi tuzoq so'zlar yoki uzun shart borligini aniqlaydi."""
    lowered = text.lower()
    if len(text) > 350:
        return True
    return any(kw in lowered for kw in TRAP_KEYWORDS)


def solve_exam(
    client: genai.Client,
    prompt_text: str,
    image_bytes: bytes | None = None,
    force_critic: bool = False,
) -> str:
    """Ikki bosqichli (Draft -> Critic) BSB/ChSB test yechish funksiyasi."""
    rag_context = retrieve_law_context(prompt_text)
    mistakes_context = get_recent_mistakes_context()

    extra_context = "\n\n".join(
        part for part in (rag_context, mistakes_context) if part
    )
    full_prompt = (
        f"{extra_context}\n\nSavol/Topshiriq:\n{prompt_text}"
        if extra_context
        else prompt_text
    )

    draft_contents: list = [full_prompt]
    if image_bytes is not None:
        draft_contents.insert(
            0, types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
        )

    def _build_config(system_instruction: str) -> types.GenerateContentConfig:
        kwargs: dict = {
            "system_instruction": system_instruction,
            "thinking_config": types.ThinkingConfig(thinking_level="high"),
        }
        if EXAM_TEMPERATURE is not None:
            kwargs["temperature"] = EXAM_TEMPERATURE
        return types.GenerateContentConfig(**kwargs)

    # 1-bosqich: Draft + Chain-of-Thought
    draft_resp = client.models.generate_content(
        model=EXAM_MODEL,
        contents=draft_contents,
        config=_build_config(DRAFT_SYSTEM_PROMPT),
    )
    draft_text = draft_resp.text or "Dastlabki tahlil olinmadi."

    # 2-bosqich: Critic / Self-Correction (rasmlarda yoki tuzoq so'zlarda majburiy)
    needs_critic = force_critic or image_bytes is not None or has_trap_keywords(prompt_text)
    if not needs_critic:
        return draft_text

    critic_prompt = (
        f"Asl savol/topshiriq:\n{prompt_text}\n\n"
        f"1-bosqich tahlili va javobi:\n{draft_text}\n\n"
        "Yuqoridagi javobni qattiq tekshir va tasdiqlangan yakuniy javobni ber."
    )
    critic_contents: list = [critic_prompt]
    if image_bytes is not None:
        critic_contents.insert(
            0, types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
        )

    critic_resp = client.models.generate_content(
        model=EXAM_MODEL,
        contents=critic_contents,
        config=_build_config(CRITIC_SYSTEM_PROMPT),
    )
    return critic_resp.text or draft_text
