#!/usr/bin/env python3
"""Validate, address, merge, and traverse Free Graph packet v0 files."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any, Iterable


SCHEMA = "free-graph.packet/v0"
MODES = {"re-enter", "metabolize", "prove", "seed"}
AUTHORITIES = {"none", "source-local", "owner-local"}
STATUSES = {
    "observed",
    "proposed",
    "unresolved",
    "tested",
    "supported",
    "refused",
    "superseded",
    "locally-adopted",
}
SOURCE_CLASSES = {
    "conversation-witness",
    "direct-observation",
    "project-source",
    "research-source",
    "graph-packet",
    "specimen-receipt",
    "human-witness",
    "gate-receipt",
    "world-head",
    "connector-receipt",
    "unresolved-receipt",
}
DERIVED_AUTHORITY = {
    "conversation-witness": "none",
    "direct-observation": "source-local",
    "project-source": "source-local",
    "research-source": "source-local",
    "graph-packet": "none",
    "specimen-receipt": "source-local",
    "human-witness": "source-local",
    "gate-receipt": "owner-local",
    "world-head": "owner-local",
    "connector-receipt": "source-local",
    "unresolved-receipt": "none",
}
NODE_KINDS = {"encounter", "world", "artifact", "claim", "question", "test", "testimony", "receipt"}
CLAIM_CLASSES = {"factual", "inferential", "design", "perceptual", "mathematical", "operational"}
WITNESS_REQUIREMENTS = {"none", "machine", "human", "both", "owner-defined"}
VERBS = {"connects", "descends-from", "tests", "bears-on", "constitutes"}
FORBIDDEN_KEYS = {"current_truth", "global_truth", "globally_true", "authority_transfer"}
TOP_KEYS = {
    "schema",
    "packet_id",
    "purpose",
    "modes",
    "scope",
    "task_world_cut",
    "sources",
    "nodes",
    "links",
    "residual_fog",
    "non_imports",
    "extensions",
}
SCOPE_KEYS = {"task", "worlds", "as_of", "resolution", "extensions"}
CUT_KEYS = {"status", "selected_ids", "owner_head_source_ids", "omitted", "rationale", "extensions"}
SOURCE_KEYS = {
    "id",
    "source_class",
    "locator",
    "observed_at",
    "acquisition",
    "speaker",
    "excerpt",
    "digest",
    "resolvable_pointer",
    "redaction",
    "access",
    "export",
    "authority",
    "world_key",
    "gate_name",
    "key_id",
    "signature",
    "extensions",
}
LOCATOR_KEYS = {"system", "container", "coordinate", "revision", "resolution", "uri"}
NODE_KEYS = {
    "id",
    "kind",
    "label",
    "aliases",
    "status",
    "source_ids",
    "world_key",
    "claim_class",
    "witness_requirement",
    "extensions",
}
LINK_KEYS = {
    "id",
    "from",
    "verb",
    "to",
    "qualifier",
    "status",
    "source_ids",
    "authority",
    "bearing",
    "owner_world",
    "gate",
    "outcome",
    "receipt_source_id",
    "world_head_source_id",
    "extensions",
}
SHA256_PREFIXES = {"source": "fgs", "node": "fgn", "link": "fgl", "packet": "fgp"}


class PacketError(ValueError):
    """Raised when a packet violates the v0 contract."""


def load_packet(path: str | Path) -> dict[str, Any]:
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise PacketError(f"cannot read JSON packet {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise PacketError("packet root must be an object")
    return value


def canonical_bytes(value: Any, *, omit_key: str | None = None) -> bytes:
    normalized = copy.deepcopy(value)
    if omit_key and isinstance(normalized, dict):
        normalized.pop(omit_key, None)
    return json.dumps(
        normalized,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def sha256_hex(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def record_id(kind: str, record: dict[str, Any]) -> str:
    return f"{SHA256_PREFIXES[kind]}:sha256:{sha256_hex(canonical_bytes(record, omit_key='id'))}"


def packet_id(packet: dict[str, Any]) -> str:
    return f"fgp:sha256:{sha256_hex(canonical_bytes(packet, omit_key='packet_id'))}"


def require(condition: bool, message: str, errors: list[str]) -> None:
    if not condition:
        errors.append(message)


def require_string(value: Any, path: str, errors: list[str]) -> None:
    require(isinstance(value, str) and bool(value.strip()), f"{path} must be a non-empty string", errors)


def validate_keys(value: dict[str, Any], allowed: set[str], path: str, errors: list[str]) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        errors.append(f"{path} has unknown fields: {', '.join(unknown)}")


def find_forbidden(value: Any, path: str, errors: list[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                errors.append(f"{path}.{key} is forbidden; Free Graph never stores global/current truth or authority transfer")
            find_forbidden(child, f"{path}.{key}", errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            find_forbidden(child, f"{path}[{index}]", errors)


def validate_digest(value: Any) -> bool:
    if not isinstance(value, str) or not value.startswith("sha256:") or len(value) != 71:
        return False
    try:
        int(value[7:], 16)
    except ValueError:
        return False
    return value == value.lower()


def detect_descent_cycle(links: list[dict[str, Any]]) -> list[str] | None:
    ancestry: dict[str, list[str]] = {}
    for link in links:
        if link.get("verb") == "descends-from":
            ancestry.setdefault(link.get("from"), []).append(link.get("to"))
    visiting: set[str] = set()
    visited: set[str] = set()
    trail: list[str] = []

    def walk(node: str) -> list[str] | None:
        if node in visiting:
            start = trail.index(node)
            return trail[start:] + [node]
        if node in visited:
            return None
        visiting.add(node)
        trail.append(node)
        for parent in ancestry.get(node, []):
            cycle = walk(parent)
            if cycle:
                return cycle
        trail.pop()
        visiting.remove(node)
        visited.add(node)
        return None

    for candidate in sorted(ancestry):
        cycle = walk(candidate)
        if cycle:
            return cycle
    return None


def validate_packet(packet: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    find_forbidden(packet, "$", errors)
    validate_keys(packet, TOP_KEYS, "$", errors)
    require(packet.get("schema") == SCHEMA, f"$.schema must equal {SCHEMA!r}", errors)
    require_string(packet.get("purpose"), "$.purpose", errors)

    modes = packet.get("modes")
    require(isinstance(modes, list) and bool(modes), "$.modes must be a non-empty array", errors)
    if isinstance(modes, list):
        require(all(mode in MODES for mode in modes), f"$.modes values must be in {sorted(MODES)}", errors)
        require(len(modes) == len(set(modes)), "$.modes must not contain duplicates", errors)

    scope = packet.get("scope")
    require(isinstance(scope, dict), "$.scope must be an object", errors)
    if isinstance(scope, dict):
        validate_keys(scope, SCOPE_KEYS, "$.scope", errors)
        require_string(scope.get("task"), "$.scope.task", errors)
        worlds = scope.get("worlds")
        require(isinstance(worlds, list), "$.scope.worlds must be an array", errors)
        if isinstance(worlds, list):
            require(all(isinstance(world, str) for world in worlds), "$.scope.worlds values must be strings", errors)
            require(len(worlds) == len(set(worlds)), "$.scope.worlds must not contain duplicates", errors)

    cut = packet.get("task_world_cut")
    require(isinstance(cut, dict), "$.task_world_cut must be an object", errors)
    if isinstance(cut, dict):
        validate_keys(cut, CUT_KEYS, "$.task_world_cut", errors)
        status = cut.get("status")
        require(status in {"sufficient", "unresolved", "not-required"}, "$.task_world_cut.status is invalid", errors)
        selected_ids = cut.get("selected_ids")
        require(isinstance(selected_ids, list), "$.task_world_cut.selected_ids must be an array", errors)
        owner_heads = cut.get("owner_head_source_ids", [])
        require(isinstance(owner_heads, list), "$.task_world_cut.owner_head_source_ids must be an array", errors)
        omitted = cut.get("omitted")
        require(isinstance(omitted, list), "$.task_world_cut.omitted must be an array", errors)
        if isinstance(omitted, list):
            for index, item in enumerate(omitted):
                path = f"$.task_world_cut.omitted[{index}]"
                require(isinstance(item, dict), f"{path} must be an object", errors)
                if isinstance(item, dict):
                    validate_keys(item, {"door", "reason"}, path, errors)
                    require_string(item.get("door"), f"{path}.door", errors)
                    require_string(item.get("reason"), f"{path}.reason", errors)
        require_string(cut.get("rationale"), "$.task_world_cut.rationale", errors)
        if status == "unresolved" and isinstance(modes, list):
            require(not ({"metabolize", "prove"} & set(modes)), "an unresolved Task World Cut is terminal; it cannot enter metabolize or prove in the same run", errors)
        if {"metabolize", "prove"} & set(modes or []):
            require(status == "sufficient", "metabolize and prove require a sufficient fresh Task World Cut", errors)

    for key in ("sources", "nodes", "links", "residual_fog", "non_imports"):
        require(isinstance(packet.get(key), list), f"$.{key} must be an array", errors)

    sources = packet.get("sources") if isinstance(packet.get("sources"), list) else []
    nodes = packet.get("nodes") if isinstance(packet.get("nodes"), list) else []
    links = packet.get("links") if isinstance(packet.get("links"), list) else []
    source_map: dict[str, dict[str, Any]] = {}
    node_map: dict[str, dict[str, Any]] = {}
    all_ids: set[str] = set()

    for index, source in enumerate(sources):
        path = f"$.sources[{index}]"
        if not isinstance(source, dict):
            errors.append(f"{path} must be an object")
            continue
        validate_keys(source, SOURCE_KEYS, path, errors)
        source_id = source.get("id")
        require_string(source_id, f"{path}.id", errors)
        if isinstance(source_id, str):
            require(source_id not in all_ids, f"duplicate record id {source_id!r}", errors)
            all_ids.add(source_id)
            source_map[source_id] = source
            require(source_id == record_id("source", source), f"{path}.id is not the canonical content hash", errors)
        source_class = source.get("source_class")
        require(source_class in SOURCE_CLASSES, f"{path}.source_class must be in {sorted(SOURCE_CLASSES)}", errors)
        authority = source.get("authority")
        require(authority in AUTHORITIES, f"{path}.authority must be in {sorted(AUTHORITIES)}", errors)
        if source_class in DERIVED_AUTHORITY:
            require(authority == DERIVED_AUTHORITY[source_class], f"{path}: authority is derived from source_class and must be {DERIVED_AUTHORITY[source_class]!r}", errors)
        require_string(source.get("observed_at"), f"{path}.observed_at", errors)
        require_string(source.get("acquisition"), f"{path}.acquisition", errors)
        locator = source.get("locator")
        require(isinstance(locator, dict), f"{path}.locator must be an object", errors)
        if isinstance(locator, dict):
            validate_keys(locator, LOCATOR_KEYS, f"{path}.locator", errors)
            for field in ("system", "coordinate", "revision", "resolution"):
                require_string(locator.get(field), f"{path}.locator.{field}", errors)
        digest = source.get("digest")
        require(validate_digest(digest), f"{path}.digest must be sha256:<64 lowercase hex characters>", errors)
        excerpt = source.get("excerpt")
        pointer = source.get("resolvable_pointer")
        require(
            (isinstance(excerpt, str) and bool(excerpt)) or (isinstance(pointer, str) and bool(pointer)),
            f"{path} needs an excerpt or resolvable_pointer",
            errors,
        )
        if isinstance(excerpt, str) and excerpt:
            expected_digest = f"sha256:{sha256_hex(excerpt.encode('utf-8'))}"
            require(digest == expected_digest, f"{path}.digest does not match the UTF-8 excerpt", errors)
        access = source.get("access")
        export = source.get("export")
        require(access in {"public", "private", "restricted", "unknown"}, f"{path}.access is invalid", errors)
        require(export in {"portable", "pointer-only", "prohibited", "unknown"}, f"{path}.export is invalid", errors)
        if access in {"private", "restricted"}:
            require(export != "portable", f"{path}: private/restricted sources cannot default to portable export", errors)
        if ("key_id" in source) != ("signature" in source):
            errors.append(f"{path}: key_id and signature must appear together")
        if source_class in {"world-head", "gate-receipt"}:
            require_string(source.get("world_key"), f"{path}.world_key", errors)
        if source_class == "gate-receipt":
            require_string(source.get("gate_name"), f"{path}.gate_name", errors)

    for index, node in enumerate(nodes):
        path = f"$.nodes[{index}]"
        if not isinstance(node, dict):
            errors.append(f"{path} must be an object")
            continue
        validate_keys(node, NODE_KEYS, path, errors)
        node_id = node.get("id")
        require_string(node_id, f"{path}.id", errors)
        if isinstance(node_id, str):
            require(node_id not in all_ids, f"duplicate record id {node_id!r}", errors)
            all_ids.add(node_id)
            node_map[node_id] = node
            require(node_id == record_id("node", node), f"{path}.id is not the canonical content hash", errors)
        kind = node.get("kind")
        require(kind in NODE_KINDS, f"{path}.kind must be in {sorted(NODE_KINDS)}", errors)
        require_string(node.get("label"), f"{path}.label", errors)
        status = node.get("status")
        require(status in STATUSES, f"{path}.status must be in {sorted(STATUSES)}", errors)
        require(status != "locally-adopted", f"{path}: local adoption belongs on a constitutes link, not a node", errors)
        source_ids = node.get("source_ids")
        require(isinstance(source_ids, list) and bool(source_ids), f"{path}.source_ids must be a non-empty array", errors)
        if isinstance(source_ids, list):
            require(len(source_ids) == len(set(source_ids)), f"{path}.source_ids must not contain duplicates", errors)
            for source_id in source_ids:
                require(source_id in source_map, f"{path}.source_ids references unknown source {source_id!r}", errors)
        if kind == "world":
            require_string(node.get("world_key"), f"{path}.world_key", errors)
        else:
            require("world_key" not in node, f"{path}.world_key is valid only for world nodes", errors)
        if kind == "claim":
            require(node.get("claim_class") in CLAIM_CLASSES, f"{path}.claim_class must be in {sorted(CLAIM_CLASSES)}", errors)
            require(node.get("witness_requirement") in WITNESS_REQUIREMENTS, f"{path}.witness_requirement must be in {sorted(WITNESS_REQUIREMENTS)}", errors)
        else:
            require("claim_class" not in node, f"{path}.claim_class is valid only for claim nodes", errors)
            require("witness_requirement" not in node, f"{path}.witness_requirement is valid only for claim nodes", errors)

    alias_owner: dict[str, str] = {}
    for node_id, node in node_map.items():
        aliases = node.get("aliases", [])
        require(isinstance(aliases, list), f"node {node_id!r}.aliases must be an array", errors)
        if isinstance(aliases, list):
            require(len(aliases) == len(set(aliases)), f"node {node_id!r}.aliases must not contain duplicates", errors)
            for alias in aliases:
                require(isinstance(alias, str), f"node {node_id!r} has a non-string alias", errors)
                if isinstance(alias, str) and alias in alias_owner and alias_owner[alias] != node_id:
                    errors.append(f"alias collision {alias!r} on {alias_owner[alias]!r} and {node_id!r}")
                elif isinstance(alias, str):
                    alias_owner[alias] = node_id

    for index, link in enumerate(links):
        path = f"$.links[{index}]"
        if not isinstance(link, dict):
            errors.append(f"{path} must be an object")
            continue
        validate_keys(link, LINK_KEYS, path, errors)
        link_id = link.get("id")
        require_string(link_id, f"{path}.id", errors)
        if isinstance(link_id, str):
            require(link_id not in all_ids, f"duplicate record id {link_id!r}", errors)
            all_ids.add(link_id)
            require(link_id == record_id("link", link), f"{path}.id is not the canonical content hash", errors)
        start = link.get("from")
        end = link.get("to")
        require(start in node_map, f"{path}.from references unknown node {start!r}", errors)
        require(end in node_map, f"{path}.to references unknown node {end!r}", errors)
        require(start != end, f"{path}: self-links are not valid in v0", errors)
        verb = link.get("verb")
        require(verb in VERBS, f"{path}.verb must be in {sorted(VERBS)}", errors)
        require_string(link.get("qualifier"), f"{path}.qualifier", errors)
        status = link.get("status")
        require(status in STATUSES, f"{path}.status must be in {sorted(STATUSES)}", errors)
        authority = link.get("authority")
        require(authority in AUTHORITIES, f"{path}.authority must be in {sorted(AUTHORITIES)}", errors)
        source_ids = link.get("source_ids")
        require(isinstance(source_ids, list) and bool(source_ids), f"{path}.source_ids must be a non-empty array", errors)
        if isinstance(source_ids, list):
            require(len(source_ids) == len(set(source_ids)), f"{path}.source_ids must not contain duplicates", errors)
            for source_id in source_ids:
                require(source_id in source_map, f"{path}.source_ids references unknown source {source_id!r}", errors)

        if verb == "connects":
            require(authority in {"none", "source-local"}, f"{path}: connects is never owner-local", errors)
        if verb == "descends-from":
            require(authority in {"none", "source-local"}, f"{path}: descends-from is never owner-local", errors)
        if verb == "tests":
            if start in node_map:
                require(node_map[start].get("kind") == "test", f"{path}.from must be a test node", errors)
            if end in node_map:
                require(node_map[end].get("kind") == "claim", f"{path}.to must be a claim node", errors)
            require(authority in {"none", "source-local"}, f"{path}: tests is never owner-local", errors)
        if verb == "bears-on":
            if start in node_map:
                require(node_map[start].get("kind") in {"test", "receipt", "testimony", "artifact"}, f"{path}.from must be test, receipt, testimony, or artifact", errors)
            if end in node_map:
                require(node_map[end].get("kind") == "claim", f"{path}.to must be a claim node", errors)
            bearing = link.get("bearing")
            require(bearing in {"supports", "refuses", "unresolved"}, f"{path}.bearing is required for bears-on", errors)
            expected_status = {"supports": "supported", "refuses": "refused", "unresolved": "unresolved"}.get(bearing)
            require(status == expected_status, f"{path}: bearing {bearing!r} requires status {expected_status!r}", errors)
            require(authority in {"none", "source-local"}, f"{path}: bears-on is never owner-local", errors)
            if isinstance(source_ids, list):
                classes = {source_map.get(source_id, {}).get("source_class") for source_id in source_ids}
                require("specimen-receipt" in classes, f"{path}: bears-on requires a specimen-receipt source", errors)
                if end in node_map and node_map[end].get("claim_class") == "perceptual" and bearing in {"supports", "refuses"}:
                    require("human-witness" in classes, f"{path}: perceptual support/refusal requires a human-witness source", errors)
        else:
            require("bearing" not in link, f"{path}.bearing is only valid for bears-on", errors)

        if verb == "constitutes":
            owner_world = link.get("owner_world")
            receipt_source_id = link.get("receipt_source_id")
            head_source_id = link.get("world_head_source_id")
            outcome = link.get("outcome")
            require(authority == "owner-local", f"{path}: constitutes authority must be 'owner-local'", errors)
            require(owner_world in node_map, f"{path}.owner_world references unknown node {owner_world!r}", errors)
            if owner_world in node_map:
                require(node_map[owner_world].get("kind") == "world", f"{path}.owner_world must reference a world node", errors)
            require(start == owner_world, f"{path}.from must equal owner_world", errors)
            require_string(link.get("gate"), f"{path}.gate", errors)
            require(outcome in {"adopts", "refuses", "defers"}, f"{path}.outcome must be adopts, refuses, or defers", errors)
            require(receipt_source_id in source_map, f"{path}.receipt_source_id references unknown source {receipt_source_id!r}", errors)
            require(head_source_id in source_map, f"{path}.world_head_source_id references unknown source {head_source_id!r}", errors)
            receipt = source_map.get(receipt_source_id, {})
            head = source_map.get(head_source_id, {})
            require(receipt.get("source_class") == "gate-receipt", f"{path}: receipt source must be gate-receipt", errors)
            require(head.get("source_class") == "world-head", f"{path}: world head source must be world-head", errors)
            if owner_world in node_map:
                world_key = node_map[owner_world].get("world_key")
                require(receipt.get("world_key") == world_key, f"{path}: gate receipt world does not match owner world", errors)
                require(head.get("world_key") == world_key, f"{path}: world head does not match owner world", errors)
            require(receipt.get("gate_name") == link.get("gate"), f"{path}: gate receipt name does not match link gate", errors)
            if isinstance(source_ids, list):
                require(receipt_source_id in source_ids, f"{path}: receipt_source_id must also appear in source_ids", errors)
                require(head_source_id in source_ids, f"{path}: world_head_source_id must also appear in source_ids", errors)
            if isinstance(cut, dict):
                require(head_source_id in cut.get("owner_head_source_ids", []), f"{path}: world head must be in the Task World Cut", errors)
            expected_status = {"adopts": "locally-adopted", "refuses": "refused", "defers": "unresolved"}.get(outcome)
            require(status == expected_status, f"{path}: outcome {outcome!r} requires status {expected_status!r}", errors)
        else:
            require(authority != "owner-local", f"{path}: only constitutes may claim owner-local authority", errors)
            require(status != "locally-adopted", f"{path}: locally-adopted requires constitutes", errors)
            for field in ("owner_world", "gate", "outcome", "receipt_source_id", "world_head_source_id"):
                require(field not in link, f"{path}.{field} is only valid for constitutes", errors)

        if isinstance(cut, dict) and cut.get("status") == "unresolved":
            require(verb not in {"tests", "bears-on", "constitutes"}, f"{path}: unresolved Task World Cut cannot test, bear on, or constitute in the same run", errors)

    cycle = detect_descent_cycle(links)
    if cycle:
        errors.append("descends-from cycle: " + " -> ".join(cycle))

    if isinstance(cut, dict):
        selected_ids = cut.get("selected_ids", [])
        owner_heads = cut.get("owner_head_source_ids", [])
        if isinstance(selected_ids, list):
            require(len(selected_ids) == len(set(selected_ids)), "$.task_world_cut.selected_ids must not contain duplicates", errors)
            for selected_id in selected_ids:
                require(selected_id in all_ids, f"$.task_world_cut.selected_ids references unknown record {selected_id!r}", errors)
        if isinstance(owner_heads, list):
            require(len(owner_heads) == len(set(owner_heads)), "$.task_world_cut.owner_head_source_ids must not contain duplicates", errors)
            cut_head_worlds: dict[str, str] = {}
            for source_id in owner_heads:
                require(source_id in source_map, f"$.task_world_cut.owner_head_source_ids references unknown source {source_id!r}", errors)
                if source_id in source_map:
                    require(source_map[source_id].get("source_class") == "world-head", f"{source_id!r} is not a world-head source", errors)
                    world_key = source_map[source_id].get("world_key")
                    if isinstance(world_key, str):
                        prior = cut_head_worlds.get(world_key)
                        require(prior is None, f"Task World Cut selects concurrent owner heads {prior!r} and {source_id!r} for {world_key!r}; stop unresolved", errors)
                        cut_head_worlds[world_key] = source_id

    claimed_id = packet.get("packet_id")
    if claimed_id is not None:
        require(claimed_id == packet_id(packet), "$.packet_id does not match canonical packet content", errors)
    return errors


def checked(path: str | Path) -> dict[str, Any]:
    packet = load_packet(path)
    errors = validate_packet(packet)
    if errors:
        raise PacketError("\n".join(f"- {error}" for error in errors))
    return packet


def dump(value: Any, output: str | None = None) -> None:
    rendered = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if output:
        Path(output).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)


def rehash_packet(packet: dict[str, Any], *, stamp: bool = False) -> dict[str, Any]:
    value = copy.deepcopy(packet)
    value.pop("packet_id", None)
    source_map: dict[str, str] = {}
    for source in value.get("sources", []):
        if "digest" not in source and isinstance(source.get("excerpt"), str):
            source["digest"] = f"sha256:{sha256_hex(source['excerpt'].encode('utf-8'))}"
        old_id = source.get("id")
        if not isinstance(old_id, str):
            raise PacketError("every source needs a temporary or canonical id before rehash")
        source["id"] = record_id("source", source)
        source_map[old_id] = source["id"]

    node_map: dict[str, str] = {}
    for node in value.get("nodes", []):
        node["source_ids"] = [source_map.get(item, item) for item in node.get("source_ids", [])]
        old_id = node.get("id")
        if not isinstance(old_id, str):
            raise PacketError("every node needs a temporary or canonical id before rehash")
        node["id"] = record_id("node", node)
        node_map[old_id] = node["id"]

    link_map: dict[str, str] = {}
    for link in value.get("links", []):
        link["source_ids"] = [source_map.get(item, item) for item in link.get("source_ids", [])]
        for field in ("receipt_source_id", "world_head_source_id"):
            if field in link:
                link[field] = source_map.get(link[field], link[field])
        for field in ("from", "to", "owner_world"):
            if field in link:
                link[field] = node_map.get(link[field], link[field])
        old_id = link.get("id")
        if not isinstance(old_id, str):
            raise PacketError("every link needs a temporary or canonical id before rehash")
        link["id"] = record_id("link", link)
        link_map[old_id] = link["id"]

    id_map = {**source_map, **node_map, **link_map}
    cut = value.get("task_world_cut")
    if isinstance(cut, dict):
        cut["selected_ids"] = [id_map.get(item, item) for item in cut.get("selected_ids", [])]
        cut["owner_head_source_ids"] = [source_map.get(item, item) for item in cut.get("owner_head_source_ids", [])]

    if stamp:
        value["packet_id"] = packet_id(value)
    errors = validate_packet(value)
    if errors:
        raise PacketError("rehashed packet is invalid:\n" + "\n".join(f"- {error}" for error in errors))
    return value


def cmd_validate(args: argparse.Namespace) -> None:
    packet = checked(args.packet)
    dump({
        "valid": True,
        "packet_id": packet_id(packet),
        "sources": len(packet["sources"]),
        "nodes": len(packet["nodes"]),
        "links": len(packet["links"]),
    })


def cmd_canonicalize(args: argparse.Namespace) -> None:
    packet = checked(args.packet)
    sys.stdout.buffer.write(canonical_bytes(packet) + b"\n")


def cmd_digest(args: argparse.Namespace) -> None:
    packet = checked(args.packet)
    sys.stdout.write(packet_id(packet) + "\n")


def cmd_stamp(args: argparse.Namespace) -> None:
    packet = checked(args.packet)
    packet["packet_id"] = packet_id(packet)
    errors = validate_packet(packet)
    if errors:
        raise PacketError("\n".join(f"- {error}" for error in errors))
    dump(packet, args.output)


def cmd_rehash(args: argparse.Namespace) -> None:
    dump(rehash_packet(load_packet(args.packet), stamp=args.stamp), args.output)


def cmd_neighbors(args: argparse.Namespace) -> None:
    packet = checked(args.packet)
    node_ids = {node["id"] for node in packet["nodes"]}
    if args.node_id not in node_ids:
        raise PacketError(f"unknown node {args.node_id!r}")
    adjacency: dict[str, list[dict[str, Any]]] = {node_id: [] for node_id in node_ids}
    for link in packet["links"]:
        adjacency[link["from"]].append(link)
        adjacency[link["to"]].append(link)
    seen = {args.node_id}
    queue: deque[tuple[str, int]] = deque([(args.node_id, 0)])
    selected_link_ids: set[str] = set()
    while queue:
        node_id, depth = queue.popleft()
        if depth >= args.depth:
            continue
        for link in adjacency[node_id]:
            selected_link_ids.add(link["id"])
            other = link["to"] if link["from"] == node_id else link["from"]
            if other not in seen:
                seen.add(other)
                queue.append((other, depth + 1))
    selected_nodes = [node for node in packet["nodes"] if node["id"] in seen]
    selected_links = [link for link in packet["links"] if link["id"] in selected_link_ids]
    source_ids = {
        source_id
        for record in [*selected_nodes, *selected_links]
        for source_id in record.get("source_ids", [])
    }
    owner_heads = [
        source_id
        for source_id in packet["task_world_cut"].get("owner_head_source_ids", [])
        if source_id in source_ids
    ]
    selected_record_ids = [record["id"] for record in [*selected_nodes, *selected_links]]
    subset = {
        "schema": SCHEMA,
        "purpose": f"Bounded neighborhood of {args.node_id}",
        "modes": ["re-enter"],
        "scope": copy.deepcopy(packet["scope"]),
        "task_world_cut": {
            "status": "sufficient",
            "selected_ids": selected_record_ids,
            "owner_head_source_ids": owner_heads,
            "omitted": [{"door": "outside requested depth", "reason": "bounded traversal"}],
            "rationale": f"Undirected neighborhood at depth {args.depth}; this is a projection, not current truth.",
        },
        "sources": [source for source in packet["sources"] if source["id"] in source_ids],
        "nodes": selected_nodes,
        "links": selected_links,
        "residual_fog": list(packet["residual_fog"]),
        "non_imports": list(packet["non_imports"]),
        "extensions": {
            "projection": "bounded-neighborhood",
            "source_packet": packet.get("packet_id", packet_id(packet)),
            "depth": args.depth,
        },
    }
    subset = rehash_packet(subset)
    dump(subset, args.output)


def merge_records(packets: Iterable[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for packet in packets:
        for record in packet[key]:
            record_id_value = record["id"]
            prior = merged.get(record_id_value)
            if prior is not None and canonical_bytes(prior) != canonical_bytes(record):
                raise PacketError(f"conflicting immutable record {record_id_value!r} while merging {key}")
            merged[record_id_value] = record
    return [merged[record_id_value] for record_id_value in sorted(merged)]


def cmd_merge(args: argparse.Namespace) -> None:
    packets = [checked(path) for path in args.packets]
    worlds = sorted({world for packet in packets for world in packet["scope"]["worlds"]})
    sources = merge_records(packets, "sources")
    nodes = merge_records(packets, "nodes")
    links = merge_records(packets, "links")
    merged = {
        "schema": SCHEMA,
        "purpose": f"Union projection of {len(packets)} immutable Free Graph packets",
        "modes": ["re-enter"],
        "scope": {"task": "Union projection; consult source packet purposes", "worlds": worlds, "resolution": "projection"},
        "task_world_cut": {
            "status": "not-required",
            "selected_ids": [],
            "owner_head_source_ids": [],
            "omitted": [{"door": "owner-currentness", "reason": "a packet union cannot select current owner state"}],
            "rationale": "Set union preserves records and performs no truth or authority promotion.",
        },
        "sources": sources,
        "nodes": nodes,
        "links": links,
        "residual_fog": sorted({item for packet in packets for item in packet["residual_fog"]}),
        "non_imports": sorted({item for packet in packets for item in packet["non_imports"]}),
        "extensions": {
            "projection": "packet-union",
            "source_packets": [
                {"packet_id": packet.get("packet_id", packet_id(packet)), "purpose": packet["purpose"]}
                for packet in packets
            ],
            "authority_effect": "none",
        },
    }
    errors = validate_packet(merged)
    if errors:
        raise PacketError("generated invalid union:\n" + "\n".join(f"- {error}" for error in errors))
    dump(merged, args.output)


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    subparsers = root.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="validate hashes, structure, provenance, and authority invariants")
    validate.add_argument("packet")
    validate.set_defaults(func=cmd_validate)

    canonicalize = subparsers.add_parser("canonicalize", help="print canonical JSON")
    canonicalize.add_argument("packet")
    canonicalize.set_defaults(func=cmd_canonicalize)

    digest = subparsers.add_parser("digest", help="print the content-addressed packet id")
    digest.add_argument("packet")
    digest.set_defaults(func=cmd_digest)

    stamp = subparsers.add_parser("stamp", help="add a matching packet_id to a valid packet")
    stamp.add_argument("packet")
    stamp.add_argument("--output")
    stamp.set_defaults(func=cmd_stamp)

    rehash = subparsers.add_parser("rehash", help="replace temporary record ids with canonical content hashes")
    rehash.add_argument("packet")
    rehash.add_argument("--stamp", action="store_true")
    rehash.add_argument("--output")
    rehash.set_defaults(func=cmd_rehash)

    neighbors = subparsers.add_parser("neighbors", help="emit a bounded undirected neighborhood projection")
    neighbors.add_argument("packet")
    neighbors.add_argument("node_id")
    neighbors.add_argument("--depth", type=int, default=1)
    neighbors.add_argument("--output")
    neighbors.set_defaults(func=cmd_neighbors)

    merge = subparsers.add_parser("merge", help="emit a no-promotion union projection")
    merge.add_argument("packets", nargs="+")
    merge.add_argument("--output")
    merge.set_defaults(func=cmd_merge)
    return root


def main() -> int:
    args = parser().parse_args()
    if getattr(args, "depth", 1) < 0:
        sys.stderr.write("error: --depth must be non-negative\n")
        return 2
    try:
        args.func(args)
    except PacketError as exc:
        sys.stderr.write(f"error:\n{exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
