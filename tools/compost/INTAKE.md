# Continuous composting

Compost remembers the local paths you choose. A refresh checks them for changes. Search includes earlier versions, even after a file disappears. Keep the original files for verification. The index cannot reconstruct an entire backup.

## Try it on Windows

1. Open **START-WINDOWS.cmd** in this folder. Choose **Add a source to track**.
2. Choose **Folder of ChatGPT ZIPs** and select a folder containing only finished ChatGPT export ZIPs. Leave the ZIPs intact. Confirm the first scan. A backup already imported in the same store is recognized by its fingerprint.
3. Open **Sources** in the desk. Choose a source to see its latest counts and up to 50 changes. **Read version** opens a card where text is available. **Earlier versions** follows an item's history. A backup change describes a whole file. Find its conversations through ordinary search.
4. Stop the desk with Ctrl+C in the console. Move another finished ZIP into that folder. Choose **Refresh tracked sources** in the launcher. New and edited conversations enter the index. Exact repeats link to existing threads.
5. For periodic intake, choose **Watch sources every 5 minutes**. Leave the console running. Stop it with Ctrl+C before reopening the desk. No startup service is installed.

For music, try **the separate demo** first. Search for **orchard**. The two songs share a title. An explicit parent ID connects them. Each has its own lyrics and style, and each can be saved separately.

## Choose a source

| Kind | What to select | What changes |
| --- | --- | --- |
| `backup` | One ChatGPT ZIP or conversation JSON, or a dedicated folder of ZIPs | Each top-level ZIP has a history by filename. A repeated conversation needs both the same ID and the same JSON object bytes in an earlier completed export. Reformatting can create another observation. |
| `documents` | Folder, file or ZIP, including an exported GitBook | Tracks relative paths and content fingerprints. Reads UTF-8 Markdown, HTML text, journals, captions, lyrics, supported code and basic DOCX/ODT text. A rename can appear as one missing path and one new path. |
| `git` | A trusted local checkout root or bare mirror, with Git installed | Records reachable commit messages and parent IDs, branch tips and supported files at those tips. Includes local and remote-tracking branches available on disk. Updates when the local refs change. |
| `catalog` | One UTF-8 JSON, JSONL, NDJSON, CSV or TSV, optionally inside a ZIP | Tracks one row per unique song or version ID. Changes to mapped fields create new versions. Play counts and row order alone have no effect with the default mapping. |
| `returns` | Dedicated folder of top-level `*.return.json` files | Validates [discovery returns](CIRCULATION.md) against this store. Replays are deduplicated. These private notes stay separate from source evidence. |

Git intake leaves the working tree alone. It does no fetching or checkout. Files from earlier commits are searchable if observed at a branch tip during a scan. To include uncommitted files, track a selected working folder as documents. For GitBook, refresh the local export yourself. There is no live GitBook connection.

## Preview a music export

Run commands from this directory with Python 3.11 or later. On Windows, substitute `py -3` for `python3`. Preview works before you create a store.

```sh
python3 compost.py shape sample-songs.json
python3 compost.py shape music.zip
```

The preview reports names, types and suggested mappings from up to 20 rows. It omits song values. File names and field names can still contain private information. With several matching ZIP members it lists up to 100 candidates. With several recognized JSON lists it reports their names. The sample is synthetic. An actual Suno account export may have different fields or omit lyrics, remix links or other metadata.

If the preview matches, use **Add a source to track** and choose **Song catalog or music export ZIP**. Cancel after preview to leave the index untouched. If the layout differs, choose a custom mapping. For example, save the following as `music-map.json` if your ZIP contains a file called `music.json` with songs under `library.entries`.

```json
{
  "member": "music.json",
  "root": "library.entries",
  "fields": {
    "id": "track.key",
    "title": "track.name",
    "lyrics": "words",
    "parent": "source.clip_id",
    "prompt": null
  }
}
```

Omit `member` for a plain file and `root` for a top-level array. Use exact column names or dotted paths. Omitted targets use automatic detection per row. Set a target to `null` to disable it. Available targets are `id`, `title`, `lyrics`, `prompt`, `style`, `album`, `created`, `duration`, `parent`, `version` and `artist`. A timestamp with timezone or a Unix time in seconds or milliseconds enables chronological sorting.

```sh
python3 compost.py shape music.zip --mapping music-map.json
python3 compost.py track catalog music.zip --mapping music-map.json
```

Each row needs an ID and title. Duplicate IDs stop the scan. Use a stable ID for each version, even when several versions share a name. Map `parent` only if the source identifies the original. The desk links one hop to current matches in the same catalog. It never guesses from a shared title. The reader indexes supplied text and metadata. It does no audio analysis, transcription or downloads.

Use one mapping per path. Re-register the same path to change its mapping. Replace a catalog at that path to preserve its history. A new path creates a separate source.

## Command line

Use only the source lines you need. Replace sample paths and numeric IDs with your own. For a separate store, put `--store PATH` before the command each time.

```sh
python3 compost.py track backup ~/Exports/ChatGPT
python3 compost.py track documents ~/Journals
python3 compost.py track documents ~/Exports/book.zip
python3 compost.py track git ~/Mirrors/MOTIF.git
python3 compost.py track returns ~/DiscoveryInbox
python3 compost.py feeds
python3 compost.py refresh
python3 compost.py changes 1 --limit 20
python3 compost.py history 7
python3 compost.py lineage 42
python3 compost.py pause 1
python3 compost.py refresh 1
python3 compost.py watch --seconds 300 --cycles 2
```

- `feeds` lists local paths, feed IDs and the last successful scan. Use a feed ID for `changes`, `pause` or `refresh`. A successful numbered refresh reactivates a paused source. A new source with a failed first scan remains paused.
- `changes` defaults to 50 entries across sources and accepts up to 500. Use a revision ID with `history` for up to 100 states back from that change. Use an occurrence ID with `lineage` to check a card's origin or repeated appearances.
- `watch` checks immediately and then waits between scans. Omit `--cycles` to continue until interrupted. Each manual refresh and every twelfth interval after the first scan fingerprints backups fully. Intermediate cycles use backup size and modification time as a shortcut. Run a manual refresh if a replacement preserves both. Documents and catalogs are read again to detect changes. Git skips unchanged tips.
- `import` remains the one-time importer. Choose `track backup` for cross-export conversation reuse.

## Retention and limits

The private store is plaintext and contains paths, selected source content and previous versions. Pausing a feed or removing a file preserves the index. Keep the store outside shared folders and choose narrow sources. Filename and possible-secret checks can miss sensitive material or skip harmless text. Review saved cards before exporting.

A missing entry means it fell out of a completed scan, including files that became ineligible. Check skip counts. An unreadable or flagged replacement can leave the last accepted version visible. Latest means latest indexed observation. A failed scan of a catalog, document folder, repository or returns inbox rolls back that scan. ChatGPT intake checkpoints separately so a completed backup and partial progress survive an interruption. Put only completed downloads in watched folders.

Documents, Git file contents and office document XML have a 4 MiB limit per item. Common build directories, hidden paths, links and selected sensitive names are skipped during folder scans. There is no PDF reader or OCR. Catalog metadata is read into memory with a 64 MiB limit on the selected file or ZIP member. Other ZIP members such as media are left alone. Large collections and many Git branches can require considerable disk space.
