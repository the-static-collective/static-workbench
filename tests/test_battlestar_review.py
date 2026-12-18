from fastapi.testclient import TestClient
from static_workbench.app import create_app
from static_workbench.config import RootConfig, WorkbenchConfig

def test_battlestar_read_only_door(tmp_path):
    root=tmp_path/"root";root.mkdir()
    cfg=WorkbenchConfig(bind_host="127.0.0.1",port=13700,state_dir=tmp_path/"state",roots=(RootConfig("static",root),))
    with TestClient(create_app(cfg),base_url="http://127.0.0.1") as c:
        before=c.get("/api/events").json()
        assert 'href="/battlestar"' in c.get("/").text
        page=c.get("/battlestar")
        assert page.status_code==200 and "review-file" in page.text
        assert "connect-src 'none'" in page.text
        js=c.get("/assets/battlestar.js").text
        assert "UNVERIFIED IMPORT" in js and "textContent" in js
        assert "fetch(" not in js and "innerHTML" not in js
        assert c.post("/battlestar",json={}).status_code==405
        assert c.get("/battlestar",headers={"host":"evil.example"}).status_code==400
        assert c.get("/api/events").json()==before
