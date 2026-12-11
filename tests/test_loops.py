"""Bounded loops in the lift (UP-11, UP-12): the model is the generation of model/loops.py, and unbounded or unsound loops are refused."""
import ast
import copy
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import lift, register  # noqa: E402


def verdicts(source):
    """The lift's row for each function of source, by name."""
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "m.py"
        path.write_text(source, encoding="utf-8")
        rows, _ = lift.lift_tree(path)
    return {r["function"].split("::")[1]: r for r in rows}


class Loops(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/loops.py")

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Loops")
        self.assertEqual((ROOT / "app/src/Loops.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/loops.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "loops.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-12"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Loops.")))
        self.assertEqual(len(theorems), sum(len(f.vectors) for f in self.fns))

    def test_every_loop_but_the_unmeasured_while_is_lifted(self):
        by = {r["function"].split("::")[1]: r for r in self.rows}
        self.assertEqual(by.pop("halving_steps")["detail"], "form outside the lift: a while loop whose measure is not derived")
        self.assertEqual({r["kind"] for r in by.values()}, {"lifted"})
        self.assertEqual(len(by), 13)
        for f in self.fns:
            self.assertTrue(f.helpers, f.qual)
            self.assertGreaterEqual(len(f.vectors), 4 if f.params else 1, f.qual)

    def test_the_vectors_tell_each_loop_exit_from_its_absence(self):
        """A gate that cannot fail is no evidence: with a break, a continue or a return inside a loop taken out,
        CPython must answer some sampled input differently, or the vectors never reached past that exit."""
        source = ast.parse((ROOT / "model/loops.py").read_text(encoding="utf-8"))
        defs = {n.name: n for n in source.body if isinstance(n, ast.FunctionDef)}
        mutants = 0
        for f in self.fns:
            exits = [n for loop in ast.walk(defs[f.qual]) if isinstance(loop, (ast.For, ast.While))
                     for st in loop.body for n in ast.walk(st) if isinstance(n, (ast.Break, ast.Continue, ast.Return))]
            for i in range(len(exits)):
                tree = copy.deepcopy(defs[f.qual])
                found = [n for loop in ast.walk(tree) if isinstance(loop, (ast.For, ast.While))
                         for st in loop.body for n in ast.walk(st) if isinstance(n, (ast.Break, ast.Continue, ast.Return))]

                class Drop(ast.NodeTransformer):
                    def generic_visit(self, node):
                        return ast.copy_location(ast.Pass(), node) if node is found[i] else super().generic_visit(node)
                ns = {}
                exec(compile(ast.fix_missing_locations(ast.Module(body=[Drop().visit(tree)], type_ignores=[])), "mutant", "exec"), ns)
                self.assertTrue(any(ns[f.qual](*copy.deepcopy(args)) != r for args, r in f.vectors),
                                f"{f.qual}: no vector tells that its {type(exits[i]).__name__.lower()} was removed")
                mutants += 1
        self.assertGreaterEqual(mutants, 3)
        answers = {f.qual: [r for _, r in f.vectors] for f in self.fns}
        self.assertTrue(any(r > 1 for r in answers["count_true"]) and any(r > 0 for r in answers["table"]))
        self.assertTrue(any(len(r) > 1 for r in answers["countdown"]))

    def test_whiles_without_a_derived_measure_are_refused(self):
        unmeasured = "form outside the lift: a while loop whose measure is not derived"
        got = verdicts(
            "def forever(n: int) -> int:\n    while True:\n        n += 1\n    return n\n\n"
            "def moving_bound(n: int) -> int:\n    i = 0\n    while i < n:\n        i += 1\n        n += 1\n    return i\n\n"
            "def skipped_step(n: int) -> int:\n    i = 0\n    while i < n:\n        if n == 3:\n            continue\n        i += 1\n    return i\n\n"
            "def conditional_step(n: int) -> int:\n    i = 0\n    while i < n:\n        if n == 3:\n            i += 1\n    return i\n\n"
            "def wrong_way(n: int) -> int:\n    i = 0\n    while i < n:\n        i -= 1\n    return i\n\n"
            "def zero_step(n: int) -> int:\n    i = 0\n    while i < n:\n        i += 0\n    return i\n\n"
            "def two_writes(n: int) -> int:\n    i = 0\n    while i < n:\n        i += 1\n        i = 0\n    return i\n")
        for name, row in got.items():
            self.assertEqual((row["kind"], row.get("detail")), ("residue", unmeasured), name)

    def test_loops_python_runs_differently_are_refused(self):
        got = verdicts(
            "def grows(n: int) -> list:\n    xs = [n]\n    for x in xs:\n        if len(xs) < 3:\n            xs.append(x)\n    return xs\n\n"
            "def shared_row(xs: list) -> list:\n    out = []\n    row = {}\n    for x in xs:\n        row['v'] = x\n        out.append(row)\n    return out\n\n"
            "def has_else(xs: list) -> int:\n    for x in xs:\n        pass\n    else:\n        return 1\n    return 0\n\n"
            "def retyped(xs: list) -> int:\n    n = 0\n    for x in xs:\n        n = 'a'\n    return 1\n\n"
            "def given(xs: list) -> list:\n    for x in xs:\n        xs.append(x)\n    return xs\n")
        self.assertEqual(got["grows"]["detail"], "state outside the lift: a loop that changes what it iterates")
        self.assertEqual(got["shared_row"]["detail"], "state outside the lift: changes a dict or list this function did not make")
        self.assertEqual(got["has_else"]["detail"], "form outside the lift: a loop with an else clause")
        self.assertEqual(got["retyped"]["detail"], "type outside the lift: n changes type inside a loop")
        self.assertEqual(got["given"]["kind"], "residue")

    def test_a_loop_no_vector_enters_is_refused(self):
        """Vectors that all skip a loop check nothing about it, so the function is not lifted on them."""
        got = verdicts("def far(n: int) -> int:\n    total = 0\n    for i in range(n - 5000):\n        total += i\n    return total\n\n"
                       "def near(n: int) -> int:\n    total = 0\n    for i in range(n):\n        total += i\n    return total\n")
        self.assertEqual((got["far"]["kind"], got["far"]["detail"]), ("residue", "vectors: no sampled input CPython answered enters the loop at line 3"))
        self.assertEqual(got["near"]["kind"], "lifted")
        got = verdicts("def none(n: int) -> list:\n    return [i for i in range(n) if i > 5000]\n\n"
                       "def some(n: int) -> list:\n    return [i for i in range(n) if i > 0]\n")
        self.assertEqual((got["none"]["kind"], got["none"]["detail"]), ("residue", "vectors: no sampled input CPython answered enters the loop at line 2"))
        self.assertEqual(got["some"]["kind"], "lifted")

    def test_pyvalue_iteration_theorems_state_cpython(self):
        """UP-11's theorems, as CPython answers them."""
        d = {"b": 1, "a": 2}
        self.assertEqual(list(d), ["b", "a"])
        self.assertEqual(list("ab"), ["a", "b"])
        self.assertEqual([list(p) for p in d.items()], [["b", 1], ["a", 2]])
        self.assertEqual(list(d.values()), [1, 2])
        self.assertEqual([list(p) for p in enumerate(["x", "y"])], [[0, "x"], [1, "y"]])
        self.assertEqual((list(range(1, 4)), list(range(-1, 2)), list(range(3, 1)), list(range(2, 2))), ([1, 2, 3], [-1, 0, 1], [], []))
        self.assertEqual((d["a"], ["x", "y"][-1]), (2, "y"))


if __name__ == "__main__":
    unittest.main()
