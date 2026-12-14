# Effects at a boundary

Status: design, 2026-12-12. Nothing here is built yet. The decisions marked
**owner** are Ilya's.

## Why

A function that logs, reads the clock or calls the network cannot be a pure
LexLean definition: its answer depends on the world, or it changes the world.
Today the lift routes every such function to `effect` and stops. In the target
ANIMA copy that is 1,002 of 3,576 functions, and the 440 Flask route handlers
are the same problem. Lifting them is the only way past about half of ANIMA.

The aim is not to model the world. It is to make every effect an explicit
request that the lifted function issues and the host answers, so that:

- the function's logic is a LexLean definition the kernel checks against
  CPython, as now;
- what the function may touch is a list of requests the gate judges
  (Hologram's HK-04, which answers allowed, denied or asked, by grant; and the
  containers standard's access control).

## What ANIMA's effects are

Measured over the 967 effect functions of the target copy that use no foreign
library:

| Effect | Uses | Shape |
| --- | --- | --- |
| Log (`logger.info`, `warning`, `debug`, `error`) | 864 | statement: output, result unused |
| `print` | 366 | statement: output |
| Clock (`datetime.now()`, `.isoformat()`, `time.time()`, `perf_counter`) | 896 | value: input |
| Environment and paths (`os.environ.get`, `os.path.*`) | 256 | value; `os.path.join` and kin are pure |
| JSON (`json.loads`, `json.dumps`) | 198 | value; pure, not an effect |
| Files (`open`, `Path`) | 140 | value: input or output |
| Random (`uuid.uuid4`) | 43 | value: input |
| Network and database | 55 | value: input and output |
| Threads | 65 | value: outside this design |

Two shapes cover nearly all of it: an output whose result is unused (log,
print), and an input whose answer the function uses (clock, environment, file
read, uuid, network). `await` is almost absent in this copy.

## The design: requests on a tape

A lifted effectful function takes one more parameter, `tape`: the answers to
its requests, in order. It returns a record instead of a bare value:

```
structure PyEffect::Run { value : PyValue, asked : PyValue, rest : PyValue, short : Bool }
```

- `asked` is the list of requests the function issued, in order. A request is
  a PyValue `[kind, args...]`, for example `["Log", "info", "loaded 3 rows"]`
  or `["Clock", "now_iso"]`.
- An output (log, print) is a request that takes no answer from the tape.
- An input (clock, uuid, file read) takes the next answer from the tape. If
  the tape is empty, the function answers None for it, sets `short`, and goes
  on. Its value is then meaningless, and the host knows it.
- `rest` is the tape left over, so a lifted caller hands it to the next call.

The host runs a lifted function by replay:

1. run it with the answers it has (at first none);
2. pass every request in `asked` to the gate; a denied request ends the run as
   refused;
3. if `short`, perform the last request, append its answer to the tape, and
   go to 1;
4. otherwise the run is done: write the outputs and return `value`.

Replay works because the function is deterministic given its tape. It costs a
rerun per input, which is cheap for the few inputs a function makes, and it
needs nothing LexLean lacks: no closures, no continuations, no mutable state.
Every run is total.

## How the lift produces it

1. **Effect calls become requests.** A call whose root is an effect name
   (`logger`, `print`, `time`, `datetime`, `uuid`, `os.environ`, `open`) is a
   request of that kind. `datetime.now().isoformat()` is one request
   (`["Clock", "now_iso"]`) answering a str. A datetime object the function
   keeps, or arithmetic on one, stays outside the lift at first.
2. **One request at a time, in Python's order.** A pass before the lift moves
   each effect call out of its expression into a fresh name, in evaluation
   order (`d = {"at": datetime.now().isoformat()}` becomes `t1 = ...; d = {"at":
   t1}`). It refuses where that would change the order: an effect inside a
   short-circuit, a conditional expression or a comprehension.
3. **The tape is threaded like class state.** The lifter already passes a
   record of fields from statement to statement. The tape, the requests so far
   and `short` travel the same way. A loop carries them in its record. Calls
   between effectful lifted functions pass `rest` along and join `asked`.
4. **The register declares the shell.** Each lifted effectful row lists the
   request kinds it may issue (`effects = ["Clock", "Log"]`). That list is
   what a grant must cover.

## How it is checked

As now, CPython is the oracle. For each sampled input the lift also samples a
tape: clock answers, uuids, environment values. It runs the original function
with the effect names replaced by stubs that record each request and answer
from that tape. The theorem states that the lifted definition, given the same
input and tape, returns CPython's value, CPython's list of requests, and the
same leftover tape. A dropped log line, a log line with the wrong words, a
request in the wrong order, or a clock read used in the wrong place each fails
a vector.

## Measured before building

With every log and print statement removed from the target ANIMA copy, 319
functions stop being effects, and 9 of them lift (237 to 246). The other 310
stop on the pure side: `try` first (81), then nested functions (41), other
expression statements (33), `with` (10). So the boundary is necessary, but
not enough on its own. `try`/`except` is the next pure feature to build, and
it multiplies what the boundary unlocks. The same measurement with clock reads
as well ran out of memory on the machine and is still to be taken.

## First steps, in order

1. Treat `json.loads`, `json.dumps` and `os.path.join`, `dirname`,
   `basename` as pure. They are not effects; they need models (a JSON codec
   over PyValue; path strings over PyStr).
2. Outputs only: log and print as requests. No tape is needed yet.
3. Inputs: clock and uuid, with the tape and replay.
4. Environment and file reads, then network and database, each a request
   kind the gate can grant.
5. Flask route handlers: a request in, a response out, as one more request
   kind at the edge.

Each step is measured on ANIMA before it is built, as floats and dynamic
values were.

## Decisions

- **owner: logs are behaviour or not.** Logs as verified outputs (this
  design): every log line is checked against CPython, and the host writes it
  through the gate. Or logs as observability, dropped from the lift. Dropping
  is simpler and lifts more; keeping them makes the logs themselves
  trustworthy. Recommendation: keep them.
- **owner: who judges a request.** HK-04 in Hologram, the containers
  standard's access control, or both. This depends on the open decision of
  whether a containers image travels inside a `.holo`.
- **owner: the names of the request kinds.** They become grant names. This
  design uses Log, Stdout, Clock, Random, Env, FsRead, FsWrite, Net, Db.
- Replay rather than a resumable machine: mine, for the reasons above.
- Effects inside short-circuits, conditional expressions and comprehensions
  are refused at first: mine; measured later.
