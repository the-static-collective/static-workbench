"""SOFACARP 001: inert, closed procedural graph specimen."""
import hashlib
import json

DONOR = "f53c1e10-5aaf-4c16-a83f-7c7cfd2e268a"
GRAPH = {
    "schema": "sofacarp.graph/1",
    "donor": DONOR,
    "entry": "intake",
    "nodes": {
        "intake": {"kind": "hard_policy", "yes": "review", "no": "hold"},
        "review": {"kind": "calibrated_decision", "yes": "lint", "no": "hold"},
        "lint": {"kind": "lint_loop", "yes": "candidate", "no": "hold"},
        "candidate": {"kind": "terminal"},
        "hold": {"kind": "terminal"},
    },
}
def run(graph, observations):
    if graph != GRAPH:
        raise ValueError("unrecognized graph")
    if set(observations) != {"intake", "review", "lint"}:
        raise ValueError("closed observation vocabulary")
    if any(type(v) is not bool for v in observations.values()):
        raise ValueError("explicit boolean observations required")
    node = graph["entry"]
    trace = []
    for _ in range(len(graph["nodes"])):
        trace.append(node)
        spec = graph["nodes"][node]
        if spec["kind"] == "terminal":
            body = {"schema": "sofacarp.receipt/1", "donor": DONOR,
                    "trace": trace, "status": node.upper(),
                    "evidence": "CALLER_DECLARED_SYNTHETIC",
                    "execution_authority": "NONE", "adoption": "NONE"}
            body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            return body
        node = spec["yes" if observations[node] else "no"]
    raise ValueError("nonterminating graph")

if __name__ == "__main__":
    import itertools
    for values in itertools.product((False, True), repeat=3):
        obs = dict(zip(("intake", "review", "lint"), values))
        result = run(GRAPH, obs)
        assert (result["status"] == "CANDIDATE") == all(values)
        assert result == run(GRAPH, obs)
    print("8 synthetic routes passed; no external commands executed")
