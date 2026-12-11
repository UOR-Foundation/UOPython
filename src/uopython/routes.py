"""The route table: the Python router, and the LexLean model written from the same register.

`model/routes.toml` is the one source. `answer` is the Python router; `model_text` writes
`app/src/Routes.lex.tex`, whose `dispatch` must answer every vector exactly as `answer` does.
"""
from __future__ import annotations

import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(path=None):
    data = tomllib.loads(pathlib.Path(path or ROOT / "model" / "routes.toml").read_text(encoding="utf-8"))
    if data.get("spec") != "uopython/routes/1":
        raise ValueError("model/routes.toml: spec is not uopython/routes/1")
    return data["route"], [vector_request(v) for v in data["vector"]]


def vector_request(v):
    if "request_hex" in v:
        return bytes.fromhex(v["request_hex"])
    if "request_repeat" in v:
        text, n = v["request_repeat"]
        return (text * n).encode()
    return v["request"].encode()


def limit(routes):
    """The length of the request that names every kind once: derived, never chosen."""
    return len("\n".join(r["python_fact"] for r in routes).encode())


def answer(routes, request: bytes) -> bytes:
    if not request:
        return b"error empty"
    if len(request) > limit(routes):
        return b"error too-large"
    try:
        text = request.decode("utf-8")
    except UnicodeDecodeError:
        return b"error invalid-utf8"
    by_fact = {r["python_fact"]: r for r in routes}
    lead = None
    for tag in text.split("\n"):
        if tag == "":
            return b"error blank-fact"
        route = by_fact.get(tag)
        if route is None:
            return f"refused unknown-fact\nfact {tag}".encode()
        if lead is None:
            lead = route
        elif route["id"] != lead["id"]:
            return f"refused ambiguous\nfact {lead['python_fact']}\nfact {tag}".encode()
    return routed(lead)


def routed(r):
    return f"route {r['id']}\nfact {r['python_fact']}\nrecord {r['prism_record']}\nfacet {r['facet']}".encode()


# ---------------------------------------------------------------- the LexLean model


def codes(s: str):
    out = "(nil Nat)"
    for b in reversed(s.encode()):
        out = f"(cons {b} {out})"
    return out


def hexlit(b: bytes):
    return "0x" + b.hex()


def utf8_valid():
    """Well-formed UTF-8 (Unicode 15, table 3-7) as a state machine over the bytes."""
    lead = [("(b <? 128)", 0, 128, 191), ("((194 <=? b) && (b <=? 223))", 1, 128, 191), ("(b =? 224)", 2, 160, 191),
            ("(((225 <=? b) && (b <=? 236)) || ((238 <=? b) && (b <=? 239)))", 2, 128, 191), ("(b =? 237)", 2, 128, 159),
            ("(b =? 240)", 3, 144, 191), ("((241 <=? b) && (b <=? 243))", 3, 128, 191), ("(b =? 244)", 3, 128, 143)]
    chain = "false"
    for cond, need, lo, hi in reversed(lead):
        chain = f"(if {cond} then (utf8From rest {need} {lo} {hi}) else {chain})"
    return chain


