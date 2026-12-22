import copy
import importlib.util
import itertools
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fillet", ROOT / "scripts/sofacarp-002.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
G = json.loads((ROOT / "experiments/sofacarp/graph-002.json").read_text())

class Fillet(unittest.TestCase):
    def test_routes(self):
        for bits in itertools.product((False, True), repeat=3):
            obs = dict(zip(("intake","review","lint"), bits))
            r = m.run(G, obs)
            self.assertEqual(r["status"], "CANDIDATE" if all(bits) else "HOLD")
            self.assertEqual(r, m.run(G, obs))
            self.assertEqual(r["execution_authority"], "NONE")
    def test_second_graph(self):
        g = {"schema":"sofacarp.graph/2","donor":"synthetic-control","entry":"check","nodes":{"check":{"kind":"hard_policy","yes":"done","no":"hold"},"done":{"kind":"terminal","status":"CANDIDATE"},"hold":{"kind":"terminal","status":"HOLD"}}}
        self.assertEqual(m.run(g, {"check":True})["status"], "CANDIDATE")
    def test_refusals(self):
        for field,value in (("yes","intake"),("yes","missing"),("kind","shell")):
            g = copy.deepcopy(G)
            g["nodes"]["intake"][field] = value
            with self.assertRaises(ValueError):
                m.validate(g)
        g = copy.deepcopy(G)
        g["nodes"]["orphan"] = {"kind":"terminal","status":"HOLD"}
        with self.assertRaises(ValueError):
            m.validate(g)
        for obs in ({}, {"intake":1,"review":True,"lint":True}):
            with self.assertRaises(ValueError):
                m.run(G,obs)

if __name__ == "__main__":
    unittest.main()
