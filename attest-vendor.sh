#!/bin/sh
# attest-vendor.sh — детерминированная аттестация целостности вендор-копии
# review-kit на волновом PR ре-вендора (решение владельца 2026-09-19).
#
# Зачем: волновой PR ре-вендора кита — побайтовая копия файлов из апстрима
# (steward), содержательного ревью там нет и быть не должно. Но правило
# ветки требует одобряющего ревью, а автор PR — учётка оператора, которая
# не может одобрить сама себя.
#
# ПРИНЦИП (ревью 6af24ee, фикс-заход; уточнение 1ce441b..HEAD, решение
# владельца): инструмент публикует одобрение от имени машины, значит НИ
# ОДИН факт, определяющий исход, не приходит из дерева проверяемого PR —
# ни перечень файлов, ни инвентарь, ни код чекера, ни текст, попадающий в
# тело. Всё доверенное — из апстрима (steward) и из GitHub API
# (baseRefName/headRefOid/state/reviews), а не из содержимого самого
# PR-диффа.
#
# Конкретно это значит:
#   - SOURCE-коммит из PIN головы (`upstream_sha`) — только САНИТАРНАЯ
#     проверка провенанса: обязан существовать и быть ПРЕДКОМ доверенной
#     ветки steward (origin/master), а не произвольным/чужим/выдуманным
#     коммитом. Дальше он в сверке НЕ участвует;
#   - и инвентарь (checksum.sh), и побайтовая/режимная сверка идут против
#     ТЕКУЩЕГО $STEWARD_TRUSTED_REF steward, а не против названного в PIN
#     коммита. Так откат на старый (но всё ещё валидный) коммит steward
#     закрывается ПО СУЩЕСТВУ — содержимое той эпохи просто не совпадёт с
#     сегодняшним апстримом — а не слежкой за направлением истории; PR,
#     не менявший кит, остаётся валиден при любом движении мастера
#     steward, а ре-вендор, отставший от реального изменения кита,
#     обязан покраснеть. Побочный эффект назван явно: пока волна едет,
#     движение кита в steward делает уже открытые PR волны недействи-
#     тельными до повторного прогона — это осознанное свойство, не дефект;
#   - инвентарь и полноту PIN проверяет checksum.sh, ИЗВЛЕЧЁННЫЙ ИЗ
#     ТЕКУЩЕГО АПСТРИМА и исполненный против дерева головы — не checksum.sh
#     из головы PR (тот же чекер, который PR мог ослабить);
#   - PR обязан целиком лежать внутри состава кита (диапазон base..head) —
#     иначе аттестация одобрила бы посторонний диф;
#   - тело называет ЧЕСТНОЕ число — N из M членов апстрима, где M читается
#     из ДОВЕРЕННОГО (апстримного) инвентаря, а не подгоняется под то, что
#     нашлось в PIN головы: легально отсутствующий переходный член
#     (`?path`, двухшаговый ре-вендор состава кита) называется поимённо, а
#     не растворяется в формулировке «все совпали»;
#   - побайтовая и режимная сверка каждого члена кита с апстримом идёт по
#     git-объектам (ls-tree: mode+blob-oid), не по чекауту — так же надёжно
#     ловит и расхождение контента, и потерянный/лишний бит исполнения, и
#     подмену обычного файла симлинком;
#   - в тело аттестации идёт ТОЛЬКО наш собственный вычисленный текст —
#     вывод чужого (даже апстримного) кода в тело не копируется, только в
#     stderr для оператора; страж перед публикацией отказывает, если в
#     теле оказалась хоть одна лишняя `<!--`-последовательность;
#   - доставленный CHANGES_REQUESTED от учётки агента на этом PR не гасится
#     синтетическим approve; повтор на той же голове идемпотентен (дедуп).
#
# Материализация головы PR и профиль публикации — тем же приёмом, что у
# review-pr.sh: служебный ref (свой — refs/attest/pr-<N>, не общий с
# review-pr.sh) + временный detached worktree, рабочее дерево целевого репо
# не трогается; публикация — под отдельным профилем gh (GH_CONFIG_DIR,
# аккаунт агента), логин сверяется перед публикацией.
#
# Коды выхода:
#   0 — сверка чиста, аттестация опубликована (или dry-run, или уже была
#       опубликована на этой голове — дедуп);
#   2 — конфигурация, аргументы, состояние PR, публикация, невозможность
#       установить факт (fail-closed: неустановленный факт — против
#       публикации);
#   3 — сверка НЕ прошла (апстрим не предок доверенной ветки, PR трогает
#       пути вне кита, расхождение с апстримом, красный checksum.sh),
#       аттестация не публикуется;
#   4 — голова PR уехала между сверкой и публикацией.
set -eu

