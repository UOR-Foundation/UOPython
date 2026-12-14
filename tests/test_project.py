"""uopython project and check: any Python source becomes a complete Prism project, and drift from the source shows."""
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import __main__ as cli  # noqa: E402

APP = "\\begin{lexlean}{App}\n\\importmodule{Lifted7}\n\\title{Text application model}\n"


class Project(unittest.TestCase):
    def test_project_writes_the_runtime_and_the_lift_and_check_sees_drift(self):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d)
            (out / "prism.toml").write_text("")          # a project already: init is not run
            (out / "app/src").mkdir(parents=True)
            (out / "app/src/App.lex.tex").write_text(APP)
            (out / "app/src/Lifted7.lex.tex").write_text("left over")
            rows, theorems = cli.project(ROOT / "model/tries.py", out)
            self.assertTrue(theorems)
            for name in ("PyInt", "PyStr", "PyFloat", "PyValue"):
                self.assertEqual((out / f"app/src/{name}.lex.tex").read_text(encoding="utf-8"),
                                 (ROOT / f"src/uopython/runtime/{name}.lex.tex").read_text(encoding="utf-8"))
            self.assertFalse((out / "app/src/Lifted7.lex.tex").exists())
            app = (out / "app/src/App.lex.tex").read_text(encoding="utf-8")
            self.assertEqual(app.count("\\importmodule{Lifted}"), 1)
            self.assertNotIn("Lifted7", app)
            self.assertEqual(cli.check(ROOT / "model/tries.py", out), [])
            (out / "app/src/Lifted.lex.tex").write_text("changed")
            self.assertEqual(cli.check(ROOT / "model/tries.py", out), ["differs: app/src/Lifted.lex.tex"])

    def test_the_repository_carries_the_runtime_models_it_ships(self):
        for f in (ROOT / "src/uopython/runtime").glob("*.lex.tex"):
            self.assertEqual((ROOT / "app/src" / f.name).read_bytes(), f.read_bytes())


if __name__ == "__main__":
    unittest.main()
