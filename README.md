<picture>
  <source srcset="assets/readme-banner.webp" type="image/webp">
  <img src="assets/readme-banner.png" alt="UOPython: Python to LexLean, with the UOR Foundation prism emblem and spectrum.">
</picture>

# UOPython

When reviewing Python code, distinguish what has been modeled from what is merely sampled or unsupported.

[Try it](#try-it) · [What it contains](#what-it-contains) · [The route table](#the-route-table) · [The lift](#the-lift) · [Prover limits found](#prover-limits-found) · [Prism template](#prism-template) · [Everyday commands](#everyday-commands) · [For coding agents](#for-coding-agents) · [Repository layout](#repository-layout)

[![License: MIT OR Apache-2.0](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-718096)](LICENSE-MIT) [![Verification scope](https://img.shields.io/badge/evidence-verification-718096)](VERIFICATION.md)

Understand what your Python code does, and what has actually been checked.

UOPython is to Python what [UORust](https://github.com/UOR-Foundation/UORust)
is to Rust. It reads a Python project and turns it into a source-linked
[Prism](https://github.com/UOR-Foundation/template) model. Its contract is
**route, admit or refuse**, never guess:

- A fact with a supported, unambiguous route becomes a model record.
- A function the lift can read becomes a LexLean definition, and Lean's kernel
  checks it against the answers CPython gave.
- Everything else is recorded, with the construct that stopped it, in
  `frontier.toml`, the work queue.

> **Important limit:** UOPython does not prove Python programs correct. It
> records what was modeled and checked, and what still needs review. A lifted
> function is held to CPython on sampled inputs, boundaries first. That is
> differential evidence that Lean's kernel checks, not a proof for every input.

## Evaluate the route-only path

From a source checkout, using Python 3.11 or later and a POSIX shell:

```sh
printf 'def-body' | PYTHONPATH=src python -m uopython route
```

Expected first line: `route UP-R13`. Earlier source `01be9383` passed 3/3 route parity tests on Python 3.12, but its full native suite passed only 16/19; see [#1](https://github.com/UOR-Foundation/UOPython/issues/1). The source at `7a4efd54` was subsequently qualified on CPython 3.11.18: 49 Python tests, 702 kernel theorems and 39 acceptance vectors passed using Prism SDK 0.11.14 (see [qualification evidence](https://github.com/UOR-Foundation/UOPython/issues/1#issuecomment-7685792126)). Cross-version frontier identity compatibility remains open in [#5](https://github.com/UOR-Foundation/UOPython/issues/5); the 3.11 qualification is not a claim that newer interpreters reproduce the same identities.

## Try it

Lift any Python project into a Prism project that Lean's kernel checks:

```sh
pip install git+https://github.com/UOR-Foundation/UOPython   # Python 3.11 or later; no dependencies
uopython project path/to/project lifted   # writes lifted/, a complete Prism project
cd lifted && npx prism-code@0.11.14 check # Lean's kernel checks every lifted function against CPython's answers
uopython check path/to/project lifted     # exits 1 when lifted/ no longer matches the source
```

`project` makes the folder with `prism-code init` when it holds no project,
then writes into `app/src` the runtime models (PyInt, PyStr, PyFloat, PyValue)
and the lifted modules, each under 500 KB, and `frontier.toml` with every
function's route: lifted, residue, foreign or effect, and what stopped it.
Running the project again replaces the lifted modules and keeps the rest.
A large project's check needs memory: the kernel checked ANIMA's 173 lifted
functions one module at a time.

In this repository:

```sh
python -m pip install -e .
uopython lift path/to/project out     # only the modules and frontier.toml
printf 'def-body' | uopython route    # answers as the model does
uopython model                        # regenerates app/src from model/ and UOPython's own source
npx prism-code check                  # Lean's kernel proves every theorem of app/
npx prism-code build                  # writes app/.prism/build/uopython.holo and replays its vectors
```

## What it contains

| Part | Path | What it is |
| --- | --- | --- |
| Route table | `model/routes.toml` | 29 kinds of Python fact, each to one Prism record and facet, plus the vectors. The one source both sides read. |
| Route model | `app/src/Routes.lex.tex` | The table as UOPython's own Prism app, written by `uopython model`. Its theorems prove the table total and every pair of routes refused as ambiguous. |
| Python router | `src/uopython/routes.py` | The same router in Python. `tests/test_routes.py` holds it to the model byte for byte. |
| Lift | `src/uopython/lift.py` | Python `ast` to LexLean: int, bool and str values, records for class state, transitions for methods that change it. |
| Runtime models | `app/src/PyInt.lex.tex`, `PyStr.lex.tex`, `PyValue.lex.tex` | Python's unbounded `int` (floor division, modulo), `str` (code points, `strip` over Python's whitespace set, `str(int)`), and dynamic values: `None`, lists and str-keyed dicts with insertion order, order-free dict equality and `True == 1` (`UP-10`), and iteration: dict keys in insertion order, `items`, `values`, `enumerate` and `range` (`UP-11`). |
| Float model | `app/src/PyFloat.lex.tex` | Python's `float` as an IEEE 754 binary64 value held exactly: a sign, an odd-or-even mantissa and a power of two, with infinities and nan. Sums, differences, products, quotients, `float(int)`, `round` and `int` round as CPython does (`UP-15`). |
| Register | `frontier.toml` | Every function by the BLAKE3 kappa of its question: lifted, residue, foreign or effect, with ranked constructs. |
| Loops | `model/loops.py`, `app/src/Loops.lex.tex`, `model/loops.frontier.toml` | Each admitted loop form once, lifted and held to CPython (`UP-12`), and one `while` with no derived measure, recorded as refused. |
| Classes | `model/classes.py`, `app/src/Classes.lex.tex`, `model/classes.frontier.toml` | A dataclass and a class whose fields `__init__` sets, as records; properties as getters; transitions (`UP-13`); and one method over a field the record cannot hold, recorded as refused. |
| Instances | `model/instances.py`, `app/src/Instances.lex.tex`, `model/instances.frontier.toml` | Instances of the project's own classes as opaque values: held, counted, keyed, indexed, iterated and tested against `None` (`UP-14`); two methods that compare one or take its truth, recorded as refused. |
| Floats | `model/floats.py`, `app/src/Floats.lex.tex`, `model/floats.frontier.toml` | Float arithmetic, comparison, rounding and a dataclass that holds floats, each float answer checked to be CPython's double bit for bit (`UP-16`); one function that takes the str of a float, recorded as refused. |
| Dynamic values | `model/dynamic.py`, `app/src/Dynamic.lex.tex`, `model/dynamic.frontier.toml` | Untyped parameters, fields of no modelled type, fields read from objects and from objects inside them, and PyValues read as the plain type around them (`UP-17`); one field read on an int, recorded as refused. |
| Try | `model/tries.py`, `app/src/Tries.lex.tex`, `model/tries.frontier.toml` | `try` and `except` lifted as the body and its `else`: a body that returns, one that assigns, an `else` clause and a `try` in a loop (`UP-18`); a `try` with `finally`, recorded as refused. |
| Logs | `model/logs.py`, `app/src/Logs.lex.tex`, `model/logs.frontier.toml` | Functions whose only effect is log and print lines, lifted as their value and their log (`UP-19`); a caller of a logging function and a log call with format arguments, recorded as not lifted. |
| Calls | `model/calls.py`, `app/src/Calls.lex.tex`, `model/calls.frontier.toml` | Calls of the project's own functions and methods with keyword arguments in any order and literal defaults left out (`UP-20`); a keyword the callee does not take and a computed default, recorded as refused. |
| Transitions | `model/transitions.py`, `app/src/Transitions.lex.tex`, `model/transitions.frontier.toml` | Methods that change their object by calling another method that does, as a statement: twice in a row and in one branch (`UP-21`); a call inside a loop, recorded as refused. |
| Self-lift | `app/src/Lifted.lex.tex` | The lift applied to UOPython's own source (`UP-09`). |

## The route table

A request is one fact's tags, one per line, at most 359 bytes, a limit derived
from the table. The answer is `route`, `fact`, `record` and `facet` lines, or
one of six registered refusals: `error empty`, `error too-large`,
`error invalid-utf8`, `error blank-fact`, `refused unknown-fact` and
`refused ambiguous`. Each is a row in `model/ids.toml` (`UP-01` to `UP-08`),
with a scenario in `features/suites/` and a theorem Lean's kernel proves.

## The lift

Each function is routed to exactly one table:

| Table | Meaning |
| --- | --- |
| lifted | Translated and checked. Each CPython answer becomes a theorem Lean's kernel proves by `decide`. |
| residue | Inside the language, but a construct the lift does not read yet (a loop, a dict, a float). |
| foreign | Uses a library with no LexLean model (numpy, pandas, ...). |
| effect | Touches the outside world: files, network, clocks, logging, randomness, threads. |

The lift reads `int`, `bool` and `str` parameters and results, and `None`,
lists and dicts (`Dict[str, Any]`, `List[str]`, `Optional[...]`) as PyValue,
from annotations or from use. A dict or list the function made itself may be
changed (`d[k] = v`, `l.append(x)`); one it was given may not. `d[k]` answers
`None` where Python raises, and the register records that divergence. It reads assignments, `if`/`elif`/`else`, returns, arithmetic,
comparisons, `and`/`or`/`not`, conditional expressions, `abs`, `min`, `max`,
`len`, `str()`, `in`, `startswith`, `endswith`, `strip()`, f-strings, calls of
other lifted functions, and class fields as records.

A class's record holds its annotated fields (a dataclass's) and the fields
`__init__` sets from an annotation, a typed parameter or a plain literal
(`UP-13`). A field of any other kind is left out, and a method that reads it is
refused. A `@property` is a getter over the record, read as `self.name`; a
method that writes fields is a transition to the next record.

A float is the IEEE 754 double CPython holds (`UP-15`, `UP-16`), never an
approximation: `+`, `-`, `*`, `/`, `float()`, `int()`, `round()`, `abs`,
`min`, `max` and comparison, with ints beside floats compared exactly. A float
result is checked to be the same double bit for bit. Inside a dict or list a
float is compared as Python's `==` does, so `1.0` there equals `1`. `//`,
`%`, `**`, `math` and the str of a float are refused. `x / 0` answers nan
where Python raises, and the register says so on each row that divides.

An instance of one of the project's own classes is an opaque value (`UP-14`):
`Optional[Action]`, `Dict[str, Action]` and `List[Action]` are held, counted,
keyed, indexed and iterated, and an instance is returned or tested against
`None`. Comparing one, taking its truth or storing it in a plain dict or list
is refused. The vectors sample an instance as a dict of its class's fields,
and the register says so on every row that reads one.

What the lift cannot type is a PyValue (`UP-17`): an untyped parameter, one
annotated with a type it does not model, and a field `__init__` sets from
anything. `x.name` on a PyValue or an instance reads the field of that name,
and the vectors sample objects as dicts whose keys are their fields. A PyValue
returned where the annotation names a plain type, added to a str or an int,
or ordered against a number, is read as that type; the vectors refuse the
function when CPython answered another. A field read that no answered input
reaches is refused, as a loop no input enters is. Each lifted row that relies
on any of this says so in its divergence.

Log lines are outputs (`UP-19`, the io-log capability). A function whose
only effect is `logger.<level>(message)` and `print(...)` lifts as two
definitions: its value, with the lines removed, and its log, which answers in
order `[level, message]` for each log call and `["print", values...]` for each
print. CPython runs the original function with a logger that records each
line, and the kernel checks both definitions against it. A log call with
format arguments stays an effect, and so does a caller of a function that
logs, until a caller's log carries its callees' lines.

The lift has no model of raising, so a `try` is lifted as its body and its
`else` (`UP-18`). An input on which CPython ran an `except` clause is not a
vector, as an input CPython raised on is not one; every lifted row with a
`try` says that it answers as if nothing raised. A `try` with `finally` is
refused.

A loop is lifted only when it is bounded (`UP-12`). A `for` over a list, a
dict, a str, `items()`, `keys()`, `values()`, `enumerate()` or `range()`
becomes a definition that recurses structurally over the iterated value and
carries the names the body changes in a record; `break`, `continue` and
`return` inside it are flags of that record, and a list or dict comprehension
is the same recursion. A `while` is lifted only when its measure is derived:
its test compares an int counter with a bound the body leaves alone, and the
body steps the counter toward the bound by a positive literal exactly once.
Any other `while` is refused, as is a loop that changes what it iterates.

CPython answers each sampled input within a step budget, and a function with a
loop or a comprehension is lifted only if some answered input enters it: vectors
that all skip a loop check nothing about it. A large lift is written as
several modules (`Lifted`, `Lifted2`, ...), cut between source files, because
LexLean refuses a source over 4 MiB.

Measured, not claimed:

- **UOPython itself:** 2 of 106 functions lifted.
- **The loop fixture:** 13 of 14 functions lifted, 91 CPython vectors, all
  kernel-checked; the fourteenth is the `while` the lift must refuse.
- **The float fixture:** 14 of 15 functions lifted, 112 CPython vectors, all
  kernel-checked; the other takes the str of a float.
- **The dynamic-value fixture:** 10 of 11 functions lifted, 66 CPython
  vectors, all kernel-checked; the other reads a field of an int.
- **The transition fixture:** 4 of 5 methods lifted, 32 CPython vectors,
  all kernel-checked.
- **The call fixture:** 10 of 12 functions lifted, 78 CPython vectors, all
  kernel-checked.
- **The log fixture:** 4 of 6 functions lifted with their logs, 62 CPython
  vectors, all kernel-checked.
- **The try fixture:** 5 of 6 functions lifted, 24 CPython vectors, all
  kernel-checked; the other has a `finally` clause.
- **The instance fixture:** 10 of 12 methods lifted, 80 CPython vectors, all
  kernel-checked; the other two compare an instance or take its truth.
- **The class fixture:** 11 of 13 methods lifted, 88 CPython vectors, all
  kernel-checked; the other two touch a field the record cannot hold.
- **ANIMA, the target (3,576 functions, Flask):** 173 lifted (128 before
  floats), kernel-checked against CPython on 1,322 sampled inputs, as 19
  modules checked one at a time in about 5 minutes. 1,992 are residue, 409
  foreign (pandas 203, numpy 128) and 1,002 effect (clock 364, log 329).
  Planted defects: a swap of the two arguments in `CategoricalMapper._key`
  was refused on 4 of its 8 vectors, and a float ratio over the total count
  in place of the non-null count, in `ColumnProfile.uniqueness_ratio`, on 3
  of 8. What stops the residue, first: nested functions, mostly route
  handlers (440), fields a record cannot hold (170), untyped parameters
  (150), reading inside an instance (130), methods of self that are not
  lifted (123).
- **pandas and numpy stay foreign.** The 331 functions that use them are
  35,777 lines over 1,690 distinct attribute names: they would be rewritten,
  not lifted.
- **An older ANIMA copy (2,558 functions, FastAPI):** 117 lifted,
  kernel-checked against CPython on 881 sampled inputs. A planted read of the
  wrong field in `UnstructuredDataProcessor.get_result` was refused on 1 of
  its 8 vectors: the others sample the two fields alike.
- **No single feature is the next unlock.** Measured as upper bounds: with
  every log call removed and every clock call replaced by an input, 2 more
  functions of the older copy lift; with `x.field` read from any instance,
  at most 8 more of the target lift. Each function that stops on one cause
  stops on another behind it.

## Prover limits found

`prism-code` 0.11.14's in-process prover does not cover `less_than` over Int,
`equal` over Bool, Bytes or String, `to_nat` from Int, or `utf8_encode`. So
PyInt is a sign and a Nat, PyStr is a list of code points, and responses are
byte literals. Each limit is a refusal of the prover, not a verdict on the
model.

## Prism template

This repository was made with `npx prism-code@latest init` from the
canonical [template](https://github.com/UOR-Foundation/template).
[AGENTS.md](AGENTS.md) holds the rules R1 to R6. `CONFORMANCE.md` is
generated by `prism-code build`.

## Everyday commands

| Command | What it does |
| --- | --- |
| `prism-code check` | Checks the model, has Lean's kernel prove every theorem, and enforces R1 to R6 over the registers, the scenarios and `template.lock`. |
| `prism-code build` | Regenerates `CONFORMANCE.md` from `model/`, runs `check`, then writes the app under `app/.prism/build` and replays every acceptance vector. |
| `prism-code verify` | Checks a built app again: its archive, its world and its vectors. |

## For coding agents

[AGENTS.md](AGENTS.md) holds the rules R1 to R6 and the required order of work.
Read it first. Every refusal `check` reports names the rule it enforces.
`init` also writes the Prism skill into `.claude/skills/prism` and
`.agents/skills/prism`.

Repositories generated from this template are already Qortara-initialized; do
not re-append managed sections; keep `.qortara/` journals empty here. The kit
these files came from is pinned in
[docs/qortara-template-pin.json](docs/qortara-template-pin.json).

## Repository layout

| Path | Owner | Purpose |
| --- | --- | --- |
| `app/` | project | The Prism application: its LexLean model, the Foundation library it imports, and its project files. |
| `model/` | project | The claim, authority and ledger registers: the single source of every claim (R1). |
| `features/suites/` | project | One Gherkin scenario per registered ID (R3). |
| `CONFORMANCE.md` | generated | Written by `prism-code build`, never by hand. |
| `AGENTS.md`, `VERIFICATION.md`, `template-contract.json`, `template.lock` | universal policy | Bound by `template.lock`. Changes arrive only as a template release. |

[TEMPLATE-CONTRACT.md](TEMPLATE-CONTRACT.md) defines the inherited policy, the
`template/2` register and the lock. [VERIFICATION.md](VERIFICATION.md) defines
the acceptance boundary, and [TEMPLATE-VERIFICATION.md](TEMPLATE-VERIFICATION.md)
records this repository's planted defects.

Licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
