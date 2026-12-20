#!/usr/bin/env python3
"""QC-проверка статей про живое родительство (PARENTING_CORE v1.1)."""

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

SYRUP_STAMPS = [
    "ваш опыт бесценен", "будем рады за вашу подписку",
    "спасибо, что дочитали до конца", "спасибо что дочитали до конца",
    "у нас еще много полезного контента", "у нас ещё много полезного контента",
    "задействуют нервную систему", "язык любви", "под надёжной защитой мамы",
    "под надежной защитой мамы", "сломаете психику", "травма на всю жизнь",
    "просто обнимите и всё пройдёт", "просто обнимите и все пройдет",
]


def check_article(text: str) -> tuple[list[tuple[str, bool, str]], list[str]]:
    results = []
    warnings = []
    clean = text.strip()
    length = len(clean)
    lower = clean.lower()
    paras = [p.strip() for p in re.split(r"\n\s*\n", clean) if p.strip()]
    lines = [l.strip() for l in clean.splitlines() if l.strip()]

    # 1. Объём
    results.append((
        "1. Объём (4 000–5 400 знаков)",
        4000 <= length <= 5400,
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

    # 6. Канцелярит и ИИ-триггеры
    found_stops = [w for w in STOP_WORDS if w in lower]
    results.append((
        "6. Нет канцелярита и ИИ-триггеров",
        len(found_stops) == 0,
        "чисто" if not found_stops else ", ".join(found_stops),
    ))

    # 7. Сиропные штампы
    found_syrup = [w for w in SYRUP_STAMPS if w in lower]
    results.append((
        "7. Нет «сиропных» штампов и шаблонных концовок",
        len(found_syrup) == 0,
        "чисто" if not found_syrup else ", ".join(found_syrup),
    ))

    # 8. Короткое тире
    en_dash = clean.count("\u2013")
    results.append((
        "8. Короткое тире (–) не более 4 раз",
        en_dash <= 4,
        f"найдено: {en_dash}",
    ))

    # 9. «Потому что»
    potomu = len(re.findall(r"потому что", lower))
    results.append((
        "9. «Потому что» не более 3 раз",
        potomu <= 3,
        f"найдено: {potomu}",
    ))

    # 10. Дубли абзацев
    dups = len(paras) - len(set(paras))
    results.append((
        "10. Нет дублирующихся абзацев",
        dups == 0,
        f"дублей: {dups}",
    ))

    # 11. Длина абзацев
    long_paras = [len(p) for p in paras if len(p) > 650]
    results.append((
        "11. Нет «простыней» (> 650 знаков в абзаце)",
        len(long_paras) == 0,
        "ок" if not long_paras else f"длинных абзацев: {len(long_paras)}",
    ))

    # 12. Слоты под фото
    photos = len(re.findall(r"\[ФОТО", clean))
    results.append((
        "12. Есть слоты под фото (3–4 шт)",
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

    # 14. Вопрос читателям
    last_para = paras[-1] if paras else ""
    results.append((
        "14. Есть вопрос читателям в конце",
        "?" in last_para,
        "есть" if "?" in last_para else "нет вопроса в последнем абзаце",
    ))

    # Мягкие методические предупреждения
    if "ты молодец" in lower:
        warnings.append("В тексте встретилось «ты молодец» — проверьте, что оно приводится как разбор ошибки, а не как совет хвалить.")
    if "племянниц" in lower or "племянник" in lower:
        warnings.append("Упомянуты племянники — проверьте, нет ли путаницы с выдуманной семьёй.")

    return results, warnings


def main() -> int:
    if len(sys.argv) < 2:
        print("Использование: python parenting/parenting_qc.py article.txt")
        return 1

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"Файл не найден: {path}")
        return 1

    text = path.read_text(encoding="utf-8")
    results, warnings = check_article(text)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)

    print(f"\n=== PARENTING QC v1.1: {path.name} ({passed}/{total}) ===\n")
    for label, ok, detail in results:
        mark = "[OK]  " if ok else "[FAIL]"
        print(f"{mark} {label} -> {detail}")

    if warnings:
        print("\nПРЕДУПРЕЖДЕНИЯ:")
        for w in warnings:
            print(f"[WARN] {w}")

    print()
    if passed == total:
        print("ИТОГ: ВСЕ МЕТРИКИ ЗЕЛЁНЫЕ — проверьте чек-лист достоверности и публикуйте в Дзен.")
        return 0
    print(f"ИТОГ: Нужно поправить {total - passed} пункт(а/ов) перед публикацией.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
