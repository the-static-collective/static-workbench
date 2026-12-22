"""CARPILLARY-001: offline, non-executing branch capability lookup."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

_CAPABILITY = re.compile(r"^[a-z][a-z0-9._-]{1,63}$")
_REPO = re.compile(r"^the-static-collective/[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
_BRANCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,160}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")


def select_capability(goal: str, radar: dict, declarations: dict) -> dict:
    """Return a held exact-source pointer, never permission or runnable code."""
    if not isinstance(goal, str) or not _CAPABILITY.fullmatch(goal):
        raise ValueError("invalid capability goal")
    if not isinstance(radar, dict) or radar.get("source") != "public_github_rolling_snapshot" or not isinstance(radar.get("branches"), list):
        raise ValueError("expected Branch Deck radar snapshot")
    if not isinstance(declarations, dict) or declarations.get("schema") != "capillary.declarations/1":
        raise ValueError("invalid declaration schema")
    entries = declarations.get("capabilities")
    if not isinstance(entries, list) or len(entries) > 64:
        raise ValueError("capability catalogue must contain at most 64 entries")
    for item in entries:
        if not isinstance(item, dict) or set(item) != {"id", "repo", "branch", "commit"}:
            raise ValueError("declaration must contain id, repo, branch, commit")
        if not all(isinstance(item[k], str) for k in item):
            raise ValueError("declaration fields must be strings")
        if not (_CAPABILITY.fullmatch(item["id"]) and _REPO.fullmatch(item["repo"])
                and _BRANCH.fullmatch(item["branch"]) and _SHA.fullmatch(item["commit"])):
            raise ValueError("invalid capability declaration")
    matches = [item for item in entries if item["id"] == goal]
    coverage_incomplete = (radar.get("all_repositories_observed") is not True
                           or radar.get("repository_list_truncated") is True
                           or radar.get("rows_truncated") is True)
    status = "HOLD_UNDECLARED" if not matches else "HOLD_AMBIGUOUS_DECLARATIONS" if len(matches) != 1 else "HOLD_NOT_OBSERVED_AT_PIN"
    candidate = None
    if len(matches) == 1:
        item = matches[0]
        observed = [row for row in radar["branches"] if isinstance(row, dict)
                    and row.get("github_repo") == item["repo"]
                    and row.get("name") == item["branch"]]
        if len(observed) > 1:
            status = "HOLD_DUPLICATE_OBSERVATION"
        elif observed and observed[0].get("scan_complete") is not True:
            status = "HOLD_INCOMPLETE_BRANCH_SCAN"
        elif observed and observed[0].get("commit") == item["commit"]:
            status = "HELD_EXACT_SOURCE_CANDIDATE"
            candidate = {**item,
                         "url": f"https://github.com/{item['repo']}/tree/{item['commit']}",
                         "repo_scanned_at": observed[0].get("repo_scanned_at")}
    body = {"schema": "capillary.lookup/1", "goal": goal, "status": status,
            "candidate": candidate, "declared_count": len(matches),
            "coverage_incomplete": coverage_incomplete,
            "declaration_provenance": "operator_supplied_unverified",
            "branch_evidence": "cached_radar_observation_not_live_git_verification",
            "execution": "NONE", "effect_authority": "NONE", "adoption": "NONE"}
    receipt = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {**body, "receipt_sha256": receipt}


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect a pinned capability against a saved Branch Deck radar snapshot")
    parser.add_argument("--goal", required=True)
    parser.add_argument("--radar", required=True, type=Path)
    parser.add_argument("--declarations", required=True, type=Path)
    args = parser.parse_args()
    try:
        radar = json.loads(args.radar.read_text(encoding="utf-8"))
        catalogue = json.loads(args.declarations.read_text(encoding="utf-8"))
        result = select_capability(args.goal, radar, catalogue)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
