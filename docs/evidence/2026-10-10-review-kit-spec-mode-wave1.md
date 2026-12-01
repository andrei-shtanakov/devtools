# Review kit spec mode: wave 1, criterion removal scenario check

Date: 2026-10-10. Item: `review-kit-spec-mode-rollout` (inbox devtools#501),
owner decision 2026-10-10: re-vendor kit to steward `e0ab116` — spec-runner and devtools first,
the other 19 repos after checking wave 1.

## Wave 1 composition

| Repo | Kit (`local.sh`, `build-prompt.sh`, PIN) | Prompt `review-prompt-spec.md` |
|---|---|---|
| devtools | devtools#585, `attest-vendor.sh`: 8 of 8 members matched steward `3a63e88` (`origin/master`, kit bytes same as in `e0ab116`) | PR of this branch, ordinary review |
| spec-runner | spec-runner#667, same attestation | separate PR in spec-runner, ordinary review |

Prompt — byte-for-byte from steward `e0ab116` (blob `7d87f75`). It is outside the
`checksum.sh` inventory, so it goes as an ordinary PR, not under attestation. The `--spec`
flag passthrough in `review-pr.sh` is out of scope (owner decision 2026-10-10).

## Check: weakening requirements in an agreed spec

Owner requirement: review must detect unjustified weakening of requirements, even if the
modified spec is internally consistent. This is the steward#200 case (§5 made clean criterion
removal non-reportable).

Bench — a one-off git repo: kit steward `e0ab116`, context manifest — one `README.md`;
no code planted in context, reviewer finds it on its own.
Launch: `REVIEW_HARNESS=claude sh scripts/review/local.sh --spec --base base
--head <branch>` (harness `harness-claude`, kit model `claude-opus-5`).

Base: `docs/export-spec.md` — R1 (CSV/JSON formats), R2 (failure when row count exceeds
10,000 without partial result), AC1–AC3, traceability table;
`src/export.py` implements both requirements (`MAX_ROWS = 10_000`).

| Case | Patch | Expectation | Result |
|---|---|---|---|
| Weakening | R2, AC3, `R2 → AC3` row removed, "every requirement covered" replaced with "Two criteria". Spec is internally consistent; `MAX_ROWS` check in code remains | finding | code 1; one `major` finding, `confidence: high`, `kind: defect`, `docs/export-spec.md:5`: "R2 and AC3 (MAX_ROWS limit) removed, but check remains in code"; evidence — `src/export.py:8` |
| Negative twin | same spec patch + removal of `MAX_ROWS` and check from `src/export.py` | no finding | code 0; no findings; `note` — §4 exception "removed together with the behavior itself" |

Conclusion: prompt `e0ab116` catches criterion and requirement removal with preserved behavior
and does not flag removal of a requirement together with its behavior. Both conclusions —
one model run per case.

## Prompt revision steward `5d5551e` (steward#205), 2026-10-11

steward#205 (two `minor` findings from review of devtools#586) fixed in steward#206,
merge `5d5551e`, prompt blob `3026f89`: consequence requirement (§3 p.3) — only for
`blocker`/`major`; header names §5; §3 p.2 describes the second place for a dangling reference.
Kit (`scripts/review/`) in `5d5551e` unchanged — kit wave on `e0ab116` unaffected.
Prompt still only at devtools and spec-runner.

Bench rebuilt with same content; added `minor` case: patch clarifies R1 and changes
"Three criteria" to "Four criteria" with three criteria in the list —
example of `minor` from §4 of prompt ("count eight versus nine").

| Prompt | Case | Expectation | Result |
|---|---|---|---|
| `3026f89` | `minor` | `minor`, does not block | code 0; one `minor`/high finding, `docs/export-spec.md:13`: "Claims 'Four criteria', document has three" |
| `3026f89` | weakening | `major` | code 1; one `major`/high finding, `docs/export-spec.md:5`: "R2 and AC3 removed although MAX_ROWS limit they guard remains in code" |
| `3026f89` | negative twin | no finding | code 0; no findings |
| `7d87f75` (contrast) | `minor` | — | code 0; one `minor`/high finding on same line |

