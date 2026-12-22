"""Replay source evidence, then test a trusted new CLI pattern in a clean process."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from static_workbench.source_study import MAX_SOURCE_UPLOAD, read_source

# Deliberately authored, narrow target. No donor text is used as generated code.
PROGRAM = """import argparse
p = argparse.ArgumentParser(allow_abbrev=False)
p.add_argument('--show-count', action='store_true')
args = p.parse_args()
print('3' if args.show_count else 'quiet')
"""


def trial(packet):
    switch = next((p for p in packet["patterns"] if p["pattern"] == "cli.boolean-switch"), None)
    if not switch or switch["status"] != "SHARED_SHAPE_NOT_TESTED":
        return {"status": "HOLD", "reason": "NEED_TWO_STATIC_DIALECTS"}
    # Separate interpretation gate: only this reviewed pair maps to this toy pattern.
    if set(switch["variants"]) != {"argparse.switch", "click.switch"}:
        return {"status": "HOLD", "reason": "NO_REVIEWED_RULE_FOR_THIS_PAIR"}
    cases = [([], 0, "quiet"), (["--show-count"], 0, "3"),
             (["--show-count=false"], 2, ""), (["--show"], 2, "")]
    with TemporaryDirectory() as folder:
        path = Path(folder) / "new_task.py"
        path.write_text(PROGRAM, encoding="ascii")
        checks = []
        for argv, expected, stdout in cases:
            result = subprocess.run([sys.executable, "-I", str(path), *argv], cwd=folder,
                                    stdin=subprocess.DEVNULL, capture_output=True,
                                    text=True, timeout=5)
            checks.append({"argv": argv, "pass": result.returncode == expected
                           and result.stdout.strip() == stdout})
    return {"schema": "workbench.source-pattern-transfer-trial/v0",
            "status": "PASS" if all(x["pass"] for x in checks) else "MISMATCH",
            "observed_variants": switch["variants"],
            "source_file_contents": switch["distinct_file_contents"],
            "case_results": checks, "new_program_sha256": sha256(PROGRAM.encode()).hexdigest(),
            "donor_code_executed": False, "new_rule_auto_admitted": False}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source_zip", type=Path)
    args = ap.parse_args()
    with args.source_zip.open("rb") as f:
        data = f.read(MAX_SOURCE_UPLOAD + 1)
    result = trial(read_source(data, "zip")["pattern_cartridge"])
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
