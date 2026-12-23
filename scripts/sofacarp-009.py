"""Synthetic memory benchmark; retrieval is not operator execution."""
import importlib.util
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("fg",ROOT/"vendor/free_graph/fg.py")
fg=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fg)
def archive(order):
    excerpt=json.dumps(order)
    draft={"schema":fg.SCHEMA,"purpose":"Synthetic capability inventory","modes":["seed"],
      "scope":{"task":"memory comparison","worlds":["static-workbench"]},
      "task_world_cut":{"status":"not-required","selected_ids":[],"omitted":[],"rationale":"authored fixture"},
      "sources":[{"id":"s","source_class":"direct-observation","locator":{"system":"fixture","coordinate":"order","revision":"captured:"+fg.sha256_hex(excerpt.encode()),"resolution":"exact"},"observed_at":"synthetic fixture","acquisition":"authored","excerpt":excerpt,"access":"public","export":"portable","authority":"source-local"}],
      "nodes":[{"id":str(i),"kind":"artifact","label":x,"status":"observed","source_ids":["s"]} for i,x in enumerate(order)],
      "links":[],"residual_fog":["No executable artifacts"],"non_imports":["No adoption"]}
    return fg.rehash_packet(draft,stamp=True)
def run(order,goals,policy):
    packet=archive(order)
    assert not fg.validate_packet(packet)
    active=list(order if policy=="accumulation" else order[-8:])
    rows=[]
    for goal in goals:
        missing=set(goal)-set(active)
        candidates=[n for n in packet["nodes"] if n["label"] in missing]
        retrieved=[]
        if policy in ("ancestral","phi"):
            budget=4 if policy=="ancestral" else 3
            retrieved=[n["label"] for n in candidates[:budget]]
            for x in retrieved:
                if len(active)==8:
                    victim=next((v for v in active if v not in goal),active[0])
                    active.remove(victim)
                active.append(x)
        rows.append({"goal":goal,"success":set(goal)<=set(active),"retrieved":retrieved,
          "unresolved":sorted(set(goal)-set(active)),"archive_id":packet["packet_id"]})
    return {"successes":sum(r["success"] for r in rows),"retrievals":sum(len(r["retrieved"]) for r in rows),"rows":rows}
if __name__=="__main__":
    corpus=json.loads((ROOT/"experiments/sofacarp/pressure-004.json").read_text())
    goals=[d["requirements"] for d in corpus["donors"]]
    order=sorted(set().union(*map(set,goals)))
    results=[]
    for i in range(len(order)):
        seq=order[i:]+order[:i]
        results.append({p:run(seq,goals*2,p) for p in ("accumulation","recency","ancestral","phi")})
    assert all(t["accumulation"]["successes"]==6 for t in results)
    assert run(order,goals,"ancestral")==run(order,goals,"ancestral")
    body={"schema":"sofacarp.memory/1","model":"synthetic inventory; exact label lookup","trials":results,"authority":"NONE"}
    body["sha256"]=fg.sha256_hex(fg.canonical_bytes(body))
    print(json.dumps(body,indent=2))
