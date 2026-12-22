# Archaeology 006

From a fragment you recognize, look for earlier appearances, later adaptations and related work. Every entry opens the exact occurrence it represents. Searching a trail leaves the source files, selections and notes alone.

## A five-stop example

Open **START-WINDOWS.cmd** and choose **Try the separate demo**, or run `python3 compost.py demo` here. Search for **chime**, choose **Code**, open the Python function and select **Archaeology** near the top of the card. The demo is fictional.

| Number | What you find | How it connects |
| --- | --- | --- |
| #1 | A function that selects a note for the hour | Your starting point |
| #2 | A proposal to repeat a five-note scale | The message contains the function |
| #3 | A joke about a buzzing orchard clock | The proposal replies to this message |
| #4 | A lyric about bees in a bell | The joke and the song share nine words in order |
| #5 | A winter version of the song | The catalog identifies #4 as its parent |

The joke appears first by date. The numbers describe the route from the chosen card. Select **Via #4** on the last song to check the original. Open **Compare wording** to see words unique to each sample. Use **Read source** for the full context. The trail stays above the reader.

Try **Recorded only**. The code, message and joke remain. The two songs disappear because the path from the joke depends on a text match. Switch back, choose **Start here** on a song, then choose **Recorded only** again. Both songs now appear. Their relationship is recorded even though the joke's influence on them remains uncertain.

## Reading the evidence

- **Recorded links** use reply pointers, fragments in one message, neighboring indexed revisions of a tracked item, catalog parent IDs within one feed, a Git file's observed branch tip and a commit's parents. The Git tip is where the file was seen. Its contents may predate that commit. A reply describes the conversation structure and says nothing about whether an idea worked.
- **Possible links** use identical card content, a run of 4–12 normalized words containing a selected term, or at least two selected words in common across threads. Matching ignores case, punctuation and underscores. Song matching omits catalog identifiers, titles and most metadata. A shared title alone cannot establish a remix.
- A **recorded link on a possible path** means a step back toward #1 depends on a match. The path stays tentative even when its final step is documented. A source can have multiple explanations. The desk presents one route per result.
- Dates use UTC. File modification, message, catalog and commit times have different meanings. Undated sources appear separately. Scan order can differ from creation order. The earliest result is the earliest dated item in this result set, with no claim about first invention.
- The archive can include branches and older versions. Starting at a reply and following its parent never directly jumps down into a sibling answer. Starting at the question can show multiple replies, each linked to that question. Branch labels refer to the original exported snapshot.
- Returned discoveries and curator notes stay outside the matching text. Missing source links, hidden turns, incomplete imports, flagged cards, spelling changes, translation, paraphrase and missing metadata can leave gaps.

## Local commands

From this directory, substitute `py -3` for `python3` on Windows. Run `find` first and use the result's **occurrence** number. The example number 42 is a placeholder. To use the separate demo index, put `--store ~/Static-Compost-Private/demo-only` before each command on Linux or macOS.

```sh
python3 compost.py find chime --tag code
python3 compost.py archaeology 42
python3 compost.py archaeology 42 --mode recorded
python3 compost.py archaeology 42 --depth 5 --limit 20
```

The CLI returns `static.archaeology/1` JSON. Each entry has a source reference, a sample, date basis, medium, unique step number and a `via` link toward #1. Follow `via.step` until `via` is null. The `possible` flag describes the entire route. The `via.evidence` field describes just that edge. Archive results include private text, titles and local identifiers. Review them before sharing.

The default search includes up to 14 entries and four steps from the seed. The CLI accepts 1–24 entries and depths of 1–5. The reader expands at most 12 entries, checks up to 48 ranked full-text candidates per expansion and follows at most two text matches per path. The second match must use identical content or a phrase. It favors short recorded routes and longer matching phrases. Repeated copies can be suppressed. These choices keep a personal collection navigable and can omit real connections.

Text comparisons sample the first 10,000 characters per card and favor infrequent terms. **Compare wording** shows up to six selected words unique to each sample. It cannot determine who introduced a word or whether a change was intentional. Review the original cards before reusing code or attributing an idea.

## Use from another Static project

Save the desired cards and choose **Export saved**. Point the consumer at that pack. Use the full card hash from the `id` field in its `cards.jsonl` or from a circulation citation's `ref.card`.

```sh
python3 compost.py archaeology "$CARD_HASH" --pack "$PACK"
```

```python
import archaeology
trail = archaeology.trace_pack(folder, card_hash, mode='all')
```

```js
const compost = require('./static-client.cjs');
compost.archaeology(folder, cardHash, 'recorded').then(trail => console.log(trail.entries));
```

The pack reader verifies the manifest and builds an in-memory index of that selection alone. It can follow included message and reply links and text matches. It cannot consult private titles, revision tables, Git history or catalog relationships. Pack output uses source fingerprints instead of local occurrence numbers. A narrower selection changes the candidate vocabulary and can produce a different trail. No history is uploaded and no recovered code is executed.
