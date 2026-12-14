"""try in the lift (UP-18): a try is its body and its else, and an input on which CPython ran an except clause is no vector."""
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import lift, register  # noqa: E402


def verdicts(source):
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "m.py"
        path.write_text(source, encoding="utf-8")
        rows, fns = lift.lift_tree(path)
    return {r["function"].split("::")[1]: r for r in rows}, {f.qual: f for f in fns}


class Tries(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/tries.py")
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Tries")
        self.assertEqual((ROOT / "app/src/Tries.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/tries.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "tries.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-18"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Tries.")))

    def test_finally_is_refused_and_each_try_says_it_answers_as_if_nothing_raised(self):
        rows = {r["function"].split("::")[1]: r for r in self.rows}
        self.assertEqual(rows.pop("tidy")["detail"], "form outside the lift: try with finally")
        self.assertEqual({r["kind"] for r in rows.values()}, {"lifted"})
        for name, r in rows.items():
            self.assertIn(lift.TRY, r["divergence"], name)

    def test_an_input_that_ran_an_except_clause_is_no_vector(self):
        """first([]) runs the except clause in CPython, where the lift answers values[0] + "!" with None; it must not be a vector."""
        for args, _ in self.by["first"].vectors:
            self.assertTrue(args[0], args)
        self.assertNotIn(((),), [a for a, _ in self.by["lookup"].vectors])
        self.assertTrue(all("a" in a[0] for a, _ in self.by["lookup"].vectors))

    def test_an_except_clause_on_every_input_is_refused(self):
        rows, _ = verdicts("def f(x: int) -> int:\n    try:\n        return x // 0\n    except ZeroDivisionError:\n        return 0\n")
        self.assertEqual(rows["f"]["kind"], "residue")
        rows, _ = verdicts("def f(x: int) -> int:\n    try:\n        return [x][1]\n    except IndexError:\n        return 0\n")
        self.assertEqual(rows["f"]["detail"], "vectors: CPython raised, or ran an except clause, on every sampled input")


if __name__ == "__main__":
    unittest.main()
