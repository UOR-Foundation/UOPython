"""Lift Python functions into LexLean: route, admit or refuse.

Every function of a Python tree is routed to exactly one row:
  lifted    translated into a LexLean definition over the PyInt and PyStr models, with vectors CPython answered
  residue   inside the language, but a construct, type or form the lift does not read yet
  foreign   uses a library that has no LexLean model (numpy, pandas, ...)
  effect    touches the outside world (files, network, clocks, logging, randomness, threads, environment)
A refusal is never a default: each row names its cause, and the ranked causes are the work queue.

The lift reads functions and methods whose parameters and result are int, bool or str (annotated, or
inferred from use), a class's int, bool and str fields as a record (a method that changes them is a
transition returning the next record), and bodies of assignments, augmented assignments, if/elif/else
and return over:
  int   + - * // % (divisor a non-zero literal), unary -, comparisons, abs, min and max of two, int()
  bool  and, or, not, ==, !=, conditional expressions, the truth of an int or a str
  str   literals, +, ==, !=, <, <=, >, >=, in, len, str(), startswith, endswith, strip(), f-strings
        of int and str parts
and calls of other lifted functions of the same module or class.

A class's record holds its annotated fields (a dataclass's) and the fields __init__ sets from an
annotation, a typed parameter or a plain literal; a field of any other kind is left out, and a method
that reads it is refused. A @property is a getter over the record, read as self.name.

A float is PyFloat's exact binary64 value: arithmetic, comparison, float, int, round, abs, min and max round as CPython
does, and a float answer is checked bit for bit. //, %, ** and the str of a float are refused.

An instance of one of the tree's own classes is opaque: Optional[C], Dict[str, C] and List[C] are held,
counted, keyed, indexed and iterated, and an instance is returned or tested against None. Anything that
compares one or takes its truth is refused; the vectors sample an instance as a dict of its class's fields.

What the lift cannot type is a PyValue: untyped parameters, unmodelled annotations, fields __init__ sets from anything.
x.name on a PyValue reads the field of that name. A PyValue beside a plain type is read as that type, and the vectors
refuse the function where CPython answered another. A field read no answered input reaches is refused.

The lift has no model of raising: a try is its body and its else, an input on which CPython ran an except clause is no
vector, and a try with finally is refused.

Log lines are outputs: a function whose only effect is logger.<level>(message) and print lifts as its value and, beside it,
its log, the lines CPython's run recorded, in order.

A loop is lifted only when it is bounded. A for over a list, a dict, a str, items(), keys(), values(),
enumerate() or range() becomes a definition that recurses structurally over the iterated value and
carries the names the body changes in a record; break, continue and return inside it are flags of
that record. A list or dict comprehension is the same recursion. A while is lifted only when its
measure is derived: its test compares an int counter with a bound the body leaves alone, and the body
steps the counter toward the bound by a positive literal exactly once, at its top level, with no
continue. Any other while is refused.
"""
from __future__ import annotations

import ast
import collections
import copy
import random
import re

FOREIGN = {"np": "numpy", "numpy": "numpy", "pd": "pandas", "pandas": "pandas", "scipy": "scipy", "sklearn": "scikit-learn",
           "statsmodels": "statsmodels", "sm": "statsmodels", "torch": "torch", "nx": "networkx", "networkx": "networkx",
           "lifelines": "lifelines", "pyarrow": "pyarrow", "umap": "umap", "mlx": "mlx", "requests": "requests", "redis": "redis",
           "qdrant_client": "qdrant-client", "psycopg2": "psycopg2", "pymongo": "pymongo", "fastapi": "fastapi", "pydantic": "pydantic"}
EFFECTS = {"open": "Fs", "print": "Stdout", "input": "Stdin", "os": "Os", "sys": "Process", "time": "Clock", "datetime": "Clock",
           "random": "Random", "uuid": "Random", "secrets": "Random", "threading": "Thread", "subprocess": "Process",
           "multiprocessing": "Process", "socket": "Net", "logging": "Log", "logger": "Log", "log": "Log", "shutil": "Fs",
           "pathlib": "Fs", "Path": "Fs", "sqlite3": "Db", "psutil": "Host", "httpx": "Net", "urllib": "Net", "asyncio": "Async",
           "smtplib": "Net", "tempfile": "Fs", "glob": "Fs", "pickle": "Fs", "json": "Codec"}

INT, BOOL, STR, VAL, FLT = "Int", "Bool", "Str", "Val", "Float"
# An instance of one of the project's own classes, or None (OBJ), and a str-keyed dict or a list of them. They are PyValues the
# lift never looks inside: it holds, counts, keys, indexes and iterates them and tests an instance against None, nothing else.
OBJ, DOBJ, LOBJ = "Obj", "DictObj", "ListObj"
OPAQUE = {OBJ, DOBJ, LOBJ}
PV = {VAL} | OPAQUE
LEX_TYPE = {INT: "PyInt::Value", FLT: "PyFloat::Value", BOOL: "Bool", STR: "(List Nat)", VAL: "PyValue::Value", OBJ: "PyValue::Value", DOBJ: "PyValue::Value",
            LOBJ: "PyValue::Value"}
NONE = "(PyValue::none)"
NARROW = {INT: "PyValue::asInt", STR: "PyValue::asStr", FLT: "PyValue::asFloat", BOOL: "PyValue::truthy"}
KNOWN = set()   # the names of the classes of the tree being lifted, written by collect
CLASS_FIELDS = {}   # each class name's record fields, the first class of that name, written by collect: what its samples hold
IS_OPAQUE = "an instance is opaque: it is held, counted, keyed and tested against None, never compared, inspected or taken for a truth"
PLAIN = "a parameter or field with no type the lift models is held as a PyValue and sampled from plain values only"
ATTR = ("x.name on a value the lift holds as a PyValue reads the field of that name: the vectors sample objects as dicts whose keys "
        "are their fields, and a missing field answers None where Python raises AttributeError")
TRY = ("a try is lifted as its body and its else: where the body raises, Python runs the except clause, and the lift answers "
       "as if nothing raised; inputs on which CPython ran an except clause are not vectors")
NUMBER = ("a PyValue ordered against a number, or added to a str or an int, is read as that type; on another type Python raises, "
          "where this answers")
SAMPLED_PLAIN = "instances of the project's classes are opaque to the lift, and the vectors sample them as plain values"


class Refuse(Exception):
    def __init__(self, reason, detail):
        super().__init__(detail)
        self.reason, self.detail = reason, detail


LOGGERS = {"logger", "log", "logging"}
LEVELS = {"debug", "info", "warning", "warn", "error", "critical", "exception"}
LOG = ("each log and print statement is an output (io-log): the function's log definition answers, in order, [level, message] for "
       "each log call and [\"print\", values...] for each print, as CPython called them; formatting and where the lines go are the host's")


def log_call(st):
    """True when statement st is a log line the lift takes as an output: logger.info(message) or print(values)."""
    if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call)) or st.value.keywords:
        return False
    c = st.value
    if isinstance(c.func, ast.Name) and c.func.id == "print":
        return not any(isinstance(a, ast.Starred) for a in c.args)
    return (isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name) and c.func.value.id in LOGGERS
            and c.func.attr in LEVELS and len(c.args) == 1 and not isinstance(c.args[0], ast.Starred))


def log_split(node):
    """A function whose only effect is log lines, as two functions: its value with the lines removed, and its log, which
    gathers each line into a list and returns it. None when the function has another effect, names a logger otherwise,
    or changes its instance's fields."""
    lines = [st for st in ast.walk(node) if isinstance(st, ast.stmt) and log_call(st)]
    if not lines:
        return None
    inside = {id(n) for st in lines for n in ast.walk(st.value.func)}
    if any(isinstance(n, ast.Name) and n.id in LOGGERS | {"print"} and id(n) not in inside for n in ast.walk(node)):
        return None
    receiver = node.args.args[0].arg if node.args.args else None
    if any(isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and n.value.id == receiver
           for n in ast.walk(node)):
        return None

    class Quiet(ast.NodeTransformer):
        def visit_Expr(self, st):
            return ast.copy_location(ast.Pass(), st) if log_call(st) else st

    class Gather(ast.NodeTransformer):
        def visit_Expr(self, st):
            if not log_call(st):
                return st
            c = st.value
            head = "print" if isinstance(c.func, ast.Name) else c.func.attr
            line = ast.List(elts=[ast.Constant(head)] + list(c.args), ctx=ast.Load())
            call = ast.Call(func=ast.Attribute(value=ast.Name(id="uplog__", ctx=ast.Load()), attr="append", ctx=ast.Load()), args=[line], keywords=[])
            return ast.copy_location(ast.Expr(value=call), st)

        def visit_Return(self, st):
            return ast.copy_location(ast.Return(value=ast.Name(id="uplog__", ctx=ast.Load())), st)
    quiet = Quiet().visit(copy.deepcopy(node))
    gather = Gather().visit(copy.deepcopy(node))
    gather.name, gather.returns = node.name + "__log", None
    start = ast.Assign(targets=[ast.Name(id="uplog__", ctx=ast.Store())], value=ast.List(elts=[], ctx=ast.Load()))
    gather.body = [ast.copy_location(start, node.body[0])] + gather.body
    if not ends(gather.body):
        gather.body.append(ast.copy_location(ast.Return(value=ast.Name(id="uplog__", ctx=ast.Load())), node.body[-1]))
    return ast.fix_missing_locations(quiet), ast.fix_missing_locations(gather)


def names_in(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            yield n.id
        elif isinstance(n, ast.Attribute):
            b = n
            while isinstance(b, ast.Attribute):
                b = b.value
            if isinstance(b, ast.Name):
                yield b.id


def ann_type(a):
    """The lift's type for an annotation: one it models, or else a PyValue (plain_annotation tells which)."""
    try:
        return strict_type(a)
    except Refuse:
        return VAL


def plain_annotation(a):
    """Whether an annotation names a type the lift does not model, so that its values are held as PyValues."""
    try:
        strict_type(a)
        return False
    except Refuse:
        return True


def strict_type(a):
    if a is None:
        return None
    s = ast.unparse(a)
    if s in ("int", "bool", "str", "float"):
        return {"int": INT, "bool": BOOL, "str": STR, "float": FLT}[s]
    q = s.replace("'", "").replace('"', "").replace("typing.", "")
    for pattern, t in ((r"(\w+)", OBJ), (r"Optional\[(\w+)\]", OBJ), (r"(?:Dict|dict)\[str, *(\w+)\]", DOBJ), (r"(?:List|list)\[(\w+)\]", LOBJ)):
        m = re.fullmatch(pattern, q)
        if m and m.group(1) in KNOWN:
            return t
    if re.match(r"^(typing\.)?(Dict|dict|List|list|Any|Optional)\b", s):
        names = set(re.findall(r"[A-Za-z_][A-Za-z_0-9]*", s)) - {"typing"}
        outside = sorted(names - {"Dict", "dict", "List", "list", "Any", "Optional", "None", "str", "int", "bool", "float"})
        if outside:
            raise Refuse("type", f"type outside the lift: {s}, whose {outside[0]} values PyValue does not hold")
        return VAL
    raise Refuse("type", f"type outside the lift: {s}")


def field_lex(name):
    """A field's LexLean name, one to one with its Python name: _x and x must not meet, so the underscores a name starts
    or ends with are counted into it."""
    core = name.strip("_")
    lead, trail = len(name) - len(name.lstrip("_")), len(name) - len(name.rstrip("_"))
    return f"f{lead if lead else ''}_" + re.sub(r"[^A-Za-z0-9_]", "_", core) + (f"_t{trail}" if trail else "")


def ident(module, qual, used):
    base = re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9]", "_", f"py_{module}_{qual}").strip("_"))
    name, i = base, 2
    while name in used:
        name, i = f"{base}_{i}", i + 1
    used.add(name)
    return name


class Fn:
    def __init__(self, module, node, qual, cls=None):
        self.module, self.node, self.qual, self.cls = module, node, qual, cls
        self.key = f"{cls}.{node.name}" if cls else node.name
        self.params = [a.arg for a in node.args.args]
        self.ptypes, self.rtype, self.lex, self.body = {}, None, None, None
        self.callees, self.vectors = set(), []
        self.receiver = self.decorator = self.state = None
        self.mutates = False
        self.divergence = set()
        self.helpers, self.loops, self.hints = [], 0, {}
        self.sampled, self.attr_lines = set(), set()
        self.handlers = []


