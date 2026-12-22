from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile, ZipInfo

from static_workbench.book_intake import BookError, read_book
from static_workbench.source_study import read_source

ARGPARSE = b"""import argparse
p = argparse.ArgumentParser()
p.add_argument('--preview', action='store_true')
p.add_argument('--keep', action='store_false')
"""
CLICK = b"""import click as cli
@cli.option('--verbose', is_flag=True)
def app(verbose): pass
"""


def package(entries):
    data = BytesIO()
    with ZipFile(data, "w") as z:
        for path, text in entries:
            z.writestr(path, text)
    return data.getvalue()


class SourceStudyTests(unittest.TestCase):
    def test_no_python_exec_and_no_source_text_in_pattern_cartridge(self):
        with TemporaryDirectory() as folder:
            marker = Path(folder) / "executed"
            code = ARGPARSE + f"open({str(marker)!r}, 'w').write('donor code ran')\n".encode()
            result = read_book(code, "py")
            self.assertFalse(marker.exists())
            self.assertEqual(result["kind"], "epub")  # real in-memory EPUB snapshot
            self.assertEqual(result["study_kind"], "source")
            self.assertIn("argparse.ArgumentParser()", str(result["sections"]))
            cartridge = result["pattern_cartridge"]
            self.assertFalse(cartridge["execution_permitted"])
            self.assertNotIn("donor code ran", json.dumps(cartridge))
            self.assertEqual(cartridge["patterns"][0]["variants"], ["argparse.switch"])
            self.assertEqual([e["direction"] for e in cartridge["patterns"][0]["evidence"]], ["on", "off"])

    def test_comparison_distinguishes_shared_shape_from_identical_copies(self):
        data = package([("one.py", ARGPARSE), ("copy.py", ARGPARSE), ("other.py", CLICK)])
        patterns = read_source(data, "zip")["pattern_cartridge"]["patterns"]
        group = next(g for g in patterns if g["pattern"] == "cli.boolean-switch")
        self.assertEqual(group["variants"], ["argparse.switch", "click.switch"])
        self.assertEqual(group["distinct_file_contents"], 2)
        self.assertEqual(group["status"], "SHARED_SHAPE_NOT_TESTED")
        self.assertTrue(all("file_sha256" in e and e["line"] > 0 for e in group["evidence"]))
        self.assertEqual(len(group["evidence"]), 3)

    def test_blocks_archive_paths_links_and_no_python(self):
        bad_link = ZipInfo("module.py")
        bad_link.create_system = 3
        bad_link.external_attr = 0o120777 << 16
        for entries in [[("../module.py", CLICK)], [(bad_link, CLICK)], [("README", "nothing")]]:
            with self.subTest(entries=entries), self.assertRaises(BookError):
                read_source(package(entries), "zip")

    def test_dynamic_or_unparsed_code_does_not_invent_matches(self):
        data = package([("first.py", b"p.add_argument('--fake', action='store_true')"),
                        ("second.py", b"if what\n")])
        result = read_source(data, "zip")
        self.assertEqual(result["pattern_cartridge"]["patterns"], [])
        self.assertEqual(result["source_files"][1]["scan"], "SYNTAX_NOT_PARSED")