def model_text(routes):
    n = len(routes)
    rows = []
    for i, r in enumerate(routes):
        rows.append("(record Route {index := %d, fact := %s, answer := %s, factLine := %s})"
                    % (i, codes(r["python_fact"]), hexlit(routed(r)), hexlit(f"fact {r['python_fact']}".encode())))
    table = "(nil Route)"
    for row in reversed(rows):
        table = f"(cons {row} {table})"
    lookup = "(ctor Option.none [Route])"
    for i in reversed(range(n)):
        lookup = f"(if (PyStr::eq tag {codes(routes[i]['python_fact'])}) then (ctor Option.some [Route] (nth {i})) else {lookup})"
    lim = limit(routes)
    return r"""\begin{lexlean}{Routes}
\useglossary{lexlean.std.bool@1.2.0}
\useglossary{lexlean.std.nat@1.2.0}
\useglossary{prism.arch@1.0.0}
\importmodule{Foundation.Bytes}
\importmodule{PyStr}
\title{Text application model}
\begin{semanticmodule}
structure{
  name: Route,
  type_parameters: [],
  parameters: [],
  fields: [
    {name: index, type: Nat},
    {name: fact, type: (List Nat)},
    {name: answer, type: Bytes},
    {name: factLine, type: Bytes}
  ]
}

structure{
  name: Tag,
  type_parameters: [],
  parameters: [],
  fields: [{name: start, type: Nat}, {name: count, type: Nat}, {name: codes, type: (List Nat)}]
}

inductive{
  name: Verdict,
  type_parameters: [],
  parameters: [],
  constructors: [
    {name: Routed, fields: [Route]},
    {name: Empty, fields: []},
    {name: TooLarge, fields: []},
    {name: InvalidUtf8, fields: []},
    {name: BlankFact, fields: []},
    {name: UnknownFact, fields: [Tag]},
    {name: Ambiguous, fields: [Route, Route]}
  ]
}

definition{
  name: routes,
  parameters: [],
  result: (List Route),
  body: TABLE
}

definition{
  name: nthFrom,
  parameters: [table : (List Route), k : Nat],
  result: Route,
  body: (match table
    | List.nil => (record Route {index := 0, fact := (nil Nat), answer := 0x, factLine := 0x})
    | List.cons head rest => (match k | Nat.zero => head | Nat.succ j => (nthFrom rest j))),
  recursive_argument: table
}

definition{
  name: nth,
  parameters: [k : Nat],
  result: Route,
  body: (nthFrom (routes) k)
}

definition{
  name: routeOf,
  parameters: [tag : (List Nat)],
  result: (Option Route),
  body: LOOKUP
}

definition{name: requestLimit, parameters: [], result: Nat, body: LIMIT}

definition{
  name: codesFrom,
  parameters: [value : Bytes, offset : Nat, remaining : Nat],
  result: (List Nat),
  body: (match remaining
    | Nat.zero => (nil Nat)
    | Nat.succ rest => (match (Foundation.Bytes::byteAt value offset)
      | Option.none => (nil Nat)
      | Option.some byte => (cons (prim to_nat byte : Nat) (codesFrom value (offset + 1) rest)))),
  recursive_argument: remaining
}

definition{
  name: utf8From,
  parameters: [bs : (List Nat), need : Nat, lo : Nat, hi : Nat],
  result: Bool,
  body: (match bs
    | List.nil => (need =? 0)
    | List.cons b rest => (match need
      | Nat.zero => UTF8
      | Nat.succ more => (((lo <=? b) && (b <=? hi)) && (utf8From rest more 128 191)))),
  recursive_argument: bs
}

definition{
  name: splitFrom,
  parameters: [bs : (List Nat), pos : Nat, start : Nat, current : (List Nat)],
  result: (List Tag),
  body: (match bs
    | List.nil => (cons (record Tag {start := start, count := (prim subtract pos start : Nat), codes := (PyStr::rev current)}) (nil Tag))
    | List.cons b rest => (if (b =? 10) then (cons (record Tag {start := start, count := (prim subtract pos start : Nat), codes := (PyStr::rev current)}) (splitFrom rest (pos + 1) (pos + 1) (nil Nat))) else (splitFrom rest (pos + 1) start (cons b current)))),
  recursive_argument: bs
}

definition{
  name: agree,
  parameters: [lead : Route, rest : (List Tag)],
  result: Verdict,
  body: (match rest
    | List.nil => (ctor Verdict.Routed lead)
    | List.cons tag more => (match (project tag codes)
      | List.nil => (ctor Verdict.BlankFact)
      | List.cons c cs => (match (routeOf (project tag codes))
        | Option.none => (ctor Verdict.UnknownFact tag)
        | Option.some route => (if ((project route index) =? (project lead index)) then (agree lead more) else (ctor Verdict.Ambiguous lead route))))),
  recursive_argument: rest
}

definition{
  name: classify,
  parameters: [tags : (List Tag)],
  result: Verdict,
  body: (match tags
    | List.nil => (ctor Verdict.Empty)
    | List.cons tag rest => (match (project tag codes)
      | List.nil => (ctor Verdict.BlankFact)
      | List.cons c cs => (match (routeOf (project tag codes))
        | Option.none => (ctor Verdict.UnknownFact tag)
        | Option.some route => (agree route rest))))
}

definition{
  name: verdictOf,
  parameters: [request : Bytes],
  result: Verdict,
  body: (if ((Foundation.Bytes::byteLength request) =? 0) then (ctor Verdict.Empty) else (if ((requestLimit) <? (Foundation.Bytes::byteLength request)) then (ctor Verdict.TooLarge) else (if (utf8From (codesFrom request 0 (Foundation.Bytes::byteLength request)) 0 128 191) then (classify (splitFrom (codesFrom request 0 (Foundation.Bytes::byteLength request)) 0 0 (nil Nat))) else (ctor Verdict.InvalidUtf8))))
}

definition{
  name: render,
  parameters: [request : Bytes, verdict : Verdict],
  result: Bytes,
  body: (match verdict
    | Verdict.Routed route => (project route answer)
    | Verdict.Empty => EMPTY
    | Verdict.TooLarge => TOOLARGE
    | Verdict.InvalidUtf8 => INVALID
    | Verdict.BlankFact => BLANK
    | Verdict.UnknownFact tag => (match (Foundation.Bytes::sliceBytes request (project tag start) (project tag count))
      | Option.none => UNKNOWN
      | Option.some echoed => (Foundation.Bytes::appendBytes UNKNOWN echoed))
    | Verdict.Ambiguous lead other => (Foundation.Bytes::appendBytes (Foundation.Bytes::appendBytes AMBIGUOUS (project lead factLine)) (Foundation.Bytes::appendBytes 0x0a (project other factLine))))
}

definition{
  name: dispatch,
  parameters: [request : Bytes],
  result: Bytes,
  body: (render request (verdictOf request))
}

definition{
  name: homeFrom,
  parameters: [table : (List Route)],
  result: Bool,
  body: (match table
    | List.nil => true
    | List.cons head rest => ((match (routeOf (project head fact)) | Option.none => false | Option.some found => ((project found index) =? (project head index))) && (homeFrom rest))),
  recursive_argument: table
}

definition{
  name: refusedAgainst,
  parameters: [lead : Route, table : (List Route)],
  result: Bool,
  body: (match table
    | List.nil => true
    | List.cons other rest => ((if ((project other index) =? (project lead index)) then true else (match (classify (cons (record Tag {start := 0, count := 0, codes := (project lead fact)}) (cons (record Tag {start := 0, count := 0, codes := (project other fact)}) (nil Tag))))
      | Verdict.Ambiguous a b => (((project a index) =? (project lead index)) && ((project b index) =? (project other index)))
      | Verdict.Routed r => false
      | Verdict.Empty => false
      | Verdict.TooLarge => false
      | Verdict.InvalidUtf8 => false
      | Verdict.BlankFact => false
      | Verdict.UnknownFact t => false)) && (refusedAgainst lead rest))),
  recursive_argument: table
}

definition{
  name: pairsFrom,
  parameters: [table : (List Route)],
  result: Bool,
  body: (match table
    | List.nil => true
    | List.cons head rest => ((refusedAgainst head (routes)) && (pairsFrom rest))),
  recursive_argument: table
}

definition{
  name: indexedFrom,
  parameters: [table : (List Route), k : Nat],
  result: Bool,
  body: (match table
    | List.nil => (k =? COUNT)
    | List.cons head rest => (((project head index) =? k) && (indexedFrom rest (k + 1)))),
  recursive_argument: table
}

theorem{
  name: every_fact_routes_home,
  parameters: [],
  statement: ((homeFrom (routes)) = true),
  proof: decide{},
  axioms: []
}

theorem{
  name: route_indexes_are_positions,
  parameters: [],
  statement: ((indexedFrom (routes) 0) = true),
  proof: decide{},
  axioms: []
}

theorem{
  name: every_pair_of_routes_is_refused_as_ambiguous,
  parameters: [],
  statement: ((pairsFrom (routes)) = true),
  proof: decide{},
  axioms: []
}
VECTORS\end{semanticmodule}
\end{lexlean}
""".replace("TABLE", table).replace("LOOKUP", lookup).replace("LIMIT", str(lim)).replace("UTF8", utf8_valid()) \
        .replace("EMPTY", hexlit(b"error empty")).replace("TOOLARGE", hexlit(b"error too-large")) \
        .replace("INVALID", hexlit(b"error invalid-utf8")).replace("BLANK", hexlit(b"error blank-fact")) \
        .replace("UNKNOWN", hexlit(b"refused unknown-fact\nfact ")).replace("AMBIGUOUS", hexlit(b"refused ambiguous\n")) \
        .replace("COUNT", str(n))


