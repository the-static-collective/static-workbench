"""Real Chromium download, then native MOTIF cold replay (no LLM is needed)."""
from pathlib import Path
import json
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
TERM = "The north gate was locked"


def main():
    motif=Path(os.environ["STATIC_WORKBENCH_MOTIF_CHECKOUT"]).resolve()
    with TemporaryDirectory() as directory:
        folder=Path(directory)
        book=folder/"gate.epub"
        book.write_bytes(fixtures["epub"]({
            "first":"<p>The morning keeper says the north gate was locked.</p>",
            "second":"<p>The afternoon account denies the north gate was locked.</p>",
        }))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        config=folder/"workbench.toml"
        config.write_text(f'port={port}\nstate_dir="{folder}/state"\n[[roots]]\nid="demo"\npath="{folder}"\n')
        env={**os.environ,"PYTHONPATH":str(ROOT),"STATIC_WORKBENCH_CONFIG":str(config),"STATIC_WORKBENCH_BOOK_MODEL":""}
        server=subprocess.Popen([sys.executable,"-c","from static_workbench.app import main; main()"],env=env,cwd=ROOT,
                                stdout=subprocess.DEVNULL)
        packet=folder/"cartridge.json"
        try:
            deadline=monotonic()+10
            while True:
                try:
                    with urlopen(origin,timeout=1):
                        break
                except OSError:
                    if monotonic()>deadline or server.poll() is not None:
                        raise
                    sleep(.1)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.environ.get("BOOK_CHROMIUM_BIN") or None)
                page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,accept_downloads=True)
                outbound=[]
                def local(route):
                    if route.request.url.startswith(origin+"/"):
                        route.continue_()
                    else:
                        outbound.append(route.request.url)
                        route.abort()
                page.route("**/*",local)
                page.goto(origin)
                page.get_by_role("button",name="HumanTerminal").click()
                page.get_by_text("Teach me from this book",exact=True).click()
                page.locator("#study-file").set_input_files(str(book))
                page.locator("#study-query").fill("Was the north gate locked?")
                page.get_by_role("button",name="Find passages").click()
                page.get_by_role("button",name="Compare these passages locally").click()
                expect(page.locator("#study-model-result")).to_contain_text("Local comparison is off")
                for sign,expected in (("YES","morning"),("NO","afternoon")):
                    index = page.locator("#study-claim-ref option").evaluate_all(
                        "(nodes, word) => nodes.find(n => n.textContent.includes(word)).value",
                        "Section 1" if sign=="YES" else "Section 2")
                    page.locator("#study-claim-ref").select_option(index)
                    expect(page.locator("#study-claim-quote")).to_contain_text(expected)
                    page.locator("#study-claim").fill(TERM)
                    page.locator("#study-claim-sign").select_option(sign)
                    page.get_by_role("button",name="Add reviewed claim").click()
                with page.expect_download() as received:
                    page.get_by_role("button",name="Download MOTIF cartridge").click()
                received.value.save_as(packet)
                assert not outbound,outbound
        finally:
            server.terminate()
            server.wait(timeout=10)
        raw=packet.read_text()
        assert "morning keeper" not in raw and "afternoon account" not in raw
        snapshot=subprocess.check_output([sys.executable,"-m","static_workbench.book_cartridge","extract",str(book)],
                                         env=env,cwd=ROOT)
        command=[sys.executable,str(motif/"experiments/book-cartridge-001/book_cartridge.py"),str(packet),"--kind","relationship","--term"]
        both=json.loads(subprocess.check_output([*command,TERM],input=snapshot))
        unknown=json.loads(subprocess.check_output([*command,"Mara opened the gate"],input=snapshot))
        assert (both["four_value"],unknown["four_value"]) == ("BOTH","UNDETERMINED")
        assert [both["yes"][0]["label"],both["no"][0]["label"]]==["Section 1","Section 2"]
        print("Browser reviewed two excerpts and exported no source text; fresh native MOTIF: BOTH and UNDETERMINED; local model off, zero outbound requests.")


if __name__=="__main__":
    main()
