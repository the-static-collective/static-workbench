"""Behavior checks for generated verdicts and the rulebook's closed syntax."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PortableRulesTests(unittest.TestCase):
    def test_generated_python_replays_shared_cases(self):
        verdict = load("verdict", ROOT / "scripts/receipt_rules_generated.py")
        cases = json.loads((ROOT / "fixtures/receipt-verdict.json").read_text())
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertEqual(verdict.classify(case["facts"]), case["expected"])

    def test_unsupported_forms_are_rejected_without_emitting_code(self):
        generator = load("generator", ROOT / "scripts/portable-rules.py")
        base = json.loads((ROOT / "rules/receipt-verdict.json").read_text())
        for change in ("unbounded", "mixed_types", "unknown_field", "raw_expression"):
            with self.subTest(change=change):
                spec = json.loads(json.dumps(base))
                condition = spec["rules"][0]["all"][0]
                if change == "unbounded":
                    spec["rules"] *= 40
                elif change == "mixed_types":
                    condition["right"] = {"field": "expected_stdout"}
                elif change == "unknown_field":
                    condition["left"] = "not_defined"
                else:
                    condition["op"] = "eval"
                with self.assertRaises(ValueError):
                    generator.render(spec)


if __name__ == "__main__":
    unittest.main()
