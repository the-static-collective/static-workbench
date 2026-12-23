import tempfile
import unittest
from pathlib import Path

import action_shelf


class ActionShelfAssets(unittest.TestCase):
    def test_only_exact_pinned_asset_is_served(self):
        owner = Path(__file__).with_name("vendor") / "living-lexicon.js"
        self.assertEqual(action_shelf.checked_lexicon(owner), owner.read_bytes())
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / owner.name
            self.assertIsNone(action_shelf.checked_lexicon(path))
            path.write_bytes(owner.read_bytes() + b";")
            self.assertIsNone(action_shelf.checked_lexicon(path))

    def test_offline_archive_lead_keeps_original_source(self):
        import json
        import compost

        messages = {
            "q": {"message": {"author": {"role": "user"}, "content": {"parts": [
                "I have a problem with duplicate photos in the field backup."
            ]}}},
            "a": {"parent": "q", "message": {"author": {"role": "assistant"}, "content": {"parts": [
                "Try a read-only list of identical files before making changes."
            ]}}},
            "r": {"parent": "a", "message": {"author": {"role": "user"}, "content": {"parts": [
                "That worked for the two copies in my sample."
            ]}}},
        }
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            sample = root / "conversations.json"
            sample.write_text(json.dumps([{"id": "photo", "title": "Duplicate photo copies",
                "current_node": "r", "mapping": messages}]), encoding="utf8")
            with compost.connect(root / "private") as db:
                compost.ingest(db, sample, lambda _: None)
                result = compost.circulation.ask(db, "auto", "duplicate", scope="archive")
                cited = [source for item in result["items"] for source in item["sources"]]
                self.assertTrue(any("That worked" in source["excerpt"] for source in cited))
                self.assertTrue(all(source["ref"]["locator"] for source in cited))
                self.assertEqual(result["execution"], "NONE")
