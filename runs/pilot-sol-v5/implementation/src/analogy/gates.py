from __future__ import annotations

from pathlib import Path

from .core import ModelClient, Taxonomy, lexical_hits, load_vocab, normalize, parallel_map, similarity
from .models import RELATION_LAYOUTS, Candidate, Decode, Recovery, VisualDecode, VisualRecovery
from .protocol import numeric_contract, value_expectations


def validate_candidate(candidate: Candidate, brief: dict, structure: dict | None, taxonomy: Taxonomy) -> list[str]:
    problems = []
    contract = numeric_contract(brief, candidate.primary_encoding.direction)
    if [state.model_dump() for state in candidate.numeric_states] != contract["states"]:
        problems.append("numeric_contract_mismatch")
    vocabulary = load_vocab()
    if candidate.domain not in taxonomy.subdomains:
        problems.append("invalid_domain")
    if lexical_hits(candidate.imagery, brief["forbidden"]):
        problems.append("forbidden_imagery")
    if lexical_hits(candidate.visual_description, [brief["metric"], "表示", "代表", "象征", "对应", "意味"]):
        problems.append("description_leaks_mapping")
    slots = {part.slot for part in candidate.scene.parts}
    for item in candidate.mapping:
        if item.omitted:
            continue
        if item.channel not in vocabulary[item.relation_type]["compatible_channels"]:
            problems.append(f"relation_channel_mismatch:{item.role}")
        allowed = RELATION_LAYOUTS.get(item.relation_type)
        if allowed is not None and candidate.scene.layout not in allowed:
            problems.append(f"layout_cannot_render:{item.relation_type}")
        if item.relation_type == "external_cause" and "agent" not in slots:
            problems.append("agent_missing:external_cause")
    if structure:
        vocabulary = load_vocab()
        for relation in structure["relations"]:
            matches = [item for item in candidate.mapping if item.role == relation["role"]]
            if len(matches) != 1 or matches[0].relation_type != relation["relation_type"] or matches[0].channel != relation["channel"]:
                problems.append("mapping_mismatch:" + relation["role"])
            elif matches[0].omitted and vocabulary[relation["relation_type"]]["encodes_value"]:
                problems.append("numeric_relation_omitted:" + relation["role"])
        if not any(item.channel == candidate.primary_encoding.channel for item in candidate.mapping if not item.omitted):
            problems.append("primary_channel_missing")
    return problems


def surface_checks(candidate: Candidate, brief: dict, structure: dict, mms: list[dict], taxonomy: Taxonomy, options: dict) -> dict:
    duplicates = []
    for exemplar in mms:
        target_similarity = similarity(brief["metric"], exemplar["target"])
        imagery_similarity = max((similarity(candidate.imagery, term) for term in exemplar["source_surface"]), default=0)
        if target_similarity >= 0.55 and imagery_similarity >= 0.8:
            duplicates.append(exemplar["exemplar_id"])
    source_examples = [item for item in mms if item["exemplar_id"] in structure["source_exemplars"]]
    terms = [term for item in source_examples for term in item["source_surface"]]
    distance = 1 - max((similarity(candidate.imagery, term) for term in terms), default=0)
    domain_distance = min((taxonomy.distance(candidate.domain, excluded) for excluded in structure["excluded_domains"]), default=2) if candidate.domain in taxonomy.subdomains else 0
    return {"G1": {"passed": not duplicates, "matches": duplicates},
            "G2": {"passed": distance >= options["surface_distance_min"] and domain_distance > 0,
                   "surface_distance": distance, "domain_distance": domain_distance,
                   "embedding": "character_ngrams_not_semantic"}}


def lexical_agrees(reading: str, expected: str) -> bool:
    return (normalize(reading) in normalize(expected) or normalize(expected) in normalize(reading)
            or similarity(reading, expected) >= 0.35)


