"""Connected-component leakage checks with bounded, reviewable candidates.

``passed`` reports graph integrity: no split overlap, unresolved candidates or
incomplete screening. ``independent_eligible`` additionally requires verified
sources, approved rights with evidence, and an unexposed training history. Gold
annotation quality and real-test protocol eligibility are checked by the lock
workflow, because completed reviews are separate from the immutable inventory.
"""
from collections import defaultdict
from pathlib import Path

from dataset_contracts import validate_manifest


def _components(samples, edges):
    parent = {sample["sample_id"]: sample["sample_id"] for sample in samples}

    def find(ident):
        while parent[ident] != ident:
            parent[ident] = parent[parent[ident]]
            ident = parent[ident]
        return ident

    def union(left, right):
        left, right = find(left), find(right)
        if left != right:
            parent[max(left, right)] = min(left, right)

    for field in ("source_doc_id", "group_id", "page_id"):
        seen = {}
        for sample in samples:
            value = sample.get(field)
            if field == "page_id" and value:
                value = (sample["source_doc_id"] or sample["group_id"], value)
            if value:
                if value in seen:
                    union(seen[value], sample["sample_id"])
                else:
                    seen[value] = sample["sample_id"]
    # Include both input and reference: a repeated HR source can leak even when
    # different degradations have different LR bytes and pixel hashes.
    for field in ("sha256", "pixel_sha256"):
        seen = {}
        for sample in samples:
            for artifact in (sample["image"], sample.get("reference")):
                value = artifact.get(field) if artifact else None
                if value:
                    if value in seen:
                        union(seen[value], sample["sample_id"])
                    else:
                        seen[value] = sample["sample_id"]
    for edge in edges:
        if edge["status"] == "confirmed":
            union(edge["a"], edge["b"])
    return {ident: find(ident) for ident in sorted(parent)}


def _edge_key(a, b, kind):
    return (*sorted((a, b)), kind)


def _candidates(samples, edges, components, max_edges, max_comparisons):
    decisions = {_edge_key(e["a"], e["b"], e["kind"]): e for e in edges}
    unresolved = [dict(e) for e in edges if e["status"] == "candidate"]
    if len(unresolved) > max_edges:
        return unresolved[:max_edges], False, 0
    complete = True

    def add(a, b, kind, **details):
        nonlocal complete
        key = _edge_key(a, b, kind)
        if key in decisions:
            return
        if len(unresolved) >= max_edges:
            complete = False
            return
        edge = {"a": key[0], "b": key[1], "kind": kind, "status": "candidate", **details}
        decisions[key] = edge
        unresolved.append(edge)

    # Compare distinct components only. Rejections apply to individual pairs;
    # rejecting A/B and A/C does not resolve the still-unreviewed B/C match.
    # Stop explicitly at the output cap instead of materializing large cliques.
    text_groups = defaultdict(dict)
    for sample in samples:
        fingerprint = sample.get("text_fingerprint")
        if fingerprint:
            text_groups[fingerprint].setdefault(components[sample["sample_id"]], sample["sample_id"])
    for groups in text_groups.values():
        ids = sorted(groups.values())
        for index, left in enumerate(ids):
            for right in ids[index + 1:]:
                add(left, right, "text", evidence="Normalized line equality; common short text is not provenance proof")
                if not complete:
                    return unresolved, False, 0

    # Components already linked by exact/source evidence need no extra pHash
    # edges. Compare input and reference hashes across remaining components.
    hashes = defaultdict(list)
    for sample in samples:
        values = {artifact.get("phash") for artifact in
                  (sample["image"], sample.get("reference")) if artifact and artifact.get("phash")}
        hashes[components[sample["sample_id"]]].extend(
            (sample["sample_id"], int(value, 16)) for value in sorted(values))
    comparisons = 0
    component_hashes = list(hashes.values())
    for index, left_group in enumerate(component_hashes):
        for right_group in component_hashes[index + 1:]:
            for left, left_hash in left_group:
                for right, right_hash in right_group:
                    if comparisons >= max_comparisons:
                        return unresolved, False, comparisons
                    comparisons += 1
                    distance = (left_hash ^ right_hash).bit_count()
                    if distance <= 6:
                        add(left, right, "phash", distance=distance)
                        if not complete:
                            return unresolved, False, comparisons
    return unresolved, complete, comparisons


def leakage_report(manifest, *, max_candidate_edges=10_000, max_phash_comparisons=1_000_000):
    """Return a report without changing the manifest or reading image files.

    Limits apply to candidate generation, never to exact connected components.
    Reaching a limit records incomplete screening and blocks independent use.
    ``source_verified=False`` remains uncertain even when a reported source ID
    conservatively connects samples for leakage detection.
    """
    for value in (max_candidate_edges, max_phash_comparisons):
        if type(value) is not int or value < 1:
            raise ValueError("Candidate limits must be positive integers")
    validate_manifest(manifest, Path.cwd(), verify_files=False)
    samples, edges = manifest["samples"], manifest["duplicate_edges"]
    components = _components(samples, edges)
    groups = defaultdict(list)
    for sample in samples:
        groups[components[sample["sample_id"]]].append(sample)
    cross_split = []
    for component, members in sorted(groups.items()):
        splits = sorted({sample["split"] for sample in members} - {"quarantine"})
        if len(splits) > 1:
            cross_split.append({"component_id": component, "splits": splits,
                                "sample_ids": sorted(sample["sample_id"] for sample in members)})
    candidates, complete, comparisons = _candidates(
        samples, edges, components, max_candidate_edges, max_phash_comparisons)
    complete = complete and manifest.get("fingerprint_coverage", {}).get("candidate_screening_complete", True)
    unknown = sorted(s["sample_id"] for s in samples if not s["source_verified"] or not s["source_doc_id"])
    rights = sorted(s["sample_id"] for s in samples if
                    s["rights"]["status"] != "approved" or not s["rights"]["evidence"])
    blockers = []
    if cross_split:
        blockers.append("confirmed_cross_split_components")
    if candidates:
        blockers.append("unresolved_duplicate_candidates")
    if not complete:
        blockers.append("candidate_screening_incomplete")
    integrity = not blockers
    if unknown:
        blockers.append("unverified_source_provenance")
    if rights:
        blockers.append("rights_not_approved_with_evidence")
    if manifest["training_exposure"] != "unexposed":
        blockers.append("training_exposure_not_unexposed")
    if not samples:
        blockers.append("empty_inventory")
    return {"passed": integrity and bool(samples), "cross_split_components": cross_split,
            "unknown_source_samples": unknown, "rights_blocked_samples": rights,
            "unresolved_duplicate_candidates": candidates, "component_by_sample": components,
            "candidate_screening_complete": bool(complete), "phash_comparisons": comparisons,
            "independent_eligible": not blockers, "blockers": blockers,
            "fingerprint_coverage": manifest.get("fingerprint_coverage", {}),
            "eligibility_scope": "graph/provenance/rights/exposure only; gold and real-test protocol require lock validation"}
