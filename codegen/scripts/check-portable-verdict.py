#!/usr/bin/env python3
"""Replay visible receipt facts through Python, TypeScript, and compiled Rust."""
import argparse
import json
from itertools import product
from pathlib import Path
import shutil
import subprocess
import tempfile

import receipt_rules_generated
import worksheet_rules_generated

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {"baseline_failed", "translation_failed", "compile_failed", "runtime_failed", "pass", "mismatch"}
NON_RULE_STATUSES = {"unsupported", "tool_missing", "skipped", "harness_error"}


def from_receipt(case):
    expected = case["expectedStdout"]
    source = case["source"]
    return {
        "baseline_ok": source["exitCode"] == 0 and source["stdout"] == expected,
        "translation_ok": case.get("translation", {"exitCode": 0})["exitCode"] == 0
        and case.get("reason") != "Translator did not emit the expected entry",
        "compile_ok": case.get("compile", {"exitCode": 0})["exitCode"] == 0
        and case.get("reason") != "Compiler did not produce the expected program",
        "run_ok": case.get("target", {}).get("exitCode") == 0,
        "expected_stdout": expected,
        "source_stdout": source["stdout"],
        "target_stdout": case.get("target", {}).get("stdout", ""),
    }


def command(args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, timeout=90, text=True, encoding="utf-8",
                          stdout=subprocess.PIPE).stdout


def rust_value(value):
    if type(value) is bool:
        return str(value).lower()
    # Fixture stdout is data, not Rust syntax, even for quotes, controls or CRLF.
    octets = ", ".join(str(b) for b in value.encode("utf-8"))
    return f"std::str::from_utf8(&[{octets}]).unwrap()"


def check(cases, compiler, *, worksheet=False):
    stem = "worksheet_rules" if worksheet else "receipt_rules"
    module = worksheet_rules_generated if worksheet else receipt_rules_generated
    payloads = [c["facts"] for c in cases]
    fields = module.Facts.__annotations__
    for case, payload in zip(cases, payloads):
        if (not isinstance(payload, dict) or payload.keys() != fields.keys()
                or any(type(payload[key]) is not kind for key, kind in fields.items())):
            raise ValueError(f"{case['id']}: facts do not match the generated record")
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        shutil.copyfile(ROOT / f"generated/{stem}.mts", work / "receipt_rules.mts")
        shutil.copyfile(ROOT / f"generated/{stem}.rs", work / "receipt_rules.rs")
        command([compiler, "--strict", "--noEmit", "--target", "ES2022", "receipt_rules.mts"], work)
        (work / "facts.json").write_text(json.dumps(payloads), encoding="utf-8")
        (work / "replay.mts").write_text(
            'import {readFileSync} from "node:fs";\n'
            'import {classify} from "./receipt_rules.mts";\n'
            'for (const facts of JSON.parse(readFileSync("facts.json", "utf8"))) '
            'console.log(classify(facts));\n', encoding="utf-8",
        )
        ts = command(["node", "replay.mts"], work).splitlines()
        constructs = ["mod receipt_rules;", "fn main() {"]
        for facts in payloads:
            members = ", ".join(f"f_{k}: {rust_value(v)}" for k, v in facts.items())
            constructs.append('    println!("{}", receipt_rules::classify(&receipt_rules::Facts { '
                              + members + " }));")
        constructs.append("}")
        (work / "replay.rs").write_text("\n".join(constructs) + "\n", encoding="utf-8")
        command(["rustc", "--edition=2021", "replay.rs", "-o", "replay"], work)
        rust = command([str(work / "replay")], work).splitlines()
    python = [module.classify(c) for c in payloads]
    for language, actual in (("Python", python), ("TypeScript", ts), ("Rust", rust)):
        if len(actual) != len(cases):
            raise ValueError(f"{language} returned {len(actual)} verdicts for {len(cases)} cases")
        for case, got in zip(cases, actual):
            if got != case["expected"]:
                raise ValueError(f"{language}: {case['id']}: expected {case['expected']}, got {got}")
    return [{"id": c["id"], "verdict": v} for c, v in zip(cases, python)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsc", required=True, type=lambda x: str(Path(x).resolve()))
    parser.add_argument("--receipt", action="append", default=[], type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New evidence JSON file")
    parser.add_argument("--worksheet", action="store_true", help="Check the complete worksheet decision table")
    args = parser.parse_args()
    if args.worksheet and args.receipt:
        parser.error("Translation receipts cannot be used for worksheet parity")
    fixture = "worksheet-next" if args.worksheet else "receipt-verdict"
    cases = json.loads((ROOT / f"fixtures/{fixture}.json").read_text(encoding="utf-8"))
    hand_written = len(cases)
    omitted = []
    for path in args.receipt:
        receipt = json.loads(path.read_text(encoding="utf-8"))
        for i, case in enumerate(receipt["cases"]):
            status = case["disposition"]
            label = f"{path.name}:{i}:{case['route']}:{case['fixture']}"
            if status in NON_RULE_STATUSES:
                omitted.append({"id": label, "verdict": status})
                continue
            if status not in STATUSES:
                raise ValueError(f"{label}: unknown disposition {status}")
            cases.append({"id": label, "facts": from_receipt(case), "expected": status})
    if args.worksheet:
        fields = sorted(worksheet_rules_generated.Facts.__annotations__)
        observed = {tuple(c["facts"][field] for field in fields) for c in cases}
        required = set(product((False, True), repeat=len(fields)))
        if observed != required or len(cases) != len(required):
            raise ValueError("Worksheet parity requires one fixture for each boolean combination")
    verdicts = check(cases, args.tsc, worksheet=args.worksheet)
    if args.worksheet:
        for c, row in zip(cases, verdicts):
            row["facts"] = c["facts"]
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps({"schema": "static.receipt-verdict-parity/v1",
                                 "rulebook": fixture,
                                 "runtimes": ["Python", "TypeScript (Node)", "Rust"],
                                 "handwritten": hand_written, "replayed": len(cases) - hand_written,
                                 "outsideRulebook": omitted, "cases": verdicts}, indent=2) + "\n")
    print(f"All three runtimes matched {len(cases)} {fixture} verdicts "
          f"({hand_written} shared fixtures, {len(cases) - hand_written} receipt replays).")


if __name__ == "__main__":
    main()
