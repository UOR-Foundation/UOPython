"""Log lines as outputs (UP-19): a function that only logs lifts as its value and its log, both checked against CPython."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import lift, register  # noqa: E402


class Logs(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/logs.py")
        self.by = {f.qual: f for f in self.fns}
        self.row = {r["function"].split("::")[1]: r for r in self.rows}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Logs")
        self.assertEqual((ROOT / "app/src/Logs.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/logs.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "logs.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-19"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Logs.")))

    def test_each_logging_function_lifts_with_its_log(self):
        for name in ("admit", "tally", "lookup", "report"):
            self.assertEqual(self.row[name]["kind"], "lifted", name)
            self.assertEqual(self.row[name]["log"], f"Lifted::{self.by[name + '__log'].lex}")
            self.assertIn(lift.LOG, self.row[name]["divergence"])
        self.assertNotIn(name + "__log", self.row)

    def test_the_log_is_what_cpython_logged_in_order(self):
        logs = self.by["tally__log"].vectors
        self.assertIn((([],), [["print", "counted", 0]]), logs)
        self.assertTrue(any(len(v) > 2 and v[0] == ["debug", "empty name"] for _, v in logs))
        self.assertIn([["warning", "negative age"]], [v for _, v in self.by["admit__log"].vectors])

    def test_a_caller_of_a_logging_function_and_a_formatted_log_are_not_lifted(self):
        self.assertEqual(self.row["caller"]["kind"], "residue")
        self.assertIn("a function that logs", self.row["caller"]["detail"])
        self.assertEqual(self.row["noisy"]["kind"], "effect")

    def test_the_register_names_the_original_function(self):
        self.assertIn("Expr(value=Call(func=Attribute(value=Name(id='logger'", self.row["admit"]["question"])


if __name__ == "__main__":
    unittest.main()