def vector_theorems(routes, requests):
    out, names = [], []
    for i, req in enumerate(requests, 1):
        name = f"answers_vector_{i}"
        names.append(f"Routes.{name}")
        out.append("theorem{\n  name: %s,\n  parameters: [],\n  statement: ((dispatch %s) = %s),\n  proof: decide{},\n  axioms: []\n}\n"
                   % (name, hexlit(req), hexlit(answer(routes, req))))
    return "\n" + "\n".join(out), names


def acceptance_vectors(routes, requests):
    """The App's acceptanceVectors: every route's own fact, then every register vector."""
    reqs = [r["python_fact"].encode() for r in routes] + list(requests)
    out = "(nil Foundation.View.Text.V1.Model::AcceptanceVector)"
    for q in reversed(reqs):
        out = ("(cons (record Foundation.View.Text.V1.Model::AcceptanceVector {request := %s, response := %s}) %s)"
               % (hexlit(q), hexlit(answer(routes, q)), out))
    facts = sorted((r["python_fact"] for r in routes), key=len)
    longest = max([len(routed(r)) for r in routes] + [len(b"refused unknown-fact\nfact ") + limit(routes),
                   len(f"refused ambiguous\nfact {facts[-1]}\nfact {facts[-2]}".encode()), len(b"error invalid-utf8")])
    return out, longest
