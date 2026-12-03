"""Английский словарь `dfl`, группа «интервью заказчика» (#769, срез 2).

Раскладка ответа (`structure`), просмотр и поправки (`interview_view`),
интервью без терминала (`interview_remote`), состояние сессии
(`interview_state`), правила брифа v1.3 (`brief_v13`) и починка брифа
(`gate_repair`, `gate_repair_v13`). Слова словаря гейта (`делать`, `стоить`…)
здесь — только показ человеку: значением в брифе остаётся русское слово.
"""

from __future__ import annotations

EN_INTERVIEW: dict[str, str] = {
    # --- structure: темы, раскладка, ошибки формы, уточнения ---
    "не удалось разобрать ответ — переформулируйте": (
        "could not parse the answer — please rephrase"
    ),
    "Вопрос {n} ({label}): {text}": "Question {n} ({label}): {text}",
    "цели": "goals",
    "пользователи": "users",
    "задачи пользователей": "user jobs",
    "функции": "functions",
    "нефункциональные требования": "non-functional requirements",
    "ограничения": "constraints",
    "метрики успеха": "success metrics",
    "что не входит": "out of scope",
    "риски": "risks",
    "системы": "systems",
    "интерфейсы": "interfaces",
    "архитектурные предпочтения": "architecture preferences",
    "оценка реализуемости": "feasibility review",
    "агент недоступен: {reason}": "the agent is unavailable: {reason}",
    'поле "items" должно быть списком': 'the field "items" must be a list',
    'поле "ask" должно быть строкой или null': (
        'the field "ask" must be a string or null'
    ),
    "в ответе нет JSON-объекта": "the answer has no JSON object",
    "пункт {n} не объект": "item {n} is not an object",
    'пункт {n}: нужно непустое строковое поле "{key}"': (
        'item {n}: a non-empty string field "{key}" is required'
    ),
    'пункт {n}: "traces" должен быть списком строк': (
        'item {n}: "traces" must be a list of strings'
    ),
    'пункт {n}: поле "{key}" должно быть строкой или null': (
        'item {n}: the field "{key}" must be a string or null'
    ),
    "пункт {n}": "item {n}",
    '{where}: "{key}" — список строк или строка через запятую': (
        '{where}: "{key}" — a list of strings or a comma-separated string'
    ),
    'поле "translations" должно быть списком': (
        'the field "translations" must be a list'
    ),
    "строка таблицы {n}": "table row {n}",
    "{where} не объект": "{where} is not an object",
    '{where}: поле "{key}" должно быть строкой или null': (
        '{where}: the field "{key}" must be a string or null'
    ),
    "translations бывают только в интервью заказчика — убери их": (
        "translations exist only in the customer interview — remove them"
    ),
    "{where}: words — слова человека дословно, не пусто": (
        "{where}: words — the person's words verbatim, not empty"
    ),
    "{where}: категория «{category}» не из {allowed}": (
        "{where}: the category “{category}” is not one of {allowed}"
    ),
    "{where}: constraint — список id {kinds} или ref нового": (
        "{where}: constraint — a list of {kinds} ids or the ref of a new item"
    ),
    "{where}: constraint → {ref}, такого пункта {kinds} нет": (
        "{where}: constraint → {ref}, there is no such {kinds} item"
    ),
    "{where}: в ячейках не бывает «|» и перевода строки": (
        "{where}: cells never contain “|” or a line break"
    ),
    "{where}: {key} пишет только человек — убери это поле": (
        "{where}: only the person writes {key} — remove this field"
    ),
    "пункт {n}: priority «{value}» не из {allowed}": (
        "item {n}: priority “{value}” is not one of {allowed}"
    ),
    "ref «{ref}» повторяется или похож на id": (
        "ref “{ref}” is repeated or looks like an id"
    ),
    "пункт {n}: префикс {prefix} недопустим (можно: {allowed})": (
        "item {n}: the prefix {prefix} is not allowed (allowed: {allowed})"
    ),
    "пункт {n}: traces → {ref}, такого пункта нет": (
        "item {n}: traces → {ref}, there is no such item"
    ),
    "пункт {n}: category {bad} — строчные латинские слова (perf, cost, …)": (
        "item {n}: category {bad} — lowercase Latin words (perf, cost, …)"
    ),
    "пункт {n}: owns {bad} — только {allowed}": (
        "item {n}: owns {bad} — only {allowed}"
    ),
    "пункт {n}: у Q owner_role — одно из {allowed}": (
        "item {n}: owner_role of a Q is one of {allowed}"
    ),
    (
        "пункт {n}: ссылка на {ref}, но такого Q нет — заведи Q в этом ответе "
        "и сошлись на его ref"
    ): (
        "item {n}: a reference to {ref}, but there is no such Q — add a Q in "
        "this answer and refer to its ref"
    ),
    (
        "пункт {n}: «{ref}» — не ref пункта Q этого ответа; ссылайся только "
        "на ref заведённого здесь Q"
    ): (
        "item {n}: “{ref}” is not the ref of a Q item of this answer; refer "
        "only to the ref of a Q added here"
    ),
    (
        "пункт {n}: preference — дословные слова человека, id {ref} в них "
        "быть не может; ссылку пиши в критерии"
    ): (
        "item {n}: preference is the person's words verbatim, the id {ref} "
        "cannot be in them; put the reference into the criterion"
    ),
    (
        "пункт {n}: у {prefix} нет критерия — напиши сам "
        "гипотезу acceptance/target по словам человека (не спрашивай "
        "его); не хватает числа — заведи Q и сошлись на его ref"
    ): (
        "item {n}: {prefix} has no criterion — write the acceptance/target "
        "hypothesis yourself from the person's words (do not ask them); if a "
        "number is missing — add a Q and refer to its ref"
    ),
    "id «{eid}» повторяется": "id “{eid}” is repeated",
    "пункт {n}: id «{eid}» нет среди записанных пунктов": (
        "item {n}: id “{eid}” is not among the recorded items"
    ),
    "пункт {n}: префикс {prefix} не совпадает с {eid}": (
        "item {n}: the prefix {prefix} does not match {eid}"
    ),
    "Не понял из ответа {label}. {question}": (
        "The answer did not make clear: {label}. {question}"
    ),
    "Не задано, как проверить «{body}» — критерий предложит агент.": (
        "No way to check “{body}” is given — the agent will propose a criterion."
    ),
    "Какой цели или задаче служит «{body}»?": (
        "Which goal or job does “{body}” serve?"
    ),
    ("Насколько важно «{body}»: обязательно, желательно, можно позже или не делаем?"): (
        "How important is “{body}”: must have, nice to have, can wait or not doing?"
    ),
    "Какую цель измеряет «{body}»?": "Which goal does “{body}” measure?",
    "К какой системе относится «{body}»?": "Which system does “{body}” belong to?",
    "Какую систему или какое ограничение затрагивает «{body}»?": (
        "Which system or constraint does “{body}” affect?"
    ),
    # --- interview_view: просмотр и поправки ---
    "не понял, что исправить — переформулируйте поправку": (
        "did not understand what to fix — please rephrase the correction"
    ),
    "вопросов больше нет": "no more questions",
    "Связь": "Link",
    "текущий вопрос не получен": "the current question was not received",
    "Мешает готовности:": "Blocks readiness:",
    "критерий: {text}": "criterion: {text}",
    "цель: {text}": "target: {text}",
    "предпочтение: {text}": "preference: {text}",
    "не раскрыта тема: {label}": "topic not covered: {label}",
    "«{body}» не связано ни с целью, ни с задачей": (
        "“{body}” is linked to neither a goal nor a job"
    ),
    "открытый вопрос мешает: «{body}»": "an open question blocks: “{body}”",
    "нет ни одного изменённого пункта": "no changed item at all",
    "пункт {n}: нет id": "item {n}: no id",
    "поправка оставила пробелы:": "the correction left gaps:",
    "у {eid} по-прежнему нет: {gap} — дополните ответом или dfl correct": (
        "{eid} still lacks: {gap} — add it with an answer or dfl correct"
    ),
    # причина отказа discovery, когда он её не назвал
    "отказ": "no reason given",
    "discovery не принял поправку ({reason})": (
        "discovery did not accept the correction ({reason})"
    ),
    "применено: {applied}; не применено: {rest} (discovery: {reason})": (
        "applied: {applied}; not applied: {rest} (discovery: {reason})"
    ),
    # --- interview_remote: вопросы без терминала ---
    "dfl answer --items <файл> --id {qid} | dfl reply --id {qid} --text пропустить": (
        "dfl answer --items <file> --id {qid} | dfl reply --id {qid} --text skip"
    ),
    "dfl reply --id {qid} --text 'да' | '<что не так>' | пропустить": (
        "dfl reply --id {qid} --text 'yes' | '<what is wrong>' | skip"
    ),
    "ответ своими словами (раскладка — dfl answer) или «пропустить»": (
        "an answer in your own words (layout — dfl answer) or “skip”"
    ),
    "«да», что не так словами или «пропустить»": (
        "“yes”, what is wrong in words or “skip”"
    ),
    "Как проверить, что выполнено: «{body}»?": (
        "How to check that it is done: “{body}”?"
    ),
    (
        "бриф не прошёл проверку: интерфейсы и архитектурные предпочтения должны "
        "быть связаны с системами (или ограничениями); без связей: {bodies}"
    ): (
        "the brief did not pass the check: interfaces and architecture "
        "preferences must be linked to systems (or constraints); without links: "
        "{bodies}"
    ),
    "С какими системами или ограничениями связаны: {bodies}?": (
        "Which systems or constraints are these linked to: {bodies}?"
    ),
    "ответ по существу — через dfl answer --items": (
        "an answer on the substance goes through dfl answer --items"
    ),
    "dfl reply --id {qid} --text '<ответ словами>' | пропустить": (
        "dfl reply --id {qid} --text '<answer in words>' | skip"
    ),
    "ответ словами или «пропустить»": "an answer in words or “skip”",
    " | dfl reply --id {qid} --text неизвестно": (
        " | dfl reply --id {qid} --text unknown"
    ),
    ("ответ своими словами (раскладка — dfl answer), «неизвестно» или «пропустить»"): (
        "an answer in your own words (layout — dfl answer), “unknown” or “skip”"
    ),
    "категория не узнана — ответьте словами ({words}) или «да» на предложенную": (
        "category not recognised — answer in words ({words}) or “yes” to the "
        "proposed one"
    ),
    "допущения перевода": "translation assumptions",
    "нет ответа, к которому записать {what}": (
        "there is no answer to record {what} in"
    ),
    "Не хватает: {label} — {hint}": "Missing: {label} — {hint}",
    "неизвестная отметка: {how}": "unknown mark: {how}",
    "вердикт": "the verdict",
    "категорию": "the category",
    "владельца": "the owner",
    "требование": "the requirement",
    # --- interview_state: сбои `discovery show` ---
    "конфиг DarkFactory: {error}": "DarkFactory config: {error}",
    "discovery show не запущен: {error}": "discovery show did not start: {error}",
    "discovery show вернул не то: {error}": (
        "discovery show returned something unexpected: {error}"
    ),
    # --- brief_v13: владельцы, ожидания, срок допущений ---
    "процесс": "process",
    "данные": "data",
    "качество": "quality",
    "эксплуатация": "operations",
    "Есть ли ожидания по скорости ответа и объёму работы?": (
        "Are there expectations for response speed and workload?"
    ),
    "Есть ли ожидания по стоимости и бюджету?": (
        "Are there expectations for cost and budget?"
    ),
    "нужна дата: ГГГГ-ММ-ДД или ДД.ММ.ГГГГ": (
        "a date is needed: YYYY-MM-DD or DD.MM.YYYY"
    ),
    "дата уже прошла": "the date has already passed",
    "кто подтверждает?": "who confirms?",
    "Кто владелец: {label}?": "Who is the owner: {label}?",
    "{name} — владелец ({label})": "{name} — owner ({label})",
    # категории таблицы перевода: слова словаря гейта, перевод — для показа
    "делать": "must do",
    "не делать": "must not do",
    "стоить": "cost",
    "доказывать": "must prove",
    "приёмка": "acceptance",
    "передача": "handover",
    # --- gate_repair: починка брифа после интервью ---
    (
        "интервью окончено, но бриф не прошёл проверку: у пунктов ниже нет "
        "способа проверить, что они выполнены — предлагаю, как проверять"
    ): (
        "the interview is over, but the brief did not pass the check: the items "
        "below have no way to check that they are done — here is how I propose "
        "to check them"
    ),
    (
        "«{body}»: проверка — {hypothesis}. Так? («да» — записать; иначе скажите "
        "своими словами, что имелось в виду; «пропустить»)"
    ): (
        "“{body}”: check — {hypothesis}. Right? (“yes” — record it; otherwise "
        "say in your own words what was meant; “skip”)"
    ),
    (
        "бриф не прошёл проверку: интерфейсы и архитектурные предпочтения должны "
        "быть связаны с системами (или ограничениями); предлагаю связи:"
    ): (
        "the brief did not pass the check: interfaces and architecture "
        "preferences must be linked to systems (or constraints); proposed links:"
    ),
    "Связи с системами уточнены.": "Links to systems clarified.",
    "Критерий для «{body}»: {shown}": "Criterion for “{body}”: {shown}",
    "Уточнение к «{body}»: {words}": "Clarification to “{body}”: {words}",
    "реализуемо как есть": "feasible as is",
    "Записать так? («да» — записать, «пропустить» — оставить)": (
        "Record it this way? (“yes” — record, “skip” — leave)"
    ),
    (
        "бриф не прошёл проверку: по каждой обязательной функции из брифа "
        "заказчика нужен вердикт инженера"
    ): (
        "the brief did not pass the check: each required function of the "
        "customer brief needs the engineer's verdict"
    ),
    (
        "реализуемо как есть? «да» — да; иначе — что не так и как реалистично "
        "(«пропустить» — оставить)"
    ): (
        "feasible as is? “yes” — yes; otherwise — what is wrong and what is "
        "realistic (“skip” — leave)"
    ),
    "скажите своими словами, что имелось в виду («пропустить» — оставить)": (
        "say in your own words what was meant (“skip” — leave)"
    ),
    "ваши слова записаны, критерий предложит следующий dfl run": (
        "your words are recorded, the next dfl run will propose a criterion"
    ),
    (
        "«{body}»: категория — {hypothesis}? («да» — так; иначе: скорость, "
        "стоимость, безопасность, доступность, регламент, вред людям, качество; "
        "«пропустить»)"
    ): (
        "“{body}”: category — {hypothesis}? (“yes” — so; otherwise: speed, "
        "cost, security, availability, compliance, harm to people, quality; "
        "“skip”)"
    ),
    (
        "«{body}»: какая категория? (скорость, стоимость, безопасность, "
        "доступность, регламент, вред людям, качество; «пропустить»)"
    ): (
        "“{body}”: which category? (speed, cost, security, availability, "
        "compliance, harm to people, quality; “skip”)"
    ),
    (
        "Кто отвечает за {label}? (имя или роль; «неизвестно» — запишу открытым "
        "вопросом; «пропустить»)"
    ): (
        "Who is responsible for {label}? (a name or a role; “unknown” — I will "
        "record an open question; “skip”)"
    ),
    "{question} («неизвестно» — заведу вопрос исследования; «пропустить»)": (
        "{question} (“unknown” — I will add a research question; “skip”)"
    ),
    (
        "Что заказчик говорил о том, что система должна «{category}»? "
        "(«пропустить» — оставить)"
    ): (
        "What did the customer say about “{category}” for the system? (“skip” — leave)"
    ),
    (
        "бриф не прошёл проверку: у допущений перевода нет подтверждающего и "
        "срока; допущения:"
    ): (
        "the brief did not pass the check: the translation assumptions have no "
        "confirmer and no due date; assumptions:"
    ),
    (
        "Кто подтвердит наши допущения и к какой дате? (например: «владелец "
        "продукта, 2026-12-01»; «пропустить»)"
    ): (
        "Who will confirm our assumptions and by what date? (for example: "
        "“product owner, 2026-12-01”; “skip”)"
    ),
    ("не исправлено пунктов: {n} — бриф не пройдёт проверку; dfl run спросит снова"): (
        "items not fixed: {n} — the brief will not pass the check; dfl run will "
        "ask again"
    ),
    "не записано: {reason}": "not recorded: {reason}",
    "записано: «{body}»: проверка — {shown}": "recorded: “{body}”: check — {shown}",
    "критерий для «{body}» не предложен: {reason}": (
        "no criterion proposed for “{body}”: {reason}"
    ),
    "  найти: {body}": "  to find: {body}",
    "значение исследования": "the research value",
    "нужен ровно пункт {eid} и, при нужде, новые Q": (
        "exactly the item {eid} is needed and, if required, new Q items"
    ),
    "Q «{body}» не упомянут в критерии — сошлись на его ref или убери": (
        "the Q “{body}” is not mentioned in the criterion — refer to its ref or "
        "remove it"
    ),
    "связи не предложены: {reason}": "no links proposed: {reason}",
    'нет объекта "traces"': 'no "traces" object',
    # --- gate_repair_v13: категории, ожидания, таблица перевода ---
    "скорость": "speed",
    "стоимость": "cost",
    "безопасность": "security",
    "регламент": "compliance",
    "вред людям": "harm to people",
    "доступность": "availability",
    "скорость ответа и объём работы": "response speed and workload",
    "стоимость и бюджет": "cost and budget",
    "категория не узнана — пункт не исправлен": (
        "category not recognised — the item is not fixed"
    ),
    "таблица перевода: строки из записанных предпочтений": (
        "translation table: rows from the recorded preferences"
    ),
    "в ответе нет пункта-ограничения — строка «{category}» не записана": (
        "the answer has no constraint item — the row “{category}” is not recorded"
    ),
    (
        "в ответе нет требования с числом и единицей (например «2 секунды», "
        "«100 000 ₽») — «{label}» не записано; значения не знаете — «неизвестно»"
    ): (
        "the answer has no requirement with a number and a unit (for example "
        "“2 seconds”, “$100,000”) — “{label}” is not recorded; if you do not "
        "know the values — “unknown”"
    ),
    "Категория «{body}»: {shown}": "Category of “{body}”: {shown}",
    "Ожидания заказчика: {label}": "Customer expectations: {label}",
    "значение из {ref}": "the value from {ref}",
    "Найти ожидания заказчика: {label}": "Find the customer expectations: {label}",
    "Кто отвечает за {label}: {answer}": "Responsible for {label}: {answer}",
    "Допущения подтвердит: {who}, срок {due}": (
        "Assumptions will be confirmed by: {who}, due {due}"
    ),
}
