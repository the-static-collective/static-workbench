import copy
import hashlib
import json
import pytest
from static_workbench.capillary import select_capability

SHA = "a" * 40

def radar(sha=SHA, complete=True):
    return {"source": "public_github_rolling_snapshot", "all_repositories_observed": True,
            "repository_list_truncated": False, "rows_truncated": False,
            "branches": [{"github_repo": "the-static-collective/CANNON",
                          "name": "experiment/circulation-001-branch-first",
                          "commit": sha, "scan_complete": complete,
                          "repo_scanned_at": "2026-12-22T00:00:00+00:00"}]}

def catalog():
    return {"schema": "capillary.declarations/1", "capabilities": [
        {"id": "branch-circulation", "repo": "the-static-collective/CANNON",
         "branch": "experiment/circulation-001-branch-first", "commit": SHA}]}

def lookup(snapshot=None, declarations=None, goal="branch-circulation"):
    return select_capability(goal, radar() if snapshot is None else snapshot,
                             catalog() if declarations is None else declarations)

def test_exact_pin_is_held_and_receipt_is_deterministic():
    result = lookup()
    assert result == lookup()
    assert result["status"] == "HELD_EXACT_SOURCE_CANDIDATE"
    assert result["candidate"]["commit"] == SHA
    assert result["execution"] == result["effect_authority"] == result["adoption"] == "NONE"
    assert result["candidate"]["url"].endswith("/tree/" + SHA)
    body = {k: v for k, v in result.items() if k != "receipt_sha256"}
    assert hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == result["receipt_sha256"]

def test_moved_head_cannot_inherit_old_pin():
    result = lookup(radar("b" * 40))
    assert result["status"] == "HOLD_NOT_OBSERVED_AT_PIN"
    assert result["candidate"] is None

def test_incomplete_scan_refuses_positive_match():
    assert lookup(radar(complete=False))["status"] == "HOLD_INCOMPLETE_BRANCH_SCAN"

def test_unknown_goal_is_not_capability_inference():
    assert lookup(goal="magic-adapter")["status"] == "HOLD_UNDECLARED"

def test_multiple_declarations_never_silently_choose():
    declarations = catalog()
    declarations["capabilities"].append(copy.deepcopy(declarations["capabilities"][0]))
    assert lookup(declarations=declarations)["status"] == "HOLD_AMBIGUOUS_DECLARATIONS"

def test_duplicate_observation_refuses():
    snapshot = radar()
    snapshot["branches"].append(copy.deepcopy(snapshot["branches"][0]))
    assert lookup(snapshot)["status"] == "HOLD_DUPLICATE_OBSERVATION"

def test_global_gaps_are_exposed_even_for_a_positive_match():
    snapshot = radar()
    snapshot["repository_list_truncated"] = True
    result = lookup(snapshot)
    assert result["status"] == "HELD_EXACT_SOURCE_CANDIDATE"
    assert result["coverage_incomplete"] is True

def test_invalid_claims_are_rejected_at_boundary():
    for field, value in [("repo", "someone-else/CANNON"), ("branch", "../main"),
                         ("commit", "abc"), ("id", "bad goal")]:
        declarations = catalog()
        declarations["capabilities"][0][field] = value
        with pytest.raises(ValueError):
            lookup(declarations=declarations)
    with pytest.raises(ValueError):
        lookup(declarations={"schema": "capillary.declarations/1", "capabilities": [{}]})
