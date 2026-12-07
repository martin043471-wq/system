#!/usr/bin/env python3
"""Автопилот генерации статей для Дзена (GitHub Actions -> Telegram)."""
import csv
import datetime
import json
import os
import re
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

ANTISHLAK_BASE = [
    (r"\bоднако\b", "однако"),
    (r"\bбезусловно\b", "безусловно"),
    (r"\bзатем\b", "затем"),
    (r"\bвесьма\b", "весьма"),
    (r"стоит\s+отметить", "стоит отметить"),
    (r"важно\s+понимать", "важно понимать"),
    (r"существует\s+множество", "существует множество"),
    (r"в\s+современном\s+мире", "в современном мире"),
    (r"в\s+заключение", "в заключение"),
    (r"погружа\w+\s+в\s+тему", "погружаясь в тему"),
    (r"\bданн\w+\b", "данный"),
    (r"\bявля\w+\b", "является"),
    (r"\bосуществл\w+\b", "осуществлять"),
    (r"представл\w+\s+собой", "представляет собой"),
    (r"в\s+рамках", "в рамках"),
    (r"на\s+сегодняшний\s+день", "на сегодняшний день"),
    (r"давайте\s+разбер[её]мся", "давайте разберёмся"),
    (r"как\s+известно", "как известно"),
    (r"не\s+секрет", "не секрет"),
    (r"подводя\s+итоги", "подводя итоги"),
    (r"резюмируя", "резюмируя"),
]

LITERATURSHINA = [
    (r"метод.{0,5}проб.{0,5}и.{0,5}ошибок", "методом проб и ошибок"),
    (r"горьк\w+\s+(привкус|улыбк)", "горький привкус / улыбка"),
    (r"глубок\w+\s+вздох", "глубокий вздох"),
    (r"мир\s+раскол\w+\s+над", "мир раскололся надвое"),
    (r"вселенн\w+\s+сжал\w+", "вселенная сжалась"),
    (r"что-то\s+щ[её]лкнул\w+\s+внутри", "что-то щёлкнуло внутри"),
    (r"сердце\s+(сжал|замер)\w+", "сердце сжалось/замерло"),
    (r"ком\s+(в|у)\s+горл", "ком в горле"),
    (r"мурашк\w+\s+по\s+кож", "мурашки по коже"),
    (r"до\s+глубин\w+\s+душ", "до глубины души"),
    (r"мир\s+перевернул\w+", "мир перевернулся"),
    (r"время\s+остановил\w+", "время остановилось"),
    (r"безусловн\w+\s+люб[во]", "безусловная любовь"),
    (r"преданн\w+\s+глаз", "преданные глаза"),
    (r"бра\w+\s+наш\w+\s+меньш", "братья наши меньшие"),
    (r"четвероног\w+\s+друг", "четвероногий друг"),
    (r"домашн\w+\s+любим\w+", "домашний любимец"),
    (r"пушист\w+\s+ком\w+", "пушистый комочек"),
    (r"мохнат\w+\s+ангел", "мохнатый ангел"),
    (r"лохмат\w+\s+(чудо|счасть|радост|ангел|комок)", "лохматое чудо/счастье"),
    (r"верн\w+\s+спутн", "верный спутник"),
    (r"он\s+понимает\s+без\s+слов", "он понимает без слов"),
    (r"душ[ауы]\s+в\s+шерст", "душа в шерсти"),
    (r"вернее\s+любого\s+человек", "вернее любого человека"),
    (r"лучше\s+(чем\s+)?люд\w+\s+(на\s+свете|в\s+мире)", "лучше людей на свете"),
    (r"он\s+мне\s+как\s+(сын|реб[её]н\w+)", "он мне как сын/ребёнок"),
    (r"стал\s+мо\w+\s+луч\w+\s+(света|жизн)", "стал моим лучом света"),
    (r"беззаветн\w+\s+преданн", "беззаветно преданный"),
    (r"верност[ьи]\s+до\s+последн\w+\s+вздох", "верность до последнего вздоха"),
    (r"залеч\w+\s+мо\w+\s+ран", "залечивает мои раны"),
    (r"он\s+научил\s+меня\s+любить", "он научил меня любить"),
    (r"лучш\w+\s+друг\s+человек", "лучший друг человека"),
]

SYUSU_WORDS = [
    r"лапк[аиоы]\w*",
    r"лапоньк\w*",
    r"носик[аоум]?",
    r"глазк[аиоы]\w*",
    r"мордочк[аиоу]\w*",
    r"ушк[аиоу]\w*\b",
    r"животик[аоум]?",
    r"хвостик[аоум]?",
    r"ш[её]рстк[аоиу]\w*",
    r"пушистик\w*",
    r"вкусняшк\w*",
    r"котичк[аиоу]\w*",
    r"собачушк[аиоу]\w*",
    r"кот[её]нчик[ауом]?",
]


def load_system_core():
    if os.path.exists(CORE_FILE):
        with open(CORE_FILE, "r", encoding="utf-8") as f:
            return f.read()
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


def extract_article_body(text):
    m = re.search(
        r"СТАТЬЯ:\s*\n(.*?)(?:\nПРОМПТЫ ДЛЯ ОБЛОЖЕК|\nТЕГИ|\Z)",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    return m.group(1).strip() if m else text.strip()


def split_sentences(text):
    text = re.sub(r"^###?\s+.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\.\.\.", "<E>", text)
    raw = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip().replace("<E>", "...") for s in raw if s.strip()]


def word_count(sentence):
    cleaned = re.sub(r'[«»".,!?:;()\[\]\-—–]', " ", sentence)
    return len([w for w in cleaned.split() if w.strip()])


