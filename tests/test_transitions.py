"""Transitions that call transitions (UP-21): the state after each call is bound once with let."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import lift, register  # noqa: E402


class Transitions(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/transitions.py")
        self.row = {r["function"].split("::")[1]: r for r in self.rows}
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Transitions")
        self.assertEqual((ROOT / "app/src/Transitions.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/transitions.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "transitions.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-21"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Transitions.")))

    def test_a_chain_of_transitions_binds_each_state_once(self):
        body = self.by["Counter.record_twice"].body
        self.assertEqual(body.count("(let st_"), 2)
        self.assertIn("(project st_1 f_total)", body)
        self.assertEqual(self.row["Counter.bump"]["kind"], "lifted")

    def test_a_transition_in_a_loop_is_refused(self):
        self.assertIn("inside a loop", self.row["Counter.loop"]["detail"])


if __name__ == "__main__":
    unittest.main()
