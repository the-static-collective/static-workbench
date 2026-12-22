"""CARPILLARY 002: consume TEACHME atlas claims without executing sources."""
import hashlib
import json
import re
from .capillary import select_capability

def lookup_atlas(goal, radar, atlas):
    if not isinstance(atlas, dict) or atlas.get("schema") != "static.teachme-atlas/v1":
        raise ValueError("invalid atlas")
    if atlas.get("canonSelected") is not False or atlas.get("executionAuthorized") is not False:
        raise ValueError("atlas must not grant authority")
    nodes = atlas.get("nodes")
    if not isinstance(nodes, list) or len(nodes) > 32:
        raise ValueError("invalid atlas nodes")
    matches = []
    gaps = bool(atlas.get("unvisited"))
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("invalid node")
        if node.get("status") != "described":
            gaps = True
            continue
        descriptor = node.get("descriptor")
        repo, commit = node.get("repository"), node.get("commit")
        if not isinstance(descriptor, dict) or descriptor.get("schema") != "static.teachme/v1" or descriptor.get("repository") != repo:
            raise ValueError("descriptor owner mismatch")
        if not isinstance(commit, str) or not re.fullmatch("[a-f0-9]{40}", commit):
            raise ValueError("invalid commit")
        digest = node.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("invalid descriptor digest")
        caps = descriptor.get("capabilities")
        if not isinstance(caps, list) or len(caps) > 64:
            raise ValueError("invalid capabilities")
        for cap in caps:
            if not isinstance(cap, dict):
                raise ValueError("invalid capability")
            if cap.get("id") == goal:
                matches.append((node, cap))
    status = "HOLD_UNDECLARED" if not matches else "HOLD_AMBIGUOUS_DECLARATIONS"
    candidate = None
    if len(matches) == 1:
        node, cap = matches[0]
        source = cap.get("source")
        evidence = node.get("capabilityEvidence", [])
        if not isinstance(evidence, list):
            raise ValueError("invalid source evidence")
        witnesses = [e for e in evidence if isinstance(e, dict) and e.get("id") == goal]
        status = "HOLD_SOURCE_UNRESOLVED"
        if (isinstance(source, str) and re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", source)
            and not any(p in (".", "..") for p in source.split("/"))
            and len(witnesses) == 1 and witnesses[0].get("source") == source
            and witnesses[0].get("observation") == "source-file-present"
            and isinstance(witnesses[0].get("sourceBlob"), str)
            and re.fullmatch("[a-f0-9]{40}", witnesses[0]["sourceBlob"])
            and cap.get("state") in ("candidate", "implemented")
            and isinstance(cap.get("effects"), list)
            and all(isinstance(e, str) for e in cap["effects"])
            and node.get("missingReferences") == []):
            rows = [r for r in radar.get("branches", []) if isinstance(r, dict)
                    and r.get("github_repo") == node["repository"] and r.get("commit") == node["commit"]]
            status = "HOLD_NO_UNIQUE_BRANCH_AT_PIN"
            if len(rows) == 1:
                result = select_capability(goal, radar, {"schema": "capillary.declarations/1",
                    "capabilities": [{"id": goal, "repo": node["repository"],
                    "branch": rows[0]["name"], "commit": node["commit"]}]})
                status = result["status"]
                if result["candidate"]:
                    candidate = {**result["candidate"], "source": source,
                        "source_blob": witnesses[0]["sourceBlob"], "descriptor_sha256": node["sha256"],
                        "declared_state": cap["state"], "declared_effects": cap["effects"]}
    body = {"schema": "capillary.teachme-lookup/1", "goal": goal, "status": status,
            "candidate": candidate, "atlas_incomplete": gaps,
            "radar_incomplete": radar.get("all_repositories_observed") is not True or bool(radar.get("repository_list_truncated")) or bool(radar.get("rows_truncated")),
            "provenance": "supplied_atlas_and_cached_radar_unverified",
            "behavior_verified": False, "execution": "NONE", "effect_authority": "NONE", "adoption": "NONE"}
    return {**body, "receipt_sha256": hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}
