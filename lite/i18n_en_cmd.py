"""Английский словарь `dfl`, группа «командный путь»: enterprise-шаги
`lite/dfl.py`, отказы, `dfl status`/`dfl log`, интервью разговором и мелкие
модули шага. Вливается в `lite.i18n_en.EN`."""

from __future__ import annotations

EN_CMD: dict[str, str] = {
    # --- подсказки следующего шага (lite/dfl.py) ---
    "dfl abandon бросит его": "dfl abandon abandons it",
    "новая тема: dfl run --subject '<тема>'": (
        "a new subject: dfl run --subject '<subject>'"
    ),
    "ответьте: dfl answer --file answer.yaml": "answer: dfl answer --file answer.yaml",
    """\
файл ответа — YAML: text (ответ своими словами) и entries (пункты темы —
только они засчитываются в покрытие интервью; id — с префикса темы вопроса):
  text: |
    команда печатает версию пакета
  entries:
    - id: FR-01
      body: команда smoke --version печатает версию и выходит с кодом 0
      traces: [G-01, J-01]
      Priority: Must
      Acceptance: вывод «smoke <версия>», код выхода 0
поправить уже данный ответ: dfl answer --question <id вопроса> --supersede --file f
(команду `discovery answer …` выше не запускайте — dfl answer сделает это сам)""": """\
the answer file is YAML: text (the answer in your own words) and entries (items
of the topic — only they count towards interview coverage; id starts with the
prefix of the question's topic):
  text: |
    the command prints the package version
  entries:
    - id: FR-01
      body: the command smoke --version prints the version and exits with code 0
      traces: [G-01, J-01]
      Priority: Must
      Acceptance: output "smoke <version>", exit code 0
to correct a given answer: dfl answer --question <question id> --supersede --file f
(do not run the `discovery answer …` command above — dfl answer does it itself)""",
    (
        "интервью разговором требует harness.author = claude — используйте "
        "dfl answer --file answer.yaml"
    ): (
        "the interview as a conversation needs harness.author = claude — use "
        "dfl answer --file answer.yaml"
    ),
    "без терминала: dfl answer --file answer.yaml": (
        "without a terminal: dfl answer --file answer.yaml"
    ),
    (
        'файл раскладки — JSON {"text": "<слова человека>", "items": [...]}; '
        "пункты — в схеме промпта из dfl pending --json"
    ): (
        'the layout file is JSON {"text": "<the person\'s words>", "items": [...]}; '
        "the items follow the schema of the prompt from dfl pending --json"
    ),
    (
        "--items и --id — только вместе: dfl answer --items <файл> --id <id вопроса "
        "из dfl pending>"
    ): (
        "--items and --id go only together: dfl answer --items <file> --id "
        "<question id from dfl pending>"
    ),
    "--items несовместим с --file, --question и --supersede": (
        "--items cannot be combined with --file, --question and --supersede"
    ),
    "раскладка не принята: {errors}": "the layout is not accepted: {errors}",
    "ждущий вопрос — не вопрос интервью с раскладкой: ответ через dfl reply": (
        "the waiting question is not an interview question with a layout: "
        "answer with dfl reply"
    ),
    (
        "интервью прогона {run_id} уже не ждёт ответа (статус {status}) — "
        "устаревший вопрос снят; dfl status покажет, что дальше"
    ): (
        "the interview of run {run_id} no longer awaits an answer (status "
        "{status}) — the stale question is removed; dfl status shows what is next"
    ),
    (
        "ответ без слов (голое «нет», «не так») не записывается: "
        "скажите своими словами, что имелось в виду, или пропустите — "
        "dfl reply --id {qid} --text пропустить"
    ): (
        "an answer without words (a bare “no”, “not so”) is not recorded: "
        "say in your own words what you meant, or skip — "
        "dfl reply --id {qid} --text skip"
    ),
    "нужны обновления пунктов из {ids}, без новых и чужих пунктов": (
        "updates of the items from {ids} are needed, without new or foreign items"
    ),
    (
        "пункт {n}: связи {eid} — непустой список действующих пунктов {allowed} "
        "(не годится: {bad})"
    ): (
        "item {n}: the traces of {eid} must be a non-empty list of existing "
        "items {allowed} (not suitable: {bad})"
    ),
    "интервью не идёт — начните: dfl run --subject '<тема>'": (
        "no interview is running — start: dfl run --subject '<subject>'"
    ),
    "прервано": "interrupted",
    "интервью завершено, бриф уже собран — поправка в бриф не попадёт": (
        "the interview is finished, the brief is already built — the correction "
        "would not get into the brief"
    ),
    "dfl run — откроет PR брифа (или покажет открытый) на ваш мерж": (
        "dfl run — opens the brief PR (or shows the open one) for you to merge"
    ),
    (
        "дальше: dfl run — ещё круг (платные вызовы), правка файла руками "
        "или dfl abandon"
    ): (
        "next: dfl run — one more round (paid calls), editing the file by hand "
        "or dfl abandon"
    ),
    "уровень 3: вывод раннера шёл на экран": (
        "level 3: the runner output went to the screen"
    ),
    "шаг завершился с кодом {code}": "the step finished with code {code}",
    "шаг завершился с кодом {code}; {line}": (
        "the step finished with code {code}; {line}"
    ),
    # --- язык вызова ---
    "неизвестный язык ({error}) — допустимы: {langs}": (
        "unknown language ({error}) — allowed: {langs}"
    ),
    ("прогон {run_id}: язык {raw!r} в run.json не поддерживается — продолжаю на ru"): (
        "run {run_id}: language {raw!r} in run.json is not supported — continuing in ru"
    ),
    (
        "прогон {run_id}: язык в dfl-language.json не читается или не поддерживается "
        "— продолжаю на ru"
    ): (
        "run {run_id}: the language in dfl-language.json is unreadable or not "
        "supported — continuing in ru"
    ),
    # --- пауза на просмотр этапа (enterprise) ---
    (
        "замечания на паузе поддерживаются только с автором claude "
        "(harness.author = claude); откройте {links} и продолжите: dfl run"
    ): (
        "remarks at the pause are supported only with the claude author "
        "(harness.author = claude); open {links} and continue: dfl run"
    ),
    "замечания к этапу «{label}» — правка": "remarks on stage “{label}” — revision",
    "{detail} — продолжить: dfl run": "{detail} — continue: dfl run",
    "прогон {run_id} уже не на паузе просмотра волны {wave} — повторите dfl run": (
        "run {run_id} is no longer at the review pause of wave {wave} — repeat dfl run"
    ),
    "не сошлось за {rounds} круга: {named}": (
        "did not converge in {rounds} rounds: {named}"
    ),
    "; повторяются — признак devtools#728": "; repeating — a sign of devtools#728",
    # --- dfl log и лог вызова ---
    "логов нет": "no logs",
    "логов {n}, а запрошен {nth}-й с конца — dfl log --list покажет все": (
        "there are {n} logs, but number {nth} from the end was requested — "
        "dfl log --list shows all"
    ),
    "{stamp} {command} код {code}": "{stamp} {command} code {code}",
    "dfl {argv} уровень {level}": "dfl {argv} level {level}",
    "лог не пишется: {err}": "the log cannot be written: {err}",
    "лог не дописан: {err}": "the log was not completed: {err}",
    "запись сбоя не удалась: {err}": "the failure record was not written: {err}",
    "файл ответа не прочитан: {exc}": "the answer file was not read: {exc}",
    # --- итог шага ---
    "discovery не принял ответ ({reason}) — dfl pending": (
        "discovery did not accept the answer ({reason}) — dfl pending"
    ),
    "discovery не принял ответ ({reason})": (
        "discovery did not accept the answer ({reason})"
    ),
    (
        "discovery не принял ответ ({reason}) — исправьте {path} и повторите dfl answer"
    ): (
        "discovery did not accept the answer ({reason}) — fix {path} "
        "and repeat dfl answer"
    ),
    "прогон {run_id} шагом не изменён: {status}": (
        "run {run_id} was not changed by the step: {status}"
    ),
    "дальше: {hint}": "next: {hint}",
    "{line}  дальше: {hint}": "{line}  next: {hint}",
    "прогон {run_id} остановлен: {first}": "run {run_id} stopped: {first}",
    "прогон {run_id} ждёт просмотра этапа: dfl run": (
        "run {run_id} awaits a stage review: dfl run"
    ),
    "прогон {run_id}: {status}": "run {run_id}: {status}",
    "прогон {run_id} ждёт ответа; вопрос: dfl interview": (
        "run {run_id} awaits an answer; the question: dfl interview"
    ),
    " · волна {wave}": " · wave {wave}",
    "шаги: {steps}": "steps: {steps}",
    (
        "журнал прогона не читается: {dirs} — по нему не понять, закончен "
        "ли конвейер; почините или уберите каталог(и) и повторите dfl run"
    ): (
        "the run journal is unreadable: {dirs} — it does not tell whether the "
        "pipeline is finished; repair or remove the directory(ies) and repeat "
        "dfl run"
    ),
    (
        "репо не подготовлен: нет {missing} — сначала "
        "dfl init-repo, смержите его PR и git pull"
    ): (
        "the repo is not prepared: {missing} missing — first "
        "dfl init-repo, merge its PR and git pull"
    ),
    "ждут ответа ручные проверки — dfl run": (
        "manual checks await an answer — dfl run"
    ),
    (
        "конвейер репо не закончен ({names}) — новая тема не "
        "начинается; dfl run без --subject продолжит его, {abandon}"
    ): (
        "the repo's pipeline is not finished ({names}) — a new subject does not "
        "start; dfl run without --subject continues it, {abandon}"
    ),
    (
        "незаконченных прогонов несколько: {names} — выберите: "
        "dfl run --subject '<тема одного из них>' (то же для dfl answer, "
        "dfl abandon, dfl pending и dfl reply)"
    ): (
        "there are several unfinished runs: {names} — choose: "
        "dfl run --subject '<subject of one of them>' (the same for dfl answer, "
        "dfl abandon, dfl pending and dfl reply)"
    ),
    "PR с кодом вмержен без автоматической приёмки: {url}; конвейер закончен": (
        "the code PR is merged without automatic acceptance: {url}; the pipeline "
        "is finished"
    ),
    (
        "PR с кодом вмержен человеком после одобряющего ревью, приёмка "
        "не завершена: {url}; конвейер закончен"
    ): (
        "the code PR was merged by a human after an approving review, acceptance "
        "is not completed: {url}; the pipeline is finished"
    ),
    "PR с кодом проверен: {url}; мерж — за вами": (
        "the code PR is checked: {url}; merging is up to you"
    ),
    "бриф: propose завершился с кодом {code}": (
        "brief: propose finished with code {code}"
    ),
    "бриф: approve завершился с кодом {code}": (
        "brief: approve finished with code {code}"
    ),
    "бриф ждёт вашего мержа: {url} — после мержа снова dfl run": (
        "the brief awaits your merge: {url} — after the merge, dfl run again"
    ),
    (
        "brief-PR {prs} закрыт без мержа — этот конвейер не "
        "продолжить; dfl abandon бросит его, затем dfl run --subject '<тема>'"
    ): (
        "brief PR {prs} is closed without a merge — this pipeline cannot be "
        "continued; dfl abandon abandons it, then dfl run --subject '<subject>'"
    ),
    "PR ветки {branch} не установлен ({detail}) — повторите": (
        "the PR of branch {branch} is not established ({detail}) — repeat"
    ),
    "brief-PR #{pr} не прочитан ({detail}) — повторите": (
        "brief PR #{pr} was not read ({detail}) — repeat"
    ),
    (
        "у {branch} PR: нет — ожидался ровно один; "
        "разберитесь в репо и повторите dfl run"
    ): (
        "{branch} has no PR — exactly one was expected; "
        "sort it out in the repo and repeat dfl run"
    ),
    (
        "у {branch} PR: {prs} — ожидался ровно один; "
        "разберитесь в репо и повторите dfl run"
    ): (
        "{branch} has PRs: {prs} — exactly one was expected; "
        "sort it out in the repo and repeat dfl run"
    ),
    # --- dfl status ---
    "{run_id}  не читается: {path}": "{run_id}  unreadable: {path}",
    "конвейер закончен ({url} вмержен)": "the pipeline is finished ({url} merged)",
    "смержите {url} — конвейер закончен": "merge {url} — the pipeline is finished",
    "смержите PR прогона, затем dfl run": "merge the run's PR, then dfl run",
    "смержите {url}, затем dfl run": "merge {url}, then dfl run",
    "разберите причину выше и dfl run": "sort out the reason above and dfl run",
    "{hint} (или {abandon})": "{hint} (or {abandon})",
    # --- dfl answer ---
    (
        "--question и --supersede — только вместе с --file: "
        "dfl answer --question <id> --supersede --file answer.yaml"
    ): (
        "--question and --supersede go only together with --file: "
        "dfl answer --question <id> --supersede --file answer.yaml"
    ),
    "--supersede требует --question <id вопроса>": (
        "--supersede needs --question <question id>"
    ),
    (
        "прогон {run_id} не ждёт ответа (статус {status}) — "
        "dfl status покажет, что дальше"
    ): (
        "run {run_id} does not await an answer (status {status}) — "
        "dfl status shows what is next"
    ),
    "нет файла ответа {path} — создайте его\n{form}": (
        "no answer file {path} — create it\n{form}"
    ),
    "сессия интервью не читается: {exc}": (
        "the interview session is unreadable: {exc}"
    ),
    "файл {path} не прочитан как JSON\n{form}": (
        "the file {path} was not read as JSON\n{form}"
    ),
    'в {path} нет непустого "text"\n{form}': ('{path} has no non-empty "text"\n{form}'),
    "у вопроса нет ответа-держателя — dfl run поставит его заново": (
        "the question has no holder answer — dfl run will post it again"
    ),
    "Критерий для «{body}»: {shown}": "Criterion for “{body}”: {shown}",
    "Уточнение к «{body}»: {words}": "Clarification to “{body}”: {words}",
    "незаконченного конвейера с темой {subject!r} нет": (
        "there is no unfinished pipeline with the subject {subject!r}"
    ),
    "Уточните: {question} — повторите dfl correct '<текст с уточнением>'": (
        "Clarify: {question} — repeat dfl correct '<text with the clarification>'"
    ),
    (
        "открытые PR конвейера (бриф, задачи) не тронуты — закройте их сами; "
        "вернуть прогон — перенести каталог обратно в {root}"
    ): (
        "the pipeline's open PRs (brief, tasks) are left untouched — close them "
        "yourself; to restore the run, move the directory back to {root}"
    ),
    # --- lite/pipeline.py ---
    (
        "конвейер после прогона остановился — причина в логе вызова (dfl log); "
        "повторите dfl run"
    ): (
        "the pipeline stopped after the run — the reason is in the call log "
        "(dfl log); repeat dfl run"
    ),
    # --- lite/pending.py ---
    (
        "ответ по существу: dfl answer --items <файл> --id {qid}; "
        "здесь — только «пропустить»"
    ): (
        "an answer on the substance: dfl answer --items <file> --id {qid}; "
        "here — only “skip”"
    ),
    (
        "ответ по существу: dfl answer --items <файл> --id {qid}; "
        "здесь — только «пропустить» или «неизвестно»"
    ): (
        "an answer on the substance: dfl answer --items <file> --id {qid}; "
        "here — only “skip” or “unknown”"
    ),
    "неизвестный вид вопроса: {kind}": "unknown question kind: {kind}",
    # --- lite/owner_review.py ---
    "ask без store: кандидата правки негде сохранить": (
        "ask without store: nowhere to keep the revision candidate"
    ),
    # --- lite/edge_memory.py ---
    "Замечание вернулось после вашего несогласия. Что делаем?": (
        "The finding came back after your disagreement. What do we do?"
    ),
    (
        "Замечание снова блокирует: текст узла изменился после вашего принятия, "
        "принятие больше не действует. Что делаем?"
    ): (
        "The finding blocks again: the node text changed after your acceptance, "
        "the acceptance no longer holds. What do we do?"
    ),
    ("По этому замечанию уже было ваше решение, оно снова блокирует. Что делаем?"): (
        "You already decided on this finding, it blocks again. What do we do?"
    ),
    # --- lite/interview_chat.py ---
    "Вопрос {n} ({label}): {text}": "Question {n} ({label}): {text}",
    "Расскажите про тему «{label}».": "Tell about the topic “{label}”.",
    "Не хватает: {label} — {hint}": "Missing: {label} — {hint}",
    "Уточнение: {question}": "Clarification: {question}",
    # --- lite/output.py ---
    "{name}={raw!r} не целое число ≥ 0 — использую уровень 0": (
        "{name}={raw!r} is not an integer ≥ 0 — using level 0"
    ),
    # --- lite/personal ---
    "шапка task_bridge изменилась: строка про approve не найдена": (
        "the task_bridge header changed: the line about approve was not found"
    ),
    "вид узла {kind!r} не из личного пути: {known}": (
        "node kind {kind!r} is not of the personal path: {known}"
    ),
    "личный прогон не читается, пропущен: {path} ({exc})": (
        "a personal run is unreadable, skipped: {path} ({exc})"
    ),
}
