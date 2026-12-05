"""Stage-2 schemas: publisher, products, trust and the run record (Task 2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from df.config import STATE_SCHEMAS, Account, ConfigError
from df.stage2_config import (
    OPERATIONS,
    ModelChange,
    ModelPin,
    Product,
    PublisherConfig,
    RunRecord,
    TrustBinding,
    dump_model_change,
    dump_products,
    dump_publisher,
    dump_run,
    effective_pins,
    expected_publisher,
    load_products,
    load_trust,
    parse_model_change,
    parse_products,
    parse_publisher,
    parse_run,
    parse_trust,
)

PUB = 'schema = "df/publisher/v1"\n'
ROW = (
    "[[product]]\n"
    "repository_id = {rid}\n"
    'full_name = "o/{rid}"\n'
    'profile = "fork"\n'
    "product_app_id = 11\n"
    "product_installation_id = 12\n"
    'machine_user = "bot"\n'
    'checkout = "/home/df-exec/{rid}"\n'
)
TRUST = (
    'schema = "df/trust/v1"\n'
    'host = "github.com"\n'
    "df_trust_repository_id = 5\n"
    'df_trust_full_name = "o/df-trust"\n'
    'df_trust_branch = "main"\n'
    "approval_policy_repository_id = 6\n"
    'transport = "{transport}"\n'
)


def accounts() -> dict[str, Account]:
    return {
        n: Account(n, uid, uid, "ready", "t")
        for n, uid in (
            ("df-exec", 601),
            ("df-review", 602),
            ("df-publisher", 603),
            ("df-precheck", 604),
        )
    }


def pin() -> ModelPin:
    return ModelPin("claude", "1.0", "m", "m-actual", None, {"a": "b"}, "h" * 8)


def record() -> RunRecord:
    return RunRecord(
        "r1", "rel1", "sha256:" + "d" * 64, "sha256:" + "a" * 64, 7, {"author": pin()},
        ("github.com", 5, "main"), "2026-10-27T00:00:00+00:00", 501,
    )  # fmt: skip


def test_publisher_expected_table() -> None:
    cfg = expected_publisher(accounts())
    assert cfg.senders[601] == {"merge", "record-violation", "perimeter-status"}
    assert cfg.senders[602] == {
        "publish-review",
        "read-token",
        "record-violation",
        "perimeter-status",
    }
    assert 603 not in cfg.senders and 604 not in cfg.senders
    assert cfg.api_base == "https://api.github.com"


def with_account(**changes: Account | None) -> dict[str, Account]:
    accs = accounts()
    for name, acc in changes.items():
        key = name.replace("_", "-")
        if acc is None:
            del accs[key]
        else:
            accs[key] = acc
    return accs


def test_expected_publisher_missing_role_refused() -> None:
    for role in ("df_exec", "df_review", "df_publisher", "df_precheck"):
        with pytest.raises(ConfigError, match=role.replace("_", "-")):
            expected_publisher(with_account(**{role: None}))


def test_expected_publisher_not_ready_refused() -> None:
    creating = Account("df-review", 602, 602, "creating", "t")
    with pytest.raises(ConfigError, match="df-review.*not ready"):
        expected_publisher(with_account(df_review=creating))


def test_expected_publisher_shared_uid_refused() -> None:
    shared = Account("df-review", 601, 601, "ready", "t")
    with pytest.raises(ConfigError, match="601"):
        expected_publisher(with_account(df_review=shared))


def test_expected_publisher_publisher_uid_equals_sender_refused() -> None:
    clash = Account("df-publisher", 602, 602, "ready", "t")
    with pytest.raises(ConfigError, match="602"):
        expected_publisher(with_account(df_publisher=clash))


def test_expected_publisher_precheck_uid_equals_publisher_refused() -> None:
    """Stage 2b: the precheck role shares no UID with the key holder."""
    clash = Account("df-precheck", 603, 603, "ready", "t")
    with pytest.raises(ConfigError, match="603"):
        expected_publisher(with_account(df_precheck=clash))


def test_publisher_roundtrip_and_unknown_key() -> None:
    cfg = expected_publisher(accounts())
    text = dump_publisher(cfg)
    assert parse_publisher(text) == cfg
    with pytest.raises(ConfigError, match="unknown key"):
        parse_publisher(text + "extra = 1\n")


def test_publisher_dump_is_sorted_and_deterministic() -> None:
    text = dump_publisher(expected_publisher(accounts()))
    assert text == dump_publisher(parse_publisher(text))
    assert text.index("601") < text.index("602")


def test_publisher_unknown_operation_refused() -> None:
    with pytest.raises(ConfigError, match="operation"):
        parse_publisher(
            PUB + '[[sender]]\nuid = 601\noperations = ["shell"]\n',
        )


def test_publisher_all_operations_known() -> None:
    assert "merge" in OPERATIONS and len(OPERATIONS) == 5


@pytest.mark.parametrize(
    "rows",
    [
        "[[sender]]\nuid = 1\noperations = []\n",
        '[[sender]]\nuid = 1\noperations = ["merge", "merge"]\n',
        '[[sender]]\nuid = -1\noperations = ["merge"]\n',
        '[[sender]]\nuid = true\noperations = ["merge"]\n',
        ('[[sender]]\nuid = 1\noperations = ["merge"]\n') * 2,
        '[[sender]]\nuid = 1\noperations = "merge"\n',
        "[[sender]]\nuid = 1\n",
    ],
)
def test_publisher_bad_sender_refused(rows: str) -> None:
    with pytest.raises(ConfigError):
        parse_publisher(PUB + rows)


def test_nested_rows_reject_schema_key() -> None:
    with pytest.raises(ConfigError, match="schema"):
        parse_publisher(
            PUB + '[[sender]]\nuid = 1\noperations = ["merge"]\nschema = "x"\n'
        )
    with pytest.raises(ConfigError, match="schema"):
        parse_products(
            'schema = "df/products/v1"\n' + ROW.format(rid=1) + 'schema = "x"\n'
        )
    data = json.loads(dump_run(record()))
    data["models"]["author"]["schema"] = "x"
    with pytest.raises(ConfigError, match="schema"):
        parse_run(json.dumps(data))


def test_publisher_wrong_schema() -> None:
    with pytest.raises(ConfigError, match="schema"):
        parse_publisher('schema = "df/publisher/v2"\n')


@pytest.mark.parametrize(
    "base",
    [
        "https://api.github.com",
        "http://127.0.0.1:1",
        "http://127.0.0.1:8080",
        "http://127.0.0.1:65535",
    ],
)
def test_api_base_accepted(base: str) -> None:
    cfg = parse_publisher(PUB + f'api_base = "{base}"\n')
    assert cfg.api_base == base
    assert parse_publisher(dump_publisher(cfg)) == cfg


@pytest.mark.parametrize(
    "base",
    [
        "https://api.github.com/",
        "https://api.github.com/v3",
        "http://localhost:8080",
        "http://127.0.0.1",
        "http://127.0.0.1:0",
        "http://127.0.0.1:65536",
        "http://127.0.0.1:080",
        "http://127.0.0.1:8080/",
        "https://127.0.0.1:8080",
        "http://127.0.0.2:8080",
        "https://example.com",
        "http://api.github.com",
        "",
    ],
)
def test_api_base_refused(base: str) -> None:
    with pytest.raises(ConfigError, match="api_base"):
        parse_publisher(PUB + f'api_base = "{base}"\n')


def test_api_base_trailing_newline_refused() -> None:
    with pytest.raises(ConfigError, match="api_base"):
        parse_publisher(PUB + 'api_base = "http://127.0.0.1:80\\n"\n')


def test_api_base_wrong_type() -> None:
    with pytest.raises(ConfigError, match="api_base"):
        parse_publisher(PUB + "api_base = 1\n")


# --- git_base (stage 2b, Task 7) ----------------------------------------------

#: A `publisher.toml` as roles setup of stage 2a wrote it: no `git_base`.
PUB_2A = (
    PUB
    + 'api_base = "http://127.0.0.1:8080"\n'
    + '\n[[sender]]\nuid = 601\noperations = ["merge"]\n'
)


def test_2a_publisher_toml_still_parses() -> None:
    cfg = parse_publisher(PUB_2A)
    assert cfg.git_base == "https://github.com"
    assert cfg.api_base == "http://127.0.0.1:8080"
    assert dump_publisher(cfg) == PUB_2A  # the default is not written
    assert expected_publisher(accounts()).git_base == "https://github.com"


@pytest.mark.parametrize(
    "base", ["https://github.com", "http://127.0.0.1:1", "http://127.0.0.1:65535"]
)
def test_git_base_accepted(base: str) -> None:
    cfg = parse_publisher(PUB + f'git_base = "{base}"\n')
    assert cfg.git_base == base
    assert parse_publisher(dump_publisher(cfg)) == cfg


@pytest.mark.parametrize(
    "base",
    [
        "http://github.com",
        "https://github.com/",
        "https://api.github.com",
        "https://example.com",
        "https://127.0.0.1:8080",
        "http://localhost:8080",
        "http://127.0.0.1",
        "http://127.0.0.1:0",
        "http://127.0.0.1:65536",
        "http://127.0.0.1:8080/",
        "file:///srv/git",
        "",
    ],
)
def test_git_base_invalid_refused(base: str) -> None:
    with pytest.raises(ConfigError, match="git_base"):
        parse_publisher(PUB + f'git_base = "{base}"\n')
    with pytest.raises(ConfigError, match="git_base"):
        PublisherConfig({}, "https://api.github.com", base)


def test_git_base_wrong_type() -> None:
    with pytest.raises(ConfigError, match="git_base"):
        parse_publisher(PUB + "git_base = 1\n")


def test_products_roundtrip_and_keys() -> None:
    text = ROW.format(rid=9) + ROW.format(rid=3)
    prods = parse_products('schema = "df/products/v1"\n' + text)
    assert sorted(prods) == [3, 9]
    assert prods[3] == Product(3, "o/3", "fork", 11, 12, "bot", "/home/df-exec/3")
    assert parse_products(dump_products(prods)) == prods
    assert dump_products(prods).index("o/3") < dump_products(prods).index("o/9")


def test_products_duplicate_repository_id() -> None:
    text = 'schema = "df/products/v1"\n' + ROW.format(rid=1) + ROW.format(rid=1)
    with pytest.raises(ConfigError, match="duplicate"):
        parse_products(text)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t: t.replace('profile = "fork"', 'profile = "admin"'),
        lambda t: t.replace("product_app_id = 11", "product_app_id = 0"),
        lambda t: t.replace("repository_id = 1", "repository_id = -1"),
        lambda t: t.replace('machine_user = "bot"', "machine_user = 1"),
        lambda t: t.replace('checkout = "/home/df-exec/1"\n', ""),
        lambda t: t + "extra = 1\n",
    ],
)
def test_products_bad_row(mutate) -> None:  # noqa: ANN001
    text = mutate('schema = "df/products/v1"\n' + ROW.format(rid=1))
    with pytest.raises(ConfigError):
        parse_products(text)


def test_products_absent_file(tmp_path: Path) -> None:
    assert load_products(tmp_path / "products.toml") == {}


def test_products_load(tmp_path: Path) -> None:
    f = tmp_path / "products.toml"
    f.write_text('schema = "df/products/v1"\n' + ROW.format(rid=2))
    assert list(load_products(f)) == [2]


def test_trust_parse_and_root_id(tmp_path: Path) -> None:
    b = parse_trust(TRUST.format(transport="public"))
    assert b == TrustBinding("github.com", 5, "o/df-trust", "main", 6, "public")
    assert b.root_id == ("github.com", 5, "main")
    f = tmp_path / "trust.toml"
    f.write_text(TRUST.format(transport="public"))
    assert load_trust(f) == b
    assert load_trust(tmp_path / "absent.toml") is None


def test_trust_transport_public_only() -> None:
    with pytest.raises(ConfigError, match="transport"):
        parse_trust(TRUST.format(transport="app"))


def test_trust_unknown_key() -> None:
    with pytest.raises(ConfigError, match="unknown key"):
        parse_trust(TRUST.format(transport="public") + "x = 1\n")


HISTORY = 'history_gh_config_dir = "/etc/df/gh-history"\n'


def test_trust_history_key_absent_unchanged() -> None:
    b = parse_trust(TRUST.format(transport="public"))
    assert b.history_gh_config_dir is None and b.root_id == ("github.com", 5, "main")


def test_trust_history_key_absolute_path() -> None:
    b = parse_trust(TRUST.format(transport="public") + HISTORY)
    assert b.history_gh_config_dir == "/etc/df/gh-history"


@pytest.mark.parametrize(
    "value",
    ['""', '"gh-history"', '"./gh"', "1"],
    ids=["empty", "relative", "dot", "int"],
)
def test_trust_history_key_rejects_bad_path(value: str) -> None:
    with pytest.raises(
        ConfigError, match="history_gh_config_dir: must be an absolute path"
    ):
        parse_trust(
            TRUST.format(transport="public") + f"history_gh_config_dir = {value}\n"
        )


def test_run_record_roundtrip() -> None:
    rec = record()
    assert parse_run(dump_run(rec)) == rec
    no_root = RunRecord(**{**rec.__dict__, "root_id": None})
    assert parse_run(dump_run(no_root)) == no_root


def test_run_record_canonical_output() -> None:
    text = dump_run(record())
    data = json.loads(text)
    assert data["schema"] == "df/run/v1"
    assert data["models"]["author"]["effort"] is None
    assert data["root_id"] == ["github.com", 5, "main"]
    assert text == json.dumps(data, sort_keys=True, separators=(",", ":"))


def test_run_schema_registered() -> None:
    assert STATE_SCHEMAS["runs/<id>.json"] == "df/run/v1"


def test_run_record_duplicate_keys_refused() -> None:
    text = dump_run(record()).replace('{"admin', '{"run_id":"r0","admin', 1)
    assert text.count('"run_id"') == 2
    with pytest.raises(ConfigError, match="duplicate"):
        parse_run(text)


def test_run_record_direct_construction_checked() -> None:
    good = record()
    with pytest.raises(ConfigError):
        RunRecord(**{**good.__dict__, "models": {"author": "x"}})  # type: ignore[arg-type]


def test_run_record_rejects_unknown_field() -> None:
    with pytest.raises(ConfigError):
        parse_run(json.dumps({**json.loads(dump_run(record())), "x": 1}))


def test_run_record_rejects_unknown_pin_field() -> None:
    data = json.loads(dump_run(record()))
    data["models"]["author"]["x"] = 1
    with pytest.raises(ConfigError):
        parse_run(json.dumps(data))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(schema="df/run/v2"),
        lambda d: d.pop("run_id"),
        lambda d: d.update(product="7"),
        lambda d: d.update(started_by_uid=True),
        lambda d: d.update(root_id=["h", 1]),
        lambda d: d.update(root_id=["h", "1", "b"]),
        lambda d: d.update(root_id=["", 1, "b"]),
        lambda d: d.update(root_id=["h", 0, "b"]),
        lambda d: d.update(root_id=["h", 1, ""]),
        lambda d: d.update(release_digest="x"),
        lambda d: d.update(admin_digest="d" * 64),
        lambda d: d.update(started_at="yesterday"),
        lambda d: d.update(started_at="2026-10-27T00:00:00"),
        lambda d: d["models"]["author"].update(model=1),
        lambda d: d["models"]["author"].update(effort=1),
        lambda d: d["models"]["author"].update(effort=""),
        lambda d: d["models"]["author"].update(effort="a b"),
        lambda d: d["models"].update({"": d["models"]["author"]}),
        lambda d: d["models"]["author"].update(params=[]),
    ],
)
def test_run_record_bad_values(mutate) -> None:  # noqa: ANN001
    data = json.loads(dump_run(record()))
    mutate(data)
    with pytest.raises(ConfigError):
        parse_run(json.dumps(data))


@pytest.mark.parametrize("text", ["{", "[]", "null", "\xff"])
def test_run_record_not_json_object(text: str) -> None:
    with pytest.raises(ConfigError):
        parse_run(text)


def test_publisher_config_is_immutable() -> None:
    cfg = PublisherConfig({601: frozenset({"merge"})}, "https://api.github.com")
    with pytest.raises(TypeError):
        cfg.senders[1] = frozenset()  # type: ignore[index]


# --- model-change events (Task 5, R12) ----------------------------------------


def other(model: str) -> ModelPin:
    return ModelPin("claude", "1.0", model, model, "high", {}, "h" * 8)


def event(before: ModelPin, after: ModelPin, role: str = "author") -> ModelChange:
    return ModelChange("r1", role, before, after, 2)


def test_model_change_roundtrip_and_canonical_form() -> None:
    ev = event(pin(), other("m2"))
    line = dump_model_change(ev)
    assert parse_model_change(line) == ev
    assert line == json.dumps(json.loads(line), sort_keys=True, separators=(",", ":"))
    assert json.loads(line)["event"] == "model_change"
    assert (
        json.loads(line)["before"] == json.loads(dump_run(record()))["models"]["author"]
    )


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.pop("from_step"),
        lambda d: d.update(extra=1),
        lambda d: d.update(event="other"),
        lambda d: d.update(from_step=-1),
        lambda d: d.update(from_step=True),
        lambda d: d.update(from_step="1"),
        lambda d: d.update(role=""),
        lambda d: d["after"].update(extra="x"),
        lambda d: d.update(before="x"),
    ],
)
def test_model_change_refuses_deviations(mutate) -> None:  # noqa: ANN001
    data = json.loads(dump_model_change(event(pin(), other("m2"))))
    mutate(data)
    with pytest.raises(ConfigError):
        parse_model_change(json.dumps(data))


@pytest.mark.parametrize("line", ["", "x", "[]", "NaN", '{"a":1,"a":2}'])
def test_model_change_refuses_bad_json(line: str) -> None:
    with pytest.raises(ConfigError):
        parse_model_change(line)


def test_model_change_duplicate_keys_refused() -> None:
    line = dump_model_change(event(pin(), other("m2")))
    doubled = line[:-1] + ',"role":"author"}'
    with pytest.raises(ConfigError, match="duplicate"):
        parse_model_change(doubled)


def test_effective_pins_apply_in_file_order() -> None:
    rec = record()
    lines = [
        dump_model_change(event(pin(), other("m2"))),
        dump_model_change(event(other("m2"), other("m3"))),
    ]
    assert effective_pins(rec, lines)["author"] == other("m3")
    assert effective_pins(rec, []) == dict(rec.models)
    assert effective_pins(rec, lines[:1])["author"] == other("m2")


@pytest.mark.parametrize(
    "lines",
    [
        ["not json"],
        [""],
        ["{}"],
    ],
)
def test_effective_pins_malformed_line_refuses(lines: list[str]) -> None:
    good = dump_model_change(event(pin(), other("m2")))
    with pytest.raises(ConfigError):
        effective_pins(record(), [good, *lines])
    with pytest.raises(ConfigError):
        effective_pins(record(), [*lines, good])


def test_effective_pins_refuses_a_broken_chain() -> None:
    swapped = [
        dump_model_change(event(pin(), other("m2"))),
        dump_model_change(event(pin(), other("m3"))),  # before is no longer in force
    ]
    with pytest.raises(ConfigError, match="before"):
        effective_pins(record(), swapped)
    foreign = dump_model_change(ModelChange("r2", "author", pin(), other("m"), 0))
    with pytest.raises(ConfigError, match="another run"):
        effective_pins(record(), [foreign])
    unknown = dump_model_change(event(pin(), other("m"), role="judge"))
    with pytest.raises(ConfigError, match="judge"):
        effective_pins(record(), [unknown])


def test_products_toml_2b_rows_still_parse() -> None:
    # 2b rows do not know the 3a fields: defaults, and the dump does not add them
    prods = parse_products('schema = "df/products/v1"\n' + ROW.format(rid=1))
    assert (prods[1].bundle_dir, prods[1].dag_variant) == (
        "workstreams/{ws}/spec",
        "full",
    )
    assert dump_products(prods) == dump_products(
        {1: Product(1, "o/1", "fork", 11, 12, "bot", "/home/df-exec/1")}
    )
    assert "bundle_dir" not in dump_products(prods)


def test_product_default_bundle_dir() -> None:
    assert Product(1, "o/1", "fork", 11, 12, "bot", "/c").bundle_dir == (
        "workstreams/{ws}/spec"
    )
    row = ROW.format(rid=1) + 'bundle_dir = "docs/{ws}/bundle"\n'
    prods = parse_products('schema = "df/products/v1"\n' + row)
    assert prods[1].bundle_dir == "docs/{ws}/bundle"
    assert parse_products(dump_products(prods)) == prods


@pytest.mark.parametrize("bad", ['""', '"/abs/{ws}/spec"', '"a/../{ws}"', "1"])
def test_product_bad_bundle_dir_refused(bad: str) -> None:
    row = ROW.format(rid=1) + f"bundle_dir = {bad}\n"
    with pytest.raises(ConfigError, match="bundle_dir"):
        parse_products('schema = "df/products/v1"\n' + row)


@pytest.mark.parametrize("variant", ['"legacy5"', '"legacy3"', '"3"', "5"])
def test_product_legacy_dag_variant_refused(variant: str) -> None:
    row = ROW.format(rid=1) + f"dag_variant = {variant}\n"
    with pytest.raises(ConfigError, match="dag_variant"):
        parse_products('schema = "df/products/v1"\n' + row)
    ok = ROW.format(rid=1) + 'dag_variant = "full"\n'
    assert parse_products('schema = "df/products/v1"\n' + ok)[1].dag_variant == "full"
