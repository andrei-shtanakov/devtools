#!/bin/sh
# human-merge.sh — ТРИГГЕР человеческого мержа по команде (ADR-ECO-011 D6).
#
# Человеческий акт (candidate-PR §I12 — всегда; финализирующий и любой PR
# по human-политике — лейбл `human-merge-required`) не обязан совершаться в
# браузере: цель DarkFactory — мерж по команде, а не по клику. Команда
# исполняет мерж ОТ УЧЁТКИ ЧЕЛОВЕКА — профилем оператора (HUMAN_GH_CONFIG_DIR,
# иначе `accounts.human_gh_config_dir` конфига DarkFactory), НИКОГДА не
# агентским профилем:
# агентский профиль записал бы человеческий акт агентским, и подпись §I12
# (merged_by ∈ allowlist) не сложилась бы. Это зеркало merge-pr.sh: тот
# сверяет, что мержит учётка агента, этот — что мержит человек из allowlist.
#
# Fail-closed: логин обязан входить в политику подписи — файл
# `policy/approvers.env` репозитория approval-policy (координаты — SSOT
# contracts/approval-policy-source/v1/source.env; `[policy]` конфига
# DarkFactory, если задан, обязан совпасть; в `mode = "test"` репо политики
# нет: логин обязан равняться `accounts.human`, `[policy]` не читается),
# прочитанный по SHA из тела
# candidate-PR (`policy: <repo>@<sha>`; у finalize и прочих PR человеческого
# мержа пина нет — судится актуальная версия); у candidate актуальная версия обязана совпасть с пином —
# иначе мерж не создаст подписи и человеческий акт сгорел бы (спека
# 2026-09-22-approver-policy-trusted-source, §4.5). Переменная окружения
# AUTHORIZED_APPROVER_ACCOUNTS больше не источник: выставленная — отказ.
# PR открыт; mergeStateStatus из разрешающих (тот же перечень, что у
# merge-pr.sh); голова пинуется `sha=` (--expect-head — пин вызывающего).
# Стратегия по умолчанию — merge-коммит: подпись читается из фактов мержа,
# не из формы, а merge-коммит сохраняет историю candidate-ветки видимой.
#
# ГРАНИЦА, которую команда не переходит (devtools#277, решение владельца
# 2026-09-23): защиту ветки она не обходит. Флага `--admin` у неё нет и не
# будет — выдать обвязке право обходить защиту значило бы отдать ей то, чем
# защита и является. Под ruleset'ом, требующим одобряющего ревью, мерж
# пройдёт ТОЛЬКО если ревью на PR есть. В волновом режиме (дефолт с
# 2026-09-23, S13) оно есть всегда: candidate несёт одобряющее ревью
# edge-check от учётки агента, и за две живые приёмки `--admin` не понадобился
# ни разу. В прежнем пути (§I12 одним бандл-PR) у candidate одобряющего
# ревью нет — там команда упрётся в 405, и это НЕ дефект команды: акт
# совершается либо после публикации ревью, либо руками оператора в
# браузере. Называть здесь `make human-merge` единственным способом
# совершить акт было бы обещанием, которого контур не держит.
#
# Коды выхода: 0 — мерж выполнен (или показан при --dry-run); 2 —
# аргументы/профиль/состояние PR (в т.ч. тело без строки `policy:`, версия
# политики не прочитана; у brief-PR — факт форджа не установлен или
# проверяльщик не запустился); 3 — актор не авторизован (логин вне политики,
# политика сменилась после candidate, выставленная переменная) либо заявка
# brief-PR отклонена; 4 — форджа отклонила мерж.
set -eu

usage() {
    echo "usage: human-merge.sh <repo> <pr-number> [--expect-head <sha>]" \
        "[--merge|--squash] [--dry-run]" >&2
    echo "  <repo> — repo directory name in the fleet; merge from OPERATOR account" >&2
    echo "  (HUMAN_GH_CONFIG_DIR, else accounts.human_gh_config_dir from" >&2
    echo "  DarkFactory config; agent profile — refused)" >&2
    echo "  login must be in approval-policy (version — pin from PR body);" >&2
    echo "  in mode=test policy repo is absent: login must equal accounts.human" >&2
    echo "  AUTHORIZED_APPROVER_ACCOUNTS is no longer read — if set, the run is refused" >&2
    echo "  does NOT bypass branch protection (no --admin): under a ruleset with required" >&2
    echo "  review, merge proceeds only when a review exists on the PR (devtools#277)" >&2
}

