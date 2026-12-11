"""The lift register, frontier.toml: every function by the kappa of its question, and the work queue."""
from __future__ import annotations

import collections

from .blake3 import blake3_hex


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def cause(row):
    if row["kind"] == "residue":
        return row["reason"], row["detail"]
    if row["kind"] == "foreign":
        return "foreign", row["detail"]
    return row["effect"].split(":")[0], row["effect"]


def frontier(rows, source):
    kinds = collections.Counter(r["kind"] for r in rows)
    stops = collections.Counter(cause(r) for r in rows if r["kind"] != "lifted")
    by_reason = collections.Counter(r["reason"] for r in rows if r["kind"] == "residue")
    out = [f"# The lift register, written by uopython from {source}: every function by the",
           "# kappa of its question (module path, qualified name and its ast). A lifted",
           "# kappa is a claim Lean's kernel checked against CPython's answers; a later",
           "# run that decides it unlifted is a regression. [lift] counts the functions",
           "# by table, and each [[construct]] row is what stops the functions it counts,",
           "# the one that stops the most first: the work queue.", "",
           f"# Honesty report: {kinds['lifted']} of {len(rows)} functions are lifted; {kinds['residue']}",
           f"# are residue, {kinds['foreign']} foreign and {kinds['effect']} effect rows.", "# Residue by cause:"]
    out += [f"#   {k}: {v}" for k, v in sorted(by_reason.items())]
    out += ["", 'spec = "uopython/register/1"', "", "[lift]", f"functions = {len(rows)}"]
    out += [f"{k} = {kinds[k]}" for k in ("lifted", "residue", "foreign", "effect")]
    for (c, detail), n in sorted(stops.items(), key=lambda x: (-x[1], x[0])):
        out += ["", "[[construct]]", f"construct = {q(detail)}", f"cause = {q(c)}", f"functions = {n}"]
    for kind in ("residue", "foreign", "effect", "lifted"):
        for r in sorted((r for r in rows if r["kind"] == kind), key=lambda r: r["function"]):
            out += ["", f"[[{kind}]]", f"kappa = {q(blake3_hex(r['question'].encode()))}", f"function = {q(r['function'])}",
                    f"source = {q(r['source'])}"]
            if kind == "residue":
                out += [f"reason = {q(r['reason'])}", f"detail = {q(r['detail'])}"]
            elif kind == "foreign":
                out += [f"detail = {q(r['detail'])}"]
            elif kind == "effect":
                out += [f"effect = {q(r['effect'])}"]
            else:
                out += [f"definition = {q(r['definition'])}"]
                if r.get("divergence"):
                    out += [f"divergence = {q(r['divergence'])}"]
    return "\n".join(out) + "\n"
