# Human Terminal — local comparison reasoning

The Human Terminal return loop now has **Suggest next check locally**. After opening an earlier receipt and comparing today's selected folder, the button invokes the existing JAR-VIS/MOTIF bridge through the local Workbench host. The comparison remains available if reasoning cannot run.

## Setup once

Use the Workbench source branch for this change. Provide a local JAR-VIS checkout containing the exact three files from commit `20f5635d1a77956ff2d8b54398b4c25683a7b920`:

- `src/motif-spine.mjs`
- `integrations/motif-spine/bridge.py`
- `integrations/motif-spine/reason_spine.py`

Set `STATIC_WORKBENCH_JARVIS_ROOT` to that directory before starting Workbench. Node must be on PATH; the host forwards its own Python interpreter to the original bridge. No npm dependencies or hosted model are needed for this path. Exact Git-blob verification covers all three files before import; the checkout may be on another branch if these bytes match. Preserve LF source bytes when checking out on Windows.

Open Human Terminal through the local Workbench page. Load a previous receipt, select the current folder and run the comparison, then choose **Suggest next check locally**. The declared priority is missing content first, followed by changes and additions. The standalone offline HTML keeps file operations; native reasoning requires the Workbench host.

## What crosses

The browser sends two completed manifest receipts to `POST /api/human-terminal/reason` on the same loopback Workbench origin. These include relative filenames and fingerprints, not file contents. Existing origin/session guards apply. JSON is capped at 32 MiB and is passed as stdin DATA to one host-owned script. The local JAR-VIS root is host-configured and cannot come from the request. The script recomputes the comparison from validated receipts, ignoring imported suggestions and caller-provided operations.

The original JAR-VIS `runMotifSpine(..., {action: 'analyze'})` function invokes the original MOTIF kernel at `139b59d22414659d75c7ffebe9e75cbd01c25925`. No copied reasoning implementation is added to Workbench. The new code only constructs the case, verifies the source and presents the result.

## Facts, possibilities and explanation

Facts are differences between supplied manifests, not a fresh filesystem verification. Missing paths, changed fingerprints and additions are counted separately. Paths are sorted for deterministic focus selection. The finite possibilities and probe costs are authored engineering choices, visibly labeled in the returned record. No report is automatically marked reviewed, and the adapter does not infer the actual cause of a missing or changed file.

The UI shows the suggested check and a **Why this route?** record with the original request, manifest-derived facts, authored assumptions/case, actual native result, receipt/case digests and exact source identities. Downloading the completed receipt preserves this reasoning record. A saved reasoning note is labeled as an unverified record when reopened; it cannot authorize execution. Suggested checks are not performed automatically.

## Validation

Local Windows Node tests exercised receipt conversion, deterministic focus, incompatible scopes, malformed data, the existing return-loop UI simulation and unavailable-host fallback. The native test executed the exact original JAR-VIS module and MOTIF Python kernel with synthetic receipts. A separate Python-host smoke exercised Python -> Node -> JAR-VIS -> MOTIF. See the PR for final command results.

CI checks out the exact donor revision and runs both Node tests and FastAPI tests, including a real guarded endpoint call into the original kernel, source tampering, request limits and session/origin rejection. Existing Workbench tests remain in place. A real Human Terminal browser/folder-picker field run is separate from the DOM simulation.

## Scope

This slice uses one existing local reasoning route. Source Council, OpenManus, ALEX research-provider selection and GHoT remain existing neighboring interfaces; they are not silently invoked by this adapter. There is no model download, background worker, remote search, external publication, deployment or automatic merge.
