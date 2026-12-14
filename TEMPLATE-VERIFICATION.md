# Template repository verification

This repository instantiates the universal verification policy in
`VERIFICATION.md` for the template itself, which is a Prism application: the
starter app in `app/`, which every new app begins as. One command is its whole
gate:

| Command | Enforces | IDs |
| --- | --- | --- |
| `prism-code check` | LexLean checks the model; Lean's kernel proves its theorem within its declared axioms (R4); R1 to R3 and R5 over `model/`, `features/suites/` and `CONFORMANCE.md`; `template.lock` over the universal policy; LexLean's lock check (R6) | `APP-01` |
| `prism-code build` | `CONFORMANCE.md` from the register, then `check`, then the holo, with its acceptance vector replayed | `APP-01` |

The register holds `APP-01`, so every check runs over a real row, scenario and
theorem.

## Planted defects

Each was applied to a copy of this repository and run with `prism-code check`,
which exited 1 and named the code below. Restored, the same command exits 0
with no violation.

| Rule | Planted defect | Refused with |
| --- | --- | --- |
| R1 | a line added to `CONFORMANCE.md` by hand | `contract.conformance` |
| R2 | `APP-01` given the level `built` | `contract.level` |
| R3 | `APP-01` names `App.answers_with_a_request`, which the model does not state | `contract.theorem-unstated` |
| R3 | `APP-01` with no `theorems` | `contract.untested` |
| R3 | `dispatch` answers `0x`, so `answers_with_the_request` is false | `contract.theorem-unproved` |
| R3 | `APP-01`'s scenario tagged `@APP-09`, which is not registered | `contract.unregistered` |
| R5 | `APP-01` given the failure `refused`, with no `@rejects` scenario and no vector refused with it | `contract.rejects-scenario`, `contract.refusal-unreplayed` |
| policy | a line added to `AGENTS.md` | `contract.policy-drift` |
| contract | the register's spec is `template/3` | `contract.spec` |

## UOPython's own planted defects