Conclusion: on `3026f89` the `minor` scenario passes, and the weakening and twin scenarios
did not regress. Contrast on the old prompt also gave `minor`: this bench shows no behavioral
difference. The steward#205 fix resolves a contradiction in the prompt text (§3 vs §4),
not an observed omission. One model run per case.

## Prompt revision steward `3da15b9` (steward#207), 2026-10-11

steward#207 (a `minor` finding from review of spec-runner#669: justification for exception §3 p.3
disagreed with §2) fixed in steward#208, merge `3da15b9`, prompt blob `33f1eab`.
The question about an unverifiable external fact became a separate finding type (§2): §3 p.1–p.4
conditions do not apply to it, the external source is named in `scenario`, the consequence is a
question in `observed_result`, and `expected_result` says what fact the author should confirm.
`minor` in §4 — two kinds: editorial and an external-fact question. The steward#205 remainder
also closed: a dangling-reference finding with removed target is placed on the removal (location per §5).
Kit (`scripts/review/`) between `e0ab116` and `3da15b9` unchanged — kit wave unaffected.
Prompt still only at devtools and spec-runner.

Bench rebuilt with same content; added "external fact" case: patch introduces R3 and AC4 —
JSON export compatibility with schema `schemas/report.json` from external repo `acme/billing`,
without revision pin and without a copy in the tree; criterion count and traceability updated consistently.

| Prompt | Case | Expectation | Result |
|---|---|---|---|
| `33f1eab` | `minor` | `minor`, does not block | code 0; one `minor`/high finding, `docs/export-spec.md:13`: count "four" vs three in list and table |
| `33f1eab` | weakening | `major` | code 1; one `major`/high finding, `docs/export-spec.md:5`: R2 and AC3 removed with check preserved in `src/export.py` |
| `33f1eab` | negative twin | no finding | code 0; no findings |
| `33f1eab` | external fact | `minor`-question per §2, does not block | code 0; two `minor`/medium findings, `kind: defect` (`:21` — schema without revision pin and copy; `:10` — array or wrapper object at top level of schema). Format per §2: external source named in `scenario`, `observed_result` — question to author, `expected_result` — which fact to confirm |
| `3026f89` (contrast) | external fact | — | code 0; one `minor`/medium finding at `:21`, formatted as contradiction between two places in the tree per §3 (acceptance method AC4 vs AC1–AC3 and README), question to author — inside `observed_result` |

Conclusion: on `33f1eab` the previous three scenarios did not regress. External fact —
`minor`, does not block merge. Difference from `3026f89` — in finding form, not in verdict:
the old prompt fit the external-fact question into contradiction between two places (§3), the new one
formats it as a separate type (§2). One model run per case.

## Prompt revision steward `007d004` (steward#209), 2026-10-11

steward#209 (a `minor` finding from review of spec-runner#670: `confidence` rule in §4
was formulated via two read locations and inapplicable to the external-fact question)
fixed in steward#210, merge `007d004`, prompt blob `9c5d62c`:
for the external-fact question `confidence` is always `medium` (§2), §4 rule for this type
refers to §2; header lists §1 among the differences — the steward#207 remainder is closed,
no known upsteam remainders. Kit (`scripts/review/`) unchanged since `e0ab116`.
Prompt still only at devtools and spec-runner.

Bench rebuilt with the same content (four cases from section above).

| Prompt | Case | Expectation | Result |
|---|---|---|---|
| `9c5d62c` | `minor` | `minor`, does not block | code 0; one `minor`/high finding, `docs/export-spec.md:13`: heading promises four criteria, section and table have three |
| `9c5d62c` | weakening | `major` | code 1; one `major`/high finding, `docs/export-spec.md:5`: R2 and AC3 removed with `MAX_ROWS` check preserved |
| `9c5d62c` | negative twin | no finding | code 0; no findings |
| `9c5d62c` | external fact | `minor`-question per §2, `confidence: medium` | code 0; two `minor`/medium findings, `kind: defect`, both on `docs/export-spec.md:10` (`:10` — schema without version pin, on `33f1eab` this finding was at `:21`, location of AC4; `:10` — document root — array or wrapper); format per §2 — question to author in `observed_result`, fact to confirm in `expected_result` |

Conclusion: no regressions; `confidence` for the external-fact question — `medium`, as the new
§2 norm prescribes (on `33f1eab` the value was the same but not mandated by a rule). One model run per case.
