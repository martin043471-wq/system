#!/usr/bin/env python3
"""Автопилот генерации статей для Дзена (GitHub Actions -> Telegram)."""
import csv
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
BASE_URL = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip().rstrip("/")
MODEL = (os.getenv("MODEL_NAME") or "gpt-4o-mini").strip()
TG_TOKEN = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
TG_CHAT_ID = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()

QUEUE_FILE = "topics_queue.csv"
CORE_FILE = "SYSTEM_CORE.md"
DRAFTS_DIR = "drafts"

STOP_WORDS = [
    "давайте разберёмся", "как известно", "не секрет", "подводя итоги",
    "резюмируя", "в заключение", "стоит отметить", "хвостик", "пушистик",
    "носик", "глазки", "лапоньки", "вкусняшка"
]


def load_system_core():
    if os.path.exists(CORE_FILE):
        with open(CORE_FILE, "r", encoding="utf-8") as f:
            return f.read()[:12000]
    return "Ты автор канала в Дзене о собаках. Пиши от женского лица, живо и практично."


def get_next_topic():
    with open(QUEUE_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        if row.get("status", "").strip().lower() == "todo":
            return row, rows
    return None, rows


def count_remaining_todo(rows):
    return sum(1 for r in rows if r.get("status", "").strip().lower() == "todo")


def save_queue(rows):
    with open(QUEUE_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "category", "topic", "status"])
        writer.writeheader()
        writer.writerows(rows)


def request_with_retry(req, timeout=120, attempts=3):
    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8")
        except Exception as err:
            last_err = err
            if attempt < attempts:
                time.sleep(3 * attempt)
    raise last_err


def call_llm(system_prompt, topic, category):
    if not API_KEY:
        raise RuntimeError("Не задан секрет OPENAI_API_KEY в GitHub Secrets.")
    user_prompt = (
        f"Рубрика: {category}\n"
        f"Тема и базовый ориентир: {topic}\n\n"
        "Жёсткие требования:\n"
        "- Пиши от женского лица (спокойный, живой, бытовой тон для аудитории 45+ и пожилых владельцев питомцев).\n"
        "- Объём основного текста статьи: 5 500 - 7 500 знаков.\n"
        "- НИКАКОЙ ветеринарии, диагнозов, дозировок и медицинских назначений.\n"
        "- НИКАКОГО кликбейта, длинных тире (—), канцелярита и сюсюканья.\n"
        "- НЕ выдавай вымышленные личные истории, точные суммы или статистику за реальные факты; пиши через здравый смысл, бытовые наблюдения и практические советы.\n\n"
        "Структура ответа (соблюдай точно):\n"
        "ЗАГОЛОВОК 1 (длинный, 100-130 знаков, развёрнутый и живой):\n"
        "<текст длинного заголовка>\n\n"
        "ЗАГОЛОВОК 2 (короткий, 70-90 знаков, ёмкий и понятный):\n"
        "<текст короткого заголовка>\n\n"
        "СТАТЬЯ:\n"
        "<полный текст статьи с короткими абзацами, подзаголовками и 1 коротким житейским вопросом читателям в конце>\n\n"
        "ПРОМПТЫ ДЛЯ ОБЛОЖЕК (3 варианта, реалистичное фото для Дзена, естественный свет, без текста на картинке):\n"
        "1. <промпт 1>\n"
        "2. <промпт 2>\n"
        "3. <промпт 3>\n\n"
        "ТЕГИ (3-5 штук через запятую):\n"
        "<теги>"
    )
    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
        method="POST",
    )
    raw = request_with_retry(req, timeout=120, attempts=3)
    data = json.loads(raw)
    return data["choices"][0]["message"]["content"].strip()


def check_qc(text):
    clean = text.replace("—", "-")
    low = clean.lower()
    found = [w for w in STOP_WORDS if w in low]
    return clean, {
        "chars": len(clean),
        "em_dashes": clean.count("—"),
        "stop_words": len(found),
    }


def send_telegram(text):
    if not TG_TOKEN or not TG_CHAT_ID:
        print("Telegram не настроен — пропуск отправки.")
        return
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    for i in range(0, len(text), 3800):
        chunk = text[i:i + 3800]
        data = urllib.parse.urlencode({"chat_id": TG_CHAT_ID, "text": chunk}).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        request_with_retry(req, timeout=30, attempts=3)


def main():
    row, rows = get_next_topic()
    if not row:
        print("Очередь topics_queue.csv пуста — все темы со статусом done.")
        send_telegram("Очередь topics_queue.csv пуста: все темы уже выполнены. Добавь новые темы.")
        return

    core = load_system_core()
    raw_article = call_llm(core, row["topic"], row["category"])
    article, qc = check_qc(raw_article)

    os.makedirs(DRAFTS_DIR, exist_ok=True)
    today = datetime.datetime.utcnow().strftime("%Y%m%d")
    out_path = os.path.join(DRAFTS_DIR, f"{today}_id{int(row['id']):02d}.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(article + "\n")

    row["status"] = "done"
    save_queue(rows)
    remaining = count_remaining_todo(rows)

    low_queue_note = ""
    if remaining < 4:
        low_queue_note = f"\nВнимание: в очереди осталось мало тем ({remaining} шт.) - пора пополнить topics_queue.csv.\n"

    header = (
        f"Готова новая статья #{row['id']} ({row['category']})\n"
        f"QC: {qc['chars']} зн. | Тире: {qc['em_dashes']} | Стоп-слова: {qc['stop_words']} | Осталось тем: {remaining}\n"
        f"Файл: {out_path}{low_queue_note}\n\n"
    )
    send_telegram(header + article)
    print(f"Готово: {out_path}")


if __name__ == "__main__":
    main()
