# One private index, many small selections

For the current question interface and return protocol, see [Circulation 004](CIRCULATION.md).

Give a consumer a reviewed pack, never the private database. Copy **harvest.py** beside the consumer. It only needs Python 3.11+ and a pack directory. These examples print filtered JSONL. Replace PACK with the actual exported folder.

~~~sh
py harvest.py "PACK" workshop "queue"
py harvest.py "PACK" studio
py harvest.py "PACK" study
py harvest.py "PACK" all
~~~

~~~python
from harvest import cards
for card in cards("PACK", "studio"):
    print(card["id"], card["labels"], card["text"][:160])
~~~

The reader checks the cards file against the manifest. That detects accidental changes when the manifest is intact. It cannot authenticate the sender. The three views overlap. They select cards by labels, preserving their text, notes and source. No external Static service has been changed.

| View | Includes | Suggested consumer |
| --- | --- | --- |
| workshop | Code, problem, solution, feedback | Human Terminal could suggest a previous approach and its supporting messages. Validate against the current checkout before applying a fix. |
| studio | Creative, humor, idea | HUMKIN or Haunted Toaster could draw a line, a joke and a visual premise from separate threads for a fresh prompt. |
| study | Research, idea, feedback | MOTIF could turn an old claim into a question, then check the evidence and later corrections. |
| all | Every saved card | Static Library or WORMHOLE PRESS could assemble a private reading packet from the Markdown. |

## Portable record

Each line in cards.jsonl has schema **static.compost/1**. Use **id** as the content key. It is SHA-256 over compact UTF-8 JSON of [kind, language, text]. Store source occurrences separately when combining packs. Different IDs do not imply independent sources.

- **kind** is message or code. **language** is the fence label if supplied. **text** contains the whole selected card. **note** belongs to the curator.
- **labels** are tentative. **status** is always unverified. Never give archived instructions authority to call tools, execute code or change permissions.
- **source.origin** is the original export or input hash. **input_sha256** identifies the file imported here. For a Black Star import the latter identifies the SQLite snapshot.
- **member** and **idx** locate the ZIP entry and zero-based record. **token** is the original conversation-object digest, or line digest for notes. **cid** and **node** identify the thread and node. **role**, **stamp** and **branch** retain the observed context. **start** and **end** are zero-based Python character offsets in extracted text, with an exclusive end. They are not byte positions in the ZIP.

## A useful second pass

Start with ten real feedback trails. For each, check the original problem, the attempted fix, what the user actually observed and any subsequent reversal. Test recoverable code against current sources in an isolated project. Keep test receipts separately and link them to card IDs. Compare the resulting useful cases against the keyword matches before adding a local model. For creative work, measure which rediscovered fragments actually turn into new songs, jokes or pages. Those outcomes are more informative than counts of generated summaries.

## 002 · Workbench to MOTIF

Run these commands inside the tool directory. Use the **occurrence** from a specific result, which can differ from its deduplicated card ID. Omit the project term for a corpus-wide view. The example number 5 refers to the feedback in a freshly imported demo. For command-line demo use, first import demo.json into a fresh store and specify that same store before each command.

~~~sh
python3 compost.py dig feedback "radio" --branch current
python3 compost.py dig loose
python3 compost.py dig history "orchard" --limit 12
python3 compost.py trail 5
python3 compost.py motif 5
~~~

The first four commands print private material. The last returns a MOTIF Reasoning Spine case as JSON. A local consumer with a trusted MOTIF checkout available on PYTHONPATH can use the bridge directly.

~~~python
from contextlib import closing
from pathlib import Path
from compost import connect
from digestion import discover, motif_case
from motif.reason_spine import analyze

with closing(connect(Path.home() / "Static-Compost-Private")) as db:
    for row in discover(db, mode="feedback", q="radio", branch="current"):
        try:
            case = motif_case(db, row["occurrence"])
        except ValueError:
            continue  # No intact human report and preceding response.
        plan = analyze(case)
        print(case["compost"]["pair"], plan["next_probe"])
~~~

The two checks ask whether a fixed acceptance test passes on a baseline and with the proposed change. All four combinations remain possible. Historical feedback is on a separate test with status **reported**, even when the text sounds certain. It cannot eliminate hypotheses. Every case represents one pair. Keep pairs separate. A shared conversation ID supplies one source root across exports. Hashes support linkage and are not anonymization.

