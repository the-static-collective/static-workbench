"""Reweave: native Free Graph projection of a replayed synthetic specimen."""
import importlib.util
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
fg=load("fg",ROOT/"vendor/free_graph/fg.py")
helix=load("helix",ROOT/"scripts/sofacarp-006.py")

def packet(cut, expected, payload, observations):
    receipt=helix.evaluate(cut,expected,payload,observations)
    def source(id,kind,value):
        return {"id":id,"source_class":kind,"locator":{"system":"local-replay",
            "coordinate":id,"revision":"captured:"+helix.fillet.digest(value),"resolution":"exact-json"},
            "observed_at":"synthetic replay; wall clock not captured","acquisition":"local deterministic evaluation",
            "excerpt":json.dumps(value,sort_keys=True,separators=(",",":")),
            "access":"unknown","export":"unknown","authority":"source-local"}
    bearing=receipt["bearing"] if receipt["evaluation"]["identity_matches"] else "unresolved"
    status={"supports":"supported","refuses":"refused","unresolved":"unresolved"}[bearing]
    def link(id,a,verb,b,qualifier,status,**extra):
        return dict(id=id,**{"from":a,"to":b},verb=verb,qualifier=qualifier,status=status,
                    source_ids=["cut","receipt"],authority="none",**extra)
    draft={"schema":fg.SCHEMA,"purpose":"Record bounded synthetic threshold evaluation",
           "modes":["prove"],"scope":{"task":"synthetic threshold replay","worlds":["static-workbench"]},
           "task_world_cut":{"status":"sufficient","selected_ids":["cut"],"owner_head_source_ids":[],
              "omitted":[{"door":"real corpus and owner adoption","reason":"synthetic specimen only"}],
              "rationale":"Sufficient for arithmetic replay, not empirical inference"},
           "sources":[source("cut","direct-observation",cut),source("receipt","specimen-receipt",receipt)],
           "nodes":[{"id":"claim","kind":"claim","label":"Supplied observations meet bound criterion",
                     "status":"proposed","source_ids":["cut"],"claim_class":"mathematical","witness_requirement":"machine"},
                    {"id":"test","kind":"test","label":"Gill and Fillet replay","status":"tested","source_ids":["cut","receipt"]},
                    {"id":"result","kind":"receipt","label":"Bounded replay result","status":status,"source_ids":["receipt"]}],
           "links":[link("l1","test","tests","claim","bounded-evaluation","tested"),
                    link("l2","result","descends-from","test","produced-by","observed"),
                    link("l3","result","bears-on","claim","synthetic-only",status,bearing=bearing)],
           "residual_fog":["Observation truth and chronological preregistration not established"],
           "non_imports":["No owner adoption or empirical corpus claim"]}
    return fg.rehash_packet(draft,stamp=True)

if __name__=="__main__":
    p=b"synthetic corpus"
    c={"schema":"sofacarp.cut/1","donor":"355f5f9a-dad9-498f-bb83-d0f7edaeb619",
       "artifact_sha256":hashlib.sha256(p).hexdigest(),"criterion":[2,3]}
    h=helix.fillet.digest(c)
    for data,obs,expected in [(p,[True,True,False],"supports"),(p,[False,True,False],"refuses"),(b"stale",[True,True,True],"unresolved")]:
        result=packet(c,h,data,obs)
        assert not fg.validate_packet(result)
        assert result["links"][-1]["bearing"]==expected
        assert result==packet(c,h,data,obs)
        import copy
        tampered=copy.deepcopy(result)
        tampered["nodes"][0]["label"]="changed"
        assert fg.validate_packet(tampered)
    print(json.dumps(packet(c,h,p,[True,True,False]),indent=2))
