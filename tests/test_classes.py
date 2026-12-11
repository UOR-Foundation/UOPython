"""Class state in the lift (UP-13): the model is the generation of model/classes.py, and fields the record cannot hold are refused."""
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


class Classes(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/classes.py")
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Classes")
        self.assertEqual((ROOT / "app/src/Classes.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/classes.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "classes.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-13"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Classes.")))

    def test_every_method_but_those_over_an_unheld_field_is_lifted(self):
        rows = {r["function"].split("::")[1]: r for r in self.rows}
        self.assertEqual(rows.pop("Meter.scaled")["detail"], "state outside the lift: reads self.scale, a field outside the class's record")
        self.assertEqual(rows.pop("Meter.__init__")["detail"], "state outside the lift: writes self.scale, a field outside the class's record")
        self.assertEqual({r["kind"] for r in rows.values()}, {"lifted"})
        self.assertEqual(len(rows), 11)
        self.assertEqual(self.by["Key.label"].state["fields"],
                         {"name": "Str", "secret": "Str", "uses": "Int", "active": "Bool", "scopes": "Val", "meta": "Val"})
        self.assertEqual(self.by["Meter.left"].state["fields"], {"limit": "Int", "unit": "Str", "used": "Int", "tags": "Val", "history": "Val"})

    def test_the_vectors_tell_each_method_from_a_constant(self):
        """A getter whose vectors all answer alike, or a transition whose vectors never change the state, would prove nothing."""
        for f in self.fns:
            answers = {repr(r) for _, r in f.vectors}
            self.assertGreater(len(answers), 1, f.qual)
            if f.mutates:
                self.assertTrue(any(args[0] != r for args, r in f.vectors), f.qual)
                self.assertTrue(any(args[0] == r for args, r in f.vectors) or f.qual == "Key.use", f.qual)
        self.assertEqual({r for _, r in self.by["Key.allows"].vectors}, {True, False})
        self.assertEqual({r for _, r in self.by["Key.usable"].vectors}, {True, False})

    def test_a_property_is_read_not_called(self):
        self.assertEqual(self.by["Key.describe"].callees, {"Key.label", "Key.usable"})
        got = verdicts("class A:\n    n: int\n\n    @property\n    def twice(self) -> int:\n        return self.n * 2\n\n"
                       "    def called(self) -> int:\n        return self.twice()\n\n"
                       "    def read(self) -> int:\n        return self.twice + 1\n")
        self.assertEqual(got["A.called"]["detail"], "call outside the lift: a call of what a property returns")
        self.assertEqual((got["A.twice"]["kind"], got["A.read"]["kind"]), ("lifted", "lifted"))

    def test_fields_the_record_cannot_hold_are_left_out(self):
        got = verdicts(
            "class B:\n    def __init__(self, n: int, f: float, o, late: int):\n        self.n = n\n        self.f = f\n        self.o = o\n"
            "        self.twice = 0\n        self.twice = 'a'\n        self.a, self.b = 1, 2\n        late = 'x'\n        self.late = late\n\n"
            "    def get_n(self) -> int:\n        return self.n\n\n"
            "    def get_f(self):\n        return self.f\n\n"
            "    def get_o(self):\n        return self.o\n\n"
            "    def get_twice(self) -> int:\n        return self.twice\n\n"
            "    def get_a(self) -> int:\n        return self.a\n\n"
            "    def get_late(self) -> int:\n        return self.late\n\n"
            "    def get_other(self) -> int:\n        return self.other\n")
        self.assertEqual(got["B.get_n"]["kind"], "lifted")
        for name in ("get_f", "get_o", "get_twice", "get_a", "get_late", "get_other"):
            self.assertEqual(got[f"B.{name}"]["reason"], "state", name)


if __name__ == "__main__":
    unittest.main()
