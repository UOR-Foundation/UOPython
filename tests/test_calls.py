"""Keyword arguments and defaults (UP-20): a call of a lifted function is put in its parameter order before it is lifted."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import lift, register  # noqa: E402


class Calls(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/calls.py")
        self.row = {r["function"].split("::")[1]: r for r in self.rows}
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Calls")
        self.assertEqual((ROOT / "app/src/Calls.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/calls.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "calls.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-20"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Calls.")))

    def test_keywords_and_defaults_lift_in_parameter_order(self):
        for name in ("twice", "shifted", "named", "both", "Box.double"):
            self.assertEqual(self.row[name]["kind"], "lifted", name)
        # scaled(factor=3, value=value) is scaled value 3 0, in its parameters' order.
        self.assertIn(f"({self.by['scaled'].lex} value (PyInt::lit 3) (PyInt::lit 0))", self.by["both"].body)

    def test_an_unknown_keyword_and_a_computed_default_are_refused(self):
        self.assertIn("does not take", self.row["unknown"]["detail"])
        self.assertIn("default that is not a literal", self.row["made"]["detail"])


if __name__ == "__main__":
    unittest.main()
