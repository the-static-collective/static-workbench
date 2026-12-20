# Human Terminal — duplicate books and return

This slice extends the Workbench-owned Living Lexicon. Type `find duplicate books except PDFs`, choose a folder, review matching/excluded file counts and bytes, and run locally. Scope and comma-separated extension exclusions are editable. “Books” means the existing extension filter, not title recognition.

Results group matching size/SHA-256 fingerprints and expand to relative paths. Different editions/formats are not recognized as the same title. Comparison lists added, missing, changed and unchanged paths. JSON remains inspectable.

Download a completed receipt, then open it on a later visit and select today's folder. Import restores scope/exclusions and proposes a fresh comparison; it does not execute anything or restore filesystem access. Imported inventories are unverified user-supplied baselines. The receipt includes original request, engine format version, resolved steps/scope/exclusions, selection totals, completion time and primary manifest. It contains relative filenames and fingerprints, so share it deliberately. It does not contain file contents or attest authorship.

A run snapshots its request and controls. The request field remains editable; the active request stays visible. Progress counts completed file reads, with bytes. Cancel takes effect after the current file digest returns; cancelled/failed work never enables export as a completed receipt. No interrupted-run resume is claimed.

Browser limits remain 5,000 matching files per collection, 32 MiB per hashed file and 256 MiB total bytes read. Preflight checks run before digesting. Imports are limited to 16 MiB. Exclusions accept extension names, not arbitrary predicates. No matching files is an explicit adjustment state.

## Validation receipt — 2026-12-20

- Source syntax compiled successfully in the available V8 JavaScript runtime.
- Five new core tests passed in V8: exclusion interpretation; receipt/next-collection roundtrip; preflight refusal before reads; cancellation; progress and malformed baseline rejection. Digests used deterministic fixtures, not real cryptography.
- A minimal DOM simulation passed grouped output, filenames rendered as text, request editing during execution, export/import, next-day comparison, cancellation and malformed import.
- Tests are appended to `tests/living_lexicon.test.cjs`, which existing CI invokes with `node --test tests/living_lexicon.test.cjs`. Existing real SHA-256 tests are retained.
- Not run here: Node test runner, real browser/Web Crypto/filesystem picker, pytest, Static OS Python build, CANNON integration, device or cold/offline field acceptance. The Windows shell setup was cancelled by the execution host (ShellExecuteExW 1223); node_repl reported no usable CODEX_CLI_PATH.

## Field acceptance

Run the existing focused Node tests and README examples, then pytest. Build the portable page against the exact new Workbench commit. In a real browser choose a small folder with two identical EPUBs, an excluded PDF and a distinct EPUB. Export a receipt; reopen it, choose a folder with an added file, changed file and missing path, and inspect all three groups. Cancel a read and confirm no completed receipt export. Record browser/version and exact source revisions. No merge, installation or field-proof claim follows from this change alone.
