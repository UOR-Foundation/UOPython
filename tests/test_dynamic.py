"""Dynamic values in the lift (UP-17): what the lift cannot type is a PyValue, a field of one reads by name, and each says how it was sampled."""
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


class Dynamic(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/dynamic.py")
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Dynamic")
        self.assertEqual((ROOT / "app/src/Dynamic.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/dynamic.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "dynamic.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-17"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Dynamic.")))

    def test_a_field_read_on_an_int_is_refused_and_each_lift_says_how_it_was_sampled(self):
        rows = {r["function"].split("::")[1]: r for r in self.rows}
        self.assertEqual(rows.pop("width")["detail"], "form outside the lift: Attribute")
        self.assertEqual({r["kind"] for r in rows.values()}, {"lifted"})
        self.assertEqual(len(rows), 10)
        self.assertIn(lift.ATTR, rows["nested"]["divergence"])
        self.assertIn(lift.NUMBER, rows["label"]["divergence"])
        for name in ("first_or", "Service.handle", "Service.available"):
            self.assertIn(lift.PLAIN, rows[name]["divergence"], name)

    def test_the_vectors_tell_each_function_from_a_constant_and_reach_inside_objects(self):
        for f in self.fns:
            self.assertGreater(len({repr(r) for _, r in f.vectors}), 1, f.qual)
        self.assertEqual({r for _, r in self.by["is_numeric"].vectors}, {True, False})
        self.assertIn("xname", {r for _, r in self.by["nested"].vectors})
        self.assertTrue(any(r.endswith(" (nullable)") for _, r in self.by["label"].vectors))
        self.assertTrue(any(r.endswith(" (nullable)") is False and r for _, r in self.by["label"].vectors))

    def test_a_field_no_sampled_input_reaches_is_refused(self):
        got = verdicts("def deep(x):\n    if x is None:\n        return 0\n    if x == 7:\n        return x.missing\n    return 1\n")
        self.assertEqual(got["deep"]["detail"], "vectors: no sampled input CPython answered reaches the field read or transition call at line 5")

    def test_a_pyvalue_read_as_a_plain_type_is_refused_when_cpython_returns_another(self):
        got = verdicts("def size(x) -> int:\n    return x\n")
        self.assertEqual(got["size"]["kind"], "residue")
        self.assertTrue(got["size"]["detail"].startswith("type outside the lift: CPython returned"))


if __name__ == "__main__":
    unittest.main()