# ---------------------------------------------------------------- types


def infer(fn, sigs, classes):
    """Assign Int, Bool or Str to every parameter and the result, from annotations, then from use."""
    node, a = fn.node, fn.node.args
    if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs:
        raise Refuse("signature", "signature outside the lift: *args, **kwargs or keyword-only parameters")
    decos = [ast.unparse(d) for d in node.decorator_list]
    if fn.cls and decos in (["staticmethod"], ["classmethod"], ["property"]):
        fn.decorator = decos[0]
    elif decos:
        raise Refuse("signature", "signature outside the lift: decorated function " + decos[0][:60])
    fn.params = [x.arg for x in a.args]
    if fn.cls and fn.decorator != "staticmethod":
        if not fn.params:
            raise Refuse("signature", "signature outside the lift: method without a receiver")
        fn.receiver, fn.params = fn.params[0], fn.params[1:]
    elif not fn.cls and fn.params and fn.params[0] in ("self", "cls"):
        raise Refuse("signature", f"signature outside the lift: function taking {fn.params[0]}")
    info = classes.get((fn.module, fn.cls))
    if fn.receiver and fn.decorator in (None, "property") and info and info["fields"]:
        fn.state = info
        fn.mutates = any(isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == fn.receiver
                         for n in ast.walk(node) if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign))
                         for t in (n.targets if isinstance(n, ast.Assign) else [n.target])) or node.name in info.get("mutators", ())
    args = a.args[1:] if fn.receiver else a.args
    defaults = dict(zip(fn.params[len(fn.params) - len(a.defaults):], a.defaults))
    types = {}
    for arg in args:
        t = ann_type(arg.annotation)
        if arg.annotation is not None and re.match(r"^(typing\.)?(List|list)\b", ast.unparse(arg.annotation)):
            fn.hints[arg.arg] = "list"
        if t is None and arg.arg in defaults and isinstance(defaults[arg.arg], (ast.Dict, ast.List)):
            t = VAL
        if t is None and arg.arg in defaults and isinstance(defaults[arg.arg], ast.Constant) and defaults[arg.arg].value is None:
            t = VAL
        if t is None and arg.arg in defaults and isinstance(defaults[arg.arg], ast.Constant):
            v = defaults[arg.arg].value
            t = BOOL if isinstance(v, bool) else INT if isinstance(v, int) else STR if isinstance(v, str) else None
            if t is None:
                raise Refuse("type", f"type outside the lift: default {type(v).__name__} of {arg.arg}")
        types[arg.arg] = t

    def unknown(x):
        return isinstance(x, ast.Name) and x.id in types and types[x.id] is None

    def lit_type(x):
        if isinstance(x, ast.Constant) and not isinstance(x.value, bool):
            return INT if isinstance(x.value, int) else STR if isinstance(x.value, str) else None
        return STR if isinstance(x, ast.JoinedStr) else None

    for n in ast.walk(node):
        if isinstance(n, (ast.For, ast.comprehension)):
            it = n.iter
            if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range":
                for x in it.args:
                    if unknown(x):
                        types[x.id] = INT
            elif isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "enumerate" and it.args and unknown(it.args[0]):
                types[it.args[0].id], fn.hints[it.args[0].id] = VAL, "list"
            elif unknown(it):
                types[it.id], fn.hints[it.id] = VAL, "list"
    for n in ast.walk(node):
        if isinstance(n, ast.Subscript) and unknown(n.value):
            types[n.value.id] = VAL
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "keys", "items", "values", "append") and unknown(n.func.value):
            types[n.func.value.id] = VAL
        elif isinstance(n, ast.Compare) and any(isinstance(o, (ast.Is, ast.IsNot)) for o in n.ops):
            for x in [n.left, *n.comparators]:
                if unknown(x):
                    types[x.id] = VAL
    for n in ast.walk(node):
        if isinstance(n, ast.Compare):
            sides = [n.left, *n.comparators]
            known = next((lit_type(s) for s in sides if lit_type(s)), None)
            if any(isinstance(o, (ast.In, ast.NotIn)) for o in n.ops):
                known = STR
            for s in sides:
                if unknown(s):
                    types[s.id] = known or INT
        elif isinstance(n, ast.BinOp):
            known = lit_type(n.left) or lit_type(n.right)
            for s in (n.left, n.right):
                if unknown(s):
                    types[s.id] = known or INT
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and unknown(n.operand):
            types[n.operand.id] = INT
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("startswith", "endswith", "strip") and unknown(n.func.value):
            types[n.func.value.id] = STR
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id == "len" and n.args and unknown(n.args[0]):
                types[n.args[0].id] = STR
            elif n.func.id in sigs:
                pnames, ptypes = sigs[n.func.id]
                for arg, p in zip(n.args, pnames):
                    if unknown(arg) and ptypes.get(p):
                        types[arg.id] = ptypes[p]
    for n in ast.walk(node):
        if isinstance(n, ast.BoolOp):
            for v in n.values:
                if unknown(v):
                    types[v.id] = BOOL
        elif isinstance(n, (ast.If, ast.IfExp)) and unknown(n.test):
            types[n.test.id] = BOOL
    for x in args:
        m = x.annotation is not None and re.fullmatch(r"(?:Optional\[)?['\"]?(\w+)['\"]?\]?", ast.unparse(x.annotation))
        if m and types.get(x.arg) == OBJ and m.group(1) in KNOWN:
            fn.hints[x.arg] = ("obj", m.group(1))
    for p in fn.params:
        if types.get(p) is None:
            types[p] = VAL
            fn.sampled.add(PLAIN)
    if any(plain_annotation(x.annotation) for x in args if x.annotation is not None):
        fn.sampled.add(PLAIN)
    fn.ptypes = types
    if fn.mutates and node.returns is not None and ast.unparse(node.returns) == "None":
        fn.rtype = None
    else:
        fn.rtype = ann_type(node.returns)


# ---------------------------------------------------------------- values as LexLean text


def lit_int(v):
    return f"(PyInt::lit {v})" if v >= 0 else f"(PyInt::litNeg {-v})"


def lit_str(s):
    """A str literal as code points; a long one as a balanced concatenation, so it nests about 256 + log2(n) deep."""
    if len(s) > 256:
        mid = len(s) // 2
        return f"(PyStr::concat {lit_str(s[:mid])} {lit_str(s[mid:])})"
    out = "(nil Nat)"
    for c in reversed(s):
        out = f"(cons {ord(c)} {out})"
    return out


def lit_float(x):
    """A float as PyFloat holds it: a sign, a mantissa and a power of two over the unit 2^-1074, exactly the double CPython has."""
    import math
    if x != x:
        return "(PyFloat::nan)"
    if x in (math.inf, -math.inf):
        return f"(PyFloat::inf {'true' if x < 0 else 'false'})"
    n, d = abs(x).as_integer_ratio()
    e = 1074 - (d.bit_length() - 1)
    while n and n % 2 == 0:
        n, e = n // 2, e + 1
    return f"(PyFloat::finite {'true' if math.copysign(1.0, x) < 0 else 'false'} {n} {e if n else 0})"


