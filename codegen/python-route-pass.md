# Python translation route pass

Five shared Python programs are the finite comparison set. They cover integer arithmetic, a branch, a bounded loop, string concatenation, and truthiness with a negative index. The runner executes the original Python source, uses the pinned donor to emit its target, compiles or interprets the target, then compares exit status and stdout with both Python and the fixture expectation. Unavailable tools, skipped checkouts, unsupported constructs, translation or compile failures, runtime failures, behavior mismatches, and passes have distinct dispositions. No skip is a pass.

## Pinned candidates

| Route | Source pin | Target/runtime |
|---|---|---|
| py2many → Rust | `py2many/py2many@937d999ad29161b4e0a0f6d88ace16cfd42b05e2` | Rust; compiler/runtime prerequisites |
| py2many → C++ | `py2many/py2many@937d999ad29161b4e0a0f6d88ace16cfd42b05e2` | C++17 |
| Pytra → Rust | `yaneurao/Pytra@9f341e04fefd8eacac1081c59e80f4042ee80a6f` | Rust plus Pytra runtime |
| Pytra → C++ | `yaneurao/Pytra@9f341e04fefd8eacac1081c59e80f4042ee80a6f` | C++ plus Pytra runtime |
| Transcrypt → JavaScript | `TranscryptOrg/Transcrypt@32b216bcd3cb08c81645528c1a108a78be0b2325` | JavaScript plus Transcrypt runtime |

Pins are source snapshots, not endorsements of every advertised backend. In particular, tests that skip targets after compiler failure do not count as differential passes. The truth/index case checks semantics that simple integer demos miss.

The Python route catalog is in `fixtures/python-routes.json`. These remain candidate Human Terminal capabilities; a finite receipt is evidence for specific cases, not a promotion or a general-purpose execution interface. Compilation-to-native projects such as Cython, mypyc, or Codon form a separate task family from source-to-source translation.

## Run the comparison

Use Python 3.12, Node, Cargo/rustc and g++. Check out the three source pins above as
`.compat/py2many`, `.compat/Pytra`, and `.compat/Transcrypt`. Use writable checkouts:
Pytra generates intermediate files under its own ignored work directory. The runner
rejects wrong pins and tracked modifications, and has no arbitrary-source argument.

```sh
python -m pip install -r codegen/python-route-requirements.txt
python codegen/scripts/python-route-trial.py .compat outputs/codegen-python --require-attempts
```

For every route × fixture, `python-routes.receipt.json` records baseline, translation,
compilation (when applicable), target execution, and the final disposition. It also
records the Git pins, source/output digests, and local tool versions. Use a fresh output
directory for each run. For py2many Rust, the adapter reads the embedded Cargo metadata
even when its indentation was not formatted, builds offline, and compiles the emitted
Rust without rewriting it. Pytra uses its pinned runtime; Transcrypt runs in Node with
its generated runtime and default semantic options.

`--require-attempts` fails on infrastructure gaps or invalid baselines but does not
hide expected compiler or behavior failures. Use `--require-all-pass` if a caller needs
all 25 cases to pass. Both write the receipt before returning status. The dedicated CI
job archives that receipt even if the run is incomplete.

## First measured result

| Route | Pass | Compile failure | Behavior mismatch |
|---|---:|---:|---:|
| py2many → Rust | 0 | 5 | 0 |
| py2many → C++ | 0 | 5 | 0 |
| Pytra → Rust | 0 | 0 | 5 |
| Pytra → C++ | 0 | 0 | 5 |
| Transcrypt → JavaScript | 4 | 0 | 1 |

All 25 pairs were attempted with Python 3.12.16, Rust 1.100.1, GCC 14.2.0,
and Node 24.24.0. In the native routes, module-level Python `print` led to invalid
module-scope output in py2many, or empty stdout from the compiled Pytra programs.
Transcrypt produced `None` instead of `3` for the combined truthiness/negative-index
fixture. The fixture set was not adapted to get passing results.

## Broader language network

Treat each supported conversion as an independently tested directed edge. Haxe and Fable are source-language hubs with multiple output targets; C2Rust is a specialized C-to-Rust migration tool. A path composed from multiple translators is a new route and needs end-to-end behavior evidence; edge availability does not establish arbitrary-language transitivity.


## Iteration 2: change one thing at a time

The original 25-pair run is unchanged. Run the separate 14-pair diagnostic
against the same donor pins to reproduce the entry-point and flag comparison:

```sh
cargo info anyhow@1.0.100
python codegen/scripts/python-route-trial.py .compat outputs/codegen-python-diagnostics --require-attempts --diagnostics
```

The diagnostic rechecks arithmetic at module scope and runs it with a
`__main__` guard and with a guarded `main()` function. All three CPython
controls must still print `5`. Transcrypt receives the exact same
truth-index source twice; the only compiler flag difference is `-o`.
The Rust adapter pins py2many's emitted wildcard `anyhow` dependency before
its offline build. An absent dependency is a prerequisite failure, not a
compiler verdict. No emitted source is edited. The diagnostic receipt is
archived alongside, not in place of, the baseline.

| Native arithmetic route | Module scope | Guard only | Guarded `main()` |
|---|---|---|---|
| py2many → Rust | Compile failure | Pass | Pass |
| py2many → C++ | Compile failure | Pass | Pass |
| Pytra → Rust | Empty stdout | Unresolved `print` | Unresolved `print` |
| Pytra → C++ | Empty stdout | Unresolved `print` | Unresolved `print` |

Transcrypt default emitted `None`; enabling `-o` emitted the expected `3`.
Overall: five passes, six compile failures, and three stdout mismatches
out of 14 attempts. The smallest verified change for py2many arithmetic
is the guard, not a new function. For Pytra the next control should isolate
numeric output/builtin resolution from arithmetic instead of trying more entry shapes.
These results do not promote any route or justify changing a default flag.

## Iteration 3: Pytra print on a fresh checkout

Use a fresh, disposable checkout at the catalog pin. Run the bare probes first;
the second command writes two ignored cache files to that checkout and refuses
to overwrite an existing cache. Run the historical trials before preparing
Pytra, or use a separate checkout for them.

```sh
python codegen/scripts/python-route-trial.py .compat outputs/pytra-print --require-attempts --pytra-print
python codegen/scripts/python-route-trial.py .compat outputs/pytra-print-prepared --require-attempts --pytra-print-prepared
```

A fresh checkout lacks the generated builtin registry read from
`test/include/east1/py/built_in/builtins.py.east1`. In the linked IR,
guarded `print(5)` remained an ordinary call with no runtime binding;
the emitters produced `print` in Rust and `::print` in C++. Generating
the registry from its checked-in declaration maps the call to `py_print`,
but the linker then needs `src/runtime/east/built_in/io_ops.east`. The
prepared mode builds both files with the pinned Pytra CLI, using its own
declarations and runtime source. It patches neither upstream nor generated
target source; the receipt records the setup commands and generated digests.

| Probe (same outcome in both targets) | Bare checkout | Prepared checkout |
|---|---|---|
| Module-scope `print(5)` | Empty stdout | Empty stdout |
| Guarded `print(5)` | Unresolved `print` | Prints `5` |
| Guarded function call and assignment, no print | Pass | Pass |
| Guarded `sys.stdout.write` | Missing `sys` runtime IR | Missing `sys` runtime IR |
| Guarded original arithmetic | Unresolved `print` | Prints `5` |

Result: two passes on the bare checkout, six after preparation, with identical
fixture sources. This is a verified setup fix for the guarded print path,
not a claim about module-scope execution, all stdout APIs, or language-wide parity.
