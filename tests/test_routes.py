"""The Python router and the LexLean model answer every vector of model/routes.toml alike (UP-01..UP-08)."""
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from uopython import routes  # noqa: E402


class Routes(unittest.TestCase):
    def setUp(self):
        self.table, self.requests = routes.load()

    def test_model_is_the_generation_of_the_register(self):
        text = (ROOT / "app/src/Routes.lex.tex").read_text(encoding="utf-8")
        vectors, _ = routes.vector_theorems(self.table, self.requests)
        self.assertEqual(text, routes.model_text(self.table).replace("VECTORS", vectors))

    def test_vector_theorems_state_the_router_answers(self):
        text = (ROOT / "app/src/Routes.lex.tex").read_text(encoding="utf-8")
        stated = re.findall(r"statement: \(\(dispatch 0x([0-9a-f]*)\) = 0x([0-9a-f]*)\)", text)
        self.assertEqual(len(stated), len(self.requests))
        for (req, resp), q in zip(stated, self.requests):
            self.assertEqual(bytes.fromhex(req), q)
            self.assertEqual(bytes.fromhex(resp), routes.answer(self.table, q))

    def test_every_fact_routes_home_and_pairs_are_refused(self):
        for r in self.table:
            self.assertTrue(routes.answer(self.table, r["python_fact"].encode()).startswith(f"route {r['id']}\n".encode()))
            for o in self.table:
                if o["id"] != r["id"]:
                    got = routes.answer(self.table, f"{r['python_fact']}\n{o['python_fact']}".encode())
                    self.assertTrue(got.startswith(b"refused ambiguous\n"))


if __name__ == "__main__":
    unittest.main()
