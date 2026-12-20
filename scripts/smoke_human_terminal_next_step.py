"""Exercise the real Workbench (or generated portable HTML) without remote effects."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Loopback Workbench origin or file:// portable HTML")
    parser.add_argument("--chromium", help="Optional local Chromium executable")
    args = parser.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "file:///")):
        parser.error("Use a loopback or local file URL.")
    with TemporaryDirectory() as folder, sync_playwright() as browser_api:
        for name, data in (
            ("a.jpg", b"fixture photo bytes"), ("b.png", b"fixture photo bytes"),
            ("c.txt", b"fixture photo bytes"),
        ):
            (Path(folder) / name).write_bytes(data)
        browser = browser_api.chromium.launch(executable_path=args.chromium)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url)
        nav = page.locator('[data-view="humanterminal"]')
        if nav.count():
            nav.click()
        panel = page.locator("#living-lexicon, #lexicon")
        expect(panel.get_by_role("heading", name="Next useful step")).to_be_visible()
        requests = []
        page.on("request", lambda req: requests.append((req.method, req.url)))

        entry = page.locator("#humanterminal-input, #intent")
        entry.fill("I think I’ve got the same photos in here twice.")
        expect(panel.get_by_text("You want to find identical photo files.")).to_be_visible()
        expect(panel.get_by_text("Choose a folder to check.")).to_be_visible()
        expect(panel.get_by_role("button", name="Run locally")).not_to_be_visible()
        expect(panel.get_by_text("#duplicates", exact=False)).not_to_be_visible()
        panel.get_by_label("Choose a folder", exact=True).set_input_files(folder)
        run = panel.get_by_role("button", name="Show identical files")
        expect(run).to_be_visible()
        expect(panel.locator("pre")).not_to_be_visible()
        run.click()
        expect(panel.get_by_text("1 identical-file group. No source files changed.")).to_be_visible()
        data = json.loads(panel.locator("pre").inner_text())
        assert data["duplicates"] == [["a.jpg", "b.png"]]
        assert all(item["path"] != "c.txt" for item in data["inventory"])
        assert (Path(folder) / "a.jpg").read_bytes() == b"fixture photo bytes"

        entry.fill("Delete the duplicate photos.")
        expect(panel.get_by_text("What would you like to check without changing any files?")).to_be_visible()
        expect(run).not_to_be_visible()
        expect(panel.locator("pre")).not_to_be_visible()
        if nav.count():
            expect(page.get_by_role("button", name="Open aperture")).to_be_visible()
        assert not errors, errors
        assert not [(method, url) for method, url in requests if method != "GET" or
                    (url.startswith("http") and not url.startswith("http://127.0.0.1:"))], requests
        context.close()
        browser.close()
    print("PASS: plain request -> one next action -> identical photos; no automatic read, deleted files or remote calls")


if __name__ == "__main__":
    main()