def check_qc(text):
    em_fixed = text.count("—")
    clean = text.replace("—", "-")
    body = extract_article_body(clean)

    n = len(body)
    issues = []
    warnings = []
    ok_count = 0

    def record(status, label):
        nonlocal ok_count
        if status == "ok":
            ok_count += 1
        elif status == "warn":
            warnings.append(label)
        else:
            issues.append(label)

    # 1. Длина
    if 5000 <= n <= 8000:
        record("ok", f"длина {n}")
    elif 8000 < n <= 10000:
        record("warn", f"длина {n} зн. (норма 5000-8000)")
    else:
        record("fail", f"длина {n} зн. (норма 5000-8000)")

    # 2. Длинные тире (после автозамены = 0)
    em_left = body.count("—")
    record("ok" if em_left == 0 else "fail", f"длинные тире: {em_left}")

    # 3. Средние тире
    en_dashes = body.count("–")
    record("ok" if en_dashes <= 5 else "warn", f"средние тире: {en_dashes}")

    # 4. Диалог в кавычках-ёлочках
    quotes = re.findall(r"«[^»]+»", body)
    dialogue_pct = round(sum(len(q) for q in quotes) / max(n, 1) * 100, 1)
    if 35 <= dialogue_pct <= 40:
        record("ok", f"диалог {dialogue_pct}%")
    elif 30 <= dialogue_pct <= 45:
        record("warn", f"диалог {dialogue_pct}% (норма 35-40%)")
    else:
        record("fail", f"диалог {dialogue_pct}% (норма 35-40%)")

    # 5-7. Ритм предложений
    sents = [(word_count(s), s) for s in split_sentences(body)]
    sents = [(w, s) for w, s in sents if w > 0]
    total = max(len(sents), 1)
    sp = round(sum(1 for w, _ in sents if w <= 6) / total * 100, 1)
    mp = round(sum(1 for w, _ in sents if 7 <= w <= 10) / total * 100, 1)
    lp = round(sum(1 for w, _ in sents if w >= 11) / total * 100, 1)

    record("ok" if 30 <= sp <= 50 else "fail", f"короткие {sp}% (норма 30-50%)")
    record("ok" if 25 <= mp <= 40 else "warn", f"средние {mp}% (норма 25-40%)")
    record("ok" if 18 <= lp <= 35 else "warn", f"длинные {lp}% (норма 18-35%)")

    # 8. 3+ коротких подряд
    streak = 0
    v_short = 0
    for w, _ in sents:
        if w <= 6:
            streak += 1
            if streak == 3:
                v_short += 1
        else:
            streak = 0
    record("ok" if v_short == 0 else "fail", f"3+ коротких подряд: {v_short}")

    # 9. 2+ длинных подряд
    streak = 0
    v_long = 0
    for w, _ in sents:
        if w >= 11:
            streak += 1
            if streak == 2:
                v_long += 1
        else:
            streak = 0
    record("ok" if v_long == 0 else "fail", f"2+ длинных подряд: {v_long}")

    # 10. Антишлак / стоп-слова
    found_a = []
    for pat, name in ANTISHLAK_BASE:
        cnt = len(re.findall(pat, body, re.IGNORECASE))
        if cnt:
            found_a.append(f"{name}×{cnt}")
    record("ok" if not found_a else "fail", f"антишлак: {', '.join(found_a[:4])}")

    # 11. Литературщина
    found_l = []
    for pat, name in LITERATURSHINA:
        cnt = len(re.findall(pat, body, re.IGNORECASE))
        if cnt:
            found_l.append(f"{name}×{cnt}")
    record("ok" if not found_l else "fail", f"литературщина: {', '.join(found_l[:4])}")

    # 12. «потому что» в середине
    pc_mid = len(re.findall(r"[а-яё,]\s+потому\s+что\s+", body, re.IGNORECASE))
    record("ok" if pc_mid <= 3 else "warn", f"«потому что» в середине: {pc_mid}")

    # 13. ASCII-кавычки
    bad_q = body.count('"') + body.count("'")
    record("ok" if bad_q == 0 else "fail", f"неправильные кавычки: {bad_q}")

    # 14. Сюсюканье
    syusu = sum(len(re.findall(pat, body, re.IGNORECASE)) for pat in SYUSU_WORDS)
    if syusu <= 2:
        record("ok", f"сюсюканье: {syusu}")
    elif syusu <= 4:
        record("warn", f"сюсюканье: {syusu} (норма <=2)")
    else:
        record("fail", f"сюсюканье: {syusu} (норма <=2)")

    return clean, {
        "chars": n,
        "em_fixed": em_fixed,
        "ok": ok_count,
        "warnings": warnings,
        "issues": issues,
        "dialogue_pct": dialogue_pct,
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

    qc_details = ""
    if qc["issues"]:
        qc_details += "\n❌ Правки: " + "; ".join(qc["issues"])
    if qc["warnings"]:
        qc_details += "\n⚠️ Предупреждения: " + "; ".join(qc["warnings"])

    header = (
        f"Готова новая статья #{row['id']} ({row['category']})\n"
        f"QC 14 метрик: ✅ {qc['ok']}/14 | ⚠️ {len(qc['warnings'])} | ❌ {len(qc['issues'])}\n"
        f"Объём: {qc['chars']} зн. | Диалог: {qc['dialogue_pct']}% | Автозамена «—»: {qc['em_fixed']} | Осталось тем: {remaining}"
        f"{qc_details}\n"
        f"Файл: {out_path}{low_queue_note}\n\n"
    )
    send_telegram(header + article)
    print(f"Готово: {out_path}")


if __name__ == "__main__":
    main()