def value_text(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return lit_float(v)
    if isinstance(v, int):
        return lit_int(v)
    return lit_str(v)


def pv_text(v):
    """A Python value as a PyValue term; refuses a value the model does not hold."""
    if v is None:
        return NONE
    if isinstance(v, bool):
        return f"(PyValue::ofBool {'true' if v else 'false'})"
    if isinstance(v, int):
        return f"(PyValue::ofInt {lit_int(v)})"
    if isinstance(v, str):
        return f"(PyValue::ofStr {lit_str(v)})"
    if isinstance(v, float):
        return f"(PyValue::ofFloat {lit_float(v)})"
    if isinstance(v, list):
        out = "(ctor PyValue::Value.Nil)"
        for e in reversed(v):
            out = f"(ctor PyValue::Value.Cons {pv_text(e)} {out})"
        return out
    if isinstance(v, dict) and all(isinstance(k, str) for k in v):
        out = "(ctor PyValue::Value.DictEnd)"
        for k, e in reversed(list(v.items())):
            out = f"(ctor PyValue::Value.Entry {lit_str(k)} {pv_text(e)} {out})"
        return out
    raise Refuse("type", f"type outside the lift: a {type(v).__name__} value")


def holds(v):
    try:
        pv_text(v)
        return True
    except Refuse:
        return False


def typed_text(v, t):
    return pv_text(v) if t in PV else value_text(v)


def box(text, t):
    """The PyValue of a typed term, to be used as a plain value: an opaque one is refused."""
    if t in OPAQUE:
        raise Refuse("form", "form outside the lift: " + IS_OPAQUE)
    return {INT: f"(PyValue::ofInt {text})", STR: f"(PyValue::ofStr {text})", BOOL: f"(PyValue::ofBool {text})",
            FLT: f"(PyValue::ofFloat {text})"}.get(t, text)


def state_text(info, st):
    return "(record %s {%s})" % (info["lex"], ", ".join(f"{field_lex(f)} := {st[f][0]}" for f in info["fields"]))


def state_value_text(info, values):
    return "(record %s {%s})" % (info["lex"], ", ".join(f"{field_lex(f)} := {typed_text(values[f], info['fields'][f])}" for f in info["fields"]))


def equal_text(a, b, t):
    if t == INT:
        return f"(PyInt::eq {a} {b})"
    if t == STR:
        return f"(PyStr::eq {a} {b})"
    if t == FLT:
        return f"(PyFloat::eq {a} {b})"
    if t in PV:
        return f"(PyValue::eq {a} {b})"
    return f"(({a} && {b}) || ((not {a}) && (not {b})))"


# ---------------------------------------------------------------- the lift


class Lifter:
    def __init__(self, fn, lifted):
        self.fn, self.lifted = fn, lifted
        self.ctx = FnCtx(self)

    def read(self, value):
        if value[1] in OPAQUE:
            self.fn.divergence.add(SAMPLED_PLAIN)
        return value

    def expr(self, e, env):
        """Translate e under env (name -> (LexLean text, type)). Returns (text, type)."""
        if isinstance(e, ast.Constant):
            v = e.value
            if isinstance(v, bool):
                return ("true" if v else "false"), BOOL
            if isinstance(v, int):
                return lit_int(v), INT
            if isinstance(v, str):
                return lit_str(v), STR
            if v is None:
                return NONE, VAL
            if isinstance(v, float):
                return lit_float(v), FLT
            raise Refuse("type", f"type outside the lift: {type(v).__name__} literal")
        if isinstance(e, ast.Attribute) and isinstance(e.value, ast.Name) and e.value.id == self.fn.receiver:
            if "__state__" in env and e.attr in env["__state__"]:
                if e.attr in self.fn.state.get("plain", ()):
                    self.fn.divergence.add(PLAIN)
                return self.read(env["__state__"][e.attr])
            getter = self.lifted.get(f"{self.fn.cls}.{e.attr}")
            if getter and getter.decorator == "property":
                if getattr(getter, "logs", False):
                    raise Refuse("call", "call outside the lift: a call of a function that logs, whose lines the caller's log would not carry")
                self.fn.callees.add(getter.key)
                return self.call_text(getter.key, [], env), getter.rtype
            if self.fn.state:
                raise Refuse("state", f"state outside the lift: reads {e.value.id}.{e.attr}, a field outside the class's record")
            raise Refuse("state", f"state outside the lift: reads {e.value.id}.{e.attr}, instance state with no record model")
        if isinstance(e, ast.Attribute):
            base, tb = self.expr(e.value, env)
            if tb not in (VAL, OBJ):
                raise Refuse("form", "form outside the lift: Attribute")
            self.fn.divergence.add(ATTR)
            self.fn.attr_lines.add(e.lineno)
            return f"(PyValue::getOr {base} {lit_str(e.attr)} {NONE})", VAL
        if isinstance(e, ast.Name):
            if e.id == self.fn.receiver:
                raise Refuse("state", f"state outside the lift: uses {e.id} as a value")
            if e.id in env:
                return self.read(env[e.id])
            if e.id in self.lifted and not self.lifted[e.id].params and not self.lifted[e.id].state:
                return self.call_text(e.id, [], env), self.lifted[e.id].rtype
            raise Refuse("name", f"name outside the lift: {e.id}")
        if isinstance(e, ast.JoinedStr):
            parts = []
            for v in e.values:
                if isinstance(v, ast.Constant):
                    parts.append(lit_str(v.value))
                    continue
                if v.conversion != -1 or v.format_spec is not None:
                    raise Refuse("form", "form outside the lift: an f-string conversion or format spec")
                text, t = self.expr(v.value, env)
                if t == INT:
                    parts.append(f"(PyStr::ofInt {text})")
                elif t == STR:
                    parts.append(text)
                elif t == FLT:
                    raise Refuse("float", "float outside the lift: the str of a float")
                else:
                    raise Refuse("type", "type outside the lift: a bool in an f-string")
            out = parts[-1] if parts else lit_str("")
            for p in reversed(parts[:-1]):
                out = f"(PyStr::concat {p} {out})"
            return out, STR
        if isinstance(e, ast.BinOp):
            a, ta = self.expr(e.left, env)
            b, tb = self.expr(e.right, env)
            op = type(e.op).__name__
            if VAL in (ta, tb) and {ta, tb} - {VAL} <= {STR, INT} and {ta, tb} != {VAL} and op in ("Add", "Sub", "Mult"):
                # A PyValue beside a str or an int is read as one: CPython answers only when it is one (or a bool, as an int),
                # and a float there gives a float, which the vectors refuse against the int this infers.
                want = STR if STR in (ta, tb) else INT
                self.fn.divergence.add(NUMBER)
                a, ta = (f"({NARROW[want]} {a})", want) if ta == VAL else (a, ta)
                b, tb = (f"({NARROW[want]} {b})", want) if tb == VAL else (b, tb)
            if ta == STR and tb == STR and op == "Add":
                return f"(PyStr::concat {a} {b})", STR
            if STR in (ta, tb):
                raise Refuse("form", f"form outside the lift: str operator {op}")
            if {ta, tb} <= {INT, FLT} and (FLT in (ta, tb) or op == "Div"):
                if op not in ("Add", "Sub", "Mult", "Div"):
                    raise Refuse("float", f"float outside the lift: operator {op} on a float")
                if op == "Div":
                    self.fn.divergence.add("x / 0 answers nan where Python raises ZeroDivisionError")
                    if ta == INT and tb == INT:
                        return f"(PyFloat::divInt {a} {b})", FLT
                a, b = to_float(a, ta), to_float(b, tb)
                return f"(PyFloat::{ {'Add': 'add', 'Sub': 'sub', 'Mult': 'mul', 'Div': 'div'}[op]} {a} {b})", FLT
            if ta != INT or tb != INT:
                raise Refuse("type", "type outside the lift: arithmetic on bool")
            if op in ("FloorDiv", "Mod"):
                d = e.right
                if isinstance(d, ast.UnaryOp) and isinstance(d.op, ast.USub):
                    d = d.operand
                if not (isinstance(d, ast.Constant) and isinstance(d.value, int) and not isinstance(d.value, bool) and d.value != 0):
                    raise Refuse("form", f"form outside the lift: {'//' if op == 'FloorDiv' else '%'} by a value that may be zero raises ZeroDivisionError")
            fname = {"Add": "add", "Sub": "sub", "Mult": "mul", "FloorDiv": "floorDiv", "Mod": "mod"}.get(op)
            if fname is None:
                raise Refuse("form", f"form outside the lift: operator {op}")
            return f"(PyInt::{fname} {a} {b})", INT
        if isinstance(e, ast.UnaryOp):
            a, ta = self.expr(e.operand, env)
            if isinstance(e.op, ast.Not):
                return f"(not {self.truth(a, ta)})", BOOL
            if ta == FLT and isinstance(e.op, (ast.USub, ast.UAdd)):
                return (f"(PyFloat::negate {a})" if isinstance(e.op, ast.USub) else a), FLT
            if ta != INT:
                raise Refuse("type", f"type outside the lift: arithmetic on {ta.lower()}")
            if isinstance(e.op, ast.USub):
                return f"(PyInt::negate {a})", INT
            if isinstance(e.op, ast.UAdd):
                return a, INT
            raise Refuse("form", "form outside the lift: operator ~")
        if isinstance(e, ast.BoolOp):
            parts = [self.expr(v, env) for v in e.values]
            if any(t != BOOL for _, t in parts):
                raise Refuse("form", "form outside the lift: and/or over non-bools returns an operand, not a bool")
            op = " && " if isinstance(e.op, ast.And) else " || "
            text = parts[-1][0]
            for p, _ in reversed(parts[:-1]):
                text = f"({p}{op}{text})"
            return text, BOOL
        if isinstance(e, ast.Compare):
            terms = [self.expr(x, env) for x in [e.left, *e.comparators]]
            pieces = [self.compare(a, ta, op, b, tb) for (a, ta), op, (b, tb) in zip(terms, e.ops, terms[1:])]
            text = pieces[-1]
            for p in reversed(pieces[:-1]):
                text = f"({p} && {text})"
            return text, BOOL
        if isinstance(e, ast.IfExp):
            c, tc = self.expr(e.test, env)
            a, ta = self.expr(e.body, env)
            b, tb = self.expr(e.orelse, env)
            a, b, ta = merge(a, ta, b, tb)
            return f"(if {self.truth(c, tc)} then {a} else {b})", ta
        if isinstance(e, ast.Call):
            return self.call(e, env)
        if isinstance(e, ast.Dict):
            out = "(ctor PyValue::Value.DictEnd)"
            for k, v in zip(e.keys, e.values):
                if k is None:
                    raise Refuse("form", "form outside the lift: ** in a dict literal")
                kt, tk = self.expr(k, env)
                if tk != STR:
                    raise Refuse("type", "type outside the lift: a dict key other than str")
                out = f"(PyValue::put {out} {kt} {box(*self.expr(v, env))})"
            return out, VAL
        if isinstance(e, ast.List):
            out = "(ctor PyValue::Value.Nil)"
            for v in reversed(e.elts):
                if isinstance(v, ast.Starred):
                    raise Refuse("form", "form outside the lift: * in a list literal")
                out = f"(ctor PyValue::Value.Cons {box(*self.expr(v, env))} {out})"
            return out, VAL
        if isinstance(e, ast.Subscript):
            if isinstance(e.slice, ast.Slice):
                raise Refuse("form", "form outside the lift: a slice")
            base, tb = self.expr(e.value, env)
            key, tk = self.expr(e.slice, env)
            if tb not in (VAL, DOBJ, LOBJ):
                raise Refuse("form", f"form outside the lift: subscript of {tb.lower()}")
            self.fn.divergence.add("d[k] and l[i] answer None where Python raises KeyError or IndexError")
            if tb == DOBJ and tk == STR:
                return f"(PyValue::get {base} {key})", OBJ
            if tb == LOBJ and tk == INT:
                return f"(PyValue::index {base} {key})", OBJ
            if tb != VAL:
                raise Refuse("type", "type outside the lift: a dict of instances read by other than a str, or a list of them by other than an int")
            if tk == STR:
                return f"(PyValue::get {base} {key})", VAL
            if tk == INT:
                return f"(PyValue::index {base} {key})", VAL
            if tk == VAL:
                return f"(PyValue::subscript {base} {key})", VAL
            raise Refuse("type", "type outside the lift: a subscript key other than str or int")
        if isinstance(e, (ast.ListComp, ast.DictComp)):
            return self.comprehension(e, env)
        kind = type(e).__name__
        label = {"List": "type outside the lift: list", "Dict": "type outside the lift: dict", "Tuple": "type outside the lift: tuple",
                 "Set": "type outside the lift: set"}.get(kind)
        raise Refuse("type" if label else "form", label or f"form outside the lift: {kind}")

    def comprehension(self, e, env):
        """A comprehension as the loop it abbreviates, over a result only it can reach."""
        if len(e.generators) != 1 or e.generators[0].is_async:
            raise Refuse("form", "form outside the lift: a comprehension of more than one for")
        g, out = e.generators[0], "comp.out"
        box_ = ast.Name(id=out, ctx=ast.Load())
        if isinstance(e, ast.ListComp):
            stmt = ast.Expr(value=ast.Call(func=ast.Attribute(value=box_, attr="append", ctx=ast.Load()), args=[e.elt], keywords=[]))
            empty = "(ctor PyValue::Value.Nil)"
        else:
            stmt = ast.Assign(targets=[ast.Subscript(value=box_, slice=e.key, ctx=ast.Store())], value=e.value)
            empty = "(ctor PyValue::Value.DictEnd)"
        for test in reversed(g.ifs):
            stmt = ast.If(test=test, body=[stmt], orelse=[])
        loop = ast.For(target=g.target, iter=g.iter, body=[stmt], orelse=[])
        inner = {**env, out: (empty, VAL), "__fresh__": env.get("__fresh__", frozenset()) | {out}}
        return self.loop(loop, inner, lambda after: after[out])

    def call(self, e, env):
        if any(k.arg is None for k in e.keywords):
            raise Refuse("form", "form outside the lift: ** in a call")
        fobj = e.func
        if isinstance(fobj, ast.Attribute) and isinstance(fobj.value, ast.Name) and self.fn.cls and fobj.value.id in (self.fn.receiver, self.fn.cls):
            key = f"{self.fn.cls}.{fobj.attr}"
            if key not in self.lifted:
                if key == self.fn.key:
                    raise Refuse("call", "call outside the lift: a call of the function itself, whose measure is not derived")
                raise Refuse("call", f"call outside the lift: {ast.unparse(fobj)}")
            if self.lifted[key].decorator == "property":
                raise Refuse("call", "call outside the lift: a call of what a property returns")
            fobj = ast.Name(id=key, ctx=ast.Load())
        if isinstance(fobj, ast.Attribute):
            recv, tr = self.expr(fobj.value, env)
            if tr == DOBJ and fobj.attr == "get" and (len(e.args) == 1 or (len(e.args) == 2 and isinstance(e.args[1], ast.Constant)
                                                                           and e.args[1].value is None)):
                key, tk = self.expr(e.args[0], env)
                if tk != STR:
                    raise Refuse("type", "type outside the lift: a .get key other than str")
                return f"(PyValue::getOr {recv} {key} {NONE})", OBJ
            if tr == VAL and fobj.attr == "get" and len(e.args) in (1, 2):
                key, tk = self.expr(e.args[0], env)
                if tk != STR:
                    raise Refuse("type", "type outside the lift: a .get key other than str")
                fallback = box(*self.expr(e.args[1], env)) if len(e.args) == 2 else NONE
                return f"(PyValue::getOr {recv} {key} {fallback})", VAL
            if tr != STR:
                raise Refuse("call", f"call outside the lift: {ast.unparse(fobj)[:60]}")
            args = [self.expr(x, env) for x in e.args]
            if fobj.attr in ("startswith", "endswith") and len(args) == 1 and args[0][1] == STR:
                return f"(PyStr::{'startsWith' if fobj.attr == 'startswith' else 'endsWith'} {recv} {args[0][0]})", BOOL
            if fobj.attr == "strip" and not args:
                return f"(PyStr::strip {recv})", STR
            if fobj.attr in ("lower", "upper", "casefold", "title", "capitalize"):
                raise Refuse("call", f"call outside the lift: str.{fobj.attr} needs a Unicode case model")
            raise Refuse("call", f"call outside the lift: str.{fobj.attr}")
        if not isinstance(fobj, ast.Name):
            raise Refuse("call", f"call outside the lift: {ast.unparse(fobj)[:60]}")
        f = fobj.id
        if f in self.lifted and (e.keywords or len(e.args) < len(self.lifted[f].params)):
            e = ast.Call(func=e.func, args=self.spread(e, self.lifted[f]), keywords=[])
        if e.keywords:
            raise Refuse("form", "form outside the lift: keyword arguments")
        args = [self.expr(x, env) for x in e.args]
        if f == "abs" and len(args) == 1 and args[0][1] == INT:
            x = args[0][0]
            return f"(if (PyInt::lt {x} (PyInt::lit 0)) then (PyInt::negate {x}) else {x})", INT
        if f == "abs" and len(args) == 1 and args[0][1] == FLT:
            return f"(PyFloat::abs {args[0][0]})", FLT
        if f in ("min", "max") and len(args) == 2 and all(t == FLT for _, t in args):
            a, b = args[0][0], args[1][0]
            return (f"(if (PyFloat::lt {b} {a}) then {b} else {a})" if f == "min" else f"(if (PyFloat::lt {a} {b}) then {b} else {a})"), FLT
        if f == "float" and len(args) == 1 and args[0][1] in (INT, FLT):
            return to_float(*args[0]), FLT
        if f in ("int", "round") and len(args) == 1 and args[0][1] == FLT:
            self.fn.divergence.add("int and round of an infinity or a nan answer an int where Python raises OverflowError or ValueError")
            return f"(PyFloat::{'trunc' if f == 'int' else 'roundInt'} {args[0][0]})", INT
        if f == "round" and len(args) == 1 and args[0][1] == INT:
            return args[0]
        if f == "round" and len(args) == 2 and args[0][1] == FLT:
            places = e.args[1]
            if not (isinstance(places, ast.Constant) and type(places.value) is int and 0 <= places.value <= 22):
                raise Refuse("float", "float outside the lift: round to a number of places that is not a literal from 0 to 22")
            return f"(PyFloat::roundTo {args[0][0]} {10 ** places.value})", FLT
        if f in ("min", "max") and len(args) == 2 and all(t == INT for _, t in args):
            a, b = args[0][0], args[1][0]
            return (f"(if (PyInt::lt {b} {a}) then {b} else {a})" if f == "min" else f"(if (PyInt::lt {a} {b}) then {b} else {a})"), INT
        if f == "int" and len(args) == 1 and args[0][1] == INT:
            return args[0]
        if f == "bool" and len(args) == 1:
            return self.truth(*args[0]), BOOL
        if f == "len" and len(args) == 1 and args[0][1] == STR:
            return f"(PyStr::len {args[0][0]})", INT
        if f == "len" and len(args) == 1 and args[0][1] in (VAL, DOBJ, LOBJ):
            return f"(PyValue::len {args[0][0]})", INT
        if f == "str" and len(args) == 1 and args[0][1] in (INT, STR):
            return (f"(PyStr::ofInt {args[0][0]})" if args[0][1] == INT else args[0][0]), STR
        if f in self.lifted:
            g = self.lifted[f]
            if getattr(g, "logs", False):
                raise Refuse("call", "call outside the lift: a call of a function that logs, whose lines the caller's log would not carry")
            if len(args) != len(g.params):
                raise Refuse("call", f"call outside the lift: {f} with defaults left out")
            texts = []
            for (a, t), p in zip(args, g.params):
                if t != g.ptypes[p] and g.ptypes[p] != VAL:
                    raise Refuse("type", f"type outside the lift: {f} takes {g.ptypes[p]} for {p}")
                texts.append(box(a, t) if g.ptypes[p] == VAL and t != VAL else a)
            self.fn.callees.add(f)
            return self.call_text(f, texts, env), g.rtype
        if f == self.fn.key:
            raise Refuse("call", "call outside the lift: a call of the function itself, whose measure is not derived")
        raise Refuse("call", f"call outside the lift: {f}")

    def spread(self, e, g):
        """A call's arguments in g's parameter order: keywords put in their places, and each one left out given g's
        default, which must be a literal: Python makes a default once, and the lift has no state between calls."""
        a = g.node.args
        names = [x.arg for x in a.args][1:] if g.receiver else [x.arg for x in a.args]
        names = names[len(names) - len(g.params):]
        defaults = dict(zip([x.arg for x in a.args][len(a.args) - len(a.defaults):], a.defaults))
        given = {k.arg: k.value for k in e.keywords}
        if any(k not in names[len(e.args):] for k in given):
            raise Refuse("call", f"call outside the lift: a keyword {g.key} does not take where it is given")
        out = list(e.args)
        for p in names[len(e.args):]:
            if p in given:
                out.append(given[p])
            elif p in defaults and isinstance(defaults[p], ast.Constant):
                out.append(defaults[p])
            else:
                raise Refuse("call", f"call outside the lift: {g.key} with a default that is not a literal left out")
        return out

    def call_text(self, f, args, env):
        g = self.lifted[f]
        if g.mutates:
            raise Refuse("call", "call outside the lift: a call of a state transition inside an expression")
        if g.state:
            if "__state__" not in env:
                raise Refuse("call", "call outside the lift: a method over state called without it")
            args = [state_text(g.state, env["__state__"])] + list(args)
        return f"({g.lex} {' '.join(args)})" if args else f"({g.lex})"

    @staticmethod
    def truth(text, t):
        if t == BOOL:
            return text
        if t == STR:
            return f"(PyStr::truthy {text})"
        if t in (VAL, DOBJ, LOBJ):
            return f"(PyValue::truthy {text})"
        if t == FLT:
            return f"(PyFloat::truthy {text})"
        if t != INT:
            raise Refuse("form", "form outside the lift: " + IS_OPAQUE)
        return f"(not (PyInt::eq {text} (PyInt::lit 0)))"

    @staticmethod
    def number(text, t):
        return {INT: f"(PyFloat::exact {text})", FLT: text, VAL: f"(PyValue::num {text})"}[t]

    def compare(self, a, ta, op, b, tb):
        o = type(op).__name__
        if o in ("Is", "IsNot"):
            if b != NONE:
                raise Refuse("form", f"form outside the lift: {o} other than against None")
            c = f"(PyValue::isNone {a if ta in OPAQUE else box(a, ta)})"
            return c if o == "Is" else f"(not {c})"
        if o in ("In", "NotIn") and tb == DOBJ and ta == STR:
            c = f"(PyValue::hasKey {b} {a})"
            return c if o == "In" else f"(not {c})"
        if ta in OPAQUE or tb in OPAQUE:
            raise Refuse("form", "form outside the lift: " + IS_OPAQUE)
        if o in ("In", "NotIn") and tb == VAL:
            c = f"(PyValue::contains {b} {box(a, ta)})"
            return c if o == "In" else f"(not {c})"
        if o in ("Eq", "NotEq") and VAL in (ta, tb):
            c = f"(PyValue::eq {box(a, ta)} {box(b, tb)})"
            return c if o == "Eq" else f"(not {c})"
        if o in ("Lt", "Gt", "LtE", "GtE") and VAL in (ta, tb) and {ta, tb} - {VAL} <= {INT, FLT} and {ta, tb} != {VAL}:
            # A PyValue ordered against a number is read as a number, exactly; Python raises on a non-number, where this answers False.
            self.fn.divergence.add(NUMBER)
            a, b = Lifter.number(a, ta), Lifter.number(b, tb)
            return {"Lt": f"(PyFloat::lt {a} {b})", "Gt": f"(PyFloat::lt {b} {a})", "LtE": f"(PyFloat::le {a} {b})", "GtE": f"(PyFloat::le {b} {a})"}[o]
        if VAL in (ta, tb):
            raise Refuse("form", "form outside the lift: ordering of a dynamic value")
        if {ta, tb} <= {INT, FLT} and FLT in (ta, tb) and o in ("Eq", "NotEq", "Lt", "Gt", "LtE", "GtE"):
            # An int beside a float is compared exactly, as Python does, so it is held unrounded.
            a = a if ta == FLT else f"(PyFloat::exact {a})"
            b = b if tb == FLT else f"(PyFloat::exact {b})"
            return {"Eq": f"(PyFloat::eq {a} {b})", "NotEq": f"(not (PyFloat::eq {a} {b}))", "Lt": f"(PyFloat::lt {a} {b})", "Gt": f"(PyFloat::lt {b} {a})",
                    "LtE": f"(PyFloat::le {a} {b})", "GtE": f"(PyFloat::le {b} {a})"}[o]
        if ta != tb:
            raise Refuse("type", f"type outside the lift: comparison of {ta.lower()} with {tb.lower()}")
        if o in ("In", "NotIn"):
            if ta != STR:
                raise Refuse("form", "form outside the lift: in over a non-str")
            c = f"(PyStr::contains {b} {a})"
            return c if o == "In" else f"(not {c})"
        if o in ("Is", "IsNot"):
            raise Refuse("form", f"form outside the lift: {o}")
        if o in ("Eq", "NotEq"):
            eq = equal_text(a, b, ta)
            return eq if o == "Eq" else f"(not {eq})"
        if ta == BOOL:
            raise Refuse("form", "form outside the lift: ordering of bools")
        lt = "PyInt::lt" if ta == INT else "PyStr::lt"
        return {"Lt": f"({lt} {a} {b})", "Gt": f"({lt} {b} {a})", "LtE": f"(not ({lt} {b} {a}))", "GtE": f"(not ({lt} {a} {b}))"}[o]

    def block(self, stmts, env):
        """The value of running stmts under env: each path must end in a return, or, in a transition, at its end."""
        stmts = [s for s in stmts if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))
                 and not isinstance(s, ast.Pass)]
        if not stmts:
            return self.ctx.fall(env)
        s, rest = stmts[0], stmts[1:]
        if isinstance(s, ast.Return):
            if self.fn.mutates:
                if s.value is not None and not (isinstance(s.value, ast.Constant) and s.value.value is None):
                    raise Refuse("form", "form outside the lift: changes state and returns a value")
                return self.ctx.ret(None, env)
            return self.ctx.ret((NONE, VAL) if s.value is None else self.expr(s.value, env), env)
        if isinstance(s, ast.Break):
            return self.ctx.brk(env)
        if isinstance(s, ast.Continue):
            return self.ctx.fall(env)
        if isinstance(s, (ast.For, ast.While)):
            return self.loop(s, env, lambda after: self.block(rest, after))
        if isinstance(s, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            target = s.targets[0] if isinstance(s, ast.Assign) else s.target
            if isinstance(s, ast.Assign) and len(s.targets) != 1:
                raise Refuse("form", "form outside the lift: assignment to more than one target")
            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == self.fn.receiver:
                st = env.get("__state__")
                if st is None or target.attr not in st:
                    raise Refuse("state", f"state outside the lift: writes {target.value.id}.{target.attr}, a field outside the class's record")
                value = (ast.BinOp(left=ast.Attribute(value=target.value, attr=target.attr, ctx=ast.Load()), op=s.op, right=s.value)
                         if isinstance(s, ast.AugAssign) else s.value)
                text, t = self.expr(value, env)
                t = settle(value, t, st[target.attr][1])
                if st[target.attr][1] == VAL and t in (INT, STR, BOOL, FLT):
                    text, t = box(text, t), VAL
                if t != st[target.attr][1]:
                    raise Refuse("type", f"type outside the lift: {target.attr} holds {st[target.attr][1]}, assigned {t}")
                return self.block(rest, {**env, "__state__": {**st, target.attr: (text, t)}})
            fresh = env.get("__fresh__", frozenset())
            if isinstance(target, ast.Subscript) and isinstance(s, ast.Assign):
                d = target.value
                if not (isinstance(d, ast.Name) and d.id in fresh):
                    raise Refuse("state", "state outside the lift: changes a dict or list this function did not make")
                key, tk = self.expr(target.slice, env)
                if tk != STR:
                    raise Refuse("type", "type outside the lift: a stored key other than str")
                vt = box(*self.expr(s.value, env))
                fresh = fresh - aliases(s.value, fresh)
                return self.block(rest, {**env, "__fresh__": fresh, d.id: (f"(PyValue::put {env[d.id][0]} {key} {vt})", VAL)})
            if not isinstance(target, ast.Name):
                raise Refuse("form", "form outside the lift: assignment to other than one name")
            if isinstance(s, ast.AugAssign):
                value = ast.BinOp(left=ast.Name(id=target.id, ctx=ast.Load()), op=s.op, right=s.value)
            else:
                if s.value is None:
                    raise Refuse("form", "form outside the lift: declaration without value")
                value = s.value
            text, t = self.expr(value, env)
            if isinstance(s, ast.AnnAssign):
                t = settle(value, t, ann_type(s.annotation))
            if isinstance(s, ast.AnnAssign) and ann_type(s.annotation) == VAL and t != VAL:
                text, t = box(text, t), VAL
            if isinstance(s, ast.AnnAssign) and ann_type(s.annotation) != t:
                raise Refuse("type", f"type outside the lift: {target.id} annotated {ann_type(s.annotation)}, assigned {t}")
            fresh = (fresh - aliases(value, fresh)) - {target.id}
            if isinstance(value, (ast.Dict, ast.List)):
                fresh = fresh | {target.id}
            return self.block(rest, {**env, "__fresh__": fresh, target.id: (text, t)})
        if (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute)
                and s.value.func.attr == "append" and isinstance(s.value.func.value, ast.Name) and len(s.value.args) == 1
                and not s.value.keywords):
            fresh = env.get("__fresh__", frozenset())
            name = s.value.func.value.id
            if name not in fresh:
                raise Refuse("state", "state outside the lift: changes a dict or list this function did not make")
            vt = box(*self.expr(s.value.args[0], env))
            fresh = fresh - aliases(s.value.args[0], fresh)
            return self.block(rest, {**env, "__fresh__": fresh, name: (f"(PyValue::append {env[name][0]} {vt})", VAL)})
        if isinstance(s, ast.If):
            c, tc = self.expr(s.test, env)
            a, ta = self.block(s.body if ends(s.body) else s.body + rest, env)
            b, tb = self.block(s.orelse if ends(s.orelse) else s.orelse + rest, env)
            a, b, ta = merge(a, ta, b, tb)
            return f"(if {self.truth(c, tc)} then {a} else {b})", ta
        name = transition_call(s, self.fn.receiver) if self.fn.receiver else None
        g = self.lifted.get(f"{self.fn.cls}.{name}") if name else None
        if g is not None and g.mutates:
            # A transition called as a statement: the state after it is bound once, and the rest reads its fields.
            if not self.fn.mutates or "__state__" not in env:
                raise Refuse("call", "call outside the lift: a state transition called from a function that is not one")
            if not isinstance(self.ctx, FnCtx):
                raise Refuse("call", "call outside the lift: a state transition called inside a loop")
            e = s.value
            if any(k.arg is None for k in e.keywords):
                raise Refuse("form", "form outside the lift: ** in a call")
            nodes = self.spread(e, g) if (e.keywords or len(e.args) < len(g.params)) else e.args
            if len(nodes) != len(g.params):
                raise Refuse("call", f"call outside the lift: {g.key} with defaults left out")
            texts = []
            for x, p in zip(nodes, g.params):
                a, t = self.expr(x, env)
                if t != g.ptypes[p] and g.ptypes[p] != VAL:
                    raise Refuse("type", f"type outside the lift: {g.key} takes {g.ptypes[p]} for {p}")
                texts.append(box(a, t) if g.ptypes[p] == VAL and t != VAL else a)
            self.fn.callees.add(g.key)
            self.fn.attr_lines.add(s.lineno)   # a call no answered input reaches was checked by nothing: refused, as a field read is
            self.steps = getattr(self, "steps", 0) + 1
            st = f"st_{self.steps}"
            after = {f: (f"(project {st} {field_lex(f)})", t) for f, (_, t) in env["__state__"].items()}
            text, t = self.block(rest, {**env, "__state__": after})
            call = f"({g.lex} {state_text(g.state, env['__state__'])}{''.join(' ' + x for x in texts)})"
            return f"(let {st} : {g.state['lex']} := {call}; {text})", t
        if isinstance(s, ast.Try):
            # The lift has no model of raising: a try is its body, then its else. An input on which CPython ran an except
            # clause is no vector, as an input CPython raised on is none, and the register says so.
            if s.finalbody:
                raise Refuse("form", "form outside the lift: try with finally")
            self.fn.handlers += [(h.lineno, h.body[0].lineno) for h in s.handlers]
            self.fn.divergence.add(TRY)
            return self.block(s.body if ends(s.body) else s.body + s.orelse + rest, env)
        kind = type(s).__name__
        if kind == "AsyncFor":
            raise Refuse("form", f"form outside the lift: {kind.lower()} loop")
        if kind in ("Try", "Raise", "With", "AsyncWith"):
            raise Refuse("form", f"form outside the lift: {kind.lower()}")
        raise Refuse("form", f"form outside the lift: {kind} statement")

    # ------------------------------------------------------------ loops

    def iterable(self, e, env):
        """The list a for walks, and the element as the body reads it."""
        if isinstance(e, ast.Tuple):
            e = ast.List(elts=e.elts, ctx=ast.Load())
        text, t = self.expr(e, env)
        if t == STR:
            return f"(PyValue::chars {text})", lambda h: (f"(PyValue::asStr {h})", STR)
        if t == DOBJ:
            return f"(PyValue::keys {text})", lambda h: (f"(PyValue::asStr {h})", STR)
        if t == LOBJ:
            return f"(PyValue::iter {text})", lambda h: (h, OBJ)
        if t == VAL:
            self.fn.divergence.add("a for over a value that is not a list, a dict or a str runs no iteration where Python raises TypeError")
            return f"(PyValue::iter {text})", lambda h: (h, VAL)
        raise Refuse("type", f"type outside the lift: a loop over {t.lower()}")

    def source(self, s, env):
        """(the list a for walks, its target names bound to the element loop_h)."""
        it, tgt, h = s.iter, s.target, "loop_h"

        def names(n):
            if n == 1 and isinstance(tgt, ast.Name):
                return [tgt.id]
            if n == 2 and isinstance(tgt, ast.Tuple) and len(tgt.elts) == 2 and all(isinstance(x, ast.Name) for x in tgt.elts):
                return [x.id for x in tgt.elts]
            raise Refuse("form", "form outside the lift: a loop target other than the names its source yields")
        if isinstance(it, ast.Call) and not it.keywords and isinstance(it.func, ast.Name) and it.func.id == "range":
            if len(it.args) not in (1, 2):
                raise Refuse("form", "form outside the lift: range with a step")
            args = [self.expr(a, env) for a in it.args]
            if any(t != INT for _, t in args):
                raise Refuse("type", "type outside the lift: range of a value that is not an int")
            start = args[0][0] if len(args) == 2 else lit_int(0)
            return f"(PyValue::range {start} {args[-1][0]})", {names(1)[0]: (f"(PyValue::asInt {h})", INT)}
        if isinstance(it, ast.Call) and not it.keywords and isinstance(it.func, ast.Name) and it.func.id == "enumerate" and len(it.args) == 1:
            src, elem = self.iterable(it.args[0], env)
            i, x = names(2)
            return f"(PyValue::enumerate {src})", {i: (f"(PyValue::asInt (PyValue::at {h} 0))", INT), x: elem(f"(PyValue::at {h} 1)")}
        if (isinstance(it, ast.Call) and not it.keywords and not it.args and isinstance(it.func, ast.Attribute)
                and it.func.attr in ("items", "keys", "values")):
            base, tb = self.expr(it.func.value, env)
            if tb not in (VAL, DOBJ):
                raise Refuse("call", f"call outside the lift: {ast.unparse(it.func)[:60]}")
            held = OBJ if tb == DOBJ else VAL
            if tb == VAL:
                self.fn.divergence.add("items(), keys() and values() of a value that is not a dict are empty where Python raises AttributeError")
            if it.func.attr == "items":
                k, v = names(2)
                return f"(PyValue::items {base})", {k: (f"(PyValue::asStr (PyValue::at {h} 0))", STR), v: (f"(PyValue::at {h} 1)", held)}
            if it.func.attr == "keys":
                return f"(PyValue::keys {base})", {names(1)[0]: (f"(PyValue::asStr {h})", STR)}
            return f"(PyValue::values {base})", {names(1)[0]: (h, held)}
        src, elem = self.iterable(it, env)
        return src, {names(1)[0]: elem(h)}

    def measure(self, s, env, changed):
        """The fuel of a while: how far its counter stands from its bound. Refused unless the body provably closes that gap."""
        refuse = Refuse("form", "form outside the lift: a while loop whose measure is not derived")
        if any(isinstance(n, ast.Continue) for st in s.body for n in ast.walk(st)):
            raise refuse
        tests = s.test.values if isinstance(s.test, ast.BoolOp) and isinstance(s.test.op, ast.And) else [s.test]
        for t in tests:
            if not (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE))):
                continue
            strict = isinstance(t.ops[0], (ast.Lt, ast.Gt))
            below = isinstance(t.ops[0], (ast.Lt, ast.LtE))
            for counter, bound, up in ((t.left, t.comparators[0], below), (t.comparators[0], t.left, not below)):
                if not (isinstance(counter, ast.Name) and env.get(counter.id, (None, None))[1] == INT):
                    continue
                if any(not isinstance(n, (ast.Name, ast.Constant, ast.BinOp, ast.operator, ast.expr_context, ast.UnaryOp, ast.unaryop)) for n in ast.walk(bound)):
                    continue
                if {n.id for n in ast.walk(bound) if isinstance(n, ast.Name)} & changed:
                    continue
                writes = [n for st in s.body for n in ast.walk(st) if counter.id in stored(n)]
                if len(writes) != 1 or not any(writes[0] is st for st in s.body):
                    continue
                w = writes[0]
                if not (isinstance(w, ast.AugAssign) and isinstance(w.op, ast.Add if up else ast.Sub) and isinstance(w.value, ast.Constant)
                        and type(w.value.value) is int and w.value.value > 0):
                    continue
                b, tb = self.expr(bound, env)
                if tb != INT:
                    continue
                c = env[counter.id][0]
                lo, hi = (c, b) if up else (b, c)
                gap = f"(project (PyInt::sub {hi} {lo}) magnitude)"
                if strict:
                    return f"(if (PyInt::lt {lo} {hi}) then {gap} else 0)"
                return f"(if (PyInt::lt {hi} {lo}) then 0 else ({gap} + 1))"
        raise refuse

    def loop(self, s, env, after):
        """A for or while as a recursive definition over the names its body changes; after(env) is what follows it."""
        fn = self.fn
        if s.orelse:
            raise Refuse("form", "form outside the lift: a loop with an else clause")
        body_names, targets, mutated, state_w = set(), set(), set(), set()
        for st in s.body:
            for n in ast.walk(st):
                body_names |= stored(n)
                mutated |= changed_in_place(n)
                if isinstance(n, (ast.For, ast.comprehension)):
                    targets |= {x.id for x in ast.walk(n.target) if isinstance(x, ast.Name)}
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else []):
                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == fn.receiver:
                        state_w.add(t.attr)
        is_for = isinstance(s, ast.For)
        if is_for:
            targets |= {x.id for x in ast.walk(s.target) if isinstance(x, ast.Name)}
            if {n.id for n in ast.walk(s.iter) if isinstance(n, ast.Name)} & mutated:
                raise Refuse("state", "state outside the lift: a loop that changes what it iterates")
            src, bound = self.source(s, env)
        else:
            src, bound = self.measure(s, env, body_names | mutated), {}
        plain = {k for k in env if not k.startswith("__")}
        carried = sorted(((body_names | mutated) & plain) - targets)
        read = {n.id for st in s.body + ([] if is_for else [ast.Expr(value=s.test)]) for n in ast.walk(st) if isinstance(n, ast.Name)}
        frees = sorted((read & plain) - set(carried) - targets)
        state = env.get("__state__")
        state_w = sorted(f for f in state_w if state and f in state)
        state_r = [f for f in (state or {}) if f not in state_w]
        fn.loops += 1
        k = fn.loops
        name, rec, r = f"loop_{fn.lex}_{k}", f"Loop_{fn.lex}_{k}", f"loop_r{k}"
        types = {n: env[n][1] for n in carried}
        fresh0 = env.get("__fresh__", frozenset())
        shape = {"brk": False, "done": False, "ret": None, "fresh": fresh0 & (set(carried) | set(frees))}
        for _ in range(8):
            henv = {n: (f"v_{lex_name(n)}", env[n][1]) for n in frees}
            henv.update({n: (f"(project loop_acc c_{lex_name(n)})", types[n]) for n in carried})
            if state:
                henv["__state__"] = {f: ((f"(project loop_acc s_{lex_name(f)})" if f in state_w else f"sf_{lex_name(f)}"), t) for f, (_, t) in state.items()}
            henv["__fresh__"] = shape["fresh"]
            henv.update(bound)
            ctx = LoopCtx(self, rec, carried, types, state_w, shape)
            saved, self.ctx = self.ctx, ctx
            try:
                test = None if is_for else self.truth(*self.expr(s.test, henv))
                body, _ = self.block(s.body, henv)
            finally:
                self.ctx = saved
            ret = None if not ctx.ret_types else ctx.ret_types.pop() if len(ctx.ret_types) == 1 else OBJ if ctx.ret_types & OPAQUE else VAL
            seen = {"brk": ctx.used_brk, "done": ctx.used_ret, "ret": ret, "fresh": shape["fresh"] & ctx.fresh}
            if seen == shape:
                break
            shape = seen
        else:
            raise Refuse("form", "form outside the lift: a loop whose carried names do not settle")
        env2 = {n: v for n, v in env.items() if n not in targets}
        env2["__fresh__"] = fresh0 - ((fresh0 & (set(carried) | set(frees))) - shape["fresh"]) - targets
        fields = ([(f"c_{lex_name(n)}", types[n]) for n in carried] + [(f"s_{lex_name(f)}", state[f][1]) for f in state_w]
                  + ([("brk", BOOL)] if shape["brk"] else []) + ([("done", BOOL)] if shape["done"] else [])
                  + ([("ret", shape["ret"])] if shape["ret"] else []))
        if not fields:
            return after(env2)
        flags = [f"(project loop_acc {f})" for f in ("brk", "done") if shape[f]]
        stop = flags[0] if len(flags) == 1 else f"({flags[0]} || {flags[1]})" if flags else None
        params = [f"v_{lex_name(n)}" for n in frees] + [f"sf_{lex_name(f)}" for f in state_r]
        ptypes = [env[n][1] for n in frees] + [state[f][1] for f in state_r]
        if is_for:
            step = f"({' '.join([name, 'loop_t', body] + params)})"
            if stop:
                step = f"(if {stop} then loop_acc else {step})"
            arms = ["None", "Bool loop_b", "Int loop_i", "Float loop_g", "Str loop_s", "Nil", "Cons loop_h loop_t", "DictEnd", "Entry loop_k loop_x loop_r"]
            text = "(match loop_it\n" + "\n".join(f"    | PyValue::Value.{a} => {step if a.startswith('Cons') else 'loop_acc'}" for a in arms) + ")"
            first, arg = "loop_it : PyValue::Value", "loop_it"
        else:
            step = f"(if {test} then ({' '.join([name, 'loop_rest', body] + params)}) else loop_acc)"
            if stop:
                step = f"(if {stop} then loop_acc else {step})"
            text = f"(match loop_fuel\n    | Nat.zero => loop_acc\n    | Nat.succ loop_rest => {step})"
            first, arg = "loop_fuel : Nat", "loop_fuel"
        sig = ", ".join([first, f"loop_acc : {rec}"] + [f"{p} : {LEX_TYPE[t]}" for p, t in zip(params, ptypes)])
        fn.helpers.append((name, rec,
                           "structure{\n  name: %s,\n  type_parameters: [],\n  parameters: [],\n  fields: [%s]\n}\n" % (
                               rec, ", ".join("{name: %s, type: %s}" % (f, LEX_TYPE[t]) for f, t in fields))
                           + "\ndefinition{\n  name: %s,\n  parameters: [%s],\n  result: %s,\n  body: %s,\n  recursive_argument: %s\n}\n" % (
                               name, sig, rec, text, arg)))
        zero = {INT: lit_int(0), STR: "(nil Nat)", BOOL: "false", FLT: lit_float(0.0), VAL: NONE, OBJ: NONE, DOBJ: NONE, LOBJ: NONE}
        init = ([f"c_{lex_name(n)} := {env[n][0]}" for n in carried] + [f"s_{lex_name(f)} := {state[f][0]}" for f in state_w]
                + (["brk := false"] if shape["brk"] else []) + (["done := false"] if shape["done"] else [])
                + ([f"ret := {zero[shape['ret']]}"] if shape["ret"] else []))
        call = " ".join([name, src, "(record %s {%s})" % (rec, ", ".join(init))] + [env[n][0] for n in frees] + [state[f][0] for f in state_r])
        for n in carried:
            env2[n] = (f"(project {r} c_{lex_name(n)})", types[n])
        if state_w:
            env2["__state__"] = {**state, **{f: (f"(project {r} s_{lex_name(f)})", state[f][1]) for f in state_w}}
        text, t = after(env2)
        if shape["done"]:
            a, ta = self.ctx.ret((f"(project {r} ret)", shape["ret"]) if shape["ret"] else None, env2)
            a, text, t = merge(a, ta, text, t)
            text = f"(if (project {r} done) then {a} else {text})"
        return f"(let {r} : {rec} := ({call}); {text})", t