| Rule | Planted defect | Refused with |
| --- | --- | --- |
| R3 | `Routes.agree` admits any tag after the lead, so two kinds of different routes route as one | `contract.theorem-unproved` for `UP-02` and `UP-06` (`Routes.every_pair_of_routes_is_refused_as_ambiguous`, `Routes.answers_vector_8`) |
| R3 | a lifted comparison weakened from `<` to `<=` (in the ANIMA lift of `AnalysisBudget.can_chart`) | `proof.rejected` on 6 of 8 CPython vectors |
| | `app/src/Routes.lex.tex` edited by hand | `tests/test_routes.py` (`test_model_is_the_generation_of_the_register`) |
| R3 | the lifted `APIKey.to_safe_dict` (ANIMA) returns `key_hash` in place of `name` | `proof.rejected` on the 4 of 8 vectors whose `name` and `key_hash` differ |
| R3 | the lifted `find` (`model/loops.py`) builds its record with `done := false`, so a `return` inside the loop does not stop it | `proof.rejected` on the 1 of 8 vectors that finds its element before the end (`UP-12`) |
| R3 | the lifted `until_blank` builds its record with `brk := false`, so `break` acts as `continue` | `proof.rejected` on the 1 of 8 vectors with a counted element after the break (`UP-12`). The first sampler had no such vector and passed this defect; `tests/test_loops.py` (`test_the_vectors_tell_each_loop_exit_from_its_absence`) now refuses a vector set that cannot tell |
| R3 | `PyValue.range` counts one further, so it includes `stop` | `proof.rejected` for `UP-11` (`range_stops_before_stop`, `range_crosses_zero`), for 11 `UP-12` vectors of `squares`, `table` and `triangle`, and for 2 `UP-13` vectors of `Meter.drain` |
| | the lift admits a `while` whatever its step (the check that the counter moves toward its bound by a positive literal removed) | `tests/test_loops.py`: `test_whiles_without_a_derived_measure_are_refused`, and CPython leaving a sampled input unanswered within the step budget |
| R3 | the lifted property `Key.usable` (`model/classes.py`) admits a third use (`< 3` weakened to `< 4`) | `proof.rejected` on 4 vectors: 2 of `usable`, and 2 of `describe` and `use`, which read it (`UP-13`) |
| R3 | the lifted `Key.to_safe_dict` answers `secret` in place of `name` | `proof.rejected` on the 4 of 8 vectors whose `name` and `secret` differ (`UP-13`) |
| R3 | the lifted property `Meter.left` subtracts the wrong way | `proof.rejected` on 14 vectors: 3 of `left`, and 11 of `can`, `record` and `drain`, which read it (`UP-13`) |
| | every sampled input of a lifted function skips its loop or comprehension (`range(n - 5000)`, a filter nothing passes), so its vectors check nothing about the body | the lift itself: `vectors: no sampled input CPython answered enters the loop`, held by `tests/test_loops.py` (`test_a_loop_no_vector_enters_is_refused`) |
| R3 | the lifted `SourcePreferences.get_proposals` (ANIMA) keeps every proposal whose `status` is truthy, not only `pending` ones | `proof.rejected` on 2 of its 3 CPython vectors |
| R3 | the lifted `Registry.has` (`model/instances.py`) looks for the key in the history, not the actions | `proof.rejected` on the 3 of 8 vectors whose key is held (`UP-14`) |
| R3 | the lifted `Registry.last` answers the first instance, not the last | `proof.rejected` on 6 of 8 vectors (`UP-14`) |
| R3 | the lifted `UnstructuredDataProcessor.get_result` (ANIMA) reads `_documents` in place of `_results` | `proof.rejected` on 1 of its 8 CPython vectors; the other 7 sample the two fields alike or miss the key, which is a weak gate |
| R3 | the lifted `CategoricalMapper._key` (ANIMA, the target copy) joins column and table in the wrong order | `proof.rejected` on 4 of its 8 CPython vectors; the other 4 give both the same value |
| R3 | `PyFloat` rounds a tie up instead of to even | `proof.rejected` on `an_int_on_a_tie_rounds_to_even` and `half_the_smallest_double_is_zero` (`UP-15`) |
| R3 | `PyFloat` keeps 54 bits of precision instead of 53 | `proof.rejected` on 4 `UP-15` theorems, 0.1 + 0.2 among them |
| R3 | `PyFloat` orders negative zero below zero | `proof.rejected` on `less_than_orders_across_zero` (`UP-15`); the first form of that theorem let it pass and was strengthened |
| R3 | `PyFloat.divInt` divides the two ints after rounding each to a float | `proof.rejected` on `int_division_rounds_the_exact_quotient` (`UP-15`). The same defect planted in the lifted `share` passed: the vectors sample no int past 2^53, so the model theorem carries this case |
| R3 | the lifted `above` (`model/floats.py`) tests `>` in place of `>=` | `proof.rejected` on 6 of 8 vectors (`UP-16`) |
| R3 | the lifted `tidy` rounds to three places in place of two | `proof.rejected` on 1 of 8 vectors (`UP-16`) |
| R3 | the lifted `blend` weighs both terms by the same weight | `proof.rejected` on 6 of 8 vectors (`UP-16`) |
| R3 | the lifted `ColumnProfile.uniqueness_ratio` (ANIMA, the target copy) divides by the total count in place of the non-null count | `proof.rejected` on 3 of its 8 CPython vectors; the other 5 sample no nulls |
| R3 | the lifted `is_numeric` (`model/dynamic.py`) tests for "int" twice in place of "int" or "float" | `proof.rejected` on 1 of its vectors (`UP-17`) |
| R3 | the lifted `nested` reads `event.name` in place of `event.source.name` | `proof.rejected` on 1 vector (`UP-17`) |
| R3 | the lifted `label` tests `nulls >= 0` in place of `nulls > 0` | `proof.rejected` on 4 vectors (`UP-17`) |
| R3 | `PyValue.num` reads every int as zero | `proof.rejected` on 3 vectors of `label` (`UP-17`) |
| R3 | the lift drops the `else` clause of a `try` | `proof.rejected` on 1 vector of `parse_level`, the input "high" (`UP-18`) |
| R3 | the lifted `first` (`model/tries.py`) appends "?" in place of "!" | `proof.rejected`; all 4 of its vector theorems unproved (`UP-18`) |
| R3 | the lift writes every log level as "info" | `proof.rejected` on the logs of `admit`, `tally` and `lookup` (`UP-19`) |
| R3 | the lift uses a default in place of a keyword argument the call gives | `proof.rejected` on every vector of `shifted`, `named` and `Box.double` (`UP-20`) |
| R3 | the lift reads the fields from before a transition call, not after it | `proof.rejected` on 8 vectors of `record_twice` and 2 of `bump` (`UP-21`) |

## Repository baseline planted-defect qualification

The new repository baseline workflow is a structural hygiene check only, not model
qualification or effective governance admission. The exact workflow blob
`2830469d10f9f5af1c36e487cb4fa2282903c5b2` was retrieved, Git-hash checked,
and its unchanged Bash `run` block extracted in an isolated local Git fixture.
The tested command was `EVENT=pull_request PR_BASE=<base> HEAD_SHA=<head> bash guard.sh`,
with real committed fixture revisions; every plant was restored before the next.

| Fixture | Actual exit | Diagnostic |
| --- | ---: | --- |
| Valid committed documents and change | 0 | Accepted |
| Empty README | 1 | Empty committed document: README.md |
| Whitespace-only README | 1 | Blank committed document: README.md |
| NUL in README | 1 | NUL byte in committed document: README.md |
| Invalid UTF-8 in README | 1 | Invalid UTF-8 document: README.md |
| Trailing whitespace in changed README | 2 | README.md:1: trailing whitespace. |
| README replaced by a symlink | 1 | Missing or invalid committed document: README.md |
| README removed | 1 | Missing or invalid committed document: README.md |
| Incorrect expected HEAD | 1 | Exact revision comparison refused |
| Restored valid revision | 0 | Accepted |

All ten expected outcomes observed. These are local fixture results for the
identical committed workflow bytes, not a claim that the provider rejected a
real merge, that this guard proves the product, or that repository-specific
owner authority has been established. The pinned SDK and native test gate
remain separate and mandatory.
