"""Exercise both book formats and the reading/correction loop in a real browser."""
from pathlib import Path
import os
import runpy
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
fixtures = runpy.run_path(str(ROOT / "tests/test_book_intake.py"))
first = "Mara holds the glass key."
third = "Only the glass key opens the north gate."
question = "How can Mara open the north gate with the glass key?"
correction = "Mara has the key; opening the gate has not happened in the text."


def ask(page):
    page.locator("#study-query").fill(question)
    page.get_by_role("button", name="Find passages").click()
    expect(page.get_by_text(first, exact=True)).to_be_visible()
    expect(page.get_by_text(third, exact=True)).to_be_visible()


def main():
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        config = folder / "workbench.toml"
        config.write_text(f'port = {port}\nstate_dir = "{folder}/state"\n[[roots]]\nid="demo"\npath="{folder}"\n')
        local = {**os.environ, "STATIC_WORKBENCH_CONFIG": str(config), "PYTHONPATH": str(ROOT)}
        serve = subprocess.Popen([sys.executable, "-c", "from static_workbench.app import main; main()"],
                                 env=local, cwd=ROOT, stdout=subprocess.DEVNULL)
        try:
            deadline = monotonic() + 10
            while True:
                try:
                    with urlopen(origin, timeout=1):
                        break
                except OSError:
                    if monotonic() > deadline or serve.poll() is not None:
                        raise
                    sleep(0.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("BOOK_CHROMIUM_BIN") or None)
                page = browser.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True,
                                        service_workers="block")
                outward = []

                def guard(route):
                    if route.request.url.startswith(origin + "/"):
                        route.continue_()
                    else:
                        outward.append(route.request.url)
                        route.abort()

                page.route("**/*", guard)
                page_errors = []
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                def desk():
                    page.goto(origin)
                    page.get_by_role("button", name="HumanTerminal").click()
                    page.get_by_text("Teach me from this book", exact=True).click()

                desk()
                pdf = {"name":"sample.pdf","mimeType":"application/pdf","buffer":fixtures["pdf"]([first,None,third])}
                page.locator("#study-file").set_input_files(pdf)
                expect(page.get_by_role("status").filter(has_text="No extractable text in Page 2")).to_be_visible()
                ask(page)
                expect(page.get_by_text("Page 1 · passage 1", exact=True)).to_be_visible()
                expect(page.get_by_text("Page 3 · passage 1", exact=True)).to_be_visible()
                page.locator("#study-kind").select_option("relationship")
                page.locator("#study-note").fill(correction)
                page.get_by_role("button", name="Save study note").click()
                expect(page.get_by_text(correction, exact=True)).to_be_visible()
                desk()
                page.locator("#study-file").set_input_files(pdf)
                ask(page)
                expect(page.get_by_text(correction, exact=True)).to_be_visible()
                page.get_by_role("button", name="Forget this book’s notes").click()
                expect(page.get_by_text(correction, exact=True)).to_have_count(0)

                book = fixtures["epub"]({"first":f"<p>{first}</p>", "second":f"<p>{third}</p>"})
                data = page.evaluate_handle("""bytes => {
                  const transfer = new DataTransfer();
                  transfer.items.add(new File([new Uint8Array(bytes)], 'sample.epub', {type:'application/epub+zip'}));
                  return transfer;
                }""", list(book))
                page.locator("#book-study").dispatch_event("drop", {"dataTransfer":data})
                ask(page)
                expect(page.get_by_text("Section 1 · passage 1", exact=True)).to_be_visible()
                assert not outward, outward
                assert not page_errors, page_errors
                print("390 px browser: PDF page 2 flagged; two cited PDF pages; correction survives reload and can be forgotten; EPUB drop, no outbound requests.")
        finally:
            serve.terminate()
            serve.wait(timeout=10)


if __name__ == "__main__":
    main()