class FnCtx:
    """Where a path of a function body ends: in its value, or, in a transition, in the next state."""

    def __init__(self, lifter):
        self.lifter = lifter

    def fall(self, env):
        fn = self.lifter.fn
        if fn.mutates:
            return state_text(fn.state, env["__state__"]), "State:" + fn.state["lex"]
        return NONE, VAL

    def ret(self, value, env):
        return self.fall(env) if value is None else value

    def brk(self, env):
        raise Refuse("form", "form outside the lift: break outside a loop")


class LoopCtx:
    """Where a path of a loop body ends: in the record the next iteration starts from."""

    def __init__(self, lifter, rec, carried, types, state_w, shape):
        self.lifter, self.rec, self.carried, self.types, self.state_w, self.shape = lifter, rec, carried, types, state_w, shape
        self.used_brk = self.used_ret = False
        self.ret_types, self.fresh = set(), shape["fresh"]

    def record(self, env, brk="false", done="false", ret="(project loop_acc ret)"):
        fields = []
        for n in self.carried:
            text, t = env[n]
            if t != self.types[n]:
                raise Refuse("type", f"type outside the lift: {n} changes type inside a loop")
            fields.append(f"c_{lex_name(n)} := {text}")
        fields += [f"s_{lex_name(f)} := {env['__state__'][f][0]}" for f in self.state_w]
        fields += ([f"brk := {brk}"] if self.shape["brk"] else []) + ([f"done := {done}"] if self.shape["done"] else [])
        fields += [f"ret := {ret}"] if self.shape["ret"] else []
        if not fields:
            return "loop_acc", "Loop"
        return "(record %s {%s})" % (self.rec, ", ".join(fields)), "Loop"

    def fall(self, env):
        self.fresh = self.fresh & env.get("__fresh__", frozenset())
        return self.record(env)

    def brk(self, env):
        self.used_brk = True
        self.fresh = self.fresh & env.get("__fresh__", frozenset())
        return self.record(env, brk="true")

    def ret(self, value, env):
        self.used_ret = True
        if value is None:
            return self.record(env, done="true")
        self.ret_types.add(value[1])
        want = self.shape["ret"]
        text = box(*value) if want == VAL and value[1] != VAL else value[0]
        if want is not None and want != VAL and value[1] != want:
            text = "(project loop_acc ret)"
        return self.record(env, done="true", ret=text)


