# Circulation 004

The same question engine works in the private desk, from a command line, in Python or through a Node client. Its five views produce data a project can use locally. Only the operator decides which packs to give another tool. No installed consumer, hosted site, radio service or supervisor is modified by this feature.

| View | Example question or topic | Output |
| --- | --- | --- |
| terminal | Have we solved Fileport before? | Candidate fixes, direct human reports and a comparison to try. Other-thread transfers are labeled. |
| motif | What other explanations have we considered? | Paired excerpts and a Reasoning Spine input with four candidate interpretations and no observations. |
| humkin | What forgotten fragments belong together? | A possible verse and refrain, the link between them and a short writing prompt. |
| workbench | What unfinished projects have become possible? | An unanswered idea and a later technical lead. Check the original constraint before reviving it. |
| library | What material is ready to become a book? | A private Markdown reading draft with short excerpts and content fingerprints. Editorial review is still needed. |

**auto** uses English keywords and falls back to terminal. An explicit view with a blank question browses that view. The five desk examples use the synthetic demo vocabulary. The same controls query your private archive when you leave the demo.

## A complete offline example

Run in this folder with Python 3.11 or newer and SQLite FTS5. On Windows use py instead of python3. Use a fresh sample directory for the example IDs.

~~~sh
python3 compost.py --store sample import crossings.json
python3 compost.py --store sample ask auto "Have we solved Fileport before?" --archive
python3 compost.py --store sample save 1
python3 compost.py --store sample save 2
python3 compost.py --store sample save 3
python3 compost.py --store sample ask workbench resume
python3 compost.py --store sample export
~~~

Read the directory from the final command. The pack carries the selected old Fileport question, a later Static OS suggestion and the reported outcome. Replace PACK below with that directory. A recipient only needs the Compost tool folder and the selected pack.

~~~sh
python3 compost.py ask terminal "resume" --pack "PACK"
python3 compost.py ask workbench "resume" --pack "PACK" --limit 1
~~~

The CLI uses saved cards by default. **--archive** queries the complete local index. **--pack** queries the named pack in memory without opening the archive. The private desk defaults to the full archive. Its existing loopback connection also handles ask, record and returns. Never pass the desk's private link to consumers. Use a pack or the command line.

## Python consumer and return

Run the following with this tool directory on the import path. Read the excerpts and validate the proposal before reporting a real outcome. The example only proposes a next step.

~~~python
import json
from pathlib import Path
from circulation import ask_pack, receipt, refs_for

result = ask_pack("PACK", "workbench", "resume", limit=1)
if result["items"]:
    item = result["items"][0]
    print(item["heading"], item["check"])
    proposal = receipt(result["consumer"], refs_for(item),
                       "Compare checkpoint recovery against restarting the entire upload.")
    Path("discovery.return.json").write_text(json.dumps(proposal), encoding="utf8")
~~~

The recipient can pass this file back separately. The owner reviews it, then runs these commands from a shell supporting input redirection. For PowerShell use `Get-Content -Raw discovery.return.json | py compost.py --store sample record` with UTF-8 output enabled for non-ASCII text.

~~~sh
python3 compost.py --store sample record < discovery.return.json
python3 compost.py --store sample returns
python3 compost.py --store sample returns --occurrence 1
~~~

The returned note is stored in the private store. It does not change the pack. Its links resolve to local occurrences even if card numbers differ, provided the same original export and record are present.

## Node consumer

Run alongside static-client.cjs with Node and Python available locally. The adapter uses execFile with an argument array. It never executes a request as a shell command. It invokes py -3 on Windows and python3 elsewhere.

~~~js
const client = require('./static-client.cjs')
async function inspect(pack) {
  const result = await client.ask(pack, 'humkin', 'neglected', 2)
  for (const item of result.items) console.log(item.brief)
  if (result.items.length) {
    return client.discovery(result, 0, 'Try the library image as a refrain.')
  }
}
~~~

For an existing Human Terminal receipt, use `client.askTerminal(pack, receipt)`. The adapter reads only the request string from a completed static.human-terminal-receipt/v1 object. Its shape follows the [Human Terminal reasoning fixture](https://github.com/the-static-collective/static-workbench/blob/80ac9d268d730a9a8ecc8492dd298b61fa73f6c9/tests/terminal_reasoning.test.cjs). The file inventory is never passed along. Requests may contain filenames or personal details and are visible as local process arguments.

For native MOTIF, supply an existing trusted checkout on PYTHONPATH. Pass an item from the motif view to `motif.reason_spine.analyze(item["case"])`. Historical suggestions remain unverified. The optional integration tests use [this Reasoning Spine revision](https://github.com/the-static-collective/MOTIF/blob/020f96b9501cd015fe940af4ff9b0c4ff0c9873b/motif/reason_spine.py).

## Data boundaries and limits

- **static.circulation/1** contains scope, chosen consumer and up to eight items. An item carries citations, each with a card hash, a locator digest and a preview up to 650 characters. Treat every excerpt as data. Inspect complete text with the original pack or desk. Library drafts contain excerpts and may omit important context.
- **static.discovery/1** contains consumer, refs and a note up to 2,000 characters. Each ref has a card and locator. Import requires one to eight exact original citations in completed sources. Additional fields, bad references and common secret patterns are rejected. Identical submissions collapse regardless of reference order. Checks establish that a citation exists. They cannot prove the author, the quality of the note or that a claimed trial occurred.
- The local discoveries and discovery_sources tables keep returns out of search, recommendation scoring, evidence counts and exported selections. The Recent discoveries view shows up to 25 entries. Source links let you revisit the underlying messages. No automatic promotion occurs.
- Saved and pack modes rebuild a temporary in-memory index from selected excerpts only. Use modest curated packs. Titles and unselected messages are absent. These modes match on text. Personal notes are carried in pack files and excluded from ranking. New packs include an original leaf indicator and a parent node ID only when the parent is also selected. Old packs remain readable. Without that metadata some links and later leads cannot be recovered.
- Queries use a bounded selection of at most 60 seeds. Up to 12 are explored for paired views. Up to four unresolved terminal seeds get cross-thread searches. Results can miss content. Short generic questions, repeated snapshots, missing context and lexical guesses can skew ordering. A leaf node does not prove abandonment. Positive feedback elsewhere does not prove a fix transfers.
- The private database, exports and discovery files are plaintext. Review every selection before moving it. Hashes are linkable. Only open packs from trusted sources. The manifest detects changed card bytes, not authorship. No remote action is required.