die() { _code="$1"; shift; echo "$*" >&2; exit "$_code"; }

script_dir=$(cd "$(dirname "$0")" && pwd)
. "$script_dir/ssot_env.sh"
. "$script_dir/df_config.sh"
. "$script_dir/approval_branches.sh"
APPROVAL_PATTERNS="${APPROVAL_PATTERNS:-\
$script_dir/contracts/approval-branches/v1/patterns.env}"

[ $# -ge 2 ] || { usage; exit 2; }
repo="$1"; pr="$2"; shift 2
expect_head=""; method="merge"; dry_run=0
while [ $# -gt 0 ]; do
    case "$1" in
        --expect-head)
            [ $# -ge 2 ] || die 2 "--expect-head requires a sha"
            expect_head="$2"; shift 2 ;;
        --merge) method="merge"; shift ;;
        --squash) method="squash"; shift ;;
        --dry-run) dry_run=1; shift ;;
        *) usage; exit 2 ;;
    esac
done
case "$pr" in *[!0-9]*|"") die 2 "PR number must be an integer: '$pr'" ;; esac

# Профиль человека: HUMAN_GH_CONFIG_DIR, иначе `accounts.human_gh_config_dir`
# конфига DarkFactory (df_config.sh; отказ конфига — код 2). Агентский профиль
# (тот же порядок, что у merge-pr.sh: MERGE_GH_CONFIG_DIR, REVIEW_GH_CONFIG_DIR,
# `accounts.agent_gh_config_dir`) здесь отказ по построению — сверка логина
# ниже его не пропустит, но названный явно он отбивается раньше и понятнее.
# Режим конфига (`mode`): в `test` одна учётка на обе роли (утверждающий —
# `accounts.human`, репо политики нет); без файла конфига — путь strict.
case "${XDG_CONFIG_HOME:-}" in
    /*) df_conf_file="$XDG_CONFIG_HOME/darkfactory/config.toml" ;;
    *)  df_conf_file="$HOME/.config/darkfactory/config.toml" ;;
esac
df_mode=strict
if [ -e "$df_conf_file" ] || [ -L "$df_conf_file" ]; then
    df_mode=$(df_cfg mode) || exit $?
fi
human_profile="${HUMAN_GH_CONFIG_DIR:-}"
if [ -z "$human_profile" ]; then
    human_profile=$(df_cfg accounts.human_gh_config_dir) || exit $?
fi
agent_profile="${MERGE_GH_CONFIG_DIR:-${REVIEW_GH_CONFIG_DIR:-}}"
if [ -z "$agent_profile" ]; then
    agent_profile=$(df_cfg accounts.agent_gh_config_dir) || exit $?
fi
if [ "$df_mode" != "test" ] && [ "$human_profile" = "$agent_profile" ]; then
    die 2 "human profile points to the agent profile ($agent_profile) — \
human merge from agent account is not possible"
fi
gh_h() {
    GH_CONFIG_DIR="$human_profile" gh "$@"
}

if [ -z "${FLEET_ROOT:-}" ]; then FLEET_ROOT=$(df_cfg workspace.root) || exit $?; fi
repo_dir="$FLEET_ROOT/$repo"
[ -d "$repo_dir" ] || die 2 "repo '$repo' not found in $FLEET_ROOT"
origin_url=$(git -C "$repo_dir" config --get remote.origin.url) \
    || die 2 "'$repo' has no remote origin configured"
case "$origin_url" in
    git@github.com:*)       slug="${origin_url#git@github.com:}" ;;
    https://github.com/*)   slug="${origin_url#https://github.com/}" ;;
    ssh://git@github.com/*) slug="${origin_url#ssh://git@github.com/}" ;;
    *) die 2 "origin '$origin_url' does not look like a GitHub URL" ;;
esac
slug="${slug%.git}"

# Источник политики подписи — репозиторий approval-policy (спека
# 2026-09-22-approver-policy-trusted-source, §4.5). Переменная окружения
# больше не источник: выставленная — отказ, чтобы старое правило не
# исполнялось молча не так, как задумано.
[ -z "${AUTHORIZED_APPROVER_ACCOUNTS+x}" ] || die 3 "AUTHORIZED_APPROVER_ACCOUNTS is set, but this variable is no longer the policy source — the source is the approval-policy repository; unset it"
# strict: координаты — SSOT contracts/approval-policy-source/v1/source.env под
# authority-root; конфиг домашнего каталога источник не перенаправляет, а
# `[policy]` конфига обязан с SSOT совпасть (иначе отказ 2; отсутствие
# `[policy]` в strict отбивает загрузчик). test: репо политики нет, `[policy]`
# не используется и не сверяется, approver = `accounts.human`.
# Правило — как в governance/policy_rule.py.
src="$script_dir/contracts/approval-policy-source/v1/source.env"
p_repo=$(ssot_key "$src" APPROVAL_POLICY_REPO "SSOT policy source") || exit $?
p_ref=$(ssot_key "$src" APPROVAL_POLICY_REF "SSOT policy source") || exit $?
p_path=$(ssot_key "$src" APPROVAL_POLICY_PATH "SSOT policy source") || exit $?
# Файла конфига нет — нет и `[policy]`, сверять нечего (путь — правило
# `config_home` из governance/df_config.py (act_settings его реэкспортирует):
# только абсолютный XDG_CONFIG_HOME, иначе ~/.config).
if [ -e "$df_conf_file" ] || [ -L "$df_conf_file" ]; then
    if [ "$df_mode" = "test" ]; then
        : # test: `[policy]` не используется и не сверяется (репо политики нет)
    else
        c_repo=$(df_cfg policy.repo) || exit $?
        c_ref=$(df_cfg policy.ref) || exit $?
        c_path=$(df_cfg policy.path) || exit $?
        [ "$c_repo|$c_ref|$c_path" = "$p_repo|$p_ref|$p_path" ] || die 2 "config \
[policy] diverges from authority-root SSOT: config $c_repo@$c_ref:$c_path, \
$src $p_repo@$p_ref:$p_path"
    fi
fi
p_owner="${p_repo%%/*}"; p_name="${p_repo#*/}"

