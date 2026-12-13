"""PyFloat (UP-15) and floats in the lift (UP-16): each model theorem states what CPython answers, and each lifted float is CPython's double."""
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
        rows, _ = lift.lift_tree(path)
    return {r["function"].split("::")[1]: r for r in rows}


class FloatModel(unittest.TestCase):
    def test_pyfloat_theorems_state_cpython(self):
        inf = float("inf")
        self.assertNotEqual(0.1 + 0.2, 0.3)
        self.assertEqual(repr(0.1 + 0.2), "0.30000000000000004")
        self.assertEqual(repr(0.3 - 0.1), "0.19999999999999998")
        self.assertEqual((1.0 / 3.0).hex(), "0x1.5555555555555p-2")
        self.assertEqual((float(2 ** 53 + 1), float(2 ** 53 + 3)), (9007199254740992.0, 9007199254740996.0))
        self.assertEqual(1.7976931348623157e308 * 2.0, inf)
        self.assertEqual(5e-324 / 2.0, 0.0)
        self.assertEqual(-0.0, 0.0)
        self.assertNotEqual((-0.0).hex(), (0.0).hex())
        self.assertNotEqual(float("nan"), float("nan"))
        self.assertNotEqual(inf - inf, inf - inf)
        self.assertEqual(round(2.675, 2), 2.67)
        self.assertEqual((round(2.5), round(0.5)), (2, 0))
        self.assertEqual(int(-1.5), -1)
        self.assertTrue(-1.5 < 5e-324 and not 0.0 < -0.0 and not -0.0 < 0.0)
        self.assertTrue(2.0 ** 53 == 2 ** 53 and 2.0 ** 53 != 2 ** 53 + 1 and 2.0 ** 53 < 2 ** 53 + 1)
        self.assertEqual(((1 / 3).hex(), -7 / 2), ("0x1.5555555555555p-2", -3.5))
        self.assertNotEqual(3885995305596567549 / 55606209479351114, float(3885995305596567549) / float(55606209479351114))

    def test_the_model_file_names_every_theorem_of_its_row(self):
        import pathlib
        import tomllib
        root = pathlib.Path(__file__).resolve().parent.parent
        row = next(r for r in tomllib.loads((root / "model" / "ids.toml").read_text(encoding="utf-8"))["id"] if r["id"] == "UP-15")
        text = (root / "app" / "src" / "PyFloat.lex.tex").read_text(encoding="utf-8")
        for name in row["theorems"]:
            self.assertIn(f"name: {name.split('.')[1]},", text)


class Floats(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/floats.py")
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Floats")
        self.assertEqual((ROOT / "app/src/Floats.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/floats.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "floats.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-16"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Floats.")))

    def test_the_str_of_a_float_is_refused_and_division_says_what_it_does_at_zero(self):
        rows = {r["function"].split("::")[1]: r for r in self.rows}
        self.assertEqual(rows.pop("label")["detail"], "float outside the lift: the str of a float")
        self.assertEqual({r["kind"] for r in rows.values()}, {"lifted"})
        self.assertEqual(len(rows), 14)
        for name in ("mean", "share"):
            self.assertIn("x / 0 answers nan where Python raises ZeroDivisionError", rows[name]["divergence"])

    def test_a_literal_is_the_double_cpython_holds(self):
        self.assertEqual(lift.lit_float(0.1), "(PyFloat::finite false 3602879701896397 1019)")
        self.assertEqual(3602879701896397 * 2 ** (1019 - 1074), 0.1)
        self.assertEqual(lift.lit_float(-0.0), "(PyFloat::finite true 0 0)")
        self.assertEqual(lift.lit_float(5e-324), "(PyFloat::finite false 1 0)")
        self.assertEqual(lift.lit_float(float("-inf")), "(PyFloat::inf true)")

    def test_the_vectors_reach_a_rounding_and_both_sides_of_each_test(self):
        self.assertTrue(any(repr(r)[-3:] not in ("0.0", "0.5", ".25", ".75") for _, r in self.by["blend"].vectors))
        for name in ("above", "whole", "Signal.live"):
            self.assertEqual({r for _, r in self.by[name].vectors}, {True, False}, name)
        self.assertEqual({r for _, r in self.by["grade"].vectors}, {"high", "medium", "low"})
        self.assertTrue(any(r != args[0] for args, r in self.by["tidy"].vectors))

    def test_float_forms_with_no_model_are_refused(self):
        got = verdicts(
            "def power(x: float) -> float:\n    return x ** 2\n\n"
            "def floor(x: float) -> float:\n    return x // 2\n\n"
            "def places(x: float, n: int) -> float:\n    return round(x, n)\n\n"
            "def text(x: float) -> str:\n    return str(x)\n\n"
            "def mixed(x: float, n: int) -> float:\n    return max(x, n)\n")
        self.assertEqual(got["power"]["detail"], "float outside the lift: operator Pow on a float")
        self.assertEqual(got["floor"]["detail"], "float outside the lift: operator FloorDiv on a float")
        self.assertEqual(got["places"]["detail"], "float outside the lift: round to a number of places that is not a literal from 0 to 22")
        self.assertEqual({got[n]["kind"] for n in ("text", "mixed")}, {"residue"})


if __name__ == "__main__":
    unittest.main()
