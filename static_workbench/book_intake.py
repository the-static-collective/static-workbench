"""Local EPUB/PDF text evidence. Content never becomes a command."""
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
import posixpath
import re
import shutil
import subprocess
from tempfile import TemporaryFile
from threading import Thread
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile, BadZipFile

MAX_BOOK = 20 * 1024 * 1024
MAX_TEXT = 2_000_000
MAX_PART = 2_000_000
MAX_SECTIONS = 300
MAX_PASSAGES = 12_000


class BookError(ValueError):
    pass


class BookReaderUnavailable(BookError):
    pass


class _Text(HTMLParser):
    blocks = set("p div section article li blockquote pre h1 h2 h3 h4 h5 h6 tr hr".split())
    hidden = set("head script style svg iframe template object noscript".split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = None

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        if tag in self.hidden:
            self.skip = tag
        elif tag in self.blocks:
            self.parts.append("\n\n")
        elif tag == "br":
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag not in self.hidden:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self.skip == tag:
            self.skip = None
        elif not self.skip and tag in self.blocks:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _passages(text):
    parts = []
    for block in re.split(r"\n[ \t]*\n+", text):
        block = " ".join(block.split())
        while len(block) > 900:
            cut = block.rfind(" ", 0, 901)
            cut = cut if cut >= 300 else 900
            parts.append(block[:cut])
            block = block[cut:].strip()
        if block:
            parts.append(block)
    return parts


def _member_path(path):
    if not path or path.startswith("/") or "\\" in path or "\x00" in path or ".." in path.split("/"):
        raise BookError("Unsafe EPUB member path.")
    return path


def _xml(data):
    # Parse only bounded UTF-8 XML. Do not let a DTD declare or expand entities.
    text = data.decode("utf-8-sig")
    if "\x00" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)\b", text, re.I):
        raise BookError("Unsupported EPUB XML declaration.")
    return ElementTree.fromstring(text)


def _epub(raw):
    try:
        with ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 3000 or len({entry.filename for entry in entries}) != len(entries):
                raise BookError("Unsupported EPUB archive directory.")
            for entry in entries:
                _member_path(entry.filename)

            def get(name, limit=MAX_PART):
                info = archive.getinfo(name)
                if info.file_size > limit or info.flag_bits & 1:
                    raise BookError("EPUB member is oversized or encrypted.")
                with archive.open(info) as f:
                    content = f.read(limit + 1)
                if len(content) > limit:
                    raise BookError("EPUB member is oversized.")
                return content

            if get("mimetype", 64) != b"application/epub+zip":
                raise BookError("This archive is not an EPUB.")
            metadata = _xml(get("META-INF/container.xml", 64_000))
            root = metadata.find("./{*}rootfiles/{*}rootfile")
            if root is None:
                raise BookError("EPUB has no package document.")
            package = _member_path(root.attrib["full-path"])
            opf = _xml(get(package, 512_000))
            items = opf.findall("./{*}manifest/{*}item")
            manifest = {item.attrib["id"]: item.attrib for item in items}
            order = opf.findall("./{*}spine/{*}itemref")
            if len(manifest) != len(items) or not 1 <= len(order) <= MAX_SECTIONS:
                raise BookError("EPUB reading order is missing or exceeds 300 sections.")
            size = 0
            for ref in order:
                item = manifest[ref.attrib["idref"]]
                url = urlsplit(item["href"])
                path = unquote(url.path, errors="strict")
                if url.scheme or url.netloc or url.query or not path or path.startswith("/") or "\\" in path:
                    raise BookError("Unsafe EPUB reading-order link.")
                target = _member_path(posixpath.normpath(posixpath.join(posixpath.dirname(package), path)))
                if item["media-type"] not in ("application/xhtml+xml", "text/html"):
                    yield ""
                    continue
                content = get(target)
                size += len(content)
                if size > MAX_TEXT:
                    raise BookError("EPUB text source exceeds the 2 MB study limit.")
                parser = _Text()
                parser.feed(content.decode("utf-8-sig"))
                parser.close()
                yield "".join(parser.parts)
    except (BadZipFile, KeyError, UnicodeError, ElementTree.ParseError, OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, BookError):
            raise
        raise BookError("EPUB is unreadable or uses an unsupported format.") from None


def _pdf(raw):
    if not raw.startswith(b"%PDF-"):
        raise BookError("This file is not a PDF.")
    executable = shutil.which("pdftotext")
    if not executable:
        raise BookReaderUnavailable("Text PDF reading needs Poppler (pdftotext) on the Workbench computer.")
    with TemporaryFile() as source:
        source.write(raw)
        source.seek(0)
        try:
            process = subprocess.Popen(
                [executable, "-f", "1", "-l", str(MAX_SECTIONS + 1), "-enc", "UTF-8", "-", "-"],
                stdin=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
        except OSError:
            raise BookReaderUnavailable("Could not start the local PDF reader.") from None
        output = bytearray()
        overflow = False

        def collect():
            nonlocal overflow
            with process.stdout:
                while chunk := process.stdout.read(65536):
                    if len(output) + len(chunk) > MAX_TEXT:
                        overflow = True
                        if process.poll() is None:
                            process.kill()
                        return
                    output.extend(chunk)

        reader = Thread(target=collect)
        reader.start()
        try:
            status = process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise BookError("PDF extraction took too long.") from None
        finally:
            reader.join()
        if overflow:
            raise BookError("PDF text exceeds the 2 MB study limit.")
        if status != 0:
            raise BookError("PDF is unreadable, protected, or does not allow text extraction.")
        pages = output.decode("utf-8", errors="replace").split("\f")
        if pages[-1] == "":
            pages.pop()
        if len(pages) > MAX_SECTIONS:
            raise BookError("PDF exceeds the 300-page study limit.")
        return pages


def read_book(raw, kind):
    if kind in ("py", "zip"):
        from .source_study import read_source
        return read_source(raw, kind)
    if not 0 < len(raw) <= MAX_BOOK:
        raise BookError("Choose a book no larger than 20 MiB.")
    if kind not in ("pdf", "epub"):
        raise BookError("Choose a PDF or EPUB.")
    texts = _pdf(raw) if kind == "pdf" else _epub(raw)
    prefix = "Page" if kind == "pdf" else "Section"
    sections = []
    count = 0
    for i, text in enumerate(texts, 1):
        passages = _passages(text)
        count += len(passages)
        if count > MAX_PASSAGES:
            raise BookError("Book exceeds the 12,000-passage study limit.")
        sections.append({"label": f"{prefix} {i}", "passages": passages})
    if len(sections) == 0:
        raise BookError("No readable sections were found.")
    return {
        "id": sha256(raw).hexdigest(),
        "kind": kind,
        "sections": sections,
        "no_text": [s["label"] for s in sections if not s["passages"]],
    }
