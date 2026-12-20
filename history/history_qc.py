#!/usr/bin/env python3
"""QC-проверка исторических статей для канала «История без скуки» (HISTORY_CORE v2.0)."""

import re
import sys
from pathlib import Path

STOP_WORDS = [
    "однако", "безусловно", "весьма", "стоит отметить", "важно понимать",
    "существует множество", "в современном мире", "в заключение", "данный",
    "является", "осуществлять", "представляет собой", "в рамках",
    "на сегодняшний день", "таким образом", "подводя итог",
    "сегодня я расскажу", "представьте себе", "а теперь давайте",
    "если честно", "честно говоря", "между прочим", "после этого",
    "в тот момент", "самое удивительное", "оказалось, что", "оказалось что",
    "как языковая модель",
]

HISTORY_CLICHES = [
    "загадочная эпоха", "навсегда изменило ход истории", "великая империя",
    "эпоха перемен", "следы прошлого", "не оставит равнодушным",
    "мало кто знает", "шокирующ", "никто не знал", "скрывали",
    "правда, которую скрывают", "сенсаци", "ужасающая правда",
]


def check_article(text: str) -> list[tuple[str, bool, str]]:
    results = []
    clean = text.strip()
    length = len(clean)
    lower = clean.lower()
    paras = [p.strip() for p in re.split(r"\n\s*\n", clean) if p.strip()]
    lines = [l.strip() for l in clean.splitlines() if l.strip()]

    # 1. Объём
    results.append((
        "1. Объём (4 800–6 200 знаков)",
        4800 <= length <= 6200,
        f"{length} знаков",
    ))

    # 2. Markdown-мусор
    md_hits = sum(clean.count(m) for m in ("*", "#", "---", "___"))
    results.append((
        "2. Нет Markdown-мусора (* # ---)",
        md_hits == 0,
        f"найдено: {md_hits}",
    ))

    # 3. Длинное тире
    em_dash = clean.count("\u2014")
    results.append((
        "3. Нет длинного тире (—)",
        em_dash == 0,
        f"найдено: {em_dash}",
    ))

    # 4. ASCII-кавычки
    ascii_quotes = clean.count('"')
    results.append((
        "4. Только кавычки «ёлочки» (0 ASCII \")",
        ascii_quotes == 0,
        f"найдено ASCII \": {ascii_quotes}",
    ))

    # 5. Списки
    list_lines = [
        l for l in lines
        if re.match(r"^(\d+[\.\)]\s+|[-•–]\s+)", l)
    ]
    results.append((
        "5. Нет списков (1. / - / •)",
        len(list_lines) == 0,
        f"строк со списками: {len(list_lines)}",
    ))

    # 6. Стоп-слова и ИИ-триггеры
    found_stops = [w for w in STOP_WORDS if w in lower]
    results.append((
        "6. Нет канцелярита и ИИ-триггеров",
        len(found_stops) == 0,
        "чисто" if not found_stops else ", ".join(found_stops),
    ))

    # 7. Исторические клише и кликбейт
    found_cliches = [w for w in HISTORY_CLICHES if w in lower]
    results.append((
        "7. Нет исторических штампов и кликбейта",
        len(found_cliches) == 0,
        "чисто" if not found_cliches else ", ".join(found_cliches),
    ))

    # 8. Частота «потому что»
    potomu = len(re.findall(r"потому что", lower))
    results.append((
        "8. «Потому что» не более 3 раз",
        potomu <= 3,
        f"найдено: {potomu}",
    ))

    # 9. Короткое тире
    en_dash = clean.count("\u2013")
    results.append((
        "9. Короткое тире (–) не более 5 раз",
        en_dash <= 5,
        f"найдено: {en_dash}",
    ))

    # 10. Дубли абзацев
    dups = len(paras) - len(set(paras))
    results.append((
        "10. Нет дублирующихся абзацев",
        dups == 0,
        f"дублей: {dups}",
    ))

    # 11. Длина абзацев
    long_paras = [len(p) for p in paras if len(p) > 700]
    results.append((
        "11. Нет «простыней» (> 700 знаков в абзаце)",
        len(long_paras) == 0,
        "ок" if not long_paras else f"длинных абзацев: {len(long_paras)}",
    ))

    # 12. Слоты под иллюстрации
    photos = len(re.findall(r"\[ФОТО", clean))
    results.append((
        "12. Есть слоты под фото/гравюры (3–4 шт)",
        3 <= photos <= 5,
        f"найдено: {photos}",
    ))

    # 13. Целостность концовки
    last_char = clean[-1] if clean else ""
    results.append((
        "13. Текст не оборван (. ! ? »)",
        last_char in ".!?»",
        f"последний символ: {last_char!r}",
    ))

    # 14. Вопрос читателям в финале
    last_para = paras[-1] if paras else ""
    results.append((
        "14. Есть вопрос читателям в конце",
        "?" in last_para,
        "есть" if "?" in last_para else "нет вопроса в последнем абзаце",
    ))

    return results


def main() -> int:
    if len(sys.argv) < 2:
        print("Использование: python history/history_qc.py article.txt")
        return 1

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"Файл не найден: {path}")
        return 1

    text = path.read_text(encoding="utf-8")
    results = check_article(text)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)

    print(f"\n=== HISTORY QC v2.0: {path.name} ({passed}/{total}) ===\n")
    for label, ok, detail in results:
        mark = "[OK]  " if ok else "[FAIL]"
        print(f"{mark} {label} -> {detail}")

    print()
    if passed == total:
        print("ИТОГ: ВСЕ МЕТРИКИ ЗЕЛЁНЫЕ — можно проверять факты и публиковать в Дзен.")
        return 0
    print(f"ИТОГ: Нужно поправить {total - passed} пункт(а/ов) перед публикацией.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
