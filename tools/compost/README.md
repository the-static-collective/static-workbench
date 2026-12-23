# Static Compost 010

## Send an idea out and bring a test back

[Living Grove](LIVING-GROVE.md) sends one chosen excerpt to Idea Grove's
Composer and Playtable. Try the fictional pocket jukebox, inspect its local
experiment, and choose whether to keep the result beside the original idea.

## Get from a question to one local action

In **Ask Compost**, choose **Find exact photo copies** or ask “I think I’ve
got the same photos in here twice.” **What we know** looks in the chosen
archive or saved-card scope; it can be empty. **What you can use** offers
**Choose a folder → Find exact copies** only when the pinned Workbench
tool is present and the browser can run the check. Similarity, deletion
and other operations are not supported. Choosing a folder does not run
the check; click **Find exact copies** to read it explicitly.

The shelf reuses the unchanged [Living Lexicon owner code](https://github.com/the-static-collective/static-workbench/blob/9a077ba1daee5cceb14e95b5673997109661bb88/static_workbench/web/living-lexicon.js).
The desk checks the local copy before serving it; the archive cannot
register or authorize a tool. The browser reads selected photo-file bytes
only after the second click. Results are relative paths in the current
tab, not an archive write, upload, or automatic follow-up. The existing
file-count and input-size limits of Living Lexicon apply. No full import
or model is required to try the local action.

## Turn a lead into an experiment

Open **START-WINDOWS.cmd** and choose **Try the separate demo** or run
`python3 compost.py demo`. In **Germination**, find **Pocket jukebox**,
choose **Seed Factory** and create the project. Follow the [Seed Factory
guide](SEED-FACTORY.md) to verify its Human Terminal inventory and run
six checks. The demo has a reviewed implementation. Your own projects
start with the selected sources, an adapter to fill in and a MOTIF case.

## What could we build now?

Open **START-WINDOWS.cmd** and choose **Try the separate demo**, or run
`python3 compost.py demo`. Select **Germination**. The fictional pocket
jukebox starts with one lead and gains four more over time. Inspect each
source, edit the needs and record the result of a small test.

In an existing archive, choose **Check this idea** on a dated card.
The [Germination guide](GERMINATION.md) explains how dates, direct replies,
gaps and conflicting reports affect the comparison. It includes examples
for Python, Node and the command line.

## Follow an idea through time

Open **START-WINDOWS.cmd** and choose **Try the separate demo**, or run
`python3 compost.py demo`. Search for **chime**, choose **Code**, open
the Python function and select **Archaeology**. Follow it back to a joke
and look for the line that reappears in a song. Switch to **Recorded only**
to check which links depend on matching words.

The [Archaeology guide](ARCHAEOLOGY.md) explains the five fictional stops,
how to read dates and evidence, and how Python and Node consumers can trace
ideas inside an exported selection. Existing stores work without reimport.

## Keep a local collection growing

Open **START-WINDOWS.cmd** and choose **Try the separate demo**, or run
`python3 compost.py demo` on Linux or macOS. Search **A Bell for the Morning**.
The two invented songs have different IDs. Open either one and follow the
**parent** or **child** button to see how the lyrics changed.
**Sources** shows what arrived and when.

For your own collection, choose **Add a source to track** in the launcher.
Start with a dedicated folder of ChatGPT ZIPs. Next time, drop a finished
backup into that folder and choose **Refresh tracked sources**. You can
also watch the folder while the console is open.

The [intake guide](INTAKE.md) covers subsequent backups, Git branches,
GitBook exports, documents, song catalogs, and returned discoveries. It
includes a field preview for unfamiliar music exports. You can keep using
a 001–007 store. The first open adds tables and indexes automatically.
Keep a copy of the closed private store before upgrading.

## Ask Compost

Inside **tools/compost**, open **START-WINDOWS.cmd** and choose **Try the separate demo**. On Linux or macOS run `python3 compost.py demo`. Open **Ask Compost** and try “Have we solved Fileport before?” Then select **Verse + refrain** for a creative example. The demo content is invented.

The desk starts with **Private archive**. Choose **Saved cards only** to try the smaller view another tool could use. Switch views explicitly if automatic routing guesses wrong. Results are short excerpts. Open **Read source** to check the exact message. A fix reported in another thread still needs a fresh test.

Choose **Return a discovery** to record what happened when you tried a fix or made something new. **Recent discoveries** takes you back to each source. These notes are private, stored separately and never counted as independent evidence. They stay out of exported selections.

Already have a private store? Choose **Open my private desk**. No ZIP reimport is needed.

For project integration, see [Circulation](CIRCULATION.md). It covers local Python, Node, the command line, pack boundaries, and the return format.

## Cross-pollinate

The matching engine uses the existing search index. Try these examples in the demo.

1. Search for **Fileport**. Open the broken upload question and choose **Cross-pollinate** and then **Other named projects**.
2. Notice how “resume” and “blackout” lead to “checkpoint” and “standalone” in a later Static OS proposal. Open its feedback button to see the exact reply, or open the source to read and save the proposal. A second Human Terminal question points to a recurring idea.
3. For the creative side, open the HUMKIN question about neglected music. Its pairing with the night librarian is an invitation to write something new.
4. Use **Shared words** for the original word-based search. **Current paths** limits target cards to exported current paths. **All threads** includes alternate and undated targets. The seed stays fixed.
5. **Copy MOTIF pair** places two fingerprints, a pair ID, a category, and proposed questions on the clipboard. It excludes the text, titles and notes. Clipboard sync may move fingerprints off this computer. The optional native planner is CLI only.

Every suggestion is a lead. Project matching uses names in thread titles. A later technique might help an old problem, and a repeated idea might come from a shared source. The tool cannot establish independent authorship, prove a solution works or tell whether work was abandoned. See [integration details](INTEGRATION.md#003--cross-pollination) for limits and command-line use.

## Follow the fix

Already used 001? Keep the same private store and choose **Open my private desk**. The new views read existing tables and work without a new import. All original packs and saved cards still work. For first use, see the Windows steps below.

1. Try **the separate demo**. Change **Least seen first** to **Feedback trails**. Open the radio result. The proposed rotation and the reply share a branch. The alternate suggestion about release year is absent. Select the code button to recover just the function.
2. In a real archive, enter a project name. The three new views match across a whole thread, so a terse reply can surface through the original problem. Clear tag and voice filters for the broadest view. Each result is one occurrence. Repeated backups can show repeated observations.
3. **Feedback trails** finds likely human reports and labels them positive, negative, mixed or unclear. These are English phrase matches. They can misread jokes, quotes or unrelated feedback. **Trace this reply** walks back along parent pointers to the nearest earlier request or problem. A trail includes up to 24 visible turns within 128 nodes, previews of 600 characters, and up to 16 code links per step. Hidden human or assistant turns stop the walk. A preceding response is a candidate, never proof of what was tried.
4. **Unanswered ideas** finds idea-tagged leaves without a child node in that snapshot. The work could have continued elsewhere. **Project history** lists visible message occurrences in matching threads, newest timestamps first. Undated ties use local occurrence order. Select **current** to exclude off-path and unknown branches.
5. **Copy MOTIF case** creates a case for the selected human feedback and its preceding assistant response. It includes fingerprints, a tentative historical signal and two proposed checks. No conversation prose is copied. The clipboard is outside Compost and may be synced by your operating system. The full trail remains private. Nothing is automatically sent to MOTIF.

A private, offline workbench for recovering things worth using twice. Try the synthetic demo first or start with the original export. No package downloads, account, GPU, language model or API key required.

## Start on Windows

1. Extract **this tool** into an ordinary local folder. Leave your ChatGPT backup zipped. Use Python 3.11 or newer with Tcl/Tk and SQLite FTS5. The Windows launcher checks Python and Tk.
2. Double-click **START-WINDOWS.cmd**. The separate demo includes a tiny radio experiment, an alternate answer, a story, a joke and a research question.
3. Choose **Import or resume a backup**. Pick your untouched ChatGPT export ZIP. The dialog reports the uncompressed conversation size separately from the media. Make room on your home drive for the index. Several times that conversation size is a reasonable planning allowance, with no guaranteed ratio.
4. Leave the console open. The importer fingerprints the ZIP, reads conversation data and opens a local browser desk. If the browser does not start, copy the private address from the console into a browser on **the same machine**. Close the console or press Ctrl+C there to stop the desk.
5. Later choose **Open my private desk**. If interrupted during import, choose the original file again. Run only one importer, watcher or desk per store at a time.

The default private folder is **Static-Compost-Private** in your home directory. It contains the SQLite index, packs you export, and a separate demo-only subfolder. Keep it outside any shared or synced folder. The index and packs are plaintext. Protect them like the original. The launcher has no public listener. Never share its temporary address. To relocate the store, use the command line below. Keep the original ZIP for verification and future passes.

## First harvest

- Choose **Feedback** and **You**. Look for “that worked” and “still broken.” Expand the earlier messages. Open the relevant answer and check the exact steps. Feedback is a lead, even when enthusiastic. Check current source and tests before you reuse old code.
- Choose **Code** and search a project name, function or library. A fenced snippet is its own card. Saving that card leaves the rest of the message out. For a full procedure, save the relevant messages separately and use the notes to connect them.
- Choose **Idea**, **Creative** or **Humor** and try **Cross-pollinate**. The demo connects neglected songs with neglected books. Matching uses relatively uncommon shared words from the card and ranks results from other threads with SQLite full-text search. It can miss synonyms. A shared word does not establish a shared origin.
- Choose **Research** to revisit questions, links and citations. Verify claims at their original sources. **Alternate** exposes branches that did not lead to the exported current node. **Least seen first** prioritizes cards opened the fewest times, then least recently, with import order as a tie-breaker. Reapply a filter to refresh the order.
- Save a card with an optional note about where to use it. Click **Update saved card** after editing a note. **Saved** shows the whole selection. **Export saved** creates a new private, dated folder in **packs** from *all* saved cards regardless of search filters. Remove any unwanted cards from Saved first. Export leaves the selection intact.

A pack contains **reading.md**, **cards.jsonl**, inert **code.txt** files with numbered prefixes, and **manifest.json**. It excludes thread titles, nearby messages and local source paths. Selected text, curator notes and source identifiers may still disclose private information. A few secret patterns block pack creation. That check misses many kinds of private data. Review before sharing. Nothing is automatically executed, published, messaged, or sent to a model.

## Command line

Run in the extracted folder. On macOS or Linux use python3 in place of py. The desk and CLI work without Tk. All commands accept an optional **--store** before the command name. Keep using the same store.

~~~sh
py launch.py
py compost.py demo
py compost.py inspect "D:\Downloads\backup.zip"
py compost.py --store "D:\Private\Compost" import "D:\Downloads\backup.zip"
py compost.py --store "D:\Private\Compost" desk
~~~

Examples for the default store follow. Substitute IDs and occurrences from the search results.

~~~sh
py compost.py import "D:\Downloads\backup.zip"
py compost.py stats
py compost.py find "motif" --tag code --limit 10
py compost.py find --role user --tag feedback
py compost.py find --branch alternate --tag idea
py compost.py show 3 --occurrence 3
py compost.py related 3
py compost.py save 3 --occurrence 3 --note "Check the tie breaker against the radio queue"
py compost.py find --order saved
py compost.py export
py compost.py remove 3
py -m unittest -v
~~~

**stats** prints counts only. It is the most useful first result to bring back for tuning. Search matches all query words within either the title or the individual card. It ignores punctuation, uses the first 16 words, and supports simple SQLite tokenization. Tags are English keyword guesses and can overlap. “Other” is searchable too.

## What gets processed

- ZIP64 and ordinary ZIP inputs with conversations.json or numbered variants in any folder, or plain UTF-8 conversation JSON. Reads a single object or an array of objects with a mapping. Empty or unexpected layouts fail visibly. Too large a record stops the import at 128 MiB per conversation. Memory depends on the largest parsed conversation and ZIP directory. The importer reads the entire ZIP for its fingerprint, decompresses only conversation members and does not extract files. Media, attachments, HTML, tool results and image interpretation are outside 001. Keep the original.
- Visible user and assistant text from supported content types, including text carried in multimodal parts, plus closed backtick or tilde fences and structured code messages. Text pieces may be joined or deduplicated. Unfenced code in ordinary prose stays searchable inside the message. Extraction cannot prove authorship. A pasted quote can appear under either role.
- Branches follow exported parent pointers. Missing or cyclic current paths become unknown. Context shows excerpts up to 2,400 characters each, up to three preceding visible messages and twelve direct visible replies. Separate replies can be alternatives. Intermediate non-text nodes can leave gaps. This is a discovery index. Black Star remains the stronger source for evidence work.
- A closed, checkpointed Black Star chat-archive.sqlite3 can be imported read-only. It must have the expected schema. The database may lack visibility metadata available in the ZIP. Prefer direct ZIP import when available.
- Reusable input for other projects is UTF-8 JSONL with one object per line. Use a string text field, optional id, title and numeric Unix time. A note becomes a standalone thread. Importing exported cards as notes flattens provenance. Use the pack reader for lossless consumption.
- Every 100 records and at member boundaries, the index commits the cursor with the data. Restarts rehash the file and scan past committed records in the unfinished part. Complete inputs are skipped by file hash. New snapshots retain new occurrences, including repeated threads. Cards deduplicate by exact extracted body, kind and language. Changing whitespace can create a new card. The desk shows up to 50 origin choices plus the selected occurrence. A saved card has one selected origin. Incomplete data can appear in search with a warning. A pack requires a completed origin for each selected card.

## Source history and testing

The direct reader is independent. Its text extraction adapts The Static Collective's [Black Star stream helper](https://github.com/the-static-collective/black-star/blob/235f584f825eced13e70934a98554c3d2d9a13ad/src/blackstar/chatarchive/stream.py). The bridge targets [its schema](https://github.com/the-static-collective/black-star/blob/235f584f825eced13e70934a98554c3d2d9a13ad/src/blackstar/chatarchive/schema.py). Rotation takes its cue from [HUMKIN Compost](https://github.com/the-static-collective/HUMKIN/blob/4b632cc3cd7f612a844a3a662d55cc9b5f81d130/fmstudio/compost.js).

Tested on Linux with Python 3.12 using synthetic data. A ZIP64 fixture with 6 GiB of sparse zero-filled dummy media and four conversation members survived a forced exit at 1,200. The rerun finished 16,000 threads, 48,000 occurrences and 16,008 distinct cards, with SQLite integrity OK. Peak resident memory was about 43 MiB on that rerun. This tests large offsets and restart behavior. It does not predict performance for multi-gigabyte conversation text. A separate demo ran through the pinned Black Star importer and then through the bridge. Local API calls and JS syntax were checked. Windows launcher and browser rendering still need on-device testing.

See [Integration](INTEGRATION.md) for the portable reader and [Circulation](CIRCULATION.md) for question and return interfaces.
