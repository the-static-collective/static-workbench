"""Double Helix: bounded evaluation with separate historical receipt.
Not a Free Graph packet or proof of chronological preregistration.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

gill = load("sofacarp-005")
fillet = load("sofacarp-002")

def evaluate(cut, expected_cut_digest, payload, observations):
    if type(cut) is not dict or set(cut) != {"schema","donor","artifact_sha256","criterion"} or cut["schema"] != "sofacarp.cut/1":
        raise ValueError("invalid cut")
    if fillet.digest(cut) != expected_cut_digest:
        raise ValueError("cut mismatch")
    if type(cut["donor"]) is not str or not cut["donor"]:
        raise ValueError("missing donor")
    ratio = cut["criterion"]
    if type(ratio) is not list or len(ratio) != 2:
        raise ValueError("invalid criterion")
    result = gill.evaluate(payload, cut["artifact_sha256"], observations, *ratio)
    graph = {"schema":"sofacarp.graph/2","donor":cut["donor"],"entry":"identity",
             "nodes":{"identity":{"kind":"hard_policy","yes":"threshold","no":"hold"},
                      "threshold":{"kind":"calibrated_decision","yes":"candidate","no":"hold"},
                      "candidate":{"kind":"terminal","status":"CANDIDATE"},
                      "hold":{"kind":"terminal","status":"HOLD"}}}
    route = fillet.run(graph, {"identity":result["identity_matches"],"threshold":result["threshold_passes"]})
    body = {"schema":"sofacarp.double-helix/1","cut_sha256":expected_cut_digest,
            "payload_sha256":hashlib.sha256(payload).hexdigest(),
            "observations_sha256":fillet.digest(observations),"evaluation":result,
            "procedure_receipt":route,"bearing":"supports" if route["status"]=="CANDIDATE" else "refuses",
            "scope":"supplied bytes and observations only","chronology":"NOT_ESTABLISHED",
            "authority":"NONE","adoption":"NONE"}
    return dict(body,sha256=fillet.digest(body))

if __name__ == "__main__":
    import unittest
    class Helix(unittest.TestCase):
        def test_controls(self):
            p=b"synthetic corpus"
            cut={"schema":"sofacarp.cut/1","donor":"355f5f9a-dad9-498f-bb83-d0f7edaeb619",
                 "artifact_sha256":hashlib.sha256(p).hexdigest(),"criterion":[2,3]}
            h=fillet.digest(cut)
            r=evaluate(cut,h,p,[True,True,False])
            self.assertEqual(r["bearing"],"supports")
            self.assertEqual(r,evaluate(cut,h,p,[True,True,False]))
            self.assertEqual(evaluate(cut,h,p,[True,False,False])["bearing"],"refuses")
            self.assertEqual(evaluate(cut,h,b"stale",[True,True,True])["bearing"],"refuses")
            with self.assertRaises(ValueError):
                evaluate(dict(cut,criterion=[1,3]),h,p,[True,False,False])
    unittest.main()
