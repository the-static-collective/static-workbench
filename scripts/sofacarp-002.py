"""SOFACARP 002: data-only acyclic boolean procedure interpreter."""
import hashlib
import json
import re

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def validate(g):
    if type(g) is not dict or set(g) != {"schema", "donor", "entry", "nodes"}:
        raise ValueError("invalid graph envelope")
    if g["schema"] != "sofacarp.graph/2" or not isinstance(g["donor"], str) or not g["donor"]:
        raise ValueError("missing provenance")
    nodes = g["nodes"]
    if type(nodes) is not dict or not 1 <= len(nodes) <= 64:
        raise ValueError("node bound")
    for name, n in nodes.items():
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", name) or type(n) is not dict:
            raise ValueError("invalid node")
        if n.get("kind") == "terminal":
            if set(n) != {"kind", "status"} or n["status"] not in ("HOLD", "CANDIDATE"):
                raise ValueError("invalid terminal")
        elif n.get("kind") in ("hard_policy", "calibrated_decision", "lint_check"):
            if set(n) != {"kind", "yes", "no"}:
                raise ValueError("invalid decision")
            if any(type(n[k]) is not str or n[k] not in nodes for k in ("yes", "no")):
                raise ValueError("missing destination")
        else:
            raise ValueError("unknown operation")
    active, seen = set(), set()
    def visit(name):
        if name in active:
            raise ValueError("cycle")
        if name in seen:
            return
        active.add(name)
        n = nodes[name]
        if n["kind"] != "terminal":
            visit(n["yes"])
            visit(n["no"])
        active.remove(name)
        seen.add(name)
    if type(g["entry"]) is not str or g["entry"] not in nodes:
        raise ValueError("missing entry")
    visit(g["entry"])
    if seen != set(nodes):
        raise ValueError("unreachable nodes")
    return {k for k,v in nodes.items() if v["kind"] != "terminal"}

def run(g, observations):
    required = validate(g)
    if type(observations) is not dict or set(observations) != required or any(type(v) is not bool for v in observations.values()):
        raise ValueError("invalid observations")
    node = g["entry"]
    trace = []
    while True:
        trace.append(node)
        n = g["nodes"][node]
        if n["kind"] == "terminal":
            body = {"schema":"sofacarp.receipt/2", "graph_sha256":digest(g),
                    "observations_sha256":digest(observations), "donor":g["donor"],
                    "trace":trace, "status":n["status"], "evidence":"CALLER_DECLARED",
                    "execution_authority":"NONE", "adoption":"NONE"}
            return dict(body, sha256=digest(body))
        node = n["yes" if observations[node] else "no"]

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("usage: sofacarp-002.py GRAPH.json OBSERVATIONS.json")
    def load(path):
        def unique(pairs):
            result = {}
            for k,v in pairs:
                if k in result:
                    raise ValueError("duplicate JSON key")
                result[k] = v
            return result
        with open(path, encoding="utf-8") as f:
            return json.load(f, object_pairs_hook=unique)
    print(json.dumps(run(load(sys.argv[1]), load(sys.argv[2])), sort_keys=True))
