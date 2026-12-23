# Living Grove 010

Take one old idea, give it a fresh reading, and keep what happened next
beside the original. This adds a CLI crossing; Ask Compost 009 still works.

## Try it on the fictional jukebox

Run from `tools/compost`. Use Python 3.11 or later. On Windows use
`python.exe` instead of `python3`. Use a fresh scratch directory for
`grove-demo` so occurrence 1 is the original jukebox idea.

```sh
python3 compost.py --store grove-demo import jukebox.json
python3 compost.py --store grove-demo grove brief 1 > brief.json
```

**Read the brief before passing it on.** It contains at most 600 characters
from one occurrence, a clipping flag, and the exact citation. No surrounding
conversation, other matches, local paths, or saved notes are in the handoff.
Avoid sharing personal excerpts or source IDs. This is a selection boundary,
not a secret detector.

### Optional: let Idea Grove make a fresh reading

Use Node 24 and the separate Idea Grove checkout at
[`139309ad`](https://github.com/the-static-collective/idea-grove/tree/139309adac953894ec2c910d641272a6628e7eac).
Point at its `src/lib` directory. The adapter needs the exact
`playtable.ts` and `composer.ts` bytes (use the original LF line endings).
They are not bundled or fetched by Workbench.

```sh
node grove-composer.mjs brief.json /path/to/idea-grove/src/lib 2026-12-22T00:00:00Z > reading.json
```

Read `hand` and `instrumentPrompt` in `reading.json`. The native Playtable
deals the selected excerpt and three supplied question lenses, not three
new archive matches. The native Composer frames an Instrument Seed: decide
what to build, what would falsify it, and what a small proof would look like.
The same date and brief make the same hand. Nothing runs the prompt, searches
for more cards, opens the live studio, or saves changes to Idea Grove.
You can also skip Composer and make those decisions yourself.

### Plant the experiment and return what happened

```sh
python3 compost.py --store grove-demo grove plant brief.json
python3 compost.py --store grove-demo grove plant brief.json --expected PREVIEW_ID
```

Use the exact ID from the first command. You can add the same repeated
`--need NAME` flags to both commands to choose the abilities under test.
Using only part of the jukebox makes a different, pending experiment;
the reviewed demo adapter is earned only by the full known fixture.
Use `--motif` on both commands only if the trusted MOTIF Reasoning Spine
is already available to that Python. The optional planner recommends a
test; it does not execute it or establish the answer.

Preview before creating: Seed Factory can include matching code and direct
reports from your local store in the project. Those stay separate from the
excerpt sent to Composer. The preview lists each included source. A changed
selection blocks creation. Different experiments get separate directories;
one never rewrites the others.

Enter the printed directory's `project` subfolder:

```sh
python3 -I -B lab.py verify
python3 -I -B lab.py test --return-note > ../trial.return.json
```

Only run a local implementation you have reviewed. Recovered text is inert,
but the lab runs the implementation, not in a sandbox. The jukebox passed
six checks; ordinary ideas start with a pending implementation. The code
records a MOTIF case and a Human Terminal file inventory as before.

Back in the Compost tool directory, inspect the short return JSON, then
explicitly save it (replace `TRIAL_PATH` with the result path):

```sh
python3 compost.py --store grove-demo grove return brief.json TRIAL_PATH
python3 compost.py --store grove-demo returns --occurrence 1
```

The result attaches to the exact original citation. Wrong citations and
mismatched handoffs are refused, identical returns collapse, and another
process can find the note without regenerating anything. A note is a
self-report, not independently verified proof. It does not alter the
archive's search evidence, register a Human Terminal action, or mark a
branch canonical.

On Windows, use a UTF-8 shell for redirected JSON (for example PowerShell 7
or cmd.exe). The optional Composer reader and Python importer accept a UTF-8
BOM.

## What is not connected yet

[GrO Fork Garden](https://github.com/the-static-collective/GrO/blob/3f977c8f7afc18d88655398943530e75485b6656/docs/FORK-GARDEN-001.md)
is the next crossing, not a second archive database. This release preserves
parallel local experiments but does not create or recombine GrO lineage.
A real recombination needs independently verified and admitted parents; a
Playtable adjacency or a returned self-report cannot stand in for either.
