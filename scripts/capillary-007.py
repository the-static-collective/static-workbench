"""Bounded synthetic comparison of capability growth policies."""
from itertools import combinations
import json
import hashlib

# A fixed, authored graph grammar; not a claim about actual project capabilities.
RULES = (
    ("ab", ("a", "b")), ("bc", ("b", "c")), ("cd", ("c", "d")),
    ("abc", ("ab", "c")), ("bcd", ("bc", "d")), ("abcd", ("abc", "d")),
    ("ac", ("a", "c")), ("bd", ("b", "d")), ("acbd", ("ac", "bd")),
)
SEED = frozenset("abcd")
GOALS = frozenset(x for x, _ in RULES)

def run(policy):
    known = set(SEED)
    history = [set(known)]
    rounds = []
    for generation in range(3):
        # Equal total proposal checks; allocations are explicit, not optimized.
        reuse, explore = {"balanced": (4, 4), "phi": (5, 3),
                          "two_generation": (4, 4)}[policy]
        start = set(known)
        ancestry = history[-2] if policy == "two_generation" and len(history)>1 else start
        available = start | ancestry
        eligible = [(name, deps) for name, deps in RULES if name not in known and set(deps)<=available]
        proposals = eligible[:reuse]
        remaining = [(name,deps) for name,deps in RULES if name not in known and (name,deps) not in proposals]
        proposals += remaining[:explore]
        rejected = []
        accepted = []
        for name,deps in proposals:
            if set(deps)<=start:
                known.add(name)
                accepted.append({"id":name,"parents":list(deps)})
            else:
                rejected.append({"id":name,"missing":sorted(set(deps)-start)})
        history.append(set(known))
        rounds.append({"generation":generation+1,"budget":8,"checks":len(proposals),
                       "accepted":accepted,"rejected":rejected,"reachable_goals":len(known & GOALS)})
    return {"policy":policy,"rounds":rounds,"reachable":sorted(known & GOALS),
            "checks":sum(r["checks"] for r in rounds)}

def experiment():
    results=[run(p) for p in ("balanced","phi","two_generation")]
    # Cumulative retention makes the two-generation union redundant by design.
    body={"schema":"capillary.phyllotaxis/1","scope":"AUTHORED_SYNTHETIC_GRAPH",
          "results":results,"ancestry_control":"cumulative union; older snapshot adds no new members",
          "phi_advantage":len(results[1]["reachable"])>len(results[0]["reachable"]),
          "adoption":"NONE"}
    return {**body,"sha256":hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()}

if __name__=="__main__":
    print(json.dumps(experiment(),indent=2))
