#!/usr/bin/env python3
"""Локальный QC-проверщик статей под стандарт SYSTEM_CORE.md v5.1 (16 метрик).

Запуск:
    python qc_check.py path/to/article.txt
"""
import re
import sys

ANTISHLAK = [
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

AI_TRIGGERS = [
    (r"если\s+честно", "если честно"),
    (r"честно\s+говоря", "честно говоря"),
    (r"по\s+правде\s+сказать", "по правде сказать"),
    (r"между\s+прочим", "между прочим"),
    (r"после\s+этого", "после этого"),
    (r"в\s+тот\s+момент", "в тот момент"),
    (r"самое\s+удивительное", "самое удивительное"),
    (r"вот\s+так\s+оно\s+и\s+работает", "вот так оно и работает"),
    (r"вс[её]\s+перевернулось", "всё перевернулось"),
    (r"как\s+языковая\s+модель", "как языковая модель"),
]

ENCYCLOPEDIA_LEADS = [
    (r"многие\s+люди\s+годами", "многие люди годами"),
    (r"многие\s+владельцы\s+собак", "многие владельцы собак"),
    (r"принято\s+считать", "принято считать"),
    (r"одни\s+собаки\b", "одни собаки"),
    (r"признаются\s+читатели", "признаются читатели"),
    (r"смеются\s+владельцы", "смеются владельцы"),
    (r"каждый\s+собаковод", "каждый собаковод"),
    (r"говорят\s+эксперты", "говорят эксперты"),
]

LITERATURSHINA = [
    (r"метод.{0,5}проб.{0,5}и.{0,5}ошибок", "методом проб и ошибок"),
    (r"сердце\s+(сжал|замер)\w+", "сердце сжалось/замерло"),
    (r"ком\s+(в|у)\s+горл", "ком в горле"),
    (r"мурашк\w+\s+по\s+кож", "мурашки по коже"),
    (r"безусловн\w+\s+люб[во]", "безусловная любовь"),
    (r"преданн\w+\s+глаз", "преданные глаза"),
    (r"бра\w+\s+наш\w+\s+меньш", "братья наши меньшие"),
    (r"четвероног\w+\s+друг", "четвероногий друг"),
    (r"пушист\w+\s+ком\w+", "пушистый комочек"),
    (r"мохнат\w+\s+ангел", "мохнатый ангел"),
    (r"верн\w+\s+спутн", "верный спутник"),
    (r"душ[ауы]\s+в\s+шерст", "душа в шерсти"),
    (r"лучш\w+\s+друг\s+человек", "лучший друг человека"),
]

SYUSU_WORDS = [
    r"лапк[аиоы]\w*",
    r"носик[аоум]?",
    r"глазк[аиоы]\w*",
    r"мордочк[аиоу]\w*",
    r"ушк[аиоу]\w*\b",
    r"животик[аоум]?",
    r"хвостик[аоум]?",
    r"ш[её]рстк[аоиу]\w*",
    r"пушистик\w*",
    r"вкусняшк\w*",
]

TEMPLATE_LABELS = [
    r"^\s*(Ошибка|Шаг|Пункт|Совет)\s+\d+[\.:]",
    r"^\s*(Вывод|Итог|Плюс|Минус)\s*:",
]

DZEN_HINT_LINE = r"^\s*\[(ПОДЗАГОЛОВОК H2|ЦИТАТА / СНОСКА|СНОСКА / ВЫДЕЛИТЬ КУРСИВОМ|МЕСТО ДЛЯ ФОТО[^\]]*)\]\s*$"


def extract_section(text, start_pattern, end_patterns):
    end_re = "|".join(end_patterns)
    pattern = rf"{start_pattern}[^\n]*\n(.*?)(?:\n(?:{end_re})|\Z)"
    m = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else None


def split_sentences(text):
    clean = re.sub(r"\.\.\.", "<E>", text)
    raw = re.split(r"(?<=[.!?])\s+", clean)
    return [s.strip().replace("<E>", "...") for s in raw if s.strip()]


def word_count(sentence):
    cleaned = re.sub(r'[«»".,!?:;()\[\]\-—–]', " ", sentence)
    return len([w for w in cleaned.split() if w.strip()])


def find_patterns(text, patterns):
    found = []
    for pat, name in patterns:
        cnt = len(re.findall(pat, text, re.IGNORECASE))
        if cnt:
            found.append(f"{name} x{cnt}")
    return found


def check_article(full_text):
    titles_block = extract_section(
        full_text,
        r"(?:###\s*1\.\s*)?5\s+ЗАГОЛОВКОВ|ЗАГОЛОВОК",
        [r"(?:###\s*2\.\s*)?СТАТЬЯ", r"АЛЬТЕРНАТИВНЫЕ ЗАГОЛОВКИ", r"ОБЛОЖКА"],
    )
    raw_body = extract_section(
        full_text,
        r"(?:###\s*2\.\s*)?СТАТЬЯ",
        [r"(?:###\s*3\.\s*)?ЗАКРЕПЛ[ЕЁ]ННЫЙ КОММЕНТАРИЙ", r"(?:###\s*4\.\s*)?SEO", r"МЕТКИ"],
    )
    if raw_body is None:
        raw_body = full_text.strip()

    h2_cnt = len(re.findall(r"\[ПОДЗАГОЛОВОК H2\]", raw_body, re.IGNORECASE))
    quote_box_cnt = len(re.findall(r"\[(ЦИТАТА / СНОСКА|СНОСКА / ВЫДЕЛИТЬ КУРСИВОМ)\]", raw_body, re.IGNORECASE))
    photo_cnt = len(re.findall(r"\[МЕСТО ДЛЯ ФОТО", raw_body, re.IGNORECASE))

    body = re.sub(DZEN_HINT_LINE, "", raw_body, flags=re.MULTILINE | re.IGNORECASE).strip()

    results = []

    def add(status, name, detail):
        results.append((status, name, detail))

    # 1. Заголовок (проверяем первый из списка)
    if titles_block:
        first_line = next((ln.strip() for ln in titles_block.splitlines() if ln.strip()), "")
        title = re.sub(r"^\d+\.\s*", "", first_line).strip()
        t_len = len(title)
        t_ok = (55 <= t_len <= 95) and (not title.endswith(".")) and ("—" not in title)
        add(
            "OK" if t_ok else "FAIL",
            "Заголовок",
            f"{t_len} зн., точка в конце: {'да' if title.endswith('.') else 'нет'}",
        )
    else:
        add("WARN", "Заголовок", "секция заголовков не найдена, проверяется только тело")

    # 2. Длина статьи
    n = len(body)
    if 5000 <= n <= 8000:
        add("OK", "Длина статьи", f"{n} зн. (норма 5000-8000)")
    elif 8000 < n <= 9500:
        add("WARN", "Длина статьи", f"{n} зн. (длинновато, цель 5500-7500)")
    else:
        add("FAIL", "Длина статьи", f"{n} зн. (норма 5000-8000)")

    # 3. Markdown-мусор
    md_hits = len(re.findall(r"\*\*|\*|^#{1,6}\s|^---+$", body, flags=re.MULTILINE))
    add("OK" if md_hits == 0 else "FAIL", "Чистота (0 Markdown)", f"найдено: {md_hits}")

    # 4. Оформление для Дзена (H2, сноски, места под фото)
    fmt_ok = h2_cnt >= 3 and quote_box_cnt >= 2 and photo_cnt >= 1
    add(
        "OK" if fmt_ok else "WARN",
        "Оформление для Дзена",
        f"H2: {h2_cnt}, сноски/цитаты: {quote_box_cnt}, фото: {photo_cnt}",
    )

    # 5. Шаблонные ярлыки
    tpl_hits = sum(
        len(re.findall(p, body, flags=re.IGNORECASE | re.MULTILINE))
        for p in TEMPLATE_LABELS
    )
    add("OK" if tpl_hits == 0 else "FAIL", "Без шаблонов Шаг 1 / Вывод:", f"найдено: {tpl_hits}")

    # 6. Длинные тире
    em = body.count("—")
    add("OK" if em == 0 else "FAIL", "Длинные тире —", f"{em} (норма 0)")

    # 7. Средние тире
    en = body.count("–")
    add("OK" if en <= 5 else "WARN", "Средние тире –", f"{en} (норма <=5)")

    # 8. ASCII-кавычки
    bad_q = body.count('"') + body.count("'")
    add("OK" if bad_q == 0 else "FAIL", "Кавычки только «ёлочки»", f"ASCII кавычек: {bad_q}")

    # 9. Анти-энциклопедия
    enc = find_patterns(body, ENCYCLOPEDIA_LEADS)
    add("OK" if not enc else "FAIL", "Анти-энциклопедия", ", ".join(enc) if enc else "чисто")

    # 10. Канцелярит
    anti = find_patterns(body, ANTISHLAK)
    add("OK" if not anti else "FAIL", "Антишлак / канцелярит", ", ".join(anti[:5]) if anti else "чисто")

    # 11. ИИ-триггеры
    ai_t = find_patterns(body, AI_TRIGGERS)
    add("OK" if not ai_t else "FAIL", "ИИ-триггеры", ", ".join(ai_t[:5]) if ai_t else "чисто")

    # 12. Литературщина и штампы PETS
    lit = find_patterns(body, LITERATURSHINA)
    add("OK" if not lit else "FAIL", "Литературщина и штампы", ", ".join(lit[:5]) if lit else "чисто")

    # 13. Сюсюканье
    syusu = sum(len(re.findall(p, body, re.IGNORECASE)) for p in SYUSU_WORDS)
    add("OK" if syusu <= 2 else ("WARN" if syusu <= 4 else "FAIL"), "Сюсюканье", f"{syusu} (норма <=2)")

    # 14. «потому что» в середине
    pc_mid = len(re.findall(r"[а-яё,]\s+потому\s+что\s+", body, re.IGNORECASE))
    add("OK" if pc_mid <= 3 else "WARN", "«потому что» в середине", f"{pc_mid} (норма <=3)")

    # 15. Живые реплики и ритм
    quotes = re.findall(r"«[^»]+»", body)
    d_pct = round(sum(len(q) for q in quotes) / max(n, 1) * 100, 1)
    sents = [word_count(s) for s in split_sentences(body)]
    sents = [w for w in sents if w > 0]
    total = max(len(sents), 1)
    sp = round(sum(1 for w in sents if w <= 6) / total * 100, 1)
    lp = round(sum(1 for w in sents if w >= 11) / total * 100, 1)
    r_ok = (7 <= d_pct <= 35) and (20 <= sp <= 55) and (15 <= lp <= 45)
    add("OK" if r_ok else "WARN", "Живые реплики и ритм", f"реплики {d_pct}%, короткие {sp}%, длинные {lp}%")

    # 16. Вопрос читателям в финале
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    last_p = paragraphs[-1] if paragraphs else ""
    has_q = "?" in last_p
    add("OK" if has_q else "FAIL", "Вопрос в финале (комменты)", "есть" if has_q else "нет вопроса в последнем абзаце")

    return results


def main():
    if len(sys.argv) < 2:
        print("Использование: python qc_check.py article.txt")
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        text = f.read()

    results = check_article(text)
    ok = sum(1 for s, _, _ in results if s == "OK")
    warn = sum(1 for s, _, _ in results if s == "WARN")
    fail = sum(1 for s, _, _ in results if s == "FAIL")

    icons = {"OK": "✅", "WARN": "⚠️", "FAIL": "❌"}
    print(f"\nQC v5.1: ✅ {ok}/{len(results)} | ⚠️ {warn} | ❌ {fail}\n")
    for status, name, detail in results:
        print(f"{icons[status]} {name}: {detail}")


if __name__ == "__main__":
    main()
