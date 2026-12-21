# Human Terminal code instruments — first two executable trials

Source owner: Static Workbench. Research ancestry: ALEX CODEGEN-COMMONS-001. This adds two source-pinned CLI adapters and a real-tool CI job. It does not register a general arbitrary-code execution endpoint in Human Terminal.

## 1. Reviewed schemas to TypeScript and Rust

Schemas cover the structural receipt and collection-worksheet formats from the current Human Terminal source. They are reviewed definitions, not inferred from samples. Runtime invariants such as duplicate-path detection, recomputed assessment, matching scopes and authority remain enforced by the existing runtime; generated models do not replace those checks. Receipt metadata not yet explicitly modeled remains permitted additional data.

The adapter uses unmodified quicktype core from `glideapps/quicktype@c39af7d303b025280e2668a1b2d29913093593c9` (Apache-2.0). Install its committed dependency graph and build its core, then run:

```sh
node codegen/scripts/schema-generate.mjs /path/to/quicktype NEW_OUTPUT_DIRECTORY
```

It validates accepted/rejected synthetic records with Ajv, generates each model twice, requires identical output, and records schema/output digests, source commit and runtime version. CI typechecks TypeScript and compiles/deserializes the generated Rust models. Generated files and the receipt are retained as CI artifacts. External schema references are refused for this first instrument.

## 2. Strict TypeScript to Rust

The adapter imports the original `compileEntry` and Cargo harness from `HoodieCollin/typescript-to-rust@edc189201954ff29416ea760f701cc42ba70a221` (MIT OR Apache-2.0; LICENSE-MIT inspected). It runs only the five committed programs: arithmetic, boolean return, conditional branch, string concatenation and a bounded array sum. No new translator is implemented.

```sh
bun codegen/scripts/translation-trial.ts /path/to/typescript-to-rust NEW_OUTPUT_DIRECTORY
```

Requirements: the donor's frozen Bun dependencies, Bun, Cargo, rustc and rustfmt. CI provisions these without modifying the user's global toolchains. The original harness writes scratch sources into its disposable donor oracle crate. Compilation may acquire Cargo dependencies; use an isolated test checkout. Generated Rust is formatted, compiled and executed, with stdout/exit observations compared to source execution and explicit expected results. Eval/prototype specimens must be rejected without executing them. A receipt retains versions, exact inputs, outputs, diagnostics and the finite comparison disposition. Matching these fixtures is not language-wide equivalence.

The adapters require matching donor HEADs and unchanged source/lock inputs, refuse existing output directories, and never overwrite a project. Determinism is checked for repeated generation/translation within the recorded environment; timestamps are omitted from receipts. Compiled outputs and diagnostics remain separate from upstream descriptions.

## Validation

`node --test codegen/tests/*.test.mjs` exercises adapter/schema boundaries without external tools. The dedicated `codegen.yml` workflow builds the actual upstream tools, verifies both slices and uploads `human-terminal-codegen-evidence` even on failure. See the PR for observed run results. The local Windows machine currently has Node/npm but no Bun/Cargo/Rust, so those runs require the pinned CI job or an explicitly prepared local toolchain.

Next integration: after these fixed trials pass, expose their narrowly defined inputs/outputs through the existing Workbench host and task-goal UI. ALEX retains source research, LOADOUT selects task-relevant instruments, and Human Terminal presents results. No automatic admission, source rewriting, installation, merge or deployment is performed by these adapters.

The [Python translation route pass](python-route-pass.md) runs 25 fixed source/target
comparisons and emits a receipt for the passes and failures alike.

## Portable receipt rules

`rules/receipt-verdict.json` owns behavior, not just field shapes. It is an
ordered list of typed comparisons over one flat record; the first matching
branch wins. Version 1 accepts boolean and string fields, same-type
equality/inequality, conjunction, and a default verdict. It limits evaluation
to 32 rules of up to eight comparisons each. It emits branches directly;
no general loops, arithmetic, imports, calls, or pasted expression strings are
accepted. Invalid rulebooks get a validation error before any source is written.

The generated Python function is used by the live Python route trial. The
adapter supplies stage facts, and retains separate infrastructure dispositions
such as `unsupported`, `skipped`, and `tool_missing`. A failed stage outranks
stdout equality. Stdout comparison is exact after existing UTF-8 decoding:
no trimming, newline conversion, or Unicode normalization. TypeScript and Rust
are tested reusable outputs, not yet bindings in the Human Terminal UI.

```sh
python codegen/scripts/portable-rules.py          # fail if checked-in outputs drift
python codegen/scripts/portable-rules.py --write  # after editing the rulebook
python codegen/scripts/check-portable-verdict.py --tsc /path/to/tsc \
  --receipt outputs/codegen-python/python-routes.receipt.json \
  --output portable-verdict.receipt.json
```

Replays accept optional repeated `--receipt` arguments. The parity runner
strict-typechecks TypeScript, executes it with Node 24, compiles and executes
Rust, and compares every output with both Python and its expected verdict.
The dedicated job replays all four Python-route receipts alongside the fixed
edge-case suite. Quicktype remains the structural model generator, not the
source of these behavioral rules.

The second rulebook, `rules/worksheet-next.json`, drives the worksheet’s
single next action in the UI and printable packet. The embedded browser
function is generated in place to preserve standalone use, and is checked
for drift with the other outputs. Run the exhaustive decision-table check:

```sh
python codegen/scripts/check-portable-verdict.py --worksheet --tsc /path/to/tsc --output worksheet-next.receipt.json
```
