"""PyFloat (UP-15): each theorem of app/src/PyFloat.lex.tex states what CPython answers."""
import unittest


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

    def test_the_model_file_names_every_theorem_of_its_row(self):
        import pathlib
        import tomllib
        root = pathlib.Path(__file__).resolve().parent.parent
        row = next(r for r in tomllib.loads((root / "model" / "ids.toml").read_text(encoding="utf-8"))["id"] if r["id"] == "UP-15")
        text = (root / "app" / "src" / "PyFloat.lex.tex").read_text(encoding="utf-8")
        for name in row["theorems"]:
            self.assertIn(f"name: {name.split('.')[1]},", text)


if __name__ == "__main__":
    unittest.main()
