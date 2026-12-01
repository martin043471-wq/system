#!/usr/bin/env python3
"""Автопилот генерации статей для Дзена (GitHub Actions -> Telegram)."""
import csv
import datetime
import json
import os
import urllib.parse
import urllib.request

API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
MODEL = os.getenv("MODEL_NAME", "gpt-4o-mini")
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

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

def save_queue(rows):
    with open(QUEUE_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "category", "topic", "status"])
        writer.writeheader()
        writer.writerows(rows)

def call_llm(system_prompt, topic, category):
    if not API_KEY:
        raise RuntimeError("Не задан секрет OPENAI_API_KEY в GitHub Secrets.")
    user_prompt = (
        f"Рубрика: {category}\n"
        f"Тема и базовый заголовок: {topic}\n\n"
        "Жёсткие требования:\n"
        "- Пиши от женского лица (спокойный, живой, бытовой тон для аудитории 45+).\n"
        "- Объём: 5 500 - 7 500 знаков.\n"
        "- НИКАКОЙ ветеринарии, диагнозов и медицинских назначений.\n"
        "- НИКАКИХ длинных тире (—), канцелярита и сюсюканья.\n"
        "- В первой строке напиши финальный заголовок, далее пустая строка и текст статьи с короткими абзацами и подзаголовками.\n"
        "- В конце добавь 1 короткий житейский вопрос читателям для комментариев."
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
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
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
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()

def main():
    row, rows = get_next_topic()
    if not row:
        print("Очередь topics_queue.csv пуста — все темы со статусом done.")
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

    header = (
        f"Готова новая статья #{row['id']} ({row['category']})\n"
        f"QC: {qc['chars']} зн. | Тире: {qc['em_dashes']} | Стоп-слова: {qc['stop_words']}\n"
        f"Файл: {out_path}\n\n"
    )
    send_telegram(header + article)
    print(f"Готово: {out_path}")

if __name__ == "__main__":
    main()
