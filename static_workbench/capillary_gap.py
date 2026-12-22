"""Route a missing capability to a held inquiry, never execute or grant effects."""
import hashlib
import json
from .capillary_teachme import lookup_atlas

GRAFT_PIN = "5023b594b0daa4f0328d01643a7f258b71f60bb9"
MOTIF_PIN = "5ee9207f04af2826750863526af7f92b31ef8578"

def route_gap(goal, radar, atlas, gap=None):
    lookup = lookup_atlas(goal, radar, atlas)
    status = "HOLD_LOOKUP_UNRESOLVED"
    inquiry = None
    if lookup["candidate"] is not None:
        status = "HELD_REUSE_CANDIDATE"
    elif lookup["status"] == "HOLD_UNDECLARED":
        if lookup["atlas_incomplete"] or lookup["radar_incomplete"]:
            status = "HOLD_INCOMPLETE_DISCOVERY"
        else:
            status = "HOLD_MOTIF_GAP_REQUIRED"
            if isinstance(gap, dict):
                proof = gap.get("proof")
                requested = gap.get("requested_goal")
                if (gap.get("schema") == "motif.missing-operator.v0"
                    and gap.get("scope") == "CLOSED_SYNTHETIC_REWRITE_ONLY"
                    and gap.get("status") == "PROVEN_UNREACHABLE_UNDER_ORIGINAL_FIXED_VERBS"
                    and gap.get("original_source_commit") == MOTIF_PIN
                    and isinstance(requested, list) and len(requested) == 2
                    and requested[0] == goal
                    and isinstance(proof, dict)
                    and proof.get("invariant") == "NO_ORIGINAL_VERB_ADDS_REQUESTED_PREDICATE"
                    and proof.get("exact_predicate_absent_from_start") is True
                    and proof.get("all_original_effects_exclude_predicate") is True
                    and gap.get("permission_to_propose_local_code") is True
                    and gap.get("permission_to_deploy") is False
                    and gap.get("permission_to_contact") is False):
                    status = "HELD_GRAFT_INQUIRY"
                    inquiry = {"repository": "the-static-collective/GRAFT",
                        "commit": GRAFT_PIN, "source": "src/missing-operator-forge-029.mjs",
                        "gap": gap, "next": "OWNER_VALIDATE_GAP_AND_CASES",
                        "gap_verified": False}
                else:
                    status = "HOLD_UNSUPPORTED_GAP"
    body = {"schema": "capillary.gap-route/1", "goal": goal,
            "status": status, "lookup": lookup, "inquiry": inquiry,
            "execution": "NONE", "effect_authority": "NONE", "adoption": "NONE"}
    return {**body, "receipt_sha256": hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}
