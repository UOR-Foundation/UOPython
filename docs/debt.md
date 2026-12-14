# Hand-written code: the debt

Status: 2026-12-12. The owner's rule for Hologram: all code is generated from
LexLean models, none is hand-written. UOPython's output already is LexLean.
Its own code is not, and this page lists it as debt, with the LexLean
capability that would let each piece be generated instead.

UOPython lifts itself (`UP-09`): 2 of its 106 functions lift today. That
number is the measure of this debt, and it rises as the lift grows.

| Code | Lines | What it does | What would let it be generated |
| --- | --- | --- | --- |
| `src/uopython/lift.py` | 1,733 | Parses Python, routes and lifts each function, runs CPython for vectors, writes LexLean | A model of Python's syntax tree as a LexLean inductive type, a parser into it, and the lift as a LexLean function from that tree to LexLean text; then a projection that runs LexLean (the `py-std` or `ts-std` projection the roadmap names) |
| `src/uopython/routes.py` | 366 | A Python router over `model/routes.toml`, and the writer of `app/src/Routes.lex.tex`, which must answer as it does | The router is a second copy of `Routes.lex.tex`: a projection of that model into runnable code removes it, and `routes.toml` written as LexLean removes the writer |
| `src/uopython/__main__.py` | 112 | Reads files, calls the lift, writes outputs | The effect boundary of `docs/effects.md`: reading `.py` files and writing `.lex.tex` files as requests the host answers |
| `src/uopython/blake3.py` | 64 | BLAKE3 for each row's kappa | A BLAKE3 model in LexLean, over bytes |
| `src/uopython/register.py` | 52 | Writes `frontier.toml` | A TOML writer in LexLean over PyValue |
| `app/src/Py*.lex.tex` | 1,374 | The runtime models PyInt, PyStr, PyFloat, PyValue | Not debt: these are LexLean models, written as the source |

## Capabilities, by the shared ledger's names

In the names of the shared capability list (hosts.toml): lift.py needs
text-parsing (for Python source), io-files and examples-in-model and io-process; routes.py
examples-in-model and io-files; `__main__.py` and register.py io-files;
blake3.py crypto-hash. Running CPython as the oracle needs io-process. Counted from the ast: 2,330 lines and 1,064
branches of hand-written Python.

## What stops the self-lift, first

Measured from `frontier.toml`: nested functions 12, tuple assignment 11,
tuples 10, expression statements 5, the `ast` module 4, `range` with a step 3,
`raise` 2, and 9 effects (files 4, `sys` 3). Tuples and nested functions are
the next pure features for ANIMA too, so the same work pays down both.

## What cannot move

CPython is the oracle. The vectors are CPython's answers, so running CPython
stays outside LexLean by design: a declared boundary, not debt.