usage() {
    echo "usage: attest-vendor.sh <repo> <pr> [--dry-run]" >&2
    echo "  <repo> — repo directory name in the fleet (e.g. dispatcher)" >&2
    echo "  <pr> — PR number for the kit re-vendor in that repo" >&2
    echo "  --dry-run — print attestation body, publish nothing" >&2
    echo "  CONSTRAINT: only PRs consisting EXACTLY of kit members and" >&2
    echo "  their PIN are attested. A PR carrying anything else — e.g." >&2
    echo "  .github/codex/review-prompt.md, intentionally outside the" >&2
    echo "  inventory (repo data, not a kit member) — is rejected with" >&2
    echo "  code 3. This is not a defect: approving a full PR after" >&2
    echo "  checking only the kit is not allowed. Such a PR requires a" >&2
    echo "  normal review." >&2
}

die() {
    _code="$1"; shift
    echo "$*" >&2
    exit "$_code"
}

# Профиль публикации — тот же, что у review-pr.sh (выставляется перед
# preflight профиля ниже).
gh_r() {
    GH_CONFIG_DIR="$REVIEW_GH_CONFIG_DIR" gh "$@"
}

# Корень флота — `workspace.root` конфига; FLEET_ROOT — оверрайд для тестов.
# Апстрим steward — сосед по флоту; STEWARD_DIR — отдельный оверрайд.
# Доверенная ветка steward, против которой проверяется ancestry (I1).
script_dir=$(cd "$(dirname "$0")" && pwd)
. "$script_dir/df_config.sh"
STEWARD_TRUSTED_REF="${STEWARD_TRUSTED_REF:-origin/master}"
MARKER_NAME="ai-prosto-vendor-attestation"
# Хвостовой \r (чекаут с autocrlf) срезается везде, где читаются строки
# PIN — как в апстримном checksum.sh (тот же класс правки: зелёный чекер и
# красный аттестатор не должны расходиться на одном и том же чекауте).
cr=$(printf '\r')

repo=""
pr=""
dry_run=0
while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) dry_run=1; shift ;;
        -*) usage; exit 2 ;;
        *)
            if [ -z "$repo" ]; then repo="$1"
            elif [ -z "$pr" ]; then pr="$1"
            else usage; exit 2
            fi
            shift ;;
    esac
done
if [ -z "$repo" ] || [ -z "$pr" ]; then
    usage
    exit 2
fi
case "$pr" in
    *[!0-9]*|"") die 2 "PR number must be an integer, got: '$pr'" ;;
esac

if [ -z "${FLEET_ROOT:-}" ]; then FLEET_ROOT=$(df_cfg workspace.root) || exit $?; fi
repo_dir="$FLEET_ROOT/$repo"
[ -d "$repo_dir" ] || die 2 "repo '$repo' not found in $FLEET_ROOT"
repo_dir=$(cd "$repo_dir" && pwd)

steward_dir="${STEWARD_DIR:-$FLEET_ROOT/steward}"
[ -d "$steward_dir" ] || die 2 "upstream 'steward' not found: $steward_dir"
steward_dir=$(cd "$steward_dir" && pwd)

if ! command -v jq >/dev/null 2>&1; then
    die 2 "jq not found — cannot determine prior review state (red verdict/dedup)," \
        "attestation not published."
fi

# Slug из СЫРОГО remote.origin.url — та же логика, что у review-pr.sh.
if ! origin_url=$(git -C "$repo_dir" config --get remote.origin.url); then
    die 2 "remote origin not configured for '$repo'"
fi
case "$origin_url" in
    git@github.com:*)        slug="${origin_url#git@github.com:}" ;;
    https://github.com/*)    slug="${origin_url#https://github.com/}" ;;
    ssh://git@github.com/*)  slug="${origin_url#ssh://git@github.com/}" ;;
    *) die 2 "origin '$origin_url' does not look like GitHub — cannot derive slug" ;;