login=$(gh_h api user --jq .login 2>&1) || die 2 "operator profile not responding: $login"

if ! facts=$(gh_h pr view "$pr" --repo "$slug" \
        --json state,headRefOid,mergeStateStatus,body,headRefName \
        --jq '.state, .headRefOid, .mergeStateStatus, (.body // "" | gsub("\n";" ")), .headRefName' 2>&1); then
    die 2 "could not read PR ${slug}#${pr}: $facts"
fi
state=$(printf '%s\n' "$facts" | sed -n '1p')
head_oid=$(printf '%s\n' "$facts" | sed -n '2p')
merge_state=$(printf '%s\n' "$facts" | sed -n '3p')
body=$(printf '%s\n' "$facts" | sed -n '4p')
head_ref=$(printf '%s\n' "$facts" | sed -n '5p')
[ "$state" = "OPEN" ] || die 2 "PR ${slug}#${pr} is not open (state=$state)"
[ -n "$head_oid" ] || die 2 "PR ${slug}#${pr}: head not established"
# Имя ветки — вход классификации ниже; пустое или `null` ушло бы в ветвь
# «прочий PR» и сняло проверку пина (major адресного ревью PR #344).
[ -n "$head_ref" ] && [ "$head_ref" != "null" ] \
    || die 2 "PR ${slug}#${pr}: head branch name not established — PR type unknown, merge not performed"

