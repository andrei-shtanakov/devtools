"""Английский словарь `dfl`, группа «репо и установка».

Модули: `lite/init_repo.py`, `lite/install.py`, `lite/report.py`,
`lite/stop_findings.py`, `lite/failure_log.py`. Вливается в `lite.i18n_en.EN`.

В отказах («причина — что сделать») до первого « — » нет апострофов:
`lite.output.split_refusal` считает `'` открывающей кавычкой и не разделит
строку. Тексты шапки и подвала отчёта проходят `report.redact`: в них нет
слов вида `token:`/`auth=` — иначе хвост строки будет скрыт.
"""

from __future__ import annotations

EN_REPO: dict[str, str] = {
    # --- init_repo ---
    "DarkFactory: подготовка репо (dfl init-repo)": (
        "DarkFactory: repo setup (dfl init-repo)"
    ),
    "PR мержит человек, не агент": "the PR is merged by a human, not by the agent",
    "правила ветки": "branch rules",
    "метки": "labels",
    (
        "{subject} не прочитаны ({what}: {detail}) — это не «правил нет»; "
        "проверьте gh auth status и права на репо, затем повторите dfl init-repo"
    ): (
        "{subject} were not read ({what}: {detail}) — this is not “no rules”; "
        "check gh auth status and your rights to the repo, then repeat dfl init-repo"
    ),
    (
        "ruleset ветки {branch} содержит правило pull_request "
        "(обязательных ревью: {count}, ревью владельцев кода: "
        "{owners}); dfl чужую защиту не меняет — "
        "снимите требование ревью сами или смержите PR вручную позже"
    ): (
        "the ruleset of branch {branch} has a pull_request rule "
        "(required reviews: {count}, code owner review: "
        "{owners}); dfl does not change protection it does not own — "
        "remove the review requirement yourself or merge the PR by hand later"
    ),
    "rulesets: ответ не разобран": "rulesets: the response was not parsed",
    "защита ветки": "branch protection",
    "защита ветки: ответ не разобран": (
        "branch protection: the response was not parsed"
    ),
    (
        "защита ветки {branch} требует ревью (обязательных: {count}, "
        "ревью владельцев кода: {owners}); "
        "dfl чужую защиту не меняет — снимите требование сами"
    ): (
        "the protection of branch {branch} requires a review (required: {count}, "
        "code owner review: {owners}); "
        "dfl does not change protection it does not own — remove the requirement "
        "yourself"
    ),
    "git {args}: {detail} — исправьте и повторите": (
        "git {args}: {detail} — fix it and repeat"
    ),
    (
        "ветка по умолчанию неизвестна (нет origin/HEAD даже после "
        "git remote set-head origin -a) — проверьте origin: git remote -v"
    ): (
        "the default branch is unknown (no origin/HEAD even after "
        "git remote set-head origin -a) — check origin: git remote -v"
    ),
    "origin/HEAD не было — выполнено git remote set-head origin -a": (
        "there was no origin/HEAD — ran git remote set-head origin -a"
    ),
    (
        "репо на ветке {current!r}, нужна {default!r} — "
        "git switch {default} и повторите"
    ): (
        "the repo is on branch {current!r}, {default!r} is needed — "
        "git switch {default} and repeat"
    ),
    "рабочее дерево не чисто — закоммитьте или уберите изменения и повторите": (
        "the working tree is not clean — commit or remove the changes and repeat"
    ),
    "{error} — нужен origin на GitHub": "{error} — an origin on GitHub is needed",
    "ответ gh ({what}) не разобран: {error} — повторите dfl init-repo": (
        "the gh response ({what}) was not parsed: {error} — repeat dfl init-repo"
    ),
    (
        "не удалось узнать вашу учётку GitHub (gh api user) — "
        "проверьте gh auth status и повторите"
    ): (
        "could not find out your GitHub account (gh api user) — "
        "check gh auth status and repeat"
    ),
    "список PR": "PR list",
    "ответ gh (pr list) не список — повторите dfl init-repo": (
        "the gh response (pr list) is not a list — repeat dfl init-repo"
    ),
    (
        "открытые PR с веткой {branch} не ваши: {urls} — "
        "это не PR подготовки (форк или чужой автор); проверьте их, "
        "закройте и повторите dfl init-repo"
    ): (
        "the open PRs with branch {branch} are not yours: {urls} — "
        "these are not setup PRs (a fork or another author); check them, "
        "close them and repeat dfl init-repo"
    ),
    "{doc} в репо devtools": "{doc} in the devtools repo",
    "- `{path}` (недостающие строки)": "- `{path}` (missing lines)",
    (
        "Подготовка репо к конвейеру DarkFactory (`dfl init-repo`).\n\n"
        "Добавляемые файлы:\n{files}\n\n"
        "Этот PR мержите вы — агент его не мержит.\n"
        "Дальше: {link}\n"
    ): (
        "Setup of the repo for the DarkFactory pipeline (`dfl init-repo`).\n\n"
        "Files added:\n{files}\n\n"
        "You merge this PR — the agent does not merge it.\n"
        "Next: {link}\n"
    ),
    "ответ gh (label list) не список — повторите dfl init-repo": (
        "the gh response (label list) is not a list — repeat dfl init-repo"
    ),
    "метка {label} не создана: {error}": "label {label} was not created: {error}",
    "номер PR не разобран из {url} — повторите dfl init-repo": (
        "the PR number was not parsed from {url} — repeat dfl init-repo"
    ),
    "метка не поставлена на {url}: {error} — повторите dfl init-repo": (
        "the label was not put on {url}: {error} — repeat dfl init-repo"
    ),
    (
        "PR не создан: {error} — ветка {branch} "
        "уже на origin; создайте PR вручную или удалите ветки "
        "(git branch -D {branch}; git push origin --delete {branch})"
    ): (
        "the PR was not created: {error} — branch {branch} "
        "is already on origin; create the PR by hand or delete the branches "
        "(git branch -D {branch}; git push origin --delete {branch})"
    ),
    (
        "локальная ветка {branch} осталась от прерванного запуска, а PR "
        "нет — удалите: git branch -D {branch} (и, если она уже на origin, "
        "git push origin --delete {branch}), затем повторите"
    ): (
        "local branch {branch} is left from an interrupted call and there is no "
        "PR — delete it: git branch -D {branch} (and, if it is already on origin, "
        "git push origin --delete {branch}), then repeat"
    ),
    (
        "в репо уже есть файлы назначения: {files}"
        " — переименуйте или удалите их (ничего не создано) и повторите"
    ): (
        "the repo already has the destination files: {files}"
        " — rename or delete them (nothing was created) and repeat"
    ),
    "PR подготовки уже открыт: {url} — смержите его сами": (
        "the setup PR is already open: {url} — merge it yourself"
    ),
    "PR подготовки открыт: {url} — смержите его сами, затем dfl run": (
        "the setup PR is open: {url} — merge it yourself, then dfl run"
    ),
    # --- install ---
    (
        "Установлено install.sh DarkFactory; повторный install.sh перезапишет "
        "этот каталог целиком.\n"
    ): (
        "Installed by DarkFactory install.sh; another install.sh run overwrites "
        "this whole directory.\n"
    ),
    "проверьте сеть и доступ к репо, затем повторите install.sh": (
        "check the network and access to the repo, then repeat install.sh"
    ),
    (
        "#!/bin/sh\n"
        "# DarkFactory (режим test) — создано install.sh; повторный install.sh "
        "перепишет.\n"
        "here=$PWD\n"
        'cd "{devtools}" || exit 2\n'
        "exec uv run --frozen --group governance python -m lite.dfl "
        '--cwd "$here" "$@"\n'
    ): (
        "#!/bin/sh\n"
        "# DarkFactory (test mode) — created by install.sh; another install.sh "
        "run rewrites it.\n"
        "here=$PWD\n"
        'cd "{devtools}" || exit 2\n'
        "exec uv run --frozen --group governance python -m lite.dfl "
        '--cwd "$here" "$@"\n'
    ),
    "{path}: ожидалась schema = {schema!r}": "{path}: expected schema = {schema!r}",
    "{path}: у {name} sha не 40-hex: {sha!r}": (
        "{path}: the sha of {name} is not 40-hex: {sha!r}"
    ),
    "{path}: у {name} нет url": "{path}: {name} has no url",
    " (код {code})": " (code {code})",
    "git {verb} в {directory} не удался{detail} — {hint}": (
        "git {verb} in {directory} failed{detail} — {hint}"
    ),
    "{directory}: каталог есть, но это не git-репозиторий": (
        "{directory}: the directory exists but it is not a git repository"
    ),
    "{directory}: origin {origin!r} не совпадает с {url}": (
        "{directory}: origin {origin!r} does not match {url}"
    ),
    "{directory}: локальные изменения — зафиксируйте или уберите": (
        "{directory}: local changes — commit or remove them"
    ),
    "{directory}: нештатная ветка (ожидался detached HEAD)": (
        "{directory}: unexpected branch (a detached HEAD was expected)"
    ),
    (
        "{dest} уже есть и не установлен install.sh — "
        "переименуйте или удалите его и повторите"
    ): (
        "{dest} already exists and was not installed by install.sh — "
        "rename or delete it and repeat"
    ),
    (
        "скил не скопирован в {dest}: {error} — прежняя копия не тронута, "
        "повторите install.sh"
    ): (
        "the skill was not copied to {dest}: {error} — the previous copy is "
        "untouched, repeat install.sh"
    ),
    "--yes: логин GitHub не узнать (gh не вошёл) — укажите --login <логин>": (
        "--yes: the GitHub login cannot be found out (gh is not logged in) — "
        "pass --login <login>"
    ),
    "Логин GitHub [{hint}]: ": "GitHub login [{hint}]: ",
    "Логин GitHub: ": "GitHub login: ",
    "логин GitHub не прочитан": "the GitHub login was not read",
    (
        "логин GitHub не спросить: ввод не из терминала или не читается — "
        "укажите --login <логин>"
    ): (
        "the GitHub login cannot be asked: input is not a terminal or is not "
        "readable — pass --login <login>"
    ),
    "не указан логин GitHub (--login)": "no GitHub login given (--login)",
    (
        "Предупреждение: {path} не в режиме test (mode={mode!r}); "
        "dfl работает только в режиме test — конфиг не изменён."
    ): (
        "Warning: {path} is not in test mode (mode={mode!r}); "
        "dfl works only in test mode — the config was not changed."
    ),
    "логин GitHub для конфига": "GitHub login for the config",
    "без вопросов": "no questions",
    "Есть незавершённые прогоны DarkFactory: {runs}": (
        "There are unfinished DarkFactory runs: {runs}"
    ),
    (
        "Компоненты посреди прогона не обновляются. В каталоге репо каждого "
        "прогона: dfl status покажет, что дальше; закончите его (dfl run) "
        "или бросьте (dfl abandon) — и повторите установку."
    ): (
        "Components are not updated in the middle of a run. In the repo "
        "directory of each run: dfl status shows what is next; finish it "
        "(dfl run) or abandon it (dfl abandon) — and repeat the installation."
    ),
    "Ошибка установки: {error}": "Installation error: {error}",
    (
        "Ошибка установки: {cmd} завершилась с кодом "
        "{code} (вывод выше) — исправьте причину и повторите install.sh"
    ): (
        "Installation error: {cmd} exited with code "
        "{code} (output above) — fix the cause and repeat install.sh"
    ),
    "Компонент {name} @ {sha}": "Component {name} @ {sha}",
    "Конфиг записан: {path}": "Config written: {path}",
    "Обёртка: {path}": "Wrapper: {path}",
    "Скил: {path}": "Skill: {path}",
    'Добавьте в PATH: export PATH="{target}:$PATH"': (
        'Add to PATH: export PATH="{target}:$PATH"'
    ),
    # --- report ---
    "<скрыто>": "<hidden>",
    "**Команда:** `dfl {argv}` — код {code}, {time}, репо `{repo}`": (
        "**Command:** `dfl {argv}` — code {code}, {time}, repo `{repo}`"
    ),
    "неизвестно": "unknown",
    "**Причина:** {cause}": "**Reason:** {cause}",
    "## Где остановилось": "## Where it stopped",
    "прогонов нет": "no runs",
    (
        "- `{run_id}`: status `{status}`, wave {wave}, "
        "последняя операция `{last_op}`, PR {pr}"
    ): (
        "- `{run_id}`: status `{status}`, wave {wave}, "
        "last operation `{last_op}`, PR {pr}"
    ),
    "## Версии": "## Versions",
    "## Конфиг": "## Config",
    "… (обрезано {n} строк)\n": "… (cut {n} lines)\n",
    "## Вывод": "## Output",
    "не читается": "not readable",
    "нет": "none",
    "нет ({reason})": "none ({reason})",
    "пин {pin}, HEAD {head}": "pin {pin}, HEAD {head}",
    "нет (код {code}: {first})": "none (code {code}: {first})",
    "конфиг не читается: {error}": "the config is not readable: {error}",
    "ввод не читается — отчёт не отправлен": (
        "the input is not readable — the report was not sent"
    ),
    (
        "отчёт уйдёт ПУБЛИЧНО; в хвосте — строки dfl и раннера, они могут называть "
        "файлы и PR целевого репо и пересказывать ошибки git/gh; скрыты только "
        "известные формы секретов и домашний каталог — перечитайте отчёт выше "
        "перед отправкой"
    ): (
        "the report will be PUBLIC; the tail holds lines of dfl and the runner, "
        "they may name files and PRs of the target repo and retell git/gh errors; "
        "only known forms of secrets and the home directory are hidden — reread "
        "the report above before sending"
    ),
    (
        "отчёт уйдёт ПУБЛИЧНО; в хвосте — вывод git, gh, раннера и ревью целевого "
        "репо (код, имена файлов и PR); скрыты только известные формы секретов и "
        "домашний каталог — перечитайте отчёт выше перед отправкой"
    ): (
        "the report will be PUBLIC; the tail holds the output of git, gh, the "
        "runner and the review of the target repo (code, names of files and PRs); "
        "only known forms of secrets and the home directory are hidden — reread "
        "the report above before sending"
    ),
    (
        "полный вывод дочерних процессов (git, gh, ревью) из лога в отчёт не "
        "включён; добавить: dfl report --with-log"
    ): (
        "the full output of child processes (git, gh, the review) from the log "
        "is not included in the report; to add it: dfl report --with-log"
    ),
    "используйте dfl report --print и пришлите вывод сами": (
        "use dfl report --print and send the output yourself"
    ),
    "записанного сбоя нет — отправлять нечего": (
        "no recorded failure — nothing to send"
    ),
    (
        "отчёт не отправлен: нет терминала для подтверждения — "
        "подтвердите отправку в терминале или используйте dfl report --print"
    ): (
        "the report was not sent: no terminal to confirm in — "
        "confirm sending in a terminal or use dfl report --print"
    ),
    "Добавить комментарий к {url}? [y/N] ": "Add a comment to {url}? [y/N] ",
    "Отправить в {repo} как публичное issue? [y/N] ": (
        "Send to {repo} as a public issue? [y/N] "
    ),
    "не отправлено": "not sent",
    "отправлено: {url}": "sent: {url}",
    "ответ gh issue list не разобран: {error} — {hint}": (
        "the response of gh issue list was not parsed: {error} — {hint}"
    ),
    "нет origin": "no origin",
    "репо для отчётов не определено: {error} — {hint}": (
        "the repo for reports is not determined: {error} — {hint}"
    ),
    # --- stop_findings ---
    "  рекомендации (проверку не валят, можно оставить):": (
        "  recommendations (they do not fail the check, may be left):"
    ),
    "ревьюер не оценил пункт правил — замечаний к файлу нет": (
        "the reviewer did not rate a rule item — no findings on the file"
    ),
    (
        "смысловая проверка узлов не состоялась — сбой ревьюера, ваш файл ни при "
        "чём; повторите dfl run, повторится — dfl report (подробно: dfl run -v)"
    ): (
        "the semantic check of the nodes did not take place — a reviewer "
        "failure, your file is not the cause; repeat dfl run, if it repeats — "
        "dfl report (details: dfl run -v)"
    ),
    (
        "смысловая проверка узлов не прошла без блокирующих замечаний (пункт "
        "правил не оценён) — повторите dfl run; повторится — dfl report"
    ): (
        "the semantic check of the nodes failed without blocking findings (a "
        "rule item was not rated) — repeat dfl run; if it repeats — dfl report"
    ),
    (
        "поправьте {files} в {target} (ветка {branch}) — коммитить не нужно, "
        "раннер закоммитит сам; затем dfl run {repeat}"
    ): (
        "fix {files} in {target} (branch {branch}) — no need to commit, "
        "the runner commits by itself; then dfl run {repeat}"
    ),
    "(повтор — новый платный вызов проверки)": (
        "(a repeat — a new paid call of the check)"
    ),
    "(после гейта снова пойдёт платная смысловая проверка)": (
        "(after the gate the paid semantic check runs again)"
    ),
    "проверка бандла не прошла: ошибок {n}": "the bundle check failed: errors {n}",
    "проверка бандла не прошла": "the bundle check failed",
    " (вывод: {path})": " (output: {path})",
    "смысловая проверка узлов: блокирующих замечаний {n}": (
        "semantic check of the nodes: blocking findings {n}"
    ),
    ", рекомендаций {n}": ", recommendations {n}",
    "отказ проверки: {text}": "the check failed to run: {text}",
    "файлы {bundle}": "the files of {bundle}",
    # --- failure_log ---
    "вызов его не менял": "the call did not change it",
    "причина не записана": "cause not recorded",
}
