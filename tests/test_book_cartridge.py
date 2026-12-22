import json
import pytest

from static_workbench.book_cartridge import StudyHold, witness_model, prepare_claims


BRIEF = [
    {"section":0,"passage":0,"text":"Mara holds the glass key."},
    {"section":2,"passage":0,"text":"Only the glass key opens the gate."},
]


def test_comparison_checks_literal_quotes_but_does_not_confirm_interpretation():
    reply = {
        "status":"suggestion","answer":"She may be able to open it.",
        "citations":[{"id":"E1","quote":"holds the glass key"},
                     {"id":"E2","quote":"opens the gate"}],
    }
    result = witness_model(json.dumps(reply), BRIEF)
    assert result["authority"] == "SUGGESTION_ONLY"
    assert result["citations"][1]["section"] == 2
    reply["citations"][0]["quote"] = "opened the gate"
    with pytest.raises(StudyHold, match="quote"):
        witness_model(json.dumps(reply), BRIEF)


def test_abstention_does_not_import_text_or_action():
    assert witness_model('{"status":"insufficient","answer":"do something","citations":[]}', BRIEF)["answer"] == ""
    with pytest.raises(StudyHold):
        witness_model('{"status":"insufficient","answer":"","citations":[],"tool":"shell"}',BRIEF)
    with pytest.raises(StudyHold, match="different"):
        witness_model(json.dumps({"status":"suggestion","answer":"guess","citations":[
            {"id":"E1","quote":"Mara holds"},{"id":"E1","quote":"glass key"}]}),BRIEF)


def test_compile_strips_source_words_from_claim_rows():
    confirmed = {"kind":"relationship","term":"Mara held the key","sign":"YES","excerpt":BRIEF[0]}
    claims = prepare_claims([confirmed])
    assert set(claims[0]["source"]) == {"section","passage","digest"}
    assert "Mara holds" not in str(claims)
    with pytest.raises(StudyHold):
        prepare_claims([{**confirmed,"execute":True}])


def test_comparison_uses_only_configured_loopback_and_checked_excerpt_data(monkeypatch):
    import static_workbench.book_cartridge as study
    monkeypatch.setenv("STATIC_WORKBENCH_BOOK_MODEL", "qwen3:0.6b")

    class Response:
        status = 200

        def read(self, cap):
            assert cap == 30_001
            return json.dumps({"model":"qwen3:0.6b","done":True,"message":{"content":json.dumps({
                "status":"suggestion","answer":"Mara may be able to open the gate.",
                "citations":[{"id":"E1","quote":"holds the glass key"},{"id":"E2","quote":"opens the gate"}],
            })}}).encode()

    class Socket:
        def __init__(self, host, port, timeout):
            assert (host,port,timeout)==("127.0.0.1",11434,20)

        def request(self, method, path, body, headers):
            packet=json.loads(body)
            assert (method,path)==("POST","/api/chat")
            assert packet["stream"] is False and packet["think"] is False
            assert "tools" not in packet
            assert len(json.loads(packet["messages"][1]["content"])["excerpts"]) == 2

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(study, "HTTPConnection", Socket)
    assert study.compare_local({"question":"Can Mara open the gate?", "excerpts":BRIEF})["status"]=="suggestion"


def test_no_cartridge_without_review_or_native_source(monkeypatch,tmp_path):
    from static_workbench.book_cartridge import StudyUnavailable, compile_reviewed
    with pytest.raises(StudyHold,match="review"):
        compile_reviewed({"book_id":"a"*64,"reviewed":False,"claims":[]})
    monkeypatch.setenv("STATIC_WORKBENCH_MOTIF_CHECKOUT", str(tmp_path))
    with pytest.raises(StudyUnavailable,match="missing"):
        compile_reviewed({"book_id":"a"*64,"reviewed":True,"claims":[]})
    path=tmp_path/"experiments/book-cartridge-001/book_cartridge.py"
    path.parent.mkdir(parents=True)
    path.write_text('raise RuntimeError("this must never execute")')
    with pytest.raises(StudyUnavailable,match="reviewed version"):
        compile_reviewed({"book_id":"a"*64,"reviewed":True,"claims":[]})