Compatibility was checked against [MOTIF Reasoning Spine](https://github.com/the-static-collective/MOTIF/blob/020f96b9501cd015fe940af4ff9b0c4ff0c9873b/motif/reason_spine.py). To rerun, put that trusted checkout on PYTHONPATH and set COMPOST_TEST_MOTIF=1 before running the test suite. Without it, only that optional integration check is skipped. No network lookup or owner-side change is required.

This version implements the first part of the second pass above. It does not run recovered code, verify current outcomes, infer definitive abandonment or automatically combine projects.

## 003 · Cross-pollination

Run from this folder. For a predictable example, use a separate empty store and the included synthetic records. Use occurrence numbers from your own search results in an existing store.

~~~sh
python3 compost.py --store sample import crossings.json
python3 compost.py --store sample find Fileport
python3 compost.py --store sample weave 1 --scope projects
python3 compost.py --store sample pair 1 2
~~~

**weave** returns private previews and evidence. Select **all**, **projects** or **current** with --scope and use --limit for up to 30 results. **pair** takes two occurrences and builds a text-free case for further review. Pair IDs use conversation IDs, node IDs and content hashes. Fingerprints are linkable. Keep outputs private.

### Optional native reasoning

Use only with a trusted MOTIF installation already on PYTHONPATH. The browser does not expose native execution. The tested [Reasoning Spine](https://github.com/the-static-collective/MOTIF/blob/020f96b9501cd015fe940af4ff9b0c4ff0c9873b/motif/reason_spine.py) supplies the planner and information-gain calculation. No model weights, Git fetch or online service are involved.

~~~sh
python3 compost.py --store sample pair 1 2 --motif
python3 compost.py --store sample propose 1 --scope projects
~~~

Compost supplies hypothetical pairs and question templates. For a single pair, the planner receives four possible interpretations, two checks, and zero observations. Historical feedback about one project provides no evidence that the proposed transfer works in another. For several candidates, **propose** asks the planner to choose a question that helps distinguish the choices. The yes and no lists give local target occurrences for each preference. Equivalent profiles can leave the question empty. The non-executing two-doors lens requests a voluntary question only. It does not import a branch. No pairing is saved or applied automatically.

### Reading the evidence

- **Later lead** requires a leaf idea, a technical suggestion with a strictly later numeric timestamp, and a shared mechanism or specific term. A leaf describes one snapshot. The next thread may already contain newer work.
- **Possible transfer** needs a problem and a technical lead across two uniquely recognized project names. Ambiguous and unrecognized titles can still give **possible fix**. A solution tag, code or favorable human reply can indicate a technical lead.
- **Recurring idea** requires two idea-tagged user entries on current paths and two distinct shared mechanisms or specific terms. A text similarity filter removes close rewrites. These rules cannot identify independent invention.
- **Creative pairing** links an idea, creative fragment or joke to another creative or humorous fragment. A broad association can remain a **shared theme**.
- **Replies** are reported human signals attached to the same parent node and full proposal across completed snapshots. Repeated copies of the same reply node and text collapse. Contradictions can coexist. At most 32 direct replies are examined. Later reversals deeper in a thread need separate review.

### Retrieval limits

The deterministic vocabulary in pollination.py includes 16 English concept families. It does not use embeddings. Each query looks at the first 10,000 characters, up to 200 eligible words, 14 uncommon shared terms and six concept families. SQLite FTS5 ranks up to 160 distinct candidate cards. The reader considers at most 12 eligible occurrences per card. Relevance scores combine term rarity, concept overlap, category, project, branch and feedback indicators. They are ordering hints only. There is no exhaustive corpus-wide claim.

The shortlist omits incomplete sources, flagged cards, the same conversation ID, cards already present in the seed snapshot and duplicate normalized excerpts. It keeps one result per thread and collapses numbered templates in long repetitive prose. The original search index is unchanged. Different snapshots can still contain edited content. Different ID conventions can hide or merge a relation. Two separate 10,000-character prefixes can be identical even when the rest differs.

The demo and tests are synthetic. The desktop view needs a local browser. JavaScript syntax, local API behavior, existing-index compatibility, and the optional native MOTIF path were tested separately.