esac
slug="${slug%.git}"
case "$slug" in
    */*) : ;;
    *) die 2 "could not parse owner/name from origin '$origin_url'" ;;
esac

# Профиль публикации — env, иначе конфиг DarkFactory (`accounts.agent*`,
# df_config.sh); зашитых умолчаний нет, отказ конфига — код 2.
if [ -z "${REVIEW_GH_CONFIG_DIR:-}" ]; then
    REVIEW_GH_CONFIG_DIR=$(df_cfg accounts.agent_gh_config_dir) || exit $?
fi
if [ -z "${REVIEW_LOGIN:-}" ]; then
    REVIEW_LOGIN=$(df_cfg accounts.agent) || exit $?
fi

# Preflight профиля — ДО любых обращений к PR.
[ -d "$REVIEW_GH_CONFIG_DIR" ] || die 2 "attester profile not found: \
$REVIEW_GH_CONFIG_DIR — run:
  GH_CONFIG_DIR=\"$REVIEW_GH_CONFIG_DIR\" gh auth login --hostname github.com --web"
if ! login=$(gh_r api user --jq .login 2>&1); then
    die 2 "attester profile not responding: $login"
fi
[ "$login" = "$REVIEW_LOGIN" ] \
    || die 2 "profile returned login '$login', expected '$REVIEW_LOGIN' — \
wrong account, publishing not allowed"

if ! pr_info=$(gh_r pr view "$pr" --repo "$slug" \
    --json baseRefName,headRefOid,state \
    --jq '.baseRefName + " " + .headRefOid + " " + .state' 2>&1); then
    die 2 "could not read PR ${slug}#${pr}: $pr_info"
fi
read -r base_ref head_oid state <<EOF
$pr_info
EOF
[ "$state" = "OPEN" ] || die 2 "PR ${slug}#${pr} is not open (state=$state)"

work=$(mktemp -d)
attest_tree_added=0
attest_ref="refs/attest/pr-$pr"
# shellcheck disable=SC2329  # trap EXIT invokes cleanup indirectly.
cleanup() {
    if [ "$attest_tree_added" -eq 1 ]; then
        git -C "$repo_dir" worktree remove --force "$work/attest-tree" \
            >/dev/null 2>&1 || true
    fi
    git -C "$repo_dir" update-ref -d "$attest_ref" >/dev/null 2>&1 || true
    rm -rf "$work"
}
trap cleanup EXIT

# --- Прошлые ревью $REVIEW_LOGIN: красный вердикт и дедуп (I3) -------------
# Один запрос к /reviews обслуживает оба guard'а ниже. Отказ API/jq здесь
# fail-closed (die 2), а не деградация с предупреждением, как в review-pr.sh:
# там это defense-in-depth поверх бюджетного барьера, здесь — единственная
# защита от гашения красного вердикта и от повторной публикации.
if ! reviews_json=$(gh_r api --paginate "repos/$slug/pulls/$pr/reviews" \
    2>&1); then
    die 2 "could not read prior reviews ${slug}#${pr}: $reviews_json"
fi
if ! lr_delivered_state=$(printf '%s' "$reviews_json" | jq -rs \
    '([ .[][] | select(.user.login == "'"$REVIEW_LOGIN"'")
       | select(.state == "APPROVED" or .state == "CHANGES_REQUESTED") ]
     | last) as $r | if $r == null then "none" else $r.state end' \
    2>&1); then
    die 2 "could not parse prior reviews ${slug}#${pr} (jq): \
$lr_delivered_state"
fi
[ "$lr_delivered_state" != "CHANGES_REQUESTED" ] || die 2 "last delivered \
review by $REVIEW_LOGIN on ${slug}#${pr} is CHANGES_REQUESTED: \
attestation not published (does not dismiss red verdict with synthetic \
approve) — PR remains for a human."

# --- Материализация головы PR (review-pr.sh, тот же приём) -----------------
if ! fetch_err=$(git -C "$repo_dir" fetch -q origin \
    "+pull/$pr/head:$attest_ref" 2>&1); then
    echo "$fetch_err" >&2
    die 2 "could not fetch head of PR ${slug}#${pr}"
fi
head_sha=$(git -C "$repo_dir" rev-parse "$attest_ref")
if [ "$head_sha" != "$head_oid" ]; then
    echo "NOTE: API returned head $head_oid, fetched $head_sha —" \
        "attesting the fetched version." >&2
fi

# Дедуп НЕ здесь: он стоит ПОСЛЕ сверки (см. ниже, перед публикацией) и
# ключуется полным маркером, включая upstream. Ранний выход по одной лишь
# голове делал бы недостижимым то, что шапка и тело обещают оператору как
# средство от протухания: апстрим уехал, голова не двигалась, повторный
# прогон — и он бы вышел нулём, не выполнив ни одной проверки.

head_tree="$work/attest-tree"
if ! worktree_err=$(git -C "$repo_dir" worktree add --detach \
    "$head_tree" "$head_sha" 2>&1); then
    echo "$worktree_err" >&2
    die 2 "could not materialize head $head_sha into a temporary worktree"
fi
attest_tree_added=1

# --- SOURCE из PIN головы ---------------------------------------------------
pin_rel="scripts/review/PIN"
pin_path="$head_tree/$pin_rel"
[ ! -L "$pin_path" ] \
    || die 2 "PIN is a symlink, must be a regular file: $pin_rel"
[ -f "$pin_path" ] || die 2 "PR head ${slug}#${pr} has no $pin_rel"
[ -r "$pin_path" ] || die 2 "$pin_rel in PR head is not readable"

# Извлекает SHA (возможно, СОКРАЩЁННЫЙ) апстрима из строки "# SOURCE:
# steward @ <sha> ..." файла $1 в parsed_sha; $2 — человекочитаемое имя
# источника для сообщений об ошибке. Формат во флоте — сокращённый SHA (7
# hex, как `git log --oneline`; боевые примеры: devtools a2d7e71, maestro
# 1634af7): полный 40-hex здесь НЕ требуется — единственность и
# существование коммита проверяются НИЖЕ, разрешением против доверенного
# steward (`git rev-parse --verify`), а не строковой длиной. Git сам
# откажет на неоднозначном префиксе и на несуществующем коммите — строгость
# не теряется, просто переносится с формата на факт.
parse_source_sha() {
    _pss_line=$(grep -m1 '^# SOURCE: steward @ ' "$1") || \
        die 2 "no '# SOURCE: steward @ <sha>' line in $2 — claimed \
upstream not named"
    _pss_line=${_pss_line%"$cr"}
    parsed_sha="${_pss_line#'# SOURCE: steward @ '}"
    parsed_sha="${parsed_sha%% *}"
    case "$parsed_sha" in
        ''|*[!0-9a-f]*) die 2 "upstream SHA is not hex, got from \
SOURCE line '$_pss_line' ($2): '$parsed_sha'" ;;
    esac
}
parse_source_sha "$pin_path" "$pin_rel in PR head"
upstream_sha_raw="$parsed_sha"

# --- I1: провенанс SOURCE обязан быть вменяемым — резолвиться в ЕДИНСТВЕННЫЙ
# коммит И быть предком доверенной ветки steward. Дальше резолвленный
# upstream_sha в сверке НЕ используется (решение владельца): именованный
# коммит — это только санитарная проверка происхождения («это настоящий, не
# выдуманный и не посторонний коммит steward»), а не якорь сравнения. Сверка
# ниже идёт против ТЕКУЩЕГО $STEWARD_TRUSTED_REF — так откат закрывается ПО
# СУЩЕСТВУ (старое содержимое просто не совпадёт с нынешним апстримом), не
# слежкой за направлением движения истории: PR, назвавший прошлогодний
# коммит, но фактически везущий байты, совпадающие с сегодняшним апстримом,
# легален; PR, совпадающий только со своим устаревшим SOURCE, — нет.
# Побочный эффект, названный явно: пока волна ре-вендора едет, движение
# кита в steward делает уже открытые PR волны недействительными до
# обновления — это осознанное свойство правила, не дефект.
if ! fetch_err=$(git -C "$steward_dir" fetch -q origin 2>&1); then
    echo "$fetch_err" >&2
    die 2 "could not refresh steward (git fetch origin) — without a fresh \
base, ancestry check and upstream comparison cannot be trusted."
fi
if ! upstream_sha=$(git -C "$steward_dir" rev-parse --verify \
    "${upstream_sha_raw}^{commit}" 2>"$work/resolve-source.err"); then
    cat "$work/resolve-source.err" >&2
    die 2 "upstream SHA '$upstream_sha_raw' from $pin_rel in PR head does not \
resolve to a single steward commit (unknown or ambiguous after fetch) — \
provenance not confirmed"
fi
if ! git -C "$steward_dir" merge-base --is-ancestor \
    "$upstream_sha" "$STEWARD_TRUSTED_REF"; then
    die 3 "steward @ $upstream_sha is NOT an ancestor of trusted branch \
$STEWARD_TRUSTED_REF — claimed upstream is outside trusted history, \
attestation not published."
fi
# Коммит, с которым реально идёт сверка — ПИННУЕТСЯ здесь же (не просто имя
# ветки): фетч и разрешение $STEWARD_TRUSTED_REF в одну и ту же строку —
# извлечение checksum.sh и ls-tree ниже обязаны видеть ОДНО и то же
# состояние апстрима, а не ветку, которая теоретически могла бы уехать
# между двумя git-командами.
current_upstream_sha=$(git -C "$steward_dir" rev-parse \
    "$STEWARD_TRUSTED_REF") \
    || die 2 "could not resolve $STEWARD_TRUSTED_REF in steward"

# Фетч базы PR нужен для I2 (диапазон диффа) ниже.
if ! fetch_err=$(git -C "$repo_dir" fetch -q origin \
    "+refs/heads/$base_ref:refs/remotes/origin/$base_ref" 2>&1); then
    echo "$fetch_err" >&2
    die 2 "could not refresh base origin/$base_ref"
fi

# --- Инвентарь и полнота PIN: checksum.sh ИЗ ТЕКУЩЕГО АПСТРИМА -------------
# Код из PR не исполняется никогда: чекер извлекается из steward на
# $current_upstream_sha (пиненный $STEWARD_TRUSTED_REF, НЕ upstream_sha из
# PIN — решение владельца, см. комментарий у I1 выше) и запускается против
# дерева головы. Так подмена/сужение head-копии checksum.sh (и вычищенные
# под неё строки PIN) больше не может ослабить проверку полноты — инвентарь
# и пороги берутся из НАСТОЯЩЕГО, ТЕКУЩЕГО checksum.sh, а не из версии,
# которую мог отредактировать автор PR, и не из версии на момент, когда кит
# вендорился.
upstream_checksum="$work/upstream-checksum.sh"
if ! git -C "$steward_dir" show \
    "${current_upstream_sha}:scripts/review/checksum.sh" \
    > "$upstream_checksum" 2>"$work/checksum-extract.err"; then
    cat "$work/checksum-extract.err" >&2
    die 2 "could not extract scripts/review/checksum.sh from upstream \
steward @ $current_upstream_sha ($STEWARD_TRUSTED_REF)"
fi
# CHECKSUM_KIT_EXTRA — операторский хук ДОБАВЛЕНИЯ членов инвентаря (см.
# заголовок апстримного checksum.sh); явно не наследуем из окружения
# аттестатора, иначе введение в теле (M-раздел ниже) описывало бы не тот
# инвентарь, что реально применялся.
unset CHECKSUM_KIT_EXTRA || true
set +e
checksum_out=$(cd "$head_tree" && sh "$upstream_checksum" \
    --pin "$pin_rel" 2>&1)
checksum_code=$?
set -e
# Вывод — только в stderr, для оператора. В тело НЕ попадает никогда, даже
# при коде 0: это защита C2, а не только «убрать грязь при отказе».
echo "$checksum_out" >&2
if [ "$checksum_code" -ne 0 ]; then
    die 3 "checksum.sh (upstream steward @ $current_upstream_sha, \
$STEWARD_TRUSTED_REF) --pin returned $checksum_code — comparison FAILED, \
attestation not published."
fi

# --- Перечень членов кита из ТЕПЕРЬ УЖЕ доверенного PIN головы --------------
# Доверие к этому перечню — не самоданность PIN, а следствие шага выше:
# checksum.sh с АПСТРИМНЫМ (не головы) инвентарём уже подтвердил, что PIN
# покрывает состав кита ровно, без лишних и без недостающих строк (иначе он
# отказал бы кодом 1/2 и мы бы сюда не дошли). Поэтому пути из PIN здесь —
# тот же факт, что и «апстримный инвентарь», просто без повторного парсинга
# синтаксиса чужого шелл-скрипта.
members_file="$work/members.list"
: > "$members_file"
compared=0
# Хвостовой \r срезается ровно как в апстримном checksum.sh (:152-156):
# чекаут с autocrlf не должен краснить валидную копию. Без этого пути в
# members.list получают \r, сверка I2 ниже не находит совпадений, и оператор
# получает ложное обвинение «PR трогает пути вне состава кита» на побайтово
# корректной копии — то есть зелёный апстримный чекер и красный аттестатор
# расходились бы ровно на этом входе. $cr задан один раз ближе к шапке.
while IFS= read -r line || [ -n "$line" ]; do
    line=${line%"$cr"}
    case "$line" in
        ''|'#'*) continue ;;
    esac
    path="${line#*  }"
    if [ "$path" = "$line" ] || [ -z "$path" ]; then
        die 2 "malformed PIN line (expected '<sha256>  <path>'): $line"
    fi
    compared=$((compared + 1))
    printf '%s\n' "$path" >> "$members_file"
done < "$pin_path"
[ "$compared" -gt 0 ] || die 2 "$pin_rel lists no files — \
nothing to compare"

# --- Честное число для тела: N из M членов апстрима ------------------------
# required_kit_default читается из УЖЕ ИЗВЛЕЧЁННОГО апстримного checksum.sh
# (доверенный текст, ancestry уже проверен выше) — единственный способ
# узнать ПОЛНЫЙ инвентарь, не исполняя чужой скрипт с произвольными
# аргументами и не паря его как код. Без этого шага тело говорило бы
# «сверено N член(ов), все совпали» и в случае, когда апстримный checksum.sh
# зелёный лишь потому, что отсутствующий ПЕРЕХОДНЫЙ член (`?path`) легален
# без строки PIN (двухшаговый ре-вендор состава кита, devtools#228) — то
# есть заявляло бы больше, чем доказано.
inv_line=$(grep -m1 '^required_kit_default=' "$upstream_checksum") \
    || die 2 "could not determine full upstream inventory — no \
required_kit_default in checksum.sh steward @ $current_upstream_sha"
inv_tokens="${inv_line#required_kit_default=\"}"
inv_tokens="${inv_tokens%\"}"
case "$inv_tokens" in
    *'"'*) die 2 "unexpected required_kit_default format in upstream checksum.sh \
— could not parse full inventory" ;;
esac
total_members=0
missing_optional=""
set -f
for tok in $inv_tokens; do
    total_members=$((total_members + 1))
    case "$tok" in
        '?'*)
            bare="${tok#?}"
            grep -qxF "$bare" "$members_file" || missing_optional="\
$missing_optional
  $bare"
            ;;
    esac
done
set +f
[ "$total_members" -gt 0 ] || die 2 "upstream inventory is empty — \
required_kit_default in checksum.sh named no members"
# Дедуп: дублирующая строка PIN не должна раздувать число в теле — кит
# считает её отдельным «проверенным» файлом, тело обязано быть честнее.
distinct_compared=$(sort -u "$members_file" | wc -l | tr -d ' ')

# --- I2: PR обязан целиком лежать внутри состава кита -----------------------
# Аттестация существует только для PR, целиком состоящих из ре-вендора
# кита: посторонний путь в диапазоне base..head одобрялся бы молча. База
# origin/$base_ref уже освежена выше (для чтения её PIN) — второй fetch не
# нужен.
if ! merge_base=$(git -C "$repo_dir" merge-base \
    "origin/$base_ref" "$head_sha" 2>"$work/mb.err"); then
    cat "$work/mb.err" >&2
    die 2 "could not determine merge-base with origin/$base_ref"
fi
changed_paths="$work/changed.list"
if ! git -C "$repo_dir" diff --no-renames --name-only \
    "$merge_base..$head_sha" > "$changed_paths" 2>"$work/diff.err"; then
    cat "$work/diff.err" >&2
    die 2 "could not get list of changed paths in PR"
fi
out_of_scope=""
while IFS= read -r cp || [ -n "$cp" ]; do
    [ -n "$cp" ] || continue
    [ "$cp" != "$pin_rel" ] || continue
    grep -qxF "$cp" "$members_file" && continue
    out_of_scope="$out_of_scope
  $cp"
done < "$changed_paths"
if [ -n "$out_of_scope" ]; then
    echo "PR ${slug}#${pr} touches paths outside kit inventory:$out_of_scope" >&2
    die 3 "attestation not published — PR does not consist entirely of kit re-vendor, \
out-of-scope diff requires a normal review."
fi

# --- Ядро: побайтовая и режимная сверка каждого члена с ТЕКУЩИМ апстримом -
# По git-объектам (ls-tree: mode + blob-oid), не по чекауту: совпавший
# blob-oid гарантирует побайтовое совпадение контента (git — content-
# addressable), а mode ловит и потерянный/лишний бит исполнения (PIN,
# требующий 100755 на harness-claude), и подмену обычного файла симлинком
# (mode 120000 не совпадёт ни с одним ожидаемым режимом кита) — без
# отдельной проверки каждого компонента пути на симлинк, которая нужна
# только при чтении с диска.
#
# Хеш из строки PIN здесь не используется: он уже проверен checksum.sh
# (апстримным, шагом выше). Сверка идёт против $current_upstream_sha —
# ТЕКУЩЕГО апстрима, НЕ upstream_sha из PIN (решение владельца, см. I1
# выше): так подмена PIN вместе с подменёнными файлами (перед которой
# checksum.sh бессилен, он сверяет копию с её же PIN) остаётся видна, И
# заодно откат на старый, но валидный коммит steward закрывается по
# существу — старое содержимое просто не совпадёт с сегодняшним апстримом,
# а не отдельной проверкой направления истории.
tree_entry() {
    # $1 = commit-ish, $2 = path, $3 = репо. Результат — te_mode/te_type/
    # te_oid; возврат 1, если пути на этом коммите нет.
    _te_line=$(git -C "$3" ls-tree "$1" -- "$2" 2>"$work/lstree.err") \
        || { cat "$work/lstree.err" >&2; die 2 "git ls-tree failed for \
$2 @ $1 in $3"; }
    if [ -z "$_te_line" ]; then
        te_mode=""; te_type=""; te_oid=""
        return 1
    fi
    _te_meta=$(printf '%s' "$_te_line" | cut -f1)
    te_mode=${_te_meta%% *}
    _te_rest=${_te_meta#* }
    te_type=${_te_rest%% *}
    te_oid=${_te_rest#* }
    return 0
}

mismatched=0
mismatch_report=""
while IFS= read -r path || [ -n "$path" ]; do
    [ -n "$path" ] || continue
    if ! tree_entry "$head_sha" "$path" "$repo_dir"; then
        mismatched=$((mismatched + 1))
        mismatch_report="$mismatch_report
  $path — absent from PR head"
        continue
    fi
    head_mode="$te_mode"; head_type="$te_type"; head_oid="$te_oid"

    if ! tree_entry "$current_upstream_sha" "$path" "$steward_dir"; then
        mismatched=$((mismatched + 1))
        mismatch_report="$mismatch_report
  $path — absent from current upstream steward @ $current_upstream_sha"
        continue
    fi
    up_mode="$te_mode"; up_type="$te_type"; up_oid="$te_oid"

    if [ "$head_type" != blob ] || [ "$up_type" != blob ]; then
        mismatched=$((mismatched + 1))
        mismatch_report="$mismatch_report
  $path — not a regular file (head: $head_type, upstream: $up_type)"
        continue
    fi
    if [ "$head_mode" != "$up_mode" ]; then
        mismatched=$((mismatched + 1))
        mismatch_report="$mismatch_report
  $path — mode mismatch (head $head_mode, upstream $up_mode)"
        continue
    fi
    if [ "$head_oid" != "$up_oid" ]; then
        mismatched=$((mismatched + 1))
        mismatch_report="$mismatch_report
  $path — bytes differ from upstream"
    fi
done < "$members_file"

if [ "$mismatched" -gt 0 ]; then
    echo "UPSTREAM COMPARISON FAILED: $mismatched of $compared member(s) \
differ from CURRENT steward @ $current_upstream_sha ($STEWARD_TRUSTED_REF):\
$mismatch_report" >&2
    die 3 "attestation not published — vendor copy not proven as copy of \
CURRENT upstream ($STEWARD_TRUSTED_REF steward); the SOURCE commit named in \
PIN is irrelevant — comparison always runs against today's upstream."
fi

# --- Тело аттестации: ТОЛЬКО наш собственный вычисленный текст (C2) --------
# Ни один символ, взятый из PIN/дифа/чужого (даже апстримного) вывода
# checksum.sh, в тело не попадает — только числа и статические
# формулировки, вычисленные этим скриптом. Путь к этому — сознательный:
# даже правильные с виду имена файлов из дерева PR не копируются в тело.
# Исключение — имена ПЕРЕХОДНЫХ членов ниже: они читаются из ДОВЕРЕННОГО
# (ancestry-проверенного) апстримного checksum.sh, не из PR, и поэтому не
# нарушают этот принцип — та же категория факта, что upstream_sha.
marker="<!-- $MARKER_NAME version=1 kind=review-kit head=$head_sha \
upstream=$current_upstream_sha -->"
{
    echo "## Vendor-copy integrity attestation — review-kit"
    echo
    echo "- PR: ${slug}#${pr}, head \`$head_sha\`"
    echo "- claimed upstream (from $pin_rel header: \`$upstream_sha_raw\`," \
        "resolved to a single steward commit): steward @" \
        "\`$upstream_sha\`, confirmed as ancestor of" \
        "\`$STEWARD_TRUSTED_REF\` steward (provenance sanity check," \
        "not a comparison anchor)"
    echo "- comparison runs against CURRENT upstream: steward @" \
        "\`$current_upstream_sha\` (\`$STEWARD_TRUSTED_REF\` at run time)" \
        "— any kit movement in steward after this run makes the" \
        "attestation stale until re-run"
    echo "- inventory and PIN completeness verified by running checksum.sh," \
        "EXTRACTED FROM CURRENT UPSTREAM (not from PR tree or SOURCE commit)," \
        "against PIN and head tree: exit 0"
    echo "- PR range (\`${base_ref}\`..head) lies entirely within" \
        "kit inventory — no out-of-scope paths"
    echo "- byte-exact and mode comparison via git objects (not checkout)" \
        "against CURRENT upstream:" \
        "$distinct_compared of $total_members upstream member(s)" \
        "present in this copy, all present members matched"
    if [ -n "$missing_optional" ]; then
        echo "- transitional upstream members absent from this copy" \
            "(legal for intermediate state of two-step kit composition" \
            "re-vendor — not covered by this comparison):$missing_optional"
    fi
    echo
    echo "**This is NOT a content review.** No model was called, semantics" \
        "of changes were not checked. This is not a \`codex-terminal-review\` —" \
        "it is a deterministic vendor-copy integrity attestation. Required" \
        "CI checks remain a mandatory independent condition for merge."
    echo
    echo "$marker"
} > "$work/body.md"

# Страж C2: тело не должно содержать ничего похожего на HTML-комментарий,
# кроме ровно нашего собственного маркера — на случай, если что-то из
# вышеперечисленного всё же протащило постороннюю `<!--`-последовательность
# (например, будущая правка случайно вставит текст с диска). Отказываем
# fail-closed, а не публикуем сомнительное тело.
body_text=$(cat "$work/body.md")
marker_count=$(printf '%s' "$body_text" | grep -o -- '<!--' | wc -l \
    | tr -d ' ')
[ "$marker_count" -eq 1 ] || die 2 "attestation body contains $marker_count \
'<!--' sequences, expected exactly one (own marker) — \
publish refused (marker injection guard, C2)."
case "$body_text" in
    *"$marker"*) : ;;
    *) die 2 "attestation body does not contain expected own marker — \
publish refused." ;;
esac

# --- Публикация -------------------------------------------------------------
check_head_current() {
    if ! cur_oid=$(gh_r pr view "$pr" --repo "$slug" \
        --json headRefOid --jq .headRefOid 2>&1); then
        die 2 "could not re-check PR head: $cur_oid"
    fi
    [ "$cur_oid" = "$head_sha" ] || die 4 "PR head moved: compared \
$head_sha, now $cur_oid — re-run attestation."
}

# Дедуп по ПОЛНОМУ маркеру (голова И апстрим): сверка уже выполнена и чиста,
# осталось решить, не публикуем ли мы то же самое второй раз. Ключ включает
# upstream именно потому, что при уехавшем апстриме прогон обязан был дойти
# сюда и либо покраснеть на сверке, либо опубликовать НОВУЮ аттестацию с
# новым upstream — а не выйти нулём по совпадению головы.
if ! dedup_seen=$(printf '%s' "$reviews_json" | jq -rs --arg m "$marker" \
    '([ .[][] | select(.user.login == "'"$REVIEW_LOGIN"'")
       | select((.body // "") | contains($m)) ] | length) > 0' \
    2>&1); then
    die 2 "could not check dedup against prior reviews (jq): $dedup_seen"
fi
if [ "$dedup_seen" = "true" ]; then
    echo "NOTE: attestation for this head and upstream was already" \
        "published — comparison re-run and clean, no publication" \
        "needed."
    exit 0
fi

if [ "$dry_run" -eq 1 ]; then
    echo "=== dry-run: attestation not published ==="
    cat "$work/body.md"
    exit 0
fi

check_head_current
if ! gh_r pr review "$pr" --repo "$slug" --approve \
    --body-file "$work/body.md"; then
    die 2 "comparison clean, but attestation publish failed."
fi
echo "published: --approve on ${slug}#${pr} (head $head_sha) from $login"
exit 0
