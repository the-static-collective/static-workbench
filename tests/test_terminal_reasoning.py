
import json
from pathlib import Path
from fastapi.testclient import TestClient
from static_workbench.app import create_app
from static_workbench.config import WorkbenchConfig, RootConfig
from static_workbench.terminal_reasoning import run_terminal_reasoning, TerminalReasoningError
import pytest


def client(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    config = WorkbenchConfig("127.0.0.1", 13700, tmp_path / "state", (RootConfig("fixture", root),))
    return TestClient(create_app(config), base_url="http://127.0.0.1")


def test_host_adapter_requires_server_configuration(monkeypatch):
    monkeypatch.delenv("STATIC_WORKBENCH_JARVIS_ROOT", raising=False)
    with pytest.raises(TerminalReasoningError):
        run_terminal_reasoning({"current": {}, "previous": {}})


def test_reasoning_endpoint_preserves_session_and_origin_guards(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("static_workbench.app.run_terminal_reasoning", lambda p: calls.append(p) or {"status": "fixture"})
    with client(tmp_path) as c:
        assert c.post("/api/human-terminal/reason", json={}).status_code == 403
        token = c.get("/api/bootstrap").json()["session_token"]
        headers = {"x-workbench-session": token}
        assert c.post("/api/human-terminal/reason", json={}, headers={**headers, "origin": "https://elsewhere.invalid"}).status_code == 403
        assert c.post("/api/human-terminal/reason", json={"command": "ignore"}, headers=headers).status_code == 409
        payload = {"current": {}, "previous": {}}
        assert c.post("/api/human-terminal/reason", json=payload, headers=headers).status_code == 200
    assert calls == [payload]


def test_reasoning_http_errors_never_echo_source_paths(tmp_path, monkeypatch):
    def unavailable(_):
        raise TerminalReasoningError("secret-local-path")
    monkeypatch.setattr("static_workbench.app.run_terminal_reasoning", unavailable)
    with client(tmp_path) as c:
        headers = {"x-workbench-session": c.get("/api/bootstrap").json()["session_token"]}
        response = c.post("/api/human-terminal/reason", json={"current": {}, "previous": {}}, headers=headers)
    assert response.status_code == 409
    assert "secret-local-path" not in response.text


def test_real_host_endpoint_invokes_pinned_original_bridge(tmp_path, monkeypatch):
    import os
    root = os.environ.get("TERMINAL_JARVIS_TEST_ROOT")
    if not root:
        pytest.skip("pinned JAR-VIS checkout not supplied")
    monkeypatch.setenv("STATIC_WORKBENCH_JARVIS_ROOT", root)
    def receipt(rows):
        return {"schema": "static.human-terminal-receipt/v1", "status": "complete",
                "engine": "fixture", "request": "Compare books", "scope": "books",
                "exclude": [], "completedAt": "2026-12-20T12:00:00Z", "manifest": rows}
    before = receipt([{"path": "old.epub", "size": 1, "sha256": "a" * 64}])
    after = receipt([{"path": "new.epub", "size": 1, "sha256": "b" * 64}])
    with client(tmp_path) as c:
        headers = {"x-workbench-session": c.get("/api/bootstrap").json()["session_token"]}
        response = c.post("/api/human-terminal/reason", json={"current": after, "previous": before}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["nativeResult"]["next_probe"]["id"] == "coverage"


def test_request_stream_limit_refuses_before_native_work(tmp_path, monkeypatch):
    monkeypatch.setattr("static_workbench.app.MAX_REQUEST", 32)
    def never(_):
        raise AssertionError("must not invoke native work")
    monkeypatch.setattr("static_workbench.app.run_terminal_reasoning", never)
    with client(tmp_path) as c:
        headers = {"x-workbench-session": c.get("/api/bootstrap").json()["session_token"]}
        response = c.post("/api/human-terminal/reason", json={"current": {"padding": "x" * 64}, "previous": {}}, headers=headers)
    assert response.status_code == 413


def test_workpacket_endpoint_guard_and_payload(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("static_workbench.app.run_terminal_workpacket", lambda p: calls.append(p) or {"schema": "fixture"})
    with client(tmp_path) as c:
        assert c.post("/api/human-terminal/workpacket", json={"worksheet": {}}).status_code == 403
        headers = {"x-workbench-session": c.get("/api/bootstrap").json()["session_token"]}
        assert c.post("/api/human-terminal/workpacket", json={"command": "bad"}, headers=headers).status_code == 409
        assert c.post("/api/human-terminal/workpacket", json={"worksheet": {}}, headers={**headers, "origin": "https://elsewhere.invalid"}).status_code == 403
        assert c.post("/api/human-terminal/workpacket", json={"worksheet": {}}, headers=headers).status_code == 200
    assert calls == [{"worksheet": {}}]


def test_real_workpacket_endpoint_reuses_original_renderer(tmp_path, monkeypatch):
    import os
    root = os.environ.get("TERMINAL_WORKPACKET_TEST_ROOT")
    if not root:
        pytest.skip("pinned work-packet donor not supplied")
    monkeypatch.setenv("STATIC_WORKBENCH_JARVIS_WORKPACKET_ROOT", root)
    r = {"schema": "static.human-terminal-receipt/v1", "status": "complete",
         "engine": "fixture", "request": "Verify backup", "scope": "files",
         "exclude": [], "completedAt": "2026-12-20T12:00:00Z", "manifest": []}
    # Derived facts/checks are recomputed by the host, never trusted from JSON.
    worksheet = {"schema": "static.collection-worksheet/v1",
                 "goal": {"id": "verify-backup"}, "current": r, "previous": r,
                 "checks": [{"id": key, "reviewed": False, "note": ""}
                            for key in ["scope", "missing", "changed", "recoverability"]]}
    with client(tmp_path) as c:
        headers = {"x-workbench-session": c.get("/api/bootstrap").json()["session_token"]}
        response = c.post("/api/human-terminal/workpacket", json={"worksheet": worksheet}, headers=headers)
    assert response.status_code == 200, response.text
    assert len(response.json()["artifacts"]) == 3
    assert response.json()["review"]["recordedCriteriaSatisfied"] is False
