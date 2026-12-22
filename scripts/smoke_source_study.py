"""Real file drop, read-only cartridge download and no outbound browser requests."""
from io import BytesIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import urlopen
from zipfile import ZipFile

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    out = BytesIO()
    with ZipFile(out, "w") as z:
        z.writestr("arg.py", "import argparse\np = argparse.ArgumentParser()\np.add_argument('--preview', action='store_true')\n")
        z.writestr("decorator.py", "import click\n@click.option('--check',is_flag=True)\ndef main(check): pass\n")
        shadowed = ROOT / "tests/fixtures/source-study/shadowed-click.py"
        z.writestr("lookalike.py", shadowed.read_bytes())
    return out.getvalue()


def main():
    external = os.environ.get("BOOK_SOURCE_ARCHIVE")
    raw = Path(external).read_bytes() if external else fixture()
    with TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        origin = f"http://127.0.0.1:{port}"
        path = Path(folder)
        config = path / "workbench.toml"
        config.write_text(f'port={port}\nstate_dir="{folder}/state"\n[[roots]]\nid="demo"\npath="{folder}"\n')
        env = {**os.environ, "STATIC_WORKBENCH_CONFIG": str(config), "STATIC_WORKBENCH_BOOK_MODEL": ""}
        server = subprocess.Popen([sys.executable, "-c", "from static_workbench.app import main; main()"],
                                  env=env, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = monotonic() + 10
            while True:
                try:
                    with urlopen(origin, timeout=1):
                        break
                except OSError:
                    if monotonic() > deadline or server.poll() is not None:
                        raise
                    sleep(.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("BOOK_CHROMIUM_BIN") or None)
                page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                        has_touch=True, accept_downloads=True)
                outbound = []
                def local(route):
                    if route.request.url.startswith(origin + "/"):
                        route.continue_()
                    else:
                        outbound.append(route.request.url)
                        route.abort()
                page.route("**/*", local)
                page.goto(origin)
                page.get_by_text("Open HumanTerminal", exact=True).click()
                page.locator("#book-study").evaluate("""(el,bytes) => {
                  const dt = new DataTransfer();
                  dt.items.add(new File([new Uint8Array(bytes)],'package.zip',{type:'application/zip'}));
                  el.dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}));
                }""", list(raw))
                count = 2 if external else 3
                expect(page.locator("#study-status")).to_contain_text(f"{count} Python file(s) read without running")
                expect(page.locator("#study-source-list")).to_contain_text("argparse.switch / click.switch")
                if not external:
                    expect(page.locator("#study-source-list")).to_contain_text("lookalike.py:5")
                    expect(page.locator("#study-source-list")).to_contain_text("Not counted.")
                with page.expect_download() as saved:
                    page.get_by_role("button", name="Download pattern cartridge").click()
                packet = json.loads(saved.value.path().read_text())
                assert packet["patterns"][0]["distinct_file_contents"] == 2
                if not external:
                    assert packet["syntax_leads"][0]["reason"] == "CLICK_BINDING_NOT_ESTABLISHED"
                assert not packet["execution_permitted"] and not packet["learner_updated"]
                assert not outbound, outbound
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("Dropped source ZIP; compared two dialects and downloaded inert patterns; no outbound requests.")


if __name__ == "__main__":
    main()
