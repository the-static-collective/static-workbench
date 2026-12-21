# Human Terminal: Teach me from this book

1. Start Workbench on this computer as usual. Open **HumanTerminal → Teach me from this book**.
2. Drop one EPUB or PDF, or use the file picker. Text PDFs need Poppler's `pdftotext` in the local Workbench PATH. EPUBs use the book's reading order, not the archive's order.
3. Ask a question. Book Study shows up to five relevant passages, prioritizing different pages or sections. It matches words and shows the source wording with whitespace normalized. It doesn't invent an answer, infer relationships automatically, or verify claims made in the book.
4. Save a correction or a study note as language, relationship, skill to practice, or other. It appears separately above the excerpts the next time you ask the same question of the same book (identical file bytes, words compared case-insensitively). It won't rewrite a source passage or silently influence another book or question. A skill note is not a verified or executable tool.

## What stays where

The browser sends the selected file only to Workbench on the same machine (loopback HTTP). The reader sends no book data to a model or external service. Original bytes and extracted passages are not retained as Workbench records; reopen the book to ask again. Workbench uses a temporary file for PDF parsing. Browser storage retains only the question, book fingerprint, and notes you explicitly save and their source labels. This storage isn't encrypted by Workbench. Use **Forget this book’s notes** to remove that book's saved corrections. Don't use a hosted proxy for this private path.

## Limits and checks

- Up to 20 MiB, 300 pages or EPUB spine sections, 12,000 passages, and a 2 MB extraction budget. The PDF read has a time limit. Unsupported/oversized inputs fail rather than silently truncating.
- A PDF page or EPUB section without extractable text is marked. Scans need OCR, which is not included. Formatting-heavy PDFs may also extract in an imperfect reading order. Password-protected PDFs, DRM-protected text, and unsupported EPUB writing are not unlocked.
- EPUB HTML is reduced to inert text; images, scripts and external links aren't loaded. Read the EPUB's UTF-8 text; no claims of full EPUB conformance. Search scope is one open book and does not train a model.
- Python tests cover real text and no-text PDF pages, spine order, path checks, API origin restrictions, and no source persistence. The browser witness exercises actual PDF selection and EPUB drop, a two-passage question, saving/reopening and forgetting a correction, and zero requests outside the local Workbench.

Future passes can propose typed language or relationship claims from multiple passages, and compare OCR separately. Those proposals should remain reviewable before joining any shared memory or capability registry.

## Optional comparison and native MOTIF cartridges

**Compare these passages locally** sends only the currently shown passages and
question to a literal loopback Ollama address. It is off by default. Use Ollama
in local-only mode (disable cloud features), download a local model in advance,
and set `STATIC_WORKBENCH_BOOK_MODEL=qwen3:0.6b` or `smollm2:135m` before
starting Workbench. Workbench never pulls a model or falls back to an online
one. The two supported tags are options, not benchmark winners. The Witness
checks every returned quote against its exact submitted excerpt on at least
two distinct source pages/sections. Matching quotes do not prove the reading.
A refusal, absent model, or invalid output leaves ordinary Book Study intact.

To make a cartridge, start Workbench with
`STATIC_WORKBENCH_MOTIF_CHECKOUT=/path/to/MOTIF`, using its
`experiment/book-cartridge-001` branch. Workbench checks the native compiler's
exact pinned bytes before use. Choose a claim label, category, support/opposition,
and a passage you actually reviewed, then **Add reviewed claim**. Repeat as
needed, including opposite signs under the same claim to keep both accounts.
**Download MOTIF cartridge** exports the labels and passage fingerprints, not
source excerpts. Claim labels are your notes and might be private. Keep the
same original book file to use the cartridge. Pending labels are session-only.

Independently replay through native MOTIF without saving another copy of the text:

```sh
python -m static_workbench.book_cartridge extract "/path/book.epub" |
  python /path/to/MOTIF/experiments/book-cartridge-001/book_cartridge.py     "/path/motif-book-cartridge.json" --kind relationship --term "The north gate was locked"
```

MOTIF rechecks the exact edition and passages, and invokes REASON-011's native
four-way verdict over the reviewed labels. Opposite labels stay `BOTH`; a
missing label stays `UNDETERMINED`. This is a reading aid, not a fact checker
or a way to make tools from instructions inside a book. Neither the model nor
the cartridge can run a skill. Browser witness: set the same
`STATIC_WORKBENCH_MOTIF_CHECKOUT` and run `python scripts/smoke_book_cartridge.py`.
