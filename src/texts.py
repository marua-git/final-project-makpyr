"""Short everyday phrases for Block A text cards and the fixed question wording.

All phrases were written for this project (no copied texts). The three languages
carry the same 24 meanings, so card length and content are comparable across
languages. Kazakh phrases use the letters ә, ғ, қ, ң, ө, ұ, ү, һ, і on purpose:
these are the letters ML Kit Latin OCR cannot read (spec problem 1).
"""

# kind -> list of (en, ru, kz); kind sets the card style (sign, menu, label, document)
PHRASES = {
    "sign": [
        ("Pharmacy open 24 hours", "Аптека работает круглосуточно", "Дәріхана тәулік бойы жұмыс істейді"),
        ("Exit only", "Только выход", "Тек шығу үшін"),
        ("Caution: slippery floor", "Осторожно, скользкий пол", "Абайлаңыз, еден тайғақ"),
        ("No smoking", "Курение запрещено", "Темекі шегуге тыйым салынады"),
        ("Bus stop", "Остановка автобуса", "Автобус аялдамасы"),
        ("Push the door", "Толкните дверь", "Есікті итеріңіз"),
        ("Staff only", "Только для персонала", "Тек қызметкерлерге арналған"),
        ("Elevator out of service", "Лифт не работает", "Лифт жұмыс істемейді"),
    ],
    "menu": [
        ("Green tea 450 tg", "Зелёный чай 450 тг", "Көк шай 450 тг"),
        ("Chicken noodle soup", "Куриный суп с лапшой", "Тауық еті қосылған кеспе"),
        ("Breakfast until 11:00", "Завтрак до 11:00", "Таңғы ас сағат 11:00-ге дейін"),
        ("Coffee of the day", "Кофе дня", "Күннің кофесі"),
        ("Apple pie with ice cream", "Яблочный пирог с мороженым", "Балмұздақ қосылған алма бәліші"),
        ("Lunch set 2500 tg", "Комплексный обед 2500 тг", "Кешенді түскі ас 2500 тг"),
    ],
    "label": [
        ("Milk 2.5% fat, 1 litre", "Молоко 2,5% жирности, 1 литр", "Сүт, майлылығы 2,5%, 1 литр"),
        ("Best before 12.03.2027", "Годен до 12.03.2027", "Жарамдылық мерзімі 12.03.2027 дейін"),
        ("Keep refrigerated", "Хранить в холодильнике", "Тоңазытқышта сақтаңыз"),
        ("Shake well before use", "Перед употреблением взбалтывать", "Қолданар алдында шайқаңыз"),
        ("Store in a dry place", "Хранить в сухом месте", "Құрғақ жерде сақтаңыз"),
    ],
    "document": [
        ("Furniture shop, second floor", "Мебельный магазин, второй этаж", "Жиһаз дүкені, екінші қабат"),
        ("Meeting moved to Friday", "Собрание перенесено на пятницу", "Жиналыс жұмаға ауыстырылды"),
        ("Library closes at 18:00", "Библиотека закрывается в 18:00", "Кітапхана сағат 18:00-де жабылады"),
        ("Return books by Monday", "Вернуть книги до понедельника", "Кітаптарды дүйсенбіге дейін қайтарыңыз"),
        ("Wi-Fi password at reception", "Пароль от Wi-Fi у администратора", "Wi-Fi құпиясөзі әкімшіде"),
    ],
}

LANGS = ("en", "ru", "kz")

# Fixed question wording per query type and language (kz only for reading text:
# macOS has no Kazakh TTS voice, so Block B and ASR use ru/en only).
QUESTIONS = {
    "read_text": {"en": "What is written here?", "ru": "Что здесь написано?", "kz": "Мұнда не жазылған?"},
    "what_is": {"en": "What is in front of me?", "ru": "Что передо мной?"},
    "count": {"en": "How many are there?", "ru": "Сколько их?"},
    "purpose": {"en": "What is it used for?", "ru": "Для чего это используют?"},
}

# One system prompt for every VLM call: mirrors NFR-07 (short answer for the glasses display).
SYSTEM_PROMPT = (
    "You are the assistant inside smart glasses. Reply in the language of the user's question. "
    "Keep the answer short: at most 120 characters. "
    "If asked what is written, reply with the exact text only."
)

KAZAKH_LETTERS = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")


def phrase_table():
    """Flat list of dicts: text_id, kind, lang, text (one entry per phrase per language)."""
    rows = []
    n = 0
    for kind, items in PHRASES.items():
        for triple in items:
            n += 1
            for lang, text in zip(LANGS, triple):
                rows.append({"text_id": f"t{n:02d}", "kind": kind, "lang": lang, "text": text})
    return rows
