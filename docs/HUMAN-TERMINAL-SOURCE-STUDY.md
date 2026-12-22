# Source Study: observation, interpretation, execution

On the local Book Study screen, drop a UTF-8 `.py` file or a small `.zip`
containing Python source. Keep ZIPs below 1 MiB compressed; only a bounded
number of bounded Python members are read. Nothing is written from an
archive to the working tree, imported, installed, or executed. No network
or LLM is needed. Unsupported files are not scanned; malformed Python
can be read as text but does not supply structure.

The local reader produces an escaped, generated EPUB snapshot for the
existing Book Study passage and manually reviewed MOTIF workflows.
Display ranges name the original source file and lines; the AST reports
use original file hashes and AST line numbers. Snapshot whitespace is
normalized by the book reader; the source hash still refers to the
original bytes. Only explicit downloads save anything. The model button
is not used for source study.

## Three branches of the experiment

1. **Language:** a closed, versioned vocabulary of observations. The initial
   two are boolean CLI switches and module entry-point guards. New
   observation classes require a deliberate change, not a file instruction.
2. **Interpreter:** bounded AST comparison. It records separate syntax
   variants and exact file/line anchors, collapses exact duplicate file
   contents for comparison, and can export a read-only pattern cartridge.
   That cartridge contains no source excerpts and grants no capability.
   Click calls count only at a supported direct module site after a unique
   top-level import with no competing static binding. Other Click-shaped
   calls remain visible and downloadable as `syntax_leads`, but do not
   add a dialect or a file to the comparison. This deliberately abstains
   on nested or conditional Click calls, including potentially valid ones.
   This is not general Python name resolution. In particular the argparse
   recognizer is unchanged, and dynamic rebinding, reachability, behavior,
   compatibility, project independence, and reuse rights are not proved.
3. **Execution:** separate trusted trial, no upload execution. For the
   reviewed Click/argparse pair, an authored target template tries the
   already-defined boolean-switch shape on a new task. The program runs in a
   clean Python subprocess against held-out checks. The selected defaults and
   limits are target policy, not inferred from donor defaults. Nothing
   automatically adds a language rule, interpreter authority, or tool.

“Shared shape” is a prompt to make a test, not a pass. This is a small
pattern recognizer with evidence, not an arbitrary code learner. Different
patterns remain separate; even a successful held-out transfer does not
turn either donor library into an executable Book Study dependency.

## Real input trial

I used two exact open-source files. Donor code is not redistributed here;
retrieve the linked files yourself and package them as a ZIP if you want to
replay. The proof verified the fetched blob IDs.

- [Click 8.3.1, repo example](https://github.com/pallets/click/blob/8.3.1/examples/repo/repo.py), blob `b773f3ae7ba950e9b5925bc3adb380f4eb1de7d1`.
- [CPython 3.13.5, venv](https://github.com/python/cpython/blob/v3.13.5/Lib/venv/__init__.py), blob `f7a6d2614018c5c28c75479f751c4d65f6bdcc06`.

[Recorded receipt](receipts/source-study-001.json).

They both declare CLI switches using different syntax. The independent
new `--show-count` specimen passed all four cases: omitted flag, full
flag, bad value, and disallowed abbreviated name.

```sh
PYTHONPATH=. python scripts/source_pattern_trial.py path/to/two-source-files.zip
```

## Counterexample: same spelling, different binding

[Regression fixture](../tests/fixtures/source-study/shadowed-click.py) and
[before/after receipt](receipts/source-study-002.json). The function's
`click` argument shadows the imported name. The original scanner counted
it as a second dialect beside real argparse and let the separate trusted
trial run. The revised scanner leaves the call visible at its original
line, but excludes it from comparison: argparse stands alone and the trial
does not run. The real Click and CPython controls still qualify and the
same four trusted target checks still pass. Neither scanner runs donor code.
The fixture is retained with its expected decision so the next pass can
challenge this rule without changing the execution checks.

This experiment is local only.
