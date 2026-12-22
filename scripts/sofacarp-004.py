import json
import hashlib
from pathlib import Path

def pressure(corpus):
    supported = set(corpus["supported"])
    rows = []
    for donor in corpus["donors"]:
        missing = sorted(set(donor["requirements"]) - supported)
        rows.append({"donor":donor["id"],"missing":missing,
                     "status":"HOLD_MISSING_OPERATORS" if missing else "HELD_EXPRESSIBLE",
                     "behavior_verified":False,"authority":"NONE"})
    body = {"schema":"sofacarp.pressure-receipt/1","rows":rows,
            "basis":"MANUALLY_CLASSIFIED_REQUIREMENTS","adoption":"NONE"}
    body["sha256"] = hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return body

if __name__ == "__main__":
    corpus = json.loads((Path(__file__).resolve().parents[1]/"experiments/sofacarp/pressure-004.json").read_text())
    result = pressure(corpus)
    assert len(result["rows"]) == 3
    assert all(r["status"] == "HOLD_MISSING_OPERATORS" for r in result["rows"])
    assert result == pressure(corpus)
    print(json.dumps(result,indent=2))
