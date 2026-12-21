#!/usr/bin/env python3
"""Run only Workbench's committed Python fixtures against pinned source checkouts."""
import argparse
from collections import Counter
from importlib.metadata import PackageNotFoundError, version
import hashlib
import json
import os
import re
from pathlib import Path
from textwrap import indent
import shutil
import subprocess
import sys

from receipt_rules_generated import classify

CATALOG = Path(__file__).resolve().parents[1] / "fixtures/python-routes.json"
TIMEOUT = 90
ANYHOW_VERSION = "1.0.100"
TOOLS = {
    "python.py2many.rust": ("cargo", "rustc"),
    "python.py2many.cpp": ("g++",),
    "python.pytra.rs": ("rustc",),
    "python.pytra.cpp": ("g++",),
    "python.transcrypt.javascript": ("node",),
}

PY2MANY_PACKAGES = ("argparse-dataclass", "spy-ast", "tree-sitter", "tree-sitter-cpp", "tree-sitter-rust")

def package_version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def command(argv, cwd, *, pythonpath=None, source_checkout=False):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    if source_checkout:
        # py2many CI=true assumes wheel-layout imports, not a source checkout.
        env.pop("CI", None)
    env["PYTHONNOUSERSITE"] = "1"
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    argv = list(map(str, argv))
    try:
        result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=TIMEOUT)
        return {"argv": argv, "exitCode": result.returncode,
                "stdout": result.stdout.decode("utf-8", errors="replace"),
                "stderr": result.stderr.decode("utf-8", errors="replace")}
    except subprocess.TimeoutExpired as error:
        return {"argv": argv, "exitCode": None, "error": "timeout",
                "stdout": (error.stdout or b"").decode("utf-8", errors="replace"),
                "stderr": (error.stderr or b"").decode("utf-8", errors="replace")}
    except OSError as error:
        return {"argv": argv, "exitCode": None, "error": "spawn_failed",
                "stdout": "", "stderr": str(error)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prerequisite(route, donor):
    if not donor.is_dir() or not (donor / ".git").exists():
        return "skipped", f"Expected source checkout: {donor.name}"
    head = command(["git", "rev-parse", "HEAD"], donor)
    if head["exitCode"] != 0:
        return "tool_missing" if head.get("error") == "spawn_failed" else "skipped", "Cannot verify Git pin"
    if head["stdout"].strip() != route["commit"]:
        return "skipped", "Donor HEAD does not match catalog pin"
    clean = command(["git", "diff", "--quiet", "HEAD", "--"], donor)
    if clean["exitCode"] != 0:
        return "skipped", "Donor tracked content differs from pin or cannot be verified"
    missing = [tool for tool in TOOLS[route["id"]] if not shutil.which(tool)]
    if route["id"].startswith("python.py2many."):
        missing += [name for name in PY2MANY_PACKAGES if package_version(name) is None]
    if missing:
        return "tool_missing", ", ".join(missing)
    return None


def verdict(*, baseline_ok=True, translation_ok=True, compile_ok=True, run_ok=True,
            expected_stdout="", source_stdout="", target_stdout=""):
    return classify({"baseline_ok": baseline_ok, "translation_ok": translation_ok,
                     "compile_ok": compile_ok, "run_ok": run_ok, "expected_stdout": expected_stdout,
                     "source_stdout": source_stdout, "target_stdout": target_stdout})


def comparison(source, target, expected):
    return verdict(baseline_ok=source["exitCode"] == 0, run_ok=target["exitCode"] == 0,
                   expected_stdout=expected, source_stdout=source["stdout"],
                   target_stdout=target["stdout"])


def py2many_rust_manifest(entry):
    # py2many embeds Cargo metadata in a doc comment block; its shell runner assumes
    # rustfmt already ran. Read the indented metadata without formatting invalid Rust.
    code = entry.read_text(encoding="utf-8")
    block = re.search(r"(?m)^ *//! ```cargo\n([\s\S]*?)^ *//! ```[ \t]*$", code)
    if not block:
        raise ValueError("py2many did not supply its embedded Cargo manifest")
    manifest = "\n".join(re.sub(r"^ *//! ?", "", line) for line in block[1].splitlines())
    if "[package]" not in manifest:
        raise ValueError("py2many embedded Cargo manifest lacks [package]")
    manifest = manifest.replace('anyhow = "*"', f'anyhow = "={ANYHOW_VERSION}"')
    manifest = manifest.replace("[package]", '[package]\nname = "python_route_fixture"', 1)
    manifest += f'\n[workspace]\n[[bin]]\nname = "python_route_fixture"\npath = "{entry.name}"\n'
    file = entry.with_name("Cargo.toml")
    file.write_text(manifest, encoding="utf-8")
    return file


def exercise(route, donor, case, source_file, work):
    route_id = route["id"]
    family = route_id.split(".")[1]
    language = route_id.rsplit(".", 1)[-1]
    emitted = work / "emitted"
    emitted.mkdir(parents=True)
    if family == "py2many":
        # Formatting is optional; never change or fix the emitted source ourselves.
        translate = command([sys.executable, donor / "py2many.py", f"--{language}",
                             "--ignore-formatter-errors", "--outdir", emitted, source_file], work,
                            source_checkout=True)
    elif family == "pytra":
        # This pinned CLI resolves its profiles relative to the checkout.
        translate = command([sys.executable, donor / "src/pytra-cli.py", "-build", source_file,
                             "--target", language, "-o", emitted], donor)
    else:
        # Node console parent and unminified ESM; only the diagnostic can opt into -o.
        translate = command([sys.executable, "-m", "transcrypt", "-b", "-n", "-p", ".none",
                             *case.get("translatorFlags", []), "-od", emitted, source_file], work, pythonpath=donor)
    case["translation"] = translate
    case["generated"] = {str(p.relative_to(emitted)): digest(p.read_bytes())
                         for p in sorted(emitted.rglob("*")) if p.is_file()}
    suffix = {"rs": ".rs", "rust": ".rs", "cpp": ".cpp", "javascript": ".js"}[language]
    entry = emitted / (source_file.stem + suffix)
    if translate["exitCode"] != 0 or not entry.is_file():
        diagnostic = (translate["stderr"] + translate["stdout"]).lower()
        if "modulenotfounderror:" in diagnostic:
            return "tool_missing", "Translator could not import a required Python module"
        rc = ("unsupported" if any(s in diagnostic for s in (
            "astnotimplementederror", "not implemented", "unsupported node", "unsupported expression",
        )) else verdict(translation_ok=False))
        return rc, ("Translator returned failure" if translate["exitCode"] != 0
                    else "Translator did not emit the expected entry")
    executable = work / "program"
    if family == "py2many" and language == "rust":
        try:
            manifest = py2many_rust_manifest(entry)
        except ValueError as error:
            return verdict(compile_ok=False), str(error)
        build = command(["cargo", "build", "--offline", "--manifest-path", manifest,
                         "--target-dir", work / "target"], emitted)
        executable = work / "target/debug/python_route_fixture"
        case["cargoManifestSha256"] = digest(manifest.read_bytes())
    elif family == "pytra" and language == "rs":
        build = command(["rustc", "--edition=2021", entry, "-o", executable], work)
    elif language == "cpp":
        if family == "pytra":
            includes = ["-I", emitted, "-I", donor / "src", "-I", donor / "src/runtime/cpp"]
            sources = sorted(emitted.rglob("*.cpp"))
            standard = "c++20"
        else:
            includes, sources, standard = ["-I", donor], [entry], "c++17"
        build = command(["g++", f"-std={standard}", *includes, *sources, "-o", executable], work)
    else:
        (emitted / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
        build = None
    if build is not None:
        case["compile"] = build
        if (family == "py2many" and language == "rust" and build["exitCode"] != 0
                and ("no matching package named" in build["stderr"]
                     or "attempting to make an HTTP request" in build["stderr"])):
            return "tool_missing", "Cargo dependencies are absent from the offline cache"
        if build["exitCode"] != 0 or not executable.is_file():
            return verdict(compile_ok=False), ("Compiler returned failure" if build["exitCode"] != 0
                                      else "Compiler did not produce the expected program")
    case["target"] = command(["node", entry] if build is None else [executable], work)
    return comparison(case["source"], case["target"], case["expectedStdout"]), None


def trials(catalog, route_id, diagnostics):
    if not diagnostics:
        return catalog["fixtures"]
    if route_id == "python.transcrypt.javascript":
        truth = next(f for f in catalog["fixtures"] if f["id"] == "truth-index")
        return [dict(truth, variant="default", translatorFlags=[]),
                dict(truth, variant="operator-overloading", translatorFlags=["-o"])]
    arithmetic = next(f for f in catalog["fixtures"] if f["id"] == "arithmetic")
    definition, call = arithmetic["source"].rsplit("\n", 2)[:2]
    guard = 'if __name__ == "__main__":\n'
    return [
        dict(arithmetic, variant="baseline", translatorFlags=[]),
        dict(arithmetic, variant="guard-only", translatorFlags=[],
             source=definition + "\n" + guard + indent(call, "    ") + "\n"),
        dict(arithmetic, variant="guarded-main", translatorFlags=[],
             source=definition + "\n\ndef main() -> None:\n" + indent(call, "    ")
             + "\n\n" + guard + "    main()\n"),
    ]


PYTRA_PRINT_CACHE = (
    Path("test/include/east1/py/built_in/builtins.py.east1"),
    Path("src/runtime/east/built_in/io_ops.east"),
)


def prepare_pytra_print(donor, output):
    # Generate only the two missing caches, using the pinned donor CLI and source.
    # Never replace an existing cache or modify tracked donor source.
    if any((donor / path).exists() for path in PYTRA_PRINT_CACHE):
        return {"error": "Pytra cache already exists; use a fresh disposable checkout"}
    cli = [sys.executable, donor / "src/pytra-cli.py"]
    builtins, io_east = (donor / path for path in PYTRA_PRINT_CACHE)
    steps = []
    try:
        builtins.parent.mkdir(parents=True, exist_ok=True)
        io_east.parent.mkdir(parents=True, exist_ok=True)
        east1, east2 = output / "io_ops.py.east1", output / "io_ops.east2"
        for operation, src, dest in (
            ("-parse", donor / "src/include/py/pytra/built_in/builtins.py", builtins),
            ("-parse", donor / "src/pytra/built_in/io_ops.py", east1),
            ("-resolve", east1, east2),
            ("-compile", east2, io_east),
        ):
            result = command([*cli, operation, src, "-o", dest], donor)
            steps.append(result)
            if result["exitCode"] != 0 or not dest.is_file():
                return {"error": "Pytra cache generation failed", "steps": steps}
        return {"steps": steps, "generated": {str(p): digest((donor / p).read_bytes())
                                               for p in PYTRA_PRINT_CACHE}}
    except OSError as error:
        return {"error": str(error), "steps": steps}


def pytra_print_trials(catalog):
    guard = 'if __name__ == "__main__":\n'
    guarded = trials(catalog, "python.pytra.rs", True)[1]
    return [
        {"id": "literal-module", "source": "print(5)\n", "stdout": "5\n"},
        {"id": "literal-guard", "source": guard + "    print(5)\n", "stdout": "5\n"},
        {"id": "guard-without-print", "source": "def pick() -> int:\n    return 5\n" + guard
         + "    value: int = pick()\n", "stdout": ""},
        {"id": "stdout-write", "source": "import sys\n" + guard
         + '    sys.stdout.write("5\\n")\n', "stdout": "5\n"},
        {"id": "guarded-arithmetic", "source": guarded["source"], "stdout": guarded["stdout"]},
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("donors", type=Path, help="Parent of py2many, Pytra and Transcrypt Git checkouts")
    parser.add_argument("output", type=Path, help="New directory for generated evidence")
    parser.add_argument("--require-all-pass", action="store_true", help="Exit 1 unless every pair passes")
    parser.add_argument("--require-attempts", action="store_true",
                        help="Exit 1 on missing prerequisites, invalid baselines or runner errors")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--diagnostics", action="store_true",
                        help="Run fixed entry-point and Transcrypt flag controls separately")
    mode.add_argument("--pytra-print", action="store_true", help="Run fixed Pytra stdout controls only")
    mode.add_argument("--pytra-print-prepared", action="store_true",
                      help="Generate Pytra stdout support in a disposable donor checkout, then run controls")
    args = parser.parse_args()
    print_mode = args.pytra_print or args.pytra_print_prepared
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    routes = [r for r in catalog["routes"] if r["id"].startswith("python.pytra.")] if print_mode else catalog["routes"]
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sources = out / "source"
    sources.mkdir()
    baselines = {}
    cases = []
    preparation = None
    for route in routes:
        donor = args.donors.resolve() / route["donor"].split("/")[1]
        blocked = prerequisite(route, donor)
        if print_mode and not blocked:
            if args.pytra_print_prepared:
                if preparation is None:
                    preparation = prepare_pytra_print(donor, out)
                if "error" in preparation:
                    blocked = ("harness_error", preparation["error"])
            elif any((donor / p).exists() for p in PYTRA_PRINT_CACHE):
                blocked = ("harness_error", "Bare Pytra trial requires a checkout without generated print caches")
        fixtures = pytra_print_trials(catalog) if print_mode else trials(catalog, route["id"], args.diagnostics)
        for fixture in fixtures:
            variant = fixture.get("variant")
            key = (fixture["id"], variant)
            if key not in baselines:
                # Keep the filename stem identical; only source or flags should vary.
                source_dir = sources / variant if variant else sources
                source_dir.mkdir(exist_ok=True)
                source_file = source_dir / (fixture["id"].replace("-", "_") + ".py")
                data = fixture["source"].encode("utf-8")
                source_file.write_bytes(data)
                baselines[key] = (source_file, digest(data),
                                  command([sys.executable, "-I", source_file], source_dir))
            source_file, sha, source = baselines[key]
            expected = fixture["stdout"]
            case = {"route": route["id"], "fixture": fixture["id"], "sourceSha256": sha,
                    "source": source, "expectedStdout": expected}
            work = out / route["id"] / fixture["id"]
            if variant:
                case.update(variant=variant, translatorFlags=fixture["translatorFlags"])
                work /= variant
            if source["exitCode"] != 0 or source["stdout"] != expected:
                disposition, reason = verdict(baseline_ok=False), "Original Python did not match the fixture expectation"
            elif blocked:
                disposition, reason = blocked
            else:
                try:
                    disposition, reason = exercise(route, donor, case, source_file, work)
                except OSError as error:
                    disposition, reason = "harness_error", str(error)
            case["disposition"] = disposition
            if reason:
                case["reason"] = reason
            cases.append(case)

    counts = dict(Counter(case["disposition"] for case in cases))
    all_passed = bool(cases) and counts.get("pass") == len(cases)
    versions = {"python": sys.version.split()[0]}
    for tool in ("rustc", "cargo", "rustfmt", "g++", "node"):
        if shutil.which(tool):
            version = command([tool, "--version"], out)
            lines = version["stdout"].splitlines()
            versions[tool] = lines[0] if version["exitCode"] == 0 and lines else None
    versions["pythonPackages"] = {name: package_version(name) for name in (*PY2MANY_PACKAGES, "mypy")}
    incomplete = {"baseline_failed", "skipped", "tool_missing", "harness_error"}
    process_error = any(case.get(stage, {}).get("error") for case in cases
                        for stage in ("translation", "compile", "target"))
    attempts_complete = bool(cases) and not (incomplete.intersection(counts) or process_error)
    receipt = {"schema": "static.codegen-python-route-receipt/v1",
               "claim": "FINITE_FIXTURE_COMPARISON_NOT_LANGUAGE_WIDE_EQUIVALENCE",
               "catalogSha256": digest(CATALOG.read_bytes()), "versions": versions,
               "routes": routes, "pairs": len(cases), "counts": counts,
               "allPassed": all_passed, "attemptsComplete": attempts_complete, "cases": cases}
    if args.diagnostics:
        receipt["schema"] = "static.codegen-python-route-diagnostics-receipt/v1"
    if print_mode:
        receipt["schema"] = "static.codegen-pytra-print-receipt/v1"
        receipt["checkout"] = "prepared" if args.pytra_print_prepared else "bare"
        receipt["preparation"] = preparation
    filename = ("pytra-print-prepared.receipt.json" if args.pytra_print_prepared else
                "pytra-print.receipt.json" if args.pytra_print else
                "python-routes-diagnostics.receipt.json" if args.diagnostics else
                "python-routes.receipt.json")
    file = out / filename
    file.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{file}: {len(cases)} pairs, {json.dumps(counts, sort_keys=True)}")
    return int((args.require_all_pass and not all_passed)
               or (args.require_attempts and not attempts_complete))


if __name__ == "__main__":
    raise SystemExit(main())