# brief-PR (спека need-stage §11.3 п.6): заявка читается форджем по
# ПРОВЕРЕННОЙ голове `head_oid`; мерж ниже пинуется тем же sha= — смена
# головы между проверкой и мержем отказывает на стороне форджи. Тело и
# метки PR в решении не участвуют. Проверяльщик — узкий
# governance/brief_merge_check.py: он, вся цепочка его импортов и
# pyproject.toml/uv.lock — под authority-root и харнесс-гвардом (ревью #573).
# Запуск исключает подмешивание: `python -I` (без PYTHONPATH, user site и
# cwd), закреплённые зависимости ровно по uv.lock (`--frozen --exact`) в
# СВОЁМ окружении (UV_PROJECT_ENVIRONMENT задаётся здесь, не наследуется),
# без uv.toml/.env (`--no-config --no-env-file`). Форму распознаёт тест
# инварианта; иная — отказ теста.
brief_check_env="${HOME}/.cache/devtools/brief-merge-check-venv"
# Коды проверяльщика (brief_merge_check.main) — свои, вне кодов `uv` и
# интерпретатора (ревью #573, круги 3–4): 11 — заявка отклонена (код 3);
# 10 — факт форджа не установлен, повторите (код 2); всё прочее (2/1 от
# `uv`, 127 — нет `uv`, 12 — ошибка проверяльщика) — проверяльщик не дал
# результата (код 2), «повторите» при этом НЕ печатается.
brief_check_failed() {
    case "$1" in
        11) die 3 "brief-PR ${slug}#${pr}: request rejected — merge not performed" ;;
        10) die 2 "brief-PR ${slug}#${pr}: forge fact not established — retry" ;;
        *) die 2 "brief-PR ${slug}#${pr}: checker did not launch or did not produce a result (code $1) — merge not performed" ;;
    esac
}
brief_pin=""
case "$head_ref" in
    brief/*)
        brief_pin=$(cd "$script_dir" && GH_CONFIG_DIR="$human_profile" \
            UV_PROJECT_ENVIRONMENT="$brief_check_env" \
            uv run --frozen --exact --no-config --no-env-file \
            python -I "$script_dir/governance/brief_merge_check.py" \
            --repo "$slug" --pr "$pr" --head "$head_oid") \
            || brief_check_failed $?
        brief_pin=$(printf '%s\n' "$brief_pin" | tail -n 1)
        case "$brief_pin" in
            *[!0-9a-f]*|"") die 2 "brief-PR ${slug}#${pr}: checker did not return a policy pin" ;;
        esac
        [ "${#brief_pin}" -eq 40 ] || die 2 "brief-PR ${slug}#${pr}: policy pin is not 40 hex"
        ;;
esac
# Версия политики, по которой судится логин. У candidate-PR (форма ветки —
# из того же SSOT, что у merge-pr.sh) версия ЗАКРЕПЛЕНА заявкой и написана
# в теле (`policy: <repo>@<sha>`, пишет approve_node): актуальная обязана
# совпасть с пином, иначе мерж не создаст подписи и акт сгорит. У любого
# другого PR человеческого мержа (finalize-PR под «Мерж: человек», лейбл
# human-merge-required) пина нет и быть не должно — судится актуальная
# версия.
# test: репо политики нет — утверждающий один, `accounts.human` (логин профиля
# обязан совпасть); пин и версия политики не читаются. Ниже, до `fi` после
# проверки allowlist, — путь strict без изменений (не переотступлен).
if [ "$df_mode" = "test" ]; then
    human_account=$(df_cfg accounts.human) || exit $?
    [ "$login" = "$human_account" ] || die 3 "login '$login' is not accounts.human ('$human_account'): cannot sign from this profile"
    case "$head_ref" in
        brief/*)
            # Версия синтетической политики = функция accounts.human: если
            # утверждающий сменился после проверки brief-PR — акт не сойдётся.
            current=$(df_cfg test.approver_version) || exit $?
            [ "$current" = "$brief_pin" ] || die 3 "approver in config changed after brief-PR check (pin $brief_pin, current $current) — merge would not produce a valid act" ;;
    esac
else
_globs=$(approval_globs "$APPROVAL_PATTERNS") || exit $?
candidate_glob=$(printf '%s\n' "$_globs" | sed -n '1p')
finalize_glob=$(printf '%s\n' "$_globs" | sed -n '2p')
current=$(gh_h api graphql -f 'query=query($o:String!,$n:String!,$q:String!,$p:String!){repository(owner:$o,name:$n){ref(qualifiedName:$q){target{... on Commit{history(first:1,path:$p){nodes{oid}}}}}}}' \
    -F "o=$p_owner" -F "n=$p_name" -F "q=refs/heads/$p_ref" -F "p=$p_path" \
    --jq '.data.repository.ref.target.history.nodes[0].oid' 2>&1) \
    || die 2 "policy version $p_repo not read: $current"
case "$head_ref" in
    brief/*)
        # Мержер авторизуется по пину, ПРОВЕРЕННОМУ вместе с заявкой; если
        # актуальная версия ушла после проверки — мерж не создал бы годного
        # акта (ревью части B, B1).
        [ "$current" = "$brief_pin" ] || die 3 "policy changed after brief-PR check (pin $brief_pin, current $current) — merge would not produce a valid act"
        version="$brief_pin" ;;
    $finalize_glob)
        # finalize — суффикс candidate-формы, проверяется ПЕРВЫМ: иначе
        # candidate-глоб накрыл бы и его (тот же порядок, что у merge-pr.sh).
        version="$current" ;;
    $candidate_glob)
        pin=$(printf '%s\n' "$body" | sed -n 's/.*policy: [^@ ]*@\([0-9a-f]\{40\}\).*/\1/p' | head -n 1)
        [ -n "$pin" ] || die 2 "PR ${slug}#${pr}: candidate has no 'policy: <repo>@<sha>' line in body — old-format candidate; create a new candidate"
        [ "$current" = "$pin" ] || die 3 "policy changed after candidate (pinned $pin, current $current) — merge would not produce a valid signature; create a new candidate"
        version="$pin" ;;
    *)
        version="$current" ;;
