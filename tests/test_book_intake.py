from io import BytesIO
from zipfile import ZipFile
import shutil

import pytest

from static_workbench.book_intake import BookError, read_book


def epub(chapters, spine=("first", "second"), extra=None):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OPS/book.opf"/></rootfiles></container>')
        items = "".join(f'<item id="{key}" href="{key}.xhtml" media-type="application/xhtml+xml"/>' for key in chapters)
        refs = "".join(f'<itemref idref="{key}"/>' for key in spine)
        archive.writestr("OPS/book.opf", f"<package><manifest>{items}</manifest><spine>{refs}</spine></package>")
        for key, body in chapters.items():
            archive.writestr(f"OPS/{key}.xhtml", body)
        if extra:
            archive.writestr(*extra)
    return stream.getvalue()


def pdf(pages):
    # A hand-built, real PDF. None denotes a page with no extractable text.
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               ("<< /Type /Pages /Count %d /Kids [%s] >>" % (len(pages), " ".join(f"{4+2*i} 0 R" for i in range(len(pages))))).encode(),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, line in enumerate(pages):
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5+2*i} 0 R >>".encode())
        content = (f"BT /F1 14 Tf 72 720 Td ({line}) Tj ET".encode() if line else b"0 0 10 10 re f")
        objects.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    body = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    start = len(body)
    body += f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()
    body += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    return body + f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()


def test_epub_uses_spine_order_and_inert_text():
    data = epub(dict(first="<h1>North Gate</h1><p>Mara holds the glass key.</p><script>do not run</script>",
                     second="<p>Only the glass key opens the north gate.</p>"), spine=("second", "first"))
    result = read_book(data, "epub")
    assert [s["label"] for s in result["sections"]] == ["Section 1", "Section 2"]
    assert result["sections"][0]["passages"] == ["Only the glass key opens the north gate."]
    assert result["sections"][1]["passages"][-1] == "Mara holds the glass key."
    assert "do not run" not in str(result)
    assert result["id"] == read_book(data, "epub")["id"]


def test_bad_archive_does_not_read_outside_book():
    data = epub({"first":"<p>Foo</p>"}, spine=("first",), extra=("../escape", "forbidden"))
    with pytest.raises(BookError, match="Unsafe EPUB"):
        read_book(data, "epub")


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="Poppler not installed")
def test_real_pdf_keeps_page_numbers_and_flags_no_text():
    result = read_book(pdf(["Mara holds the glass key.", None, "Only the glass key opens the north gate."]), "pdf")
    assert [s["label"] for s in result["sections"]] == ["Page 1", "Page 2", "Page 3"]
    assert result["sections"][1]["passages"] == []
    assert result["no_text"] == ["Page 2"]
    assert result["sections"][2]["passages"] == ["Only the glass key opens the north gate."]


def test_intake_is_loopback_only_and_does_not_save_book(tmp_path):
    from fastapi.testclient import TestClient
    from static_workbench.app import create_app
    from static_workbench.config import WorkbenchConfig
    app = create_app(WorkbenchConfig("127.0.0.1", 13700, tmp_path, ()))
    data = epub({"first": "<p>This book stays local.</p>"}, spine=("first",))
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1)) as c:
        url = "/api/human-terminal/learn-book?kind=epub"
        headers = {"Origin": "http://127.0.0.1", "x-workbench-study":"book/v1", "Content-Type":"application/octet-stream"}
        assert c.post(url, content=data).status_code == 403
        assert c.post(url, content=data, headers={**headers,"Origin":"https://another.example"}).status_code == 403
        response = c.post(url, content=data, headers=headers)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["sections"][0]["passages"] == ["This book stays local."]
    assert not any(path.is_file() and b"This book stays local." in path.read_bytes() for path in tmp_path.glob("*"))
    with TestClient(app, base_url="http://127.0.0.1", client=("198.51.100.2", 1)) as c:
        assert c.post(url, content=data, headers=headers).status_code == 403