def lex_name(name):
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def stored(n):
    """The names statement n binds."""
    if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
        return {t.id for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) if isinstance(t, ast.Name)}
    if isinstance(n, (ast.For, ast.comprehension)):
        return {x.id for x in ast.walk(n.target) if isinstance(x, ast.Name)}
    if isinstance(n, ast.NamedExpr):
        return {n.target.id}
    return set()


def changed_in_place(n):
    """The names whose dict or list n changes."""
    if isinstance(n, (ast.Assign, ast.AugAssign)):
        return {t.value.id for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name)}
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.attr in (
            "append", "extend", "insert", "pop", "remove", "clear", "update", "setdefault", "sort", "reverse", "add", "discard", "popitem"):
        return {n.func.value.id}
    return set()


def to_float(text, t):
    return text if t == FLT else f"(PyFloat::ofInt {text})"


def settle(value, t, want):
    """The type of a plain literal stored where an opaque value is declared: None as an instance, {} and [] as empty containers."""
    if want in OPAQUE and t == VAL and ((isinstance(value, ast.Constant) and value.value is None and want == OBJ)
                                        or (isinstance(value, ast.Dict) and not value.keys and want == DOBJ)
                                        or (isinstance(value, ast.List) and not value.elts and want == LOBJ)):
        return want
    return t


