# Human Terminal / Living Lexicon
One input. Describe the outcome you want. Recognized words become suggested command tags, not automatic authority.

## Getting started
Open Workbench → HumanTerminal. Type "find duplicate books", choose a folder, and select Run locally. The plan expands to inventory → hash → duplicates. The files are read in the browser, never uploaded by the Lexicon, and never modified. The original APERTURE form remains an independent local semantic receipt surface. Use What's possible? or Clarify further at any time.

## Command reference
The [source-owned registry](../../static_workbench/web/living-lexicon.js) is the single source for aliases, descriptions, prerequisites, dependencies and result classes. The in-app legend is generated from it. These examples do not define a second registry.

| Tag | Meaning | Required |
| --- | --- | --- |
| #inventory | List relative paths and sizes | selected folder |
| #count | Count matching files | inventory |
| #hash | SHA-256 fingerprints | inventory, Web Crypto |
| #duplicates | Group identical content; never delete | hash |
| #compare | Missing, extra, changed, unchanged paths | hash, reference folder |
| #help | Explain commands | nothing |
| #available | Show vocabulary and availability | nothing |
| #clarify | Revise intention | nothing |
| #why | Explain proposed plan | nothing |

Tags are optional: "fingerprint these files" recognizes #hash. "What is a hash?" is explanation only. Negation, alternative wording and mutation requests are unresolved rather than silently executed. Choose scope explicitly when desired; books means filename extensions, not validated books or unique works.

## Portability / Static OS
The browser module exports commands, infer, selectFiles, execute and mount. Use the same module in a local Static OS browser surface rather than copying a second vocabulary. Its executor accepts selected files and a digest function, never shell strings. Native Static OS installation is not established by this change. Future adapter-backed tags must point to a source-owned operation descriptor and check live capability availability; a descriptor does not itself grant execution.

## Limits and verification
Up to 5,000 matching files per collection; SHA-256 operations limit each file to 32 MiB and both collections together to 256 MiB. Comparison is by relative path and content, not title. Empty folder pickers may provide no files. Browser directory selection and secure-context Web Crypto support are required. Use the standalone Python approach for large collections. No model, account, API, deployment, or scheduled job is required. No arbitrary shell, project mutations, or automatic publication.

Run the focused Node test with `node --test tests/living_lexicon.test.cjs`. Run the existing Workbench suite separately with `pytest -q`. Native OS and browser field tests remain to be performed. This Home page is intentionally versioned in the repository; it can seed a native GitHub wiki without losing source history.

## Learn the neighborhood — TEACHME v1

This repository now publishes its own [TEACHME descriptor](../../TEACHME.json). With CANNON and the participating revisions checked out under a common local parent, invoke its source-owned discovery engine:

```sh
node ~/static/CANNON/scripts/teachme.cjs ~/static static-workbench
```

The result is a local capability atlas, not an execution or canon grant. Missing descriptors and unavailable checkouts remain visible. See [CANNON USEME](https://github.com/the-static-collective/CANNON/blob/feature/useme-teachme-001/USEME.md) for the standard. No background discovery or duplicate registry is installed. Native contextual menu import is a subsequent adapter step.
