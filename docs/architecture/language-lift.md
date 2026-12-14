# UOPython: language lifting architecture

## Purpose and boundary

The existing [README](../../README.md) describes source-linked translation of supported Python facts and functions into Prism/LexLean records. Route, admit or refuse; do not silently infer unsupported behavior. Sampled agreement against CPython is differential evidence, not proof of correctness of all source programs or of the translator.

## Source ownership map

| Boundary | Existing source | Responsibility |
| --- | --- | --- |
| CLI | [__main__.py](../../src/uopython/__main__.py) | Entry and command routing |
| Fact routing | [route table](../../model/routes.toml), [router](../../src/uopython/routes.py) | Declared routes and refusals |
| Translation | [lifter](../../src/uopython/lift.py) | Source-to-LexLean translation and supported forms |
| Runtime source custody | [runtime](../../src/uopython/runtime/), [project instructions](../../README.md), [effects](../effects.md), [debt](../debt.md) | Runtime model generation, source-linked project creation and documented limits |
| Evidence register | [register](../../src/uopython/register.py), [IDs](../../model/ids.toml), [ledger](../../model/ledger.toml) | Recorded dispositions, claims and evidence boundaries |
| Formal model | [app/src](../../app/src/) | Runtime and lifted models, including numeric, dynamic-value, call, transition, exception and logging forms; model definitions and checked vectors |
| Qualification | [tests](../../tests/), [scenarios](../../features/suites/), [verification](../../VERIFICATION.md) | Product-specific tests and existing Prism checks |

Python 3.11+; [pyproject.toml](../../pyproject.toml) declares the CLI and build dependencies.

## Change control

Preserve the actual product model, generated [CONFORMANCE.md](../../CONFORMANCE.md), exact dependency selection and existing acceptance gate. Keep observed source claims distinct from independently replayed evidence. This source map does not assert successful execution, universal correctness, accepted owner identity or production readiness. Record authenticated architectural decisions and exact-revision evidence through the existing issue/PR process.