def blind_check(client: ModelClient, candidate: Candidate, brief: dict, sample_base: int = 0, image: Path | None = None) -> dict:
    options = client.config.section("generation")
    vocabulary = load_vocab()
    expected = value_expectations(candidate, vocabulary)
    value_roles = [item["role"] for item in expected if item["scope"] == "value"]
    narrative_roles = [item["role"] for item in expected if item["scope"] == "narrative"]
    mode = options.get("decode_input", "text")
    if mode == "image" and image is None:
        raise ValueError("decode_input=image requires a rendered preview")
    levels = brief["value_range"]["levels"]

    def decode_once(sample: int):
        if mode == "image":
            reading = client.complete("decode_visual", {"frames": levels + 1, "channel": candidate.primary_encoding.channel,
                                                        "frame_order": "指标状态图集，从指标最小到最大排列；不是时间过程。只报告实际看到的图形和数量。"},
                                      VisualDecode, sample_base + sample, images=[image])
        else:
            reading = client.complete("decode", {"metric": brief["metric"], "visual_description": candidate.visual_description}, Decode, sample_base + sample)
        payload = {"expected": expected, "primary_encoding": candidate.primary_encoding.model_dump(),
                   "reading": reading.model_dump(), "reading_input": mode}
        if mode == "image":
            payload["intended_object"] = candidate.imagery
        recovery = client.complete("recovery", payload, VisualRecovery if mode == "image" else Recovery, sample_base + sample)
        expected_amounts = [state["visual_amount"] for state in numeric_contract(brief, candidate.primary_encoding.direction)["states"]]
        count_match = (reading.visual_amounts == expected_amounts) if mode == "image" and candidate.primary_encoding.channel == "count" else None
        by_role = {item.role: item.recovered for item in recovery.items}
        direction = reading.direction == candidate.primary_encoding.direction
        primary = bool(direction and recovery.primary_recovered)
        return {"reading": reading.model_dump(), "judgment": recovery.model_dump(),
                "recovery": sum(by_role.get(role, False) for role in value_roles) / len(value_roles) if value_roles else 0,
                "narrative_recovery": sum(by_role.get(role, False) for role in narrative_roles) / len(narrative_roles) if narrative_roles else None,
                "direction_matches": direction, "primary_recovered": primary,
                "count_matches_contract": count_match,
                "object_recovered": recovery.object_recovered if mode == "image" else None,
                "lexical_agrees": lexical_agrees(reading.element, candidate.primary_encoding.element)}

    samples = parallel_map(decode_once, list(range(options["decode_samples"])), client.config.section("llm")["concurrency"])
    rate = sum(item["recovery"] for item in samples) / len(samples)
    hits = sum(item["primary_recovered"] for item in samples)
    narrative = [item["narrative_recovery"] for item in samples if item["narrative_recovery"] is not None]
    narrative_rate = sum(narrative) / len(narrative) if narrative else None
    passed = rate >= options["recovery_min"] and hits >= options["primary_hits_min"]
    if options.get("narrative_required", False) and narrative_rate is not None:
        passed = passed and narrative_rate >= options["recovery_min"]
    count_samples = [item["count_matches_contract"] for item in samples if item["count_matches_contract"] is not None]
    object_samples = [item["object_recovered"] for item in samples if item["object_recovered"] is not None]
    if count_samples:
        passed = passed and all(count_samples)
    if options.get("object_required", False):
        passed = passed and bool(object_samples) and all(object_samples)
    return {"passed": passed, "input": mode, "recovery": rate, "narrative_recovery": narrative_rate,
            "expected_value_task": expected,
            "role_provenance": {f"value-{index}": item.role for index, item in enumerate(candidate.mapping, start=1)
                                if not item.omitted and vocabulary[item.relation_type]["encodes_value"]},
            "unverified_claims": "Trigger mechanisms, real-time irreversibility and fixed-time periods are not measured by this static value task.",
            "count_exact_hits": sum(count_samples), "count_trials": len(count_samples),
            "object_hits": sum(object_samples), "object_trials": len(object_samples),
            "object_required": options.get("object_required", False),
            "primary_hits": hits, "lexical_agreements": sum(item["lexical_agrees"] for item in samples), "samples": samples,
            "limitation": ("Same-model reading of the rendered frames, not a human study." if mode == "image"
                           else "Same-model reading of the text description; the rendered image was not read.")}


def process_checks(candidate: Candidate, rendering: dict, tolerance: float = 0.02) -> dict:
    types = {item.relation_type for item in candidate.mapping if not item.omitted}
    nested = [check["max_violation"] for check in rendering.get("checks", []) if check["name"] == "nested_states"]
    kept = bool(nested) and max(nested) <= tolerance
    checks = []
    if "irreversible_depletion" in types:
        temporal = rendering.get("temporal_checks", [])
        verified = bool(temporal) and all(item["passed"] for item in temporal)
        checks.append({"name": "units_leave_without_relocation", "passed": verified, "temporal_checks": temporal})
    if "layered_accumulation" in types:
        checks.append({"name": "earlier_layers_kept", "passed": kept, "max_violation": max(nested, default=None)})
    if "conserved_transfer" in types:
        checks.append({"name": "total_conserved", "passed": candidate.scene.layout == "split_transfer"})
    if "cycle" in types:
        checks.append({"name": "returns_to_start", "passed": None, "reason": "Static frame sequence cannot show the wrap-around."})
    return {"passed": all(check["passed"] for check in checks if check["passed"] is not None), "checks": checks,
            "limitation": "Checks the rendered state sequence; irreversibility over real time also depends on the product data."}


def evaluate_candidate(client: ModelClient, candidate: Candidate, brief: dict, structure: dict, mms: list[dict], sample: int = 0,
                       image: Path | None = None, rendering: dict | None = None) -> dict:
    options = client.config.section("generation")
    results = surface_checks(candidate, brief, structure, mms, Taxonomy(), options)
    results["G3"] = blind_check(client, candidate, brief, sample, image)
    results["G5"] = process_checks(candidate, rendering or {})
    results["G4"] = {"passed": None, "verdict": "not_checked", "reason": "No public prior-art search configured in this pilot."}
    return {"results": results, "local_passed": all(results[key]["passed"] for key in ("G1", "G2", "G3", "G5")),
            "prior_art_verdict": "not_checked"}