esac
text=$(gh_h api graphql -f 'query=query($o:String!,$n:String!,$s:GitObjectID!,$p:String!){repository(owner:$o,name:$n){object(oid:$s){... on Commit{file(path:$p){object{... on Blob{text}}}}}}}' \
    -F "o=$p_owner" -F "n=$p_name" -F "s=$version" -F "p=$p_path" \
    --jq '.data.repository.object.file.object.text' 2>&1) \
    || die 2 "policy $p_repo@$version not read: $text"
# `file: null` печатается как строка `null` → ниже отказ «без ключа» (код 3):
# для скрипта это приемлемо и названо здесь.
allow=$(printf '%s\n' "$text" | sed -n 's/^[[:space:]]*AUTHORIZED_APPROVER_ACCOUNTS=//p' | head -n 1 | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
[ -n "$allow" ] || die 3 "policy $p_repo@$version has no AUTHORIZED_APPROVER_ACCOUNTS — no one can sign"
_ok=0
_saved_ifs="$IFS"; IFS=','
for _acc in $allow; do
    _acc=$(printf '%s' "$_acc" | tr -d ' ')
    [ "$_acc" = "$login" ] && _ok=1
done
IFS="$_saved_ifs"
[ "$_ok" -eq 1 ] || die 3 "login '$login' is not in policy $p_repo@$version ($allow)"
fi
if [ -n "$expect_head" ] && [ "$expect_head" != "$head_oid" ]; then
    die 2 "PR ${slug}#${pr}: head is $head_oid, caller expected $expect_head — re-verify"
fi
# Тот же allowlist состояний, что у merge-pr.sh: BLOCKED — политика базы
# для обычного актора, человек с bypass мержит; DIRTY/BEHIND/UNKNOWN — нет.
case "$merge_state" in
    CLEAN|HAS_HOOKS|UNSTABLE|BLOCKED) : ;;
    *) die 2 "PR ${slug}#${pr}: mergeStateStatus='$merge_state' not among \
merge-permitting values (CLEAN|HAS_HOOKS|UNSTABLE|BLOCKED)" ;;
esac

if [ "$dry_run" -eq 1 ]; then
    echo "human-merge (dry-run): $login merges ${slug}#${pr} ($method, sha=$head_oid, merge_state=$merge_state)"
    exit 0
fi
if ! out=$(gh_h api -X PUT "repos/$slug/pulls/$pr/merge" \
        -f merge_method="$method" -f sha="$head_oid" 2>&1); then
    die 4 "forge rejected merge of ${slug}#${pr}: $out"
fi
echo "merged by human: ${slug}#${pr} ($method, head $head_oid, merge_state=$merge_state) by $login"
