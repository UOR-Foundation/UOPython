"""Opaque instances in the lift (UP-14): held, counted, keyed and tested against None; anything that looks inside one is refused."""
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import lift, register  # noqa: E402

OPAQUE = "form outside the lift: " + lift.IS_OPAQUE


def verdicts(source):
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "m.py"
        path.write_text(source, encoding="utf-8")
        rows, _ = lift.lift_tree(path)
    return {r["function"].split("::")[1]: r for r in rows}


class Instances(unittest.TestCase):
    def setUp(self):
        self.rows, self.fns = lift.lift_tree(ROOT / "model/instances.py")
        self.by = {f.qual: f for f in self.fns}

    def test_model_and_register_are_the_generation_of_the_fixture(self):
        text, theorems = lift.render(self.fns, "Instances")
        self.assertEqual((ROOT / "app/src/Instances.lex.tex").read_text(encoding="utf-8"), text)
        self.assertEqual((ROOT / "model/instances.frontier.toml").read_text(encoding="utf-8"), register.frontier(self.rows, "instances.py"))
        ids = (ROOT / "model/ids.toml").read_text(encoding="utf-8").split('id = "UP-14"', 1)[1].split("[[id]]")[0]
        self.assertEqual(sorted(theorems), sorted(t for t in ids.split('"') if t.startswith("Instances.")))

    def test_methods_that_look_inside_an_instance_are_refused_and_the_rest_say_how_they_were_sampled(self):
        rows = {r["function"].split("::")[1]: r for r in self.rows}
        self.assertEqual(rows.pop("Registry.same")["detail"], OPAQUE)
        self.assertEqual(rows.pop("Registry.active")["detail"], OPAQUE)
        self.assertEqual({r["kind"] for r in rows.values()}, {"lifted"})
        self.assertEqual(len(rows), 10)
        for name, r in rows.items():
            if name != "Action.__init__":
                self.assertIn(lift.SAMPLED_PLAIN, r["divergence"], name)
        self.assertEqual(self.by["Registry.get"].state["fields"], {"_actions": "DictObj", "_history": "ListObj", "_owner": "Obj"})

    def test_the_vectors_tell_each_method_from_a_constant(self):
        for f in self.fns:
            if f.qual != "Action.__init__":
                self.assertGreater(len({repr(r) for _, r in f.vectors}), 1, f.qual)
        for name in ("Registry.get", "Registry.find", "Registry.last", "Registry.second"):
            answers = [r for _, r in self.by[name].vectors]
            self.assertTrue(any(r is None for r in answers) and any(r is not None for r in answers), name)

    def test_only_classes_of_the_tree_are_opaque_and_nothing_reads_inside_them(self):
        got = verdicts(
            "from typing import Dict, List, Optional\n\nclass A:\n    pass\n\n"
            "class R:\n    def __init__(self, a: Optional[A], xs: List[A], d: Dict[str, A], other: Optional['Elsewhere']):\n"
            "        self.a = a\n        self.xs = xs\n        self.d = d\n        self.other = other\n\n"
            "    def held(self) -> Optional[A]:\n        return self.a\n\n"
            "    def truth(self) -> bool:\n        if self.a:\n            return True\n        return False\n\n"
            "    def equal(self, b: A) -> bool:\n        return self.a == b\n\n"
            "    def member(self, b: A) -> bool:\n        return b in self.xs\n\n"
            "    def inside(self) -> int:\n        return len(self.a)\n\n"
            "    def boxed(self) -> dict:\n        return {'a': self.a}\n\n"
            "    def text(self) -> str:\n        return f'{self.a}'\n\n"
            "    def attr(self) -> str:\n        return self.a.name\n\n"
            "    def default(self, k: str) -> Optional[A]:\n        return self.d.get(k, self.a)\n\n"
            "    def foreign(self) -> bool:\n        return self.other is None\n\n"
            "    def keyed(self, k: str) -> bool:\n        return k in self.d and len(self.xs) > 0\n")
        self.assertEqual((got["R.held"]["kind"], got["R.keyed"]["kind"]), ("lifted", "lifted"))
        for name in ("truth", "equal", "member"):
            self.assertEqual(got[f"R.{name}"].get("detail"), OPAQUE, name)
        for name in ("inside", "boxed", "text", "default"):
            self.assertEqual(got[f"R.{name}"]["kind"], "residue", name)
        # A field of an instance reads as a dict key; a type from outside the tree is a plain value. Each says so.
        self.assertIn(lift.ATTR, got["R.attr"]["divergence"])
        self.assertIn(lift.PLAIN, got["R.foreign"]["divergence"])


if __name__ == "__main__":
    unittest.main()
