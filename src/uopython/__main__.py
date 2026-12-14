"""uopython: route, lift and register.

  python -m uopython route              answer one request read from stdin, as the model does
  python -m uopython lift PATH [OUT]    lift every function under PATH; write OUT/Lifted.lex.tex and OUT/frontier.toml
  python -m uopython project SRC OUT    lift every function under SRC into OUT, a complete Prism project:
                                        prism-code check in OUT has Lean's kernel check every lifted function
  python -m uopython check SRC OUT      exit 1 when OUT is not what project would write from SRC today
  python -m uopython model              write UOPython's own model in app/src from model/routes.toml, model/loops.py, model/classes.py, model/instances.py and its own source
"""
from __future__ import annotations

import pathlib
import re
import sys

from . import lift, register, routes

ROOT = routes.ROOT
PRISM = "prism-code@0.11.14"
# The runtime models every lift links: the one source of PyInt, PyStr, PyFloat and PyValue, carried in the package.
RUNTIME = pathlib.Path(__file__).resolve().parent / "runtime"
# The authored Python each lift capability is held to: (model/NAME.py, its LexLean module, its row of model/ids.toml).
FIXTURES = [("loops", "Loops", "UP-12"), ("classes", "Classes", "UP-13"), ("instances", "Instances", "UP-14"), ("floats", "Floats", "UP-16"), ("dynamic", "Dynamic", "UP-17"), ("tries", "Tries", "UP-18"), ("logs", "Logs", "UP-19"), ("calls", "Calls", "UP-20"), ("transitions", "Transitions", "UP-21")]


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def lift_to(source, out, module="Lifted", frontier=None):
    rows, fns = lift.lift_tree(source)
    theorems = []
    for name, part in parts(fns, module):
        text, proved = lift.render(part, name)
        write(pathlib.Path(out) / f"{name}.lex.tex", text)
        theorems += proved
    write(frontier or pathlib.Path(out) / "frontier.toml", register.frontier(rows, pathlib.Path(source).name))
    return rows, theorems


def generated(source):
    """What project writes from source: each file's path inside the project and its text, and the register's rows."""
    rows, fns = lift.lift_tree(source)
    files, theorems = {}, []
    for name, part in parts(fns, "Lifted"):
        text, proved = lift.render(part, name)
        files[f"app/src/{name}.lex.tex"] = text
        theorems += proved
    for f in sorted(RUNTIME.glob("*.lex.tex")):
        files[f"app/src/{f.name}"] = f.read_text(encoding="utf-8")
    files["frontier.toml"] = register.frontier(rows, pathlib.Path(source).resolve().name)
    return files, rows, theorems


def project(source, out):
    """Lift source into out, a Prism project made by prism-code init when out holds none. The lifted modules and runtime
    models are written into app/src, App imports every lifted module, and frontier.toml records each function's route."""
    import subprocess
    import shutil
    out = pathlib.Path(out)
    if not (out / "prism.toml").exists():
        npx = shutil.which("npx") or "npx"
        subprocess.run([npx, PRISM, "init", str(out), "--name", "lifted", "--no-skill"], check=True)
    files, rows, theorems = generated(source)
    for old in (out / "app/src").glob("Lifted*.lex.tex"):
        old.unlink()
    for path, text in files.items():
        write(out / path, text)
    app = out / "app/src/App.lex.tex"
    text = re.sub(r"\\importmodule\{Lifted\d*\}\n", "", app.read_text(encoding="utf-8"))
    imports = "".join(f"\\importmodule{{{pathlib.PurePosixPath(p).name[:-8]}}}\n" for p in files if pathlib.PurePosixPath(p).name.startswith("Lifted"))
    write(app, text.replace("\\title{", imports + "\\title{", 1))
    return rows, theorems


def check(source, out):
    """The files of out that differ from what project would write from source today, and the lifted modules it would no
    longer write."""
    out = pathlib.Path(out)
    files, _, _ = generated(source)
    drift = [f"differs: {p}" for p, text in files.items()
             if not (out / p).exists() or (out / p).read_text(encoding="utf-8") != text]
    drift += [f"left over: app/src/{f.name}" for f in (out / "app/src").glob("Lifted*.lex.tex") if f"app/src/{f.name}" not in files]
    return sorted(drift)


def parts(fns, module, limit=500_000):
    """The lifted functions as modules LexLean will read, cut between source files, which never call each other. LexLean
    refuses a source over 4 MiB, and the kernel's time and memory grow faster than a module's size: the 173-function ANIMA
    lift took 45 minutes as three modules of about 2.5 MB and 5 as nineteen of about 500 KB. The first part keeps the
    module's name; the rest are numbered from 2."""
    out, size = [[]], 0
    by_file = {}
    for fn in fns:
        by_file.setdefault(fn.module, []).append(fn)
    for group in by_file.values():
        weight = len(lift.render(group, module)[0])
        if out[-1] and size + weight > limit:
            out.append([])
            size = 0
        out[-1] += group
        size += weight
    return [(module if i == 0 else f"{module}{i + 1}", part) for i, part in enumerate(out)]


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
    for f in RUNTIME.glob("*.lex.tex"):
        write(ROOT / "app/src" / f.name, f.read_text(encoding="utf-8"))
    app = (ROOT / "model/App.lex.tex.in").read_text(encoding="utf-8")
    acceptance, longest = routes.acceptance_vectors(table, requests)
    app = (app.replace("ACCEPTANCE", acceptance).replace("REQUEST_MAX", str(routes.limit(table)))
           .replace("RESPONSE_MAX", str(longest)))
    write(ROOT / "app/src/App.lex.tex", app)
    rows, theorems = lift_to(ROOT / "src/uopython", ROOT / "app/src")
    (ROOT / "app/src/frontier.toml").replace(ROOT / "frontier.toml")
    ids = name_theorems((ROOT / "model/ids.toml").read_text(encoding="utf-8"), "UP-09", theorems)
    for source, module, row in FIXTURES:
        frows, ftheorems = lift_to(ROOT / f"model/{source}.py", ROOT / "app/src", module, ROOT / f"model/{source}.frontier.toml")
        ids = name_theorems(ids, row, ftheorems)
        print(f"{source}: {sum(r['kind'] == 'lifted' for r in frows)} of {len(frows)} functions lifted, {len(ftheorems)} vector theorems")
    write(ROOT / "model/ids.toml", ids)
    lifted = sum(r["kind"] == "lifted" for r in rows)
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
    if cmd == "project" and len(argv) == 3:
        rows, theorems = project(argv[1], argv[2])
        kinds = {k: sum(r["kind"] == k for r in rows) for k in ("lifted", "residue", "foreign", "effect")}
        print(f"{len(rows)} functions: " + ", ".join(f"{v} {k}" for k, v in kinds.items()) + f"; {len(theorems)} vector theorems")
        print(f"next: cd {argv[2]} && npx {PRISM} check")
        return 0
    if cmd == "check" and len(argv) == 3:
        drift = check(argv[1], argv[2])
        for line in drift:
            print(line)
        print("current" if not drift else f"{len(drift)} files differ from what project writes today")
        return 1 if drift else 0
    if cmd == "model":
        model()
        return 0
    print(__doc__, file=sys.stderr)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


def entry():
    sys.exit(main(sys.argv[1:]))