def merge(a, ta, b, tb):
    """Two paths as one type: alike, or both as PyValue; None beside an instance is an instance."""
    if ta == tb:
        return a, b, ta
    if (ta == OBJ and tb == VAL and b == NONE) or (tb == OBJ and ta == VAL and a == NONE):
        return a, b, OBJ
    if "Loop" in (ta, tb) or ta.startswith("State:") or tb.startswith("State:"):
        raise Refuse("type", "type outside the lift: paths return different types")
    return box(a, ta), box(b, tb), VAL


def aliases(expr, fresh):
    """The fresh names expr may hand on as the same object: every use but a read through them, len, or a comparison."""
    safe = set()
    for n in ast.walk(expr):
        if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name):
            safe.add(id(n.value))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" and isinstance(n.func.value, ast.Name):
            safe.add(id(n.func.value))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("len", "bool"):
            safe.update(id(a) for a in n.args if isinstance(a, ast.Name))
        elif isinstance(n, ast.Compare):
            safe.update(id(a) for a in [n.left, *n.comparators] if isinstance(a, ast.Name))
    return {n.id for n in ast.walk(expr) if isinstance(n, ast.Name) and n.id in fresh and id(n) not in safe}


def ends(stmts):
    """True when every path of stmts returns, so the statements after an if are not reached."""
    if not stmts:
        return False
    last = stmts[-1]
    if isinstance(last, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
        return True
    if isinstance(last, ast.If):
        return ends(last.body) and ends(last.orelse)
    if isinstance(last, ast.Try):
        return ends(last.body + last.orelse)
    return False


# ---------------------------------------------------------------- vectors from CPython

SMALL_INT, WIDE_INT = [-2, -1, 0, 1, 2, 3], [7, -7, 10, 100, -100, 1000]
FLOATS = [0.0, 1.0, -1.0, 0.5, 0.25, 0.75, 0.1, 0.2, 0.3, 0.9, 1.5, 2.5, -0.5, 3.14159, 100.0, 0.05, 1e-3, 12.345, 99.995, 1e6, 7.0, 0.333, -2.75, 0.8]
STRINGS = ["", "a", "ab", "b", " a ", "hello", "Hi there", "é", "data.csv", "\t", "10", "a.b"]


def samples(fn, n, seed):
    """Boundaries first: every value of a type equal (a few such rounds), then small values, then wide ones."""
    rnd = random.Random(seed)
    keys = sorted({n.value for n in ast.walk(fn.node) if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 40}
                  | {n.attr for n in ast.walk(fn.node) if isinstance(n, ast.Attribute) and not (isinstance(n.value, ast.Name) and n.value.id == fn.receiver)
                     and isinstance(n.ctx, ast.Load)}) or ["a"]
    full = {k: 1 for k in keys}
    pool = [None, {}, [], full, {k: "x" for k in keys}, {k: None for k in keys}, {k: 0 for k in keys}, {k: [1, "a"] for k in keys},
            {k: {"a": 1} for k in keys}, {keys[0]: True}, {k: "" for k in keys}, [1, 2], ["a", None], "ab", 3, -1, True, {"zz": 1}]
    # Nested values, so a loop over d[k] whose body reads each element's keys has two elements to read. They grow with the
    # square of the function's str constants, and the kernel pays for every entry, so a function with many gets none.
    # A str is tested against the function's own constants, so each one is sampled after the boundary values.
    fixed = {FLT: [0.5, 0.0, -1.5, 3.0, 0.1, 2.675], INT: [3, 0, -1, 1], STR: ["", "ab", "a", "hello"] + [k for k in keys if k not in ("", "ab", "a", "hello")][:4], BOOL: [True, False, True, False], VAL: [full, {}, None, {k: "x" for k in keys}]}
    # A float is tested against thresholds: each one the function names, and a value between each two of them, is sampled.
    cuts = sorted({n.value for n in ast.walk(fn.node) if isinstance(n, ast.Constant) and type(n.value) is float and n.value == n.value})
    between = [(lo + hi) / 2 for lo, hi in zip(cuts, cuts[1:])]
    fixed[FLT] = fixed[FLT][:2] + [x for pair in zip(between, cuts) for x in pair][:4] + fixed[FLT][2:]
    if len(keys) <= 8:
        leaf = {j: "x" + j for j in keys}
        nested = [{k: [leaf, {j: 1 for j in keys}] for k in keys}, {k: {"a": leaf, "b": {j: [j] for j in keys}} for k in keys}]
        nested.append({k: dict(leaf) for k in keys})   # an object whose fields are objects, so x.a.b has something to read
        pool += nested
        fixed[VAL] += nested
    # A loop's vectors must reach past its exits: the first list holds every kind of element, with more after each.
    lists = [["a", None, "ab", keys[0], "", "a", None, 0, "b"], [], [{k: keys[0] for k in keys}, {k: keys[-1] for k in keys}, full],
             ["a", "ab", "a"], [1, 2, 3], [None, 0, True, "ab"], ["", "a"], [full, {}],
             [[1], [], ["a"]], [-1, 7], [keys[0], "hello", keys[0]], ["", ""], [{k: "x" for k in keys}, full], [3]]
    objs = [{"id": 1}, {"id": 2, "name": "x"}, {}]
    fixed[OBJ] = [objs[0], None, objs[1], objs[2]]
    fixed[DOBJ] = [{"ab": objs[0], "a": objs[1], "": objs[2]}, {}, {"a": objs[0]}, {"hello": objs[2], "b": objs[0], keys[0]: objs[1]}]
    fixed[LOBJ] = [[objs[0], objs[1], objs[2]], [], [objs[1]], [objs[2], objs[0]]]
    out, seen = [], set()

    def instance(cls, i, value):
        """A sampled instance: a dict of its class's fields, each sampled by its type; None in one round."""
        if i == 2:
            return None
        return {f: value(t) for f, t in CLASS_FIELDS.get(cls, {}).items()} or objs[i % 3]

    def one(t, i, hint=None):
        if isinstance(hint, tuple):
            return instance(hint[1], i, lambda u: one(u, i))
        if hint == "list":
            return lists[i] if i < 4 else rnd.choice(lists)
        if i < len(fixed[t]):
            return fixed[t][i]
        if t == VAL:
            return rnd.choice(pool)
        if t in OPAQUE:
            return rnd.choice(fixed[t])
        if t == BOOL:
            return rnd.choice([True, False])
        if t == FLT:
            return rnd.choice(FLOATS)
        if t == STR:
            return rnd.choice(STRINGS)
        return rnd.choice(SMALL_INT if i < n * 4 else SMALL_INT + WIDE_INT)
    counter = iter(range(1, 10 ** 6))

    def distinct(t):
        """A value no other parameter or field of this round holds, so a swap of two of them shows."""
        k = next(counter)
        return {FLT: k + 0.25, INT: k + 1, STR: f"s{k}", BOOL: k % 2 == 0, VAL: {keys[0]: k}, OBJ: {"id": k}, DOBJ: {f"s{k}": {"id": k}, "a": {"id": -k}},
                LOBJ: [{"id": k}, {"id": -k}]}[t]
    for i in range(n * 8):
        if i == 1:
            args = tuple(instance(fn.hints[p][1], 1, distinct) if isinstance(fn.hints.get(p), tuple) else distinct(fn.ptypes[p]) for p in fn.params)
            if fn.state:
                args = ({f: distinct(t) for f, t in fn.state["fields"].items()},) + args
        else:
            j = i - 1 if i > 1 else i
            args = tuple(one(fn.ptypes[p], j, fn.hints.get(p)) for p in fn.params)
            if fn.state:
                args = ({f: one(t, j, fn.state.get("hints", {}).get(f)) for f, t in fn.state["fields"].items()},) + args
        key = repr(args)
        if key not in seen:
            seen.add(key)
            out.append(args)
        if len(out) == n:
            break
    return out


STEPS = 200_000


class Unanswered(Exception):
    """CPython did not answer within STEPS lines: the function may not terminate, so it is no vector."""


def run_python(fn, lifted, args, reached=None):
    """Run the original function in a namespace holding only it and the lifted functions it calls, within STEPS lines.
    The lines of its module that ran are added to reached."""
    import sys
    left = [STEPS]

    def tracer(frame, event, arg):
        left[0] -= 1
        if left[0] < 0:
            raise Unanswered()
        if reached is not None and event == "line" and frame.f_code.co_filename == fn.module:
            reached.add(frame.f_lineno)
        return tracer
    before = sys.gettrace()
    sys.settrace(tracer)
    try:
        return run_untraced(fn, lifted, args, reached)
    finally:
        sys.settrace(before)


class Marked(ast.NodeTransformer):
    """A comprehension whose every element passes through __hit__, so a run tells whether it produced one."""

    def visit_ListComp(self, node):
        self.generic_visit(node)
        node.elt = self.mark(node, node.elt)
        return node

    def visit_DictComp(self, node):
        self.generic_visit(node)
        node.value = self.mark(node, node.value)
        return node

    @staticmethod
    def mark(node, value):
        key = ast.Tuple(elts=[ast.Constant(value=node.lineno), ast.Constant(value=node.col_offset)], ctx=ast.Load())
        return ast.Call(func=ast.Name(id="__hit__", ctx=ast.Load()), args=[key, value], keywords=[])


class Fields(dict):
    """A sampled dict whose keys also read as fields, as an object's do: x.name is x["name"], and a missing one raises AttributeError."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None

    def __deepcopy__(self, memo):
        return Fields({k: copy.deepcopy(v, memo) for k, v in self.items()})


def as_fields(v):
    if isinstance(v, dict):
        return Fields({k: as_fields(x) for k, x in v.items()})
    if isinstance(v, list):
        return [as_fields(x) for x in v]
    if isinstance(v, tuple):
        return tuple(as_fields(x) for x in v)
    return v


# The exception classes an except clause may name; nothing raises one but what the function itself runs.
EXCEPTIONS = {n: v for n, v in vars(__import__("builtins")).items() if isinstance(v, type) and issubclass(v, BaseException)}


def run_untraced(fn, lifted, args, reached=None):
    import builtins
    args = as_fields(args)

    def hit(key, value):
        if reached is not None:
            reached.add(key)
        return value
    ns = {"__builtins__": {"abs": abs, "min": min, "max": max, "int": int, "bool": bool, "str": str, "len": len, "range": range, "enumerate": enumerate,
                           "staticmethod": staticmethod, "classmethod": classmethod, "property": property, "float": float, "round": round, "__build_class__": builtins.__build_class__,
                           "__name__": "lifted", "print": lambda *a: said.append(["print", *copy.deepcopy(list(a))]), **EXCEPTIONS},
          "__name__": "lifted", "__hit__": hit}
    said = []

    class Logger:
        def __getattr__(self, level):
            return lambda message: said.append([level, copy.deepcopy(message)])
    ns.update({n: Logger() for n in LOGGERS})
    r = run_body(fn, lifted, args, ns)
    return said if getattr(fn, "logs_of", None) else r


def run_body(fn, lifted, args, ns):
    seen, order = set(), []

    def need(f):
        if f.key in seen:
            return
        seen.add(f.key)
        for c in f.callees:
            need(lifted[c])
        order.append(f)
    need(fn)

    def plain(f):
        src = getattr(f, "oracle", None) or f.node
        return ast.FunctionDef(name=f.node.name, args=f.node.args, body=Marked().visit(copy.deepcopy(src)).body if f is fn else src.body,
                               decorator_list=[ast.Name(id=f.decorator, ctx=ast.Load())] if f.decorator else [],
                               returns=None, lineno=1, col_offset=0)
    body = [plain(f) for f in order if not f.cls]
    classes = collections.OrderedDict()
    for f in order:
        if f.cls:
            classes.setdefault(f.cls, []).append(plain(f))
    for c, methods in classes.items():
        body.append(ast.ClassDef(name=c, bases=[], keywords=[], body=methods, decorator_list=[], lineno=1, col_offset=0))
    exec(compile(ast.fix_missing_locations(ast.Module(body=body, type_ignores=[])), fn.module, "exec"), ns)
    if not fn.cls:
        return ns[fn.node.name](*copy.deepcopy(args))
    owner = ns[fn.cls]
    if fn.decorator in ("staticmethod", "classmethod"):
        return getattr(owner, fn.node.name)(*copy.deepcopy(args))
    obj = object.__new__(owner)
    if fn.state:
        state, args = args[0], args[1:]
        for f, v in copy.deepcopy(state).items():
            setattr(obj, f, v)
    if fn.decorator == "property":
        return getattr(obj, fn.node.name)
    r = getattr(obj, fn.node.name)(*copy.deepcopy(args))
    if fn.mutates:
        return {f: getattr(obj, f) for f in fn.state["fields"]}
    return r


def type_of(v):
    return BOOL if isinstance(v, bool) else INT if isinstance(v, int) else STR if isinstance(v, str) else FLT if isinstance(v, float) else None


# ---------------------------------------------------------------- driver


def collect(root):
    """Every Python file under root (or root itself), parsed, with its functions and class records."""
    import pathlib
    root = pathlib.Path(root)
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*.py")
                                                  if not any(x in p.parts for x in (".venv", "venv", "node_modules", "__pycache__", ".git")))
    used, classes, modules, rows = set(), {}, [], []
    KNOWN.clear()
    CLASS_FIELDS.clear()
    for path in files:
        try:
            KNOWN.update(n.name for n in ast.parse(path.read_text(encoding="utf-8", errors="replace")).body if isinstance(n, ast.ClassDef))
        except SyntaxError:
            pass
    for path in files:
        rel = path.name if root.is_file() else path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as e:
            rows.append({"kind": "residue", "function": rel, "source": rel, "reason": "parse", "detail": f"parse: {e.msg}", "question": rel})
            continue
        fns = []

        def visit(node, prefix, top, cls):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fns.append((Fn(rel, child, prefix + child.name, cls), top))
                    visit(child, prefix + child.name + ".<locals>.", False, None)
                elif isinstance(child, ast.ClassDef):
                    if top:
                        fields, hints, plain = {}, {}, set()
                        for st in child.body:
                            if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                                try:
                                    t = ann_type(st.annotation)
                                except Refuse:
                                    t = None
                                if t and plain_annotation(st.annotation):
                                    plain.add(st.target.id)
                                if t:
                                    fields[st.target.id] = t
                                    if re.match(r"^(typing\.)?(List|list)\b", ast.unparse(st.annotation)):
                                        hints[st.target.id] = "list"
                            elif isinstance(st, ast.FunctionDef) and st.name == "__init__":
                                init_fields(st, fields, hints, plain)
                        classes[(rel, child.name)] = {"fields": fields, "hints": hints, "plain": plain, "lex": ident(rel, child.name + "State", used),
                                                      "mutators": mutators(child)}
                    visit(child, prefix + child.name + ".", top, child.name if top else None)
        visit(tree, "", True, None)
        modules.append((rel, fns))
    for (rel, name), info in classes.items():
        CLASS_FIELDS.setdefault(name, info["fields"])
    return modules, classes, used, rows


def mutators(cls):
    """The methods of cls that change its fields: by assigning one, or by calling, as a statement, a method that does."""
    methods = [m for m in cls.body if isinstance(m, ast.FunctionDef) and m.args.args]
    out = {m.name for m in methods if any(isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == m.args.args[0].arg
                                          for n in ast.walk(m) if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign))
                                          for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))}
    grew = True
    while grew:
        grew = False
        for m in methods:
            if m.name not in out and any(transition_call(st, m.args.args[0].arg) in out for st in ast.walk(m)):
                out.add(m.name)
                grew = True
    return out


def transition_call(st, receiver):
    """The method name when statement st is receiver.name(...), else None."""
    if (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and isinstance(st.value.func, ast.Attribute)
            and isinstance(st.value.func.value, ast.Name) and st.value.func.value.id == receiver):
        return st.value.func.attr
    return None


def init_fields(init, fields, hints, plain):
    """The fields __init__ sets whose type is plain: an annotation, a typed parameter, or an int, bool, str, None, list or dict literal.
    A field set twice with different types, or once with anything else, is left out, so a method that reads it is refused."""
    a = init.args
    ptypes, bad, lists, plainp = {}, set(), set(), set()
    defaults = dict(zip([x.arg for x in a.args][len(a.args) - len(a.defaults):], a.defaults))
    for arg in a.args[1:]:
        try:
            t = ann_type(arg.annotation)
        except Refuse:
            continue
        d = defaults.get(arg.arg)
        if t is None and isinstance(d, ast.Constant) and type(d.value) in (bool, int, str, float):
            t = {bool: BOOL, int: INT, str: STR, float: FLT}[type(d.value)]
        if t:
            ptypes[arg.arg] = t
            if arg.annotation is not None and plain_annotation(arg.annotation):
                plainp.add(arg.arg)
            if arg.annotation is not None and re.match(r"^(typing\.)?(List|list)\b", ast.unparse(arg.annotation)):
                lists.add(arg.arg)
    receiver = a.args[0].arg if a.args else None
    rebound = {n.id for n in ast.walk(init) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    for n in ast.walk(init):
        if not isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            continue
        for target in (n.targets if isinstance(n, ast.Assign) else [n.target]):
            if isinstance(target, (ast.Tuple, ast.List)):
                bad |= {x.attr for x in ast.walk(target) if isinstance(x, ast.Attribute)}
            if not (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == receiver):
                continue
            t, v = None, n.value
            try:
                if isinstance(n, ast.AnnAssign):
                    t = ann_type(n.annotation)
                elif isinstance(n, ast.Assign) and isinstance(v, ast.Name) and v.id not in rebound:
                    t = ptypes.get(v.id)
                    if v.id in plainp:
                        plain.add(target.attr)
                elif isinstance(n, ast.Assign) and isinstance(v, ast.Constant):
                    t = VAL if v.value is None else {bool: BOOL, int: INT, str: STR, float: FLT}.get(type(v.value))
                elif isinstance(n, ast.Assign) and isinstance(v, (ast.Dict, ast.List)):
                    t = VAL
                elif isinstance(n, ast.Assign) and (isinstance(v, ast.Compare) or (isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not))):
                    t = BOOL
            except Refuse:
                t = None
            if isinstance(n, ast.AnnAssign) and plain_annotation(n.annotation):
                plain.add(target.attr)
            if t is None or fields.get(target.attr, t) != t:
                t = VAL
                plain.add(target.attr)
                fields[target.attr] = t
            else:
                fields[target.attr] = t
                if isinstance(v, ast.List) or (isinstance(v, ast.Name) and v.id in lists):
                    hints[target.attr] = "list"
    for f in bad:
        fields.pop(f, None)
        hints.pop(f, None)


def lift_tree(root, vectors=8, excluded=None):
    """Route and lift every function under root. Returns (rows, lifted functions in definition order, class records)."""
    excluded = excluded or {}
    modules, classes, used, rows = collect(root)
    lifted_all = []
    for rel, fns in modules:
        lifted, verdict, twins = {}, {}, []
        for fn, top in fns:
            q = f"{rel}::{fn.qual}"
            node = fn.node
            seen = set(names_in(node)) - {a.arg for a in node.args.args}
            foreign = sorted({FOREIGN[n] for n in seen if n in FOREIGN})
            effect = sorted({f"{EFFECTS[n]} effect: {n}" for n in seen if n in EFFECTS})
            if isinstance(node, ast.AsyncFunctionDef) or any(isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom)) for n in ast.walk(node)):
                effect = effect or ["Async effect: coroutine or generator"]
            if any(isinstance(n, (ast.Global, ast.Nonlocal)) for n in ast.walk(node)):
                effect = effect or ["State effect: global or nonlocal"]
            split = None
            if effect and not foreign and top and q not in excluded and all(n in LOGGERS | {"print"} for n in seen if n in EFFECTS) \
                    and not isinstance(node, ast.AsyncFunctionDef) and not any(isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom, ast.Global, ast.Nonlocal)) for n in ast.walk(node)):
                split = log_split(node)
            if split:
                # Its log lines are outputs: the function lifts as its value and, beside it, its log.
                fn.oracle, fn.node, fn.logs = node, split[0], True
                twin = Fn(rel, split[1], fn.qual + "__log", fn.cls)
                twin.oracle, twin.logs_of = node, fn
                twins.append((twin, top))
            elif foreign:
                verdict[fn] = {"kind": "foreign", "detail": f"uses {foreign[0]}, a library with no LexLean model"}
            elif effect:
                verdict[fn] = {"kind": "effect", "effect": effect[0]}
            elif not top:
                verdict[fn] = {"kind": "residue", "reason": "signature", "detail": "signature outside the lift: nested function or class"}
            elif q in excluded:
                verdict[fn] = {"kind": "residue", "reason": "kernel", "detail": excluded[q]}
        pending = [fn for fn, _ in fns if fn not in verdict] + [t for t, _ in twins]
        progress = True
        while progress:
            progress = False
            for fn in list(pending):
                sigs = {f: (g.params, g.ptypes) for f, g in lifted.items()}
                try:
                    infer(fn, sigs, classes)
                    fn.lex = fn.lex or ident(rel, fn.qual, used)
                    fn.callees, fn.helpers, fn.loops, fn.divergence = set(), [], 0, set()
                    env0 = {p: (p, fn.ptypes[p]) for p in fn.params}
                    if fn.state:
                        env0["__state__"] = {f: (f"(project st {field_lex(f)})", t) for f, t in fn.state["fields"].items()}
                    body, t = Lifter(fn, lifted).block(fn.node.body, env0)
                    if fn.rtype == VAL and t in (INT, STR, BOOL):
                        body, t = box(body, t), VAL
                    if fn.rtype in OPAQUE and t == VAL and body == NONE:
                        t = fn.rtype
                    if t == VAL and fn.rtype in NARROW:
                        # A PyValue returned where the annotation names a plain type is read as that type. Each vector checks
                        # that CPython returned one: a sampled input on which it did not would refuse the function.
                        body, t = f"({NARROW[fn.rtype]} {body})", fn.rtype
                    if fn.rtype is not None and fn.rtype != t:
                        raise Refuse("type", f"type outside the lift: annotated {fn.rtype}, returns {t}")
                    fn.rtype, fn.body = t, body
                    fn.helpers = used_helpers(fn)
                    lifted[fn.key] = fn
                    pending.remove(fn)
                    verdict.pop(fn, None)
                    progress = True
                except Refuse as r:
                    verdict[fn] = {"kind": "residue", "reason": r.reason, "detail": r.detail}
        for key, fn in list(lifted.items()):
            vecs, bad, reached = [], None, set()
            for args in samples(fn, vectors, seed_of(rel, fn.qual)):
                ran = set()
                try:
                    r = run_python(fn, lifted, args, ran)
                except Unanswered:
                    bad = f"vectors: CPython did not answer a sampled input within {STEPS} lines"
                    break
                except Exception:
                    continue
                if any(a in ran or b in ran for a, b in fn.handlers):
                    continue
                if fn.mutates:
                    if any((not holds(r[f])) if t in PV else type_of(r[f]) != t for f, t in fn.state["fields"].items()):
                        bad = "type outside the lift: a field left with another type"
                        break
                elif (not holds(r)) if fn.rtype in PV else type_of(r) != fn.rtype:
                    bad = f"type outside the lift: CPython returned {'dict' if isinstance(r, dict) else type(r).__name__} where the lift infers {fn.rtype}"
                    break
                vecs.append((args, r))
                reached |= ran
            # A loop no vector entered is a loop nothing was checked about. A body on its header's line cannot be told apart.
            unentered = [n.lineno for n in ast.walk(fn.node) if isinstance(n, (ast.For, ast.While))
                         and n.body[0].lineno != n.lineno and n.body[0].lineno not in reached]
            unentered += [n.lineno for n in ast.walk(fn.node) if isinstance(n, (ast.ListComp, ast.DictComp))
                          and (n.lineno, n.col_offset) not in reached]
            if vecs and not bad and unentered:
                bad = f"vectors: no sampled input CPython answered enters the loop at line {unentered[0]}"
            unread = sorted(n for n in fn.attr_lines if n not in reached)
            if vecs and not bad and unread:
                bad = f"vectors: no sampled input CPython answered reaches the field read or transition call at line {unread[0]}"
            if bad or not vecs:
                verdict[fn] = {"kind": "residue", "reason": "type" if bad and bad.startswith("type") else "vectors", "detail": bad or ("vectors: CPython raised, or ran an except clause, on every sampled input" if fn.handlers else "vectors: CPython raised on every sampled input")}
                del lifted[key]
            else:
                fn.vectors = vecs
                verdict[fn] = {"kind": "lifted", "definition": f"Lifted::{fn.lex}"}
                fn.divergence |= fn.sampled
                if fn.divergence:
                    verdict[fn]["divergence"] = "; ".join(sorted(fn.divergence)) + "; the vectors cover only inputs CPython answered"
        for twin, _ in twins:
            value = twin.logs_of
            if value.key in lifted and twin.key in lifted:
                verdict[value]["log"] = f"Lifted::{twin.lex}"
                value.divergence |= twin.divergence | {LOG}
                verdict[value]["divergence"] = "; ".join(sorted(value.divergence)) + "; the vectors cover only inputs CPython answered"
            else:
                lifted.pop(value.key, None)
                lifted.pop(twin.key, None)
                if verdict[value]["kind"] == "lifted":
                    verdict[value] = {**verdict[twin], "detail": "log: " + verdict[twin]["detail"]}
        changed = True
        while changed:
            changed = False
            for key, fn in list(lifted.items()):
                if any(c not in lifted for c in fn.callees):
                    verdict[fn] = {"kind": "residue", "reason": "call", "detail": "call outside the lift: a callee was refused"}
                    del lifted[key]
                    changed = True
        for fn, _ in fns:
            node = getattr(fn, "oracle", None) or fn.node
            rows.append({"function": f"{rel}::{fn.qual}", "source": f"{rel}:{node.lineno}",
                         "question": f"{rel}::{fn.qual}\n{ast.dump(node, include_attributes=False)}", **verdict[fn]})
        lifted_all.extend(topo(lifted))
    return rows, lifted_all


def used_helpers(fn):
    """The loop definitions the body reaches, in the order they were written; a pass that did not settle leaves others behind."""
    keep, text = [], fn.body
    for name, rec, definition in reversed(fn.helpers):
        if re.search(r"\b%s\b" % re.escape(name), text):
            keep.append((name, rec, definition))
            text += definition
    return keep[::-1]


def seed_of(rel, qual):
    h = 0
    for ch in f"{rel}::{qual}":
        h = (h * 131 + ord(ch)) % (2 ** 31)
    return h


def topo(lifted):
    done, order = set(), []

    def go(fn):
        if fn.key in done:
            return
        done.add(fn.key)
        for c in sorted(fn.callees):
            go(lifted[c])
        order.append(fn)
    for key in sorted(lifted):
        go(lifted[key])
    return order


def render(fns, module="Lifted", title="Text application model"):
    """The LexLean module of the lifted functions, with one theorem per CPython vector."""
    head = ["\\begin{lexlean}{%s}" % module, "\\useglossary{lexlean.std.bool@1.2.0}", "\\useglossary{lexlean.std.nat@1.2.0}",
            "\\useglossary{prism.arch@1.0.0}", "\\importmodule{PyInt}", "\\importmodule{PyStr}", "\\importmodule{PyFloat}", "\\importmodule{PyValue}",
            "\\title{%s}" % title,
            "\\begin{semanticmodule}"]
    body, ty, records, theorems = [], dict(LEX_TYPE), [], []
    for fn in fns:
        if fn.state and fn.state not in records:
            records.append(fn.state)
    for info in records:
        fields = ", ".join("{name: %s, type: %s}" % (field_lex(f), ty[t]) for f, t in info["fields"].items())
        body.append("structure{\n  name: %s,\n  type_parameters: [],\n  parameters: [],\n  fields: [%s]\n}\n" % (info["lex"], fields))
        ty["State:" + info["lex"]] = info["lex"]
    for fn in fns:
        params = ", ".join(([f"st : {fn.state['lex']}"] if fn.state else []) + [f"{p} : {ty[fn.ptypes[p]]}" for p in fn.params])
        body.extend(definition for _, _, definition in fn.helpers)
        body.append("definition{\n  name: %s,\n  parameters: [%s],\n  result: %s,\n  body: %s\n}\n" % (fn.lex, params, ty[fn.rtype], fn.body))
        for i, (args, r) in enumerate(fn.vectors, 1):
            plain = list(args[1:] if fn.state else args)
            texts = ([state_value_text(fn.state, args[0])] if fn.state else []) + [typed_text(a, fn.ptypes[p]) for a, p in zip(plain, fn.params)]
            call = f"({fn.lex} {' '.join(texts)})" if texts else f"({fn.lex})"
            if fn.mutates:
                checks = [(f"(PyFloat::same (project {call} {field_lex(f)}) {lit_float(v)})" if fn.state["fields"][f] == FLT else
                           equal_text(f"(project {call} {field_lex(f)})", typed_text(v, fn.state["fields"][f]), fn.state["fields"][f])) for f, v in r.items()]
                conj = checks[-1]
                for c in reversed(checks[:-1]):
                    conj = f"({c} && {conj})"
                stmt = f"({conj} = true)"
            elif fn.rtype == BOOL:
                stmt = f"({call} = {value_text(r)})"
            elif fn.rtype == FLT:
                stmt = f"((PyFloat::same {call} {lit_float(r)}) = true)"   # the same double, bit for bit, not only an equal one
            else:
                stmt = f"({equal_text(call, typed_text(r, fn.rtype), fn.rtype)} = true)"
            name = f"v_{fn.lex}_{i}"
            theorems.append(f"{module}.{name}")
            body.append("theorem{\n  name: %s,\n  parameters: [],\n  statement: %s,\n  proof: decide{},\n  axioms: []\n}\n" % (name, stmt))
    return "\n".join(head + body + ["\\end{semanticmodule}", "\\end{lexlean}", ""]), theorems
