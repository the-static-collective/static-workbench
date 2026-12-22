# Seed Factory 008

A Germination result can become a standalone directory for a local experiment. Each one includes the selected idea, the leads that matched it, linked reports, import hints, questions, acceptance checks, a MOTIF case and a Human Terminal inventory. No background task installs software or executes archive text.

## Five minutes with the pocket jukebox

1. In this folder open **START-WINDOWS.cmd** and choose **Try the separate demo**. On macOS or Linux run `python3 compost.py demo`.
2. Choose **Germination** and find **Pocket jukebox / Road trip**. Select **Seed Factory**. Check the source count, import hints and questions. The complete text of the listed cards goes into the project.
3. Select **Create local project**. Open the printed directory. Keep the receipt beside the **project** folder. Enter **project** and read **README.md**.
4. In that folder, run the two commands below. On Windows use `py -3` in place of `python3`.

```sh
python3 -I -B lab.py verify
python3 -I -B lab.py test
```

The fictional jukebox has a reviewed adapter tied to the exact five sample code fingerprints and the original idea. It checks search, offline availability, resume position, deduplication and fair rotation. The sixth check combines them. Two blue tracks remain after filtering the synthetic library. Track B has fewer plays, so the selector chooses B and resumes at 37 seconds. The demo models track selection and keeps audio playback outside the experiment.

Change a value in **acceptance.json** and repeat both commands. Verification identifies the edited file. A wrong expected answer makes the trial fail. Each new build uses a fresh folder, so the original can be recreated from the same selection.

## Your own experiment

Open a dated card, choose **Check this idea**, edit its needs and run **Find leads**. Use the **Seed Factory** button on the resulting card. Each preview has a fingerprint. The desk recomputes it when you create the project and rejects a stale selection. Stored seeds are under **seeds** inside the active private store. The demo has its own store.

| File in the project | Purpose |
| --- | --- |
| README.md | Where to start, gaps, proposed trials and local commands |
| sources/ | Full original idea, matching lead cards and their direct reports as numbered text files |
| experiment.json | Source fingerprints, requirement mapping, wording that triggered each match, dates, open questions and dependency hints |
| acceptance.json | Per-need inputs, proposed expected outputs, manual trial descriptions and an integration check |
| implementation.py | A place to connect reviewed code to the checks |
| lab.py | Standalone file comparison, trial runner and return-note generator |
| motif-case.json | One hypothesis for all checks passing, one per missing component and one for integration failure |
| motif-plan.json | Optional native Reasoning Spine output |

For ordinary ideas, the adapter starts with `NotImplementedError`. Read the original text, inspect dependencies and permissions, and write or connect a reviewed implementation of `exercise(need, sample)`. Return JSON-compatible data. You can use an adapter to call your own project in its native language. Review the sample and expected value for each need. Replace missing examples, including the combined case. A null expected value means pending. Keep the ID and name of each test.

Only the explicit test command runs the adapter. Review that file before running a project obtained from someone else. Python's isolated mode does not sandbox code. Exit code 0 means the specified cases passed, 1 means a check failed or the project is invalid, and 2 means some checks are still pending. A successful trial says nothing about cases you left out.

## Workbench and terminal commands

Use Python 3.11 or newer. Run the following commands from the Compost tool directory. In your store replace 42 with an occurrence number from `find`. Use the same arguments in preview and creation. Replace PREVIEW_ID with the full fingerprint.

```sh
python3 compost.py find jukebox
python3 compost.py seed 42 --preview
python3 compost.py seed 42 --expected PREVIEW_ID
```

A reproducible example with a fresh sample directory follows. The first occurrence in this particular fixture is the jukebox idea.

```sh
python3 compost.py --store sample import jukebox.json
python3 compost.py --store sample seed 1
```

Use `--since YYYY-MM-DD` and repeated `--need` arguments for a specific [Germination comparison](GERMINATION.md). A CLI build without `--preview` creates a directory. The private desk accepts only its own output location. To share a smaller selection, export a reviewed pack and build using the idea's card hash. This route searches the pack in memory. It does not open the private database.

```sh
python3 compost.py --store OUTPUT seed CARD_HASH --pack PACK
```

The Node adapter uses a two-step preview and creation flow. Supply an exported pack path, the full idea hash and a destination store.

```js
const client = require('./static-client.cjs');
async function build(pack, idea, output) {
  const preview = await client.seed(pack, idea, output);
  console.log(preview.questions);
  return client.seed(pack, idea, output, {expected: preview.id});
}
```

## MOTIF and Human Terminal

The case starts with zero observations. Its hypotheses model single failures. Multiple simultaneous faults can fall outside that model. With a trusted MOTIF installation on PYTHONPATH, add `--motif` to both CLI commands or start the desk with `COMPOST_MOTIF=1`. The native planner ranks tests by how they separate those hypotheses. Ties may be resolved by ID. Germination uses a different rule based on blockers and dates. Neither suggestion establishes that a component works.

The adjacent **human-terminal-receipt.json** is a completed file inventory. It covers the project directory only. In a Human Terminal version with Living Lexicon receipt comparison, open it as the previous receipt, choose the project folder, select all files with no exclusions and compare. A developer can also pass a trusted Living Lexicon module, baseline and current receipt to `client.compareSeed(lexicon, baseline, current)`. This produces a file-change reasoning case. The current Compost branch can check files alone with `lab.py verify` and print a fresh receipt with `lab.py snapshot`. Write that snapshot outside the project.

Tested with [Human Terminal Living Lexicon](https://github.com/the-static-collective/static-workbench/blob/80ac9d268d730a9a8ecc8492dd298b61fa73f6c9/static_workbench/web/living-lexicon.js) and [MOTIF Reasoning Spine](https://github.com/the-static-collective/MOTIF/blob/020f96b9501cd015fe940af4ff9b0c4ff0c9873b/motif/reason_spine.py). The optional integration tests use COMPOST_LEXICON pointing to that exact JavaScript file, and COMPOST_TEST_MOTIF=1 with the trusted module on PYTHONPATH. Neither external checkout is bundled.

## Return the result

From the project folder, `python3 -I -B lab.py test --return-note` repeats the trial and prints a private discovery JSON. Save the output as UTF-8 in a file ending in **.return.json** outside the project. Review it before importing through a [tracked returns folder](INTAKE.md) or the [record command](CIRCULATION.md) of the originating store. The note cites the original idea and identifies the experiment and current inventory. Matching repeated notes collapse. A return stays a self-report and cannot supply evidence for a new Germination match.

## Limits

A source card is limited to 4 MiB. One idea can bring up to eight matching needs and their reports. Shared source references are included once. Only selected cards travel with the project. Surrounding conversations, saved notes and installation credentials are unnecessary. Inspect the plaintext files before sharing. Pattern checks can miss sensitive text. Python and JavaScript import detection gives hints only, skips large snippets and cannot resolve dynamic imports, versions, licensing or compatibility. Manifests detect differences relative to a supplied baseline. They do not authenticate the source.
