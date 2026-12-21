# Human Terminal — goal to verification worksheet

Choose **Verify a backup**, **Review collection changes**, or **Find duplicate files**. The definition of done is visible before running. A backup request prioritizes missing reference content; a change-review request prioritizes changed content; duplicate discovery uses its existing deterministic file route and worksheet without invoking comparison reasoning.

“Verify my backup”, “review changes” and “find duplicate files” are supported bounded requests. Goal selection is editable. Unsupported requests and change/negation clarification remain explicit. Selecting a goal does not run anything; **Run locally** still starts file reads. An existing result keeps the goal selected for that run even when the next request is edited.

## Use

1. For backup/change review, open an earlier receipt or select a reference folder. Select the current folder: for backup verification this is the backup being checked against the reference.
2. Inspect scope, exclusions and definition of done, then run locally.
3. Review the verification worksheet. Add review marks and notes. Missing/changed backup records keep manifest criteria unmet even if every review box is checked. Extra backup files are allowed.
4. **Download worksheet** saves both manifest snapshots, the goal and self-recorded reviews as JSON. It works offline.
5. Reopen that JSON through **Open receipt or worksheet** to recover the record and notes. Derived labels/counts/assessment are recomputed from its manifests. It remains a saved record, not fresh verification. Running against selected files again starts a fresh worksheet with review marks reset.
6. **Prepare verification files locally** uses the configured Workbench host and the original JAR-VIS renderer. Choose a checklist TXT, populated CSV tracker, or printable HTML page to download. An unavailable renderer leaves the worksheet and JSON download usable.

No file is copied, deleted or repaired by the worksheet. Manifest matching does not prove physical recoverability; the backup worksheet includes a separate place to record restore/readability checks. Recorded completion is explicitly self-recorded review plus manifest criteria, never independent certification.

## Existing code reused

Workbench supplies the new collection-specific contracts and facts. The host invokes the unmodified pure `renderWorkSpec` function from JAR-VIS `src/motif-goal-workpacket.mjs` at commit `f35e68e68fa23b7ed61b5a984d3709148ec372aa`. Its three static import dependencies are also checked against their exact Git blobs before loading. No upstream goal interpreter is asked to understand an unsupported collection domain. Only checklist/CSV/HTML artifacts are exposed; no message handoff is requested.

Set `STATIC_WORKBENCH_JARVIS_WORKPACKET_ROOT` before starting Workbench to a directory containing the exact four modules under `src/`: `motif-goal-workpacket.mjs`, `motif-composable-goals.mjs`, `motif-goal-examples.mjs`, and `motif-human-goal.mjs`. It falls back to `STATIC_WORKBENCH_JARVIS_ROOT` when that directory contains the matching modules. These modules live on a different JAR-VIS branch from the reasoning bridge; keep separate checkouts or preserve both exact sets of files. No merge of those branches is required.

The worksheet POST uses the existing loopback session/origin guard. The browser sends its explicitly prepared worksheet to the local host; file contents are not included. Request JSON is bounded to 32 MiB and generated artifacts to 16 MiB. The existing renderer keeps its own per-artifact template limits; the populated tracker is separately bounded. CSV fields with spreadsheet formula prefixes are neutralized, and the donor renderer escapes HTML. A changed note during rendering invalidates the pending files and requires preparation again.

## Evidence and limits

Node tests cover goal-dependent routing, backup extras/missing/changed/size inconsistencies, tampered worksheet facts, notes/re-entry, stale review reset, CSV cells, the exact original renderer, changed donor rejection, and UI export/import with the native renderer. Existing receipt/reasoning tests remain in place. FastAPI integration tests exercise guarded work-packet preparation against the pinned donor in CI. See the PR for actual run results.

The UI scenarios use a minimal DOM simulation; a real Human Terminal browser/folder-picker field run remains separate. No broad natural-language understanding, automatic task completion, background execution, deployment or merge is claimed.

## Next step, not a score

The worksheet now points to one action and lets you jump straight to the relevant
check or notes. It asks about scope first. For backup verification, the next
blocking missing or changed path still wins after all review boxes are checked;
it is never converted into a pass by a checkbox. Once comparisons and reviews
allow it, it suggests downloading the record, not certifying the backup.
The printable packet includes the same next step. Reopening a worksheet
recomputes it from accepted receipts and review records, not from saved advice.

The action is chosen by `codegen/rules/worksheet-next.json`. The same rulebook
generates Python, TypeScript, Rust, and a small inline browser function so
offline use needs no extra file. The parity check exercises all 16 combinations
of the four decision facts, including overlapping blockers, and retains the
full decision table as a CI artifact. Paths, labels, and trust remain the
Workbench adapter’s responsibility; the rule neither performs a filesystem
operation nor claims independent verification.
