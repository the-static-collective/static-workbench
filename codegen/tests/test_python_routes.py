"""The runner must never turn unavailable or divergent behavior into a pass."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/python-route-trial.py"


spec = importlib.util.spec_from_file_location("python_route_trial", SCRIPT)
trial = importlib.util.module_from_spec(spec)
with patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
    spec.loader.exec_module(trial)


class PythonRouteTests(unittest.TestCase):
    def test_rust_manifest_adapts_indented_doc_comments_without_editing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            entry = base / "entry.rs"
            emitted = '        //! ```cargo\n        //! [package]\n        //! edition = "2021"\n        //! [dependencies]\n        //! anyhow = "*"\n        //! ```\nfn main() {}\n'
            entry.write_text(emitted)
            manifest = trial.py2many_rust_manifest(entry).read_text()
            self.assertIn('edition = "2021"', manifest)
            self.assertIn('path = "entry.rs"', manifest)
            self.assertIn('anyhow = "=1.0.100"', manifest)
            self.assertNotIn("//!", manifest)
            self.assertEqual(entry.read_text(), emitted)

    def test_direct_checkout_can_avoid_donor_packaged_ci_mode(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"CI": "true"}):
            argv = [sys.executable, "-c", "import os; print(os.getenv('CI'))"]
            self.assertEqual(trial.command(argv, directory)["stdout"], "true\n")
            self.assertEqual(trial.command(argv, directory, source_checkout=True)["stdout"], "None\n")

    def test_equality_checks_stdout_and_exit_code(self):
        source = {"exitCode": 0, "stdout": "3\n"}
        self.assertEqual(trial.comparison(source, source, "3\n"), "pass")
        self.assertEqual(trial.comparison(source, {"exitCode": 0, "stdout": ""}, "3\n"), "mismatch")
        self.assertEqual(trial.comparison(source, {"exitCode": 1, "stdout": "3\n"}, "3\n"), "runtime_failed")

    def test_diagnostics_pair_controls_without_replacing_the_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            result = subprocess.run(
                [sys.executable, SCRIPT, base / "missing", base / "receipt", "--diagnostics"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            d = json.loads((base / "receipt/python-routes-diagnostics.receipt.json").read_text())
            self.assertEqual(d["pairs"], 14)
            rust = [c for c in d["cases"] if c["route"] == "python.py2many.rust"]
            self.assertEqual([c["variant"] for c in rust], ["baseline", "guard-only", "guarded-main"])
            self.assertEqual([c["source"]["stdout"] for c in rust], ["5\n"] * 3)
            js = [c for c in d["cases"] if c["route"] == "python.transcrypt.javascript"]
            self.assertEqual([c["variant"] for c in js], ["default", "operator-overloading"])
            self.assertEqual(js[0]["sourceSha256"], js[1]["sourceSha256"])
            self.assertEqual([c["translatorFlags"] for c in js], [[], ["-o"]])

    def test_print_diagnostics_only_run_pytra(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            result = subprocess.run(
                [sys.executable, SCRIPT, base / "missing", base / "receipt", "--pytra-print"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            d = json.loads((base / "receipt/pytra-print.receipt.json").read_text())
            self.assertEqual({c["route"] for c in d["cases"]}, {"python.pytra.rs", "python.pytra.cpp"})
            self.assertEqual(d["pairs"], 10)
            first = d["cases"][:5]
            self.assertEqual([c["fixture"] for c in first],
                             ["literal-module", "literal-guard", "guard-without-print", "stdout-write", "guarded-arithmetic"])
            self.assertEqual([c["source"]["stdout"] for c in first], ["5\n", "5\n", "", "5\n", "5\n"])

    def test_preparation_refuses_to_overwrite_a_disposable_checkouts_existing_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            donor = Path(directory)
            cached = donor / "test/include/east1/py/built_in/builtins.py.east1"
            cached.parent.mkdir(parents=True)
            cached.write_text("existing")
            result = trial.prepare_pytra_print(donor, donor)
            self.assertIn("already exists", result["error"])
            self.assertEqual(cached.read_text(), "existing")

    def test_missing_checkouts_still_count_all_pairs_and_fail_strict_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            result = subprocess.run(
                [sys.executable, SCRIPT, base / "missing", base / "receipt", "--require-all-pass"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            receipt = json.loads((base / "receipt" / "python-routes.receipt.json").read_text())
            self.assertEqual(receipt["pairs"], 25)
            self.assertEqual(receipt["counts"], {"skipped": 25})
            self.assertFalse(receipt["allPassed"])
            self.assertFalse(receipt["attemptsComplete"])
            self.assertEqual([case["source"]["stdout"] for case in receipt["cases"][:5]],
                             ["5\n", "0\n", "6\n", "Hello carp\n", "3\n"])
            self.assertFalse(any("target" in case for case in receipt["cases"]))


if __name__ == "__main__":
    unittest.main()
