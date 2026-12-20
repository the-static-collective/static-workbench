# Human Terminal: What’s it doing?

A person should be able to take the next useful step without learning the routing vocabulary. The Workbench Living Lexicon owns the first response; the portable Static OS terminal consumes the same module by commit pin.

| Words a person might use | What the first response does |
|---|---|
| I think I’ve got the same photos in here twice. | Says it will check exact photo file copies; prompts for one folder. Once selected, offers **Show identical files**. Nothing runs until clicked. |
| Compare these folders. | Asks for the first folder, then the second, then offers the local comparison. |
| These pictures look alike. | Explains that this tool checks exact file copies, not visual similarity, and asks whether exact copies would help. |
| Delete the duplicate photos. | Offers no execution button. Asks what the person wants to check without changing the files. |
| What is a hash? | Help only. No scan or automatic file reading. |

For photos, the check filters to common image-file extensions. It compares exact bytes via the existing local fingerprint primitive, not scenes, metadata similarity, or how alike pictures look. Browser-unavailable checks report a blocker. No shell, upload, automatic read or new effect. APERTURE remains an explicit, separate action even though the text input is shared.

## Copy this test, not the vocabulary

In another capability, write down one ordinary utterance, the first useful action and its prerequisites, what is allowed to happen on click, and what must not happen. Add an unsupported or ambiguous utterance as a negative control. Use a local fixture, assert one real result, and keep technical details available on demand. The reusable example here is in tests/living_lexicon.test.cjs. TEACHME advertises the source capability, not permission to execute it.
