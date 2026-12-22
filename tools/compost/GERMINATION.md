# Germination 007

**Which older ideas have a new reason to try them?** Open **Germination** in the local desk. It compares what the archive can show at the time of an idea with what it can show later. You get the original request, possible building blocks, gaps, and a small test to try first.

## Try the pocket jukebox

Open **START-WINDOWS.cmd** and choose **Try the separate demo**, or run `python3 compost.py demo` from this folder. All examples are fictional. Choose **Germination** and look for **Pocket jukebox / Road trip**.

A January 2023 request asks for a jukebox for long drives. Five snippets from separate projects appear in the sample archive.

| Need | First matching date in the demo | What the snippet offers |
| --- | --- | --- |
| Retrieval | June 2022 | Search titles without matching case |
| Local operation | June 2023 | Filter a list to files present on disk |
| Resuming work | January 2024 | Look up the previous playback position |
| Duplicate control | June 2024 | Keep each track ID once |
| Fair rotation | February 2025 | Sort IDs by play count, then by ID |

One lead was present when the idea was recorded. Four appear later. Choose January 1, 2025 under **Compare since (UTC)** and select **Find leads**. Only fair rotation is newly matched in this comparison.

Select **Edit needs**, add `, captions` to the list and choose **Find leads**. The resulting gap is a sixth requirement. A track selector cannot establish that a player supports captions. Choose **Reset** to clear the focus and filters.

### A first experiment

Inspect the rotation snippet. Start with three track IDs, A, B and C, all at zero plays. Pick the first result, increment its count and repeat. The expected sequence is A, B, C. Then try A, A, B, C with duplicate control applied first. Compare the results. A second experiment could check that a resume restores the correct position after a restart. The five snippets still need a player and integration work.

Under **Record a private test result**, tick the leads you actually tried and write down the result. The idea is linked automatically. Each note supports up to seven additional distinct sources. Find it again under **Ask Compost → Recent discoveries**. Notes remain separate from the evidence, including when a test succeeds.

## Use your archive

1. Open an existing store. No migration or new import is required for this view. To add material, use [tracked sources](INTAKE.md).
2. Select **Germination**. Enter a project or keywords to narrow the candidate ideas. The board only shows ideas with at least one newly matched need. The date defaults to each idea's own timestamp. A later comparison date moves the baseline to midnight UTC on that day.
3. To inspect a particular idea even when there are no new leads, open a dated card and choose **Check this idea**. This also works on a dated note. Choose **Read source** to see a candidate in context, or **Archaeology** on that source to follow its history.
4. Edit the inferred needs whenever the match is too broad. Use up to eight comma-separated names or literal phrases. A group name such as `resuming work` matches its vocabulary, including checkpoint and resume. A custom phrase such as `playback offset` requires consecutive words. Case, underscores and punctuation are normalized. A focused list replaces automatic detection for the current request only.

| Label | Meaning |
| --- | --- |
| Earlier lead | At least one eligible dated match is at or before the baseline |
| New lead | The earliest eligible dated match found is after the baseline |
| Check failure | A matching candidate has a direct negative or mixed report. Inspect it before counting this need |
| Undated | A candidate lacks a usable date and cannot establish a gain |
| No match | Nothing eligible appeared in this sample |

**Read the counts together.** One answer can match several needs. Distinct supporting cards count unique content fingerprints. Five matches can still describe incompatible parts. The most recent gain is the latest of the first matching dates for newly matched needs. A date describes an observation in the archive, and the earliest available result can move when older material is imported.

## What qualifies

- The automatic board samples up to 40 human idea cards via the Workbench search, grouping duplicate content. It looks in other threads for code or assistant proposals with short direct human outcome reports. A proposal with a positive report uses the reply date. A code match can stand on its own as an untested candidate. A suggestion in prose without a report cannot fill a gap.
- The comparison considers up to 64 candidate cards per need and eight occurrences per card. Matching inspects the first 10,000 characters and up to 16 direct human replies. A negative or mixed report in this sample marks the whole need for review. That can hide an unrelated working alternative. Refine the phrase and check the source.
- Alternate branches, incomplete imports, flagged cards and superseded or removed tracked file versions are excluded as leads. The original text stays available through its usual archive views. A Git file uses the observed branch tip time where available. Local file modification times and Git tip dates can be later than authorship.
- Matching is word-based. Comments, examples, ambiguous words and proposed code can all look like capabilities. The board cannot establish novelty, compatibility, current deployment or successful execution. It never executes recovered code. The recommended tests are templates.
- The board sorts by number of newly matched needs, then fraction covered and most recent gain. The first suggested test addresses a reported failure, missing piece or missing date before trying the most recent gain.

## Local interface

Use Python 3.11 or later. On Windows substitute `py -3` for `python3`. To use another store put `--store PATH` before the command. Replace 42 with the occurrence number from `find`.

```sh
python3 compost.py germinate
python3 compost.py germinate --query jukebox --since 2025-01-01
python3 compost.py find jukebox
python3 compost.py germinate 42 --need "local operation" --need "playback offset"
```

The result is `static.germination/1` JSON. Each item contains an idea citation, baseline, coverage counts, latest gain, requirements with source references, and a proposed next test. The default limit is five ideas, adjustable from one to ten. Private results include titles and excerpts.

## Give another project a selection

Save the idea and the matching snippets, plus the actual proposal and reply for any reported outcome. Export those cards together. A consumer can use the resulting [pack](CIRCULATION.md) without opening the original store.

```sh
python3 compost.py germinate --pack "$PACK" --query jukebox
python3 compost.py germinate "$CARD_HASH" --pack "$PACK" --need "fair rotation"
```

```python
import germination
board = germination.scan_pack(folder, query="jukebox")
```

```js
const compost = require('./static-client.cjs');
compost.germinate(folder, 'jukebox', '2025-01-01').then(board => console.log(board.items));
```

The pack reader verifies the manifest and builds a temporary index using only the selected cards. Pack results omit local occurrence IDs, private titles and curator notes. They may differ from archive results because private revision history, Git tip dates and unselected replies are absent. Use a card hash from the pack when focusing on one idea.
