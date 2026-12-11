"""uopython: route, lift and register.

  python -m uopython route              answer one request read from stdin, as the model does
  python -m uopython lift PATH [OUT]    lift every function under PATH; write OUT/Lifted.lex.tex and OUT/frontier.toml
  python -m uopython model              write UOPython's own model in app/src from model/routes.toml, model/loops.py and its own source
"""
from __future__ import annotations

import pathlib
import re
import sys

from . import lift, register, routes

ROOT = routes.ROOT


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def lift_to(source, out, module="Lifted", frontier=None):
    rows, fns = lift.lift_tree(source)
    text, theorems = lift.render(fns, module)
    write(pathlib.Path(out) / f"{module}.lex.tex", text)
    write(frontier or pathlib.Path(out) / "frontier.toml", register.frontier(rows, pathlib.Path(source).name))
    return rows, theorems


def name_theorems(ids, row, theorems):
    """The register with row's theorems list rewritten: the one line of a generated row the lift owns."""
    head, tail = ids.split(f'id = "{row}"', 1)
    tail = re.sub(r"theorems = \[[^\]]*\]", "theorems = [" + ", ".join(f'"{t}"' for t in theorems) + "]", tail, count=1)
    return head + f'id = "{row}"' + tail


def model():
    table, requests = routes.load()
    text = routes.model_text(table)
    vectors, names = routes.vector_theorems(table, requests)
    write(ROOT / "app/src/Routes.lex.tex", text.replace("VECTORS", vectors))
    app = (ROOT / "model/App.lex.tex.in").read_text(encoding="utf-8")
    acceptance, longest = routes.acceptance_vectors(table, requests)
    app = (app.replace("ACCEPTANCE", acceptance).replace("REQUEST_MAX", str(routes.limit(table)))
           .replace("RESPONSE_MAX", str(longest)))
    write(ROOT / "app/src/App.lex.tex", app)
    rows, theorems = lift_to(ROOT / "src/uopython", ROOT / "app/src")
    (ROOT / "app/src/frontier.toml").replace(ROOT / "frontier.toml")
    loop_rows, loop_theorems = lift_to(ROOT / "model/loops.py", ROOT / "app/src", "Loops", ROOT / "model/loops.frontier.toml")
    ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8")
    write(ROOT / "model/ids.toml", name_theorems(name_theorems(ids, "UP-09", theorems), "UP-12", loop_theorems))
    lifted = sum(r["kind"] == "lifted" for r in rows)
    print(f"loops: {sum(r['kind'] == 'lifted' for r in loop_rows)} of {len(loop_rows)} functions lifted, {len(loop_theorems)} vector theorems")
    print(f"routes: {len(table)} routes, {len(names)} vector theorems, request limit {routes.limit(table)}")
    print(f"self-lift: {lifted} of {len(rows)} functions lifted, {len(theorems)} vector theorems")


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "route":
        table, _ = routes.load()
        sys.stdout.buffer.write(routes.answer(table, sys.stdin.buffer.read()))
        return 0
    if cmd == "lift" and len(argv) in (2, 3):
        rows, theorems = lift_to(argv[1], argv[2] if len(argv) == 3 else "out")
        kinds = {k: sum(r["kind"] == k for r in rows) for k in ("lifted", "residue", "foreign", "effect")}
        print(f"{len(rows)} functions: " + ", ".join(f"{v} {k}" for k, v in kinds.items()) + f"; {len(theorems)} vector theorems")
        return 0
    if cmd == "model":
        model()
        return 0
    print(__doc__, file=sys.stderr)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


def entry():
    sys.exit(main(sys.argv[1:]))
