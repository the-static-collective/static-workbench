"""Synthetic allocation model; no actual operator synthesis or adoption."""
import json
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SEED={"boolean_route","trace","exact_identity","count","numeric_threshold"}
# Authored hypothetical dependencies, not discovered implementation facts.
DEPS={"bounded_retry":{"boolean_route"},"typed_risk":{"numeric_threshold"},
      "preregister":{"exact_identity"},"bounded_map":{"count"},
      "corpus_provenance":{"exact_identity"},"ledger":{"corpus_provenance"},
      "bounded_lookup":{"bounded_map"},"unique_match":{"bounded_lookup","count"},
      "freshness":{"exact_identity","preregister"}}

def trial(corpus,reuse_budget,order):
    known=set(SEED)
    rounds=[]
    for generation in range(1,4):
        start=set(known)
        eligible=[x for x in order if x not in start and DEPS[x]<=start]
        reuse=eligible[:reuse_budget]
        explore=[x for x in order if x not in start and x not in reuse][:8-reuse_budget]
        attempts=reuse+explore
        accepted=[x for x in attempts if DEPS[x]<=start]
        known.update(accepted)
        rounds.append({"generation":generation,"attempts":attempts,"accepted":accepted,
            "refused":[x for x in attempts if x not in accepted],
            "coverage":len(known),"complete_donors":sum(set(d["requirements"])<=known for d in corpus["donors"])})
    return {"rounds":rounds,"coverage":len(known),"complete_donors":rounds[-1]["complete_donors"],
            "attempts":sum(len(r["attempts"]) for r in rounds)}

def compare(corpus):
    order=sorted(DEPS)
    trials=[]
    for label,seq in [("ascending",order),("descending",order[::-1])]+[
        ("rotation-"+str(i),order[i:]+order[:i]) for i in range(1,len(order))]:
        balanced=trial(corpus,4,seq)
        phi=trial(corpus,5,seq)
        trials.append({"order":label,"balanced":balanced,"phi":phi})
    def score(t):
        return (t["complete_donors"],t["coverage"],-t["attempts"])
    wins=sum(score(t["phi"])>score(t["balanced"]) for t in trials)
    losses=sum(score(t["phi"])<score(t["balanced"]) for t in trials)
    body={"schema":"sofacarp.phi-school/1","model":"AUTHORED_SYNTHETIC_DEPENDENCIES",
          "parent":"0eab0f3fe361d0a651073a1492eccdba9d4fa11e",
          "budget_per_generation":8,"trials":trials,"phi_wins":wins,"phi_losses":losses,
          "ties":len(trials)-wins-losses,"authority":"NONE","adoption":"NONE"}
    body["sha256"]=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return body

if __name__=="__main__":
    c=json.loads((ROOT/"experiments/sofacarp/pressure-004.json").read_text())
    assert set().union(*(set(d["requirements"]) for d in c["donors"]))==SEED|set(DEPS)
    r=compare(c)
    assert r==compare(c)
    assert r["phi_wins"]+r["phi_losses"]+r["ties"]==len(r["trials"])
    assert all(len(g["attempts"])<=8 for t in r["trials"] for p in ("balanced","phi") for g in t[p]["rounds"])
    print(json.dumps(r,indent=2))
