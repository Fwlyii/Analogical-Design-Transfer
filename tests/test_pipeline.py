import json

import pytest

from analogy.core import Config, ROOT, Taxonomy, read_json, write_json
from analogy.gates import surface_checks, validate_candidate
from analogy.models import Adaptation, Attributes, Candidate, Candidates, Decode, Recovery, SceneGlyphs
from analogy.pipeline import generate_report, run_pipeline, wilson
from analogy.protocol import numeric_contract


@pytest.fixture
def candidate():
    return Candidate.model_validate({
        "imagery": "机械筹码", "domain": "machine.gear", "visual_description": "五枚相连的齿轮，每次取下一枚，剩下的无法补回。",
        "mapping": [{"element": "齿轮", "role": "剩余单元数", "relation_type": "monotonic_decreasing", "channel": "count", "meaning": "剩余量", "omitted": False}],
        "primary_encoding": {"element": "齿轮", "channel": "count", "direction": "more_means_larger"},
        "scene": {"layout": "unit_grid", "parts": [{"slot": "unit", "hint": "一个齿轮"}]},
        "numeric_states": numeric_contract(read_json(ROOT / "examples/brief-remaining-time.json"))["states"],
        "rationale": "数量减少"})


def test_surface_and_mapping_constraints(candidate):
    brief = read_json(ROOT / "examples/brief-remaining-time.json")
    structure = {"relations": [{"role": "剩余单元数", "relation_type": "monotonic_decreasing", "channel": "count"}],
                 "excluded_domains": ["plant"], "source_exemplars": []}
    assert validate_candidate(candidate, brief, structure, Taxonomy()) == []
    candidate.domain = "plant.flower"
    assert not surface_checks(candidate, brief, structure, [], Taxonomy(), Config().section("generation"))["G2"]["passed"]
    candidate.mapping[0].role = "其他"
    assert any(error.startswith("mapping_mismatch") for error in validate_candidate(candidate, brief, structure, Taxonomy()))


def test_end_to_end_files_resume_and_report(tmp_path, monkeypatch, candidate):
    structure = {"structure_id": "structure-test", "abstract_description": "整体由可数单元构成，剩余单元数递减。",
                 "relations": [{"role": "剩余单元数", "relation_type": "monotonic_decreasing", "channel": "count"}],
                 "excluded_domains": ["plant"], "source_exemplars": []}
    library = tmp_path / "library"
    write_json(library / "structures/structure-test.json", structure)
    write_json(library / "exemplars.json", [])
    config = Config()
    config.data["generation"].update(batch_size=1, rounds=1, decode_samples=1, primary_hits_min=1)
    calls = []

    class FixedClient:
        def __init__(self, settings, run_dir):
            self.config, self.calls = settings, 0

        def complete(self, task, payload, output, sample=0, images=None):
            self.calls += 1
            calls.append(task)
            replies = {
                "match": {"required_relations": [{"relation_type": "monotonic_decreasing", "weight": 1.0, "because": "递减"}]},
                "generate": {"candidates": [candidate.model_dump()]},
                "decode": {"element": "齿轮", "direction": "more_means_larger", "readings": [], "confidence": 0.9},
                "recovery": {"items": [{"role": "value-1", "recovered": True, "why": "数量"}], "primary_recovered": True},
                "adapt": {"target_description": "整体由可数单元构成，剩余单元数递减。",
                          "relations": [{"role": "剩余单元数", "keep": True, "target_role": "剩余单元数", "dropped_detail": "无", "because": "递减"}]},
                "glyph": {"parts": [{"slot": "unit", "svg": '<svg><circle cx="50" cy="50" r="35" fill="#B52338"/></svg>'}]}}
            return output.model_validate(replies[task])

    monkeypatch.setattr("analogy.pipeline.ModelClient", FixedClient)
    folder = tmp_path / "pilot/test-transfer-s0"
    brief = read_json(ROOT / "examples/brief-remaining-time.json")
    result = run_pipeline(config, brief, library, folder, count=1)
    assert result["eligible"] == 1
    assert (folder / "s7-cards/1-cand-r1-01-001.md").exists()
    before = len(calls)
    assert run_pipeline(config, brief, library, folder, count=1, resume=True) == result
    assert len(calls) == before
    write_json(folder.parent / "conditions.json", [{"directory": folder.name, **result}])
    report = generate_report(folder.parent)
    assert report["metrics"]["transfer"]["generated"] == 1
    assert report["all_search_verdicts"] == "not_checked"
    assert (folder.parent / "gallery.html").exists()


def test_wilson_small_samples_does_not_claim_certainty():
    lower, upper = wilson(3, 3)
    assert lower < 0.5 and upper == pytest.approx(1)


def test_layout_must_fit_relations(candidate):
    brief = read_json(ROOT / "examples/brief-remaining-time.json")
    candidate.mapping[0].relation_type = "conserved_transfer"
    errors = validate_candidate(candidate, brief, {}, Taxonomy())
    assert "layout_cannot_render:conserved_transfer" in errors
    candidate.mapping[0].relation_type = "external_cause"
    assert "agent_missing:external_cause" in validate_candidate(candidate, brief, {}, Taxonomy())


def test_scene_rejects_missing_or_unknown_slots():
    with pytest.raises(ValueError):
        Candidate.model_validate({"imagery": "x", "domain": "machine.gear", "visual_description": "五枚齿轮排成一行",
                                  "mapping": [{"element": "齿轮", "role": "r", "relation_type": "monotonic_decreasing", "channel": "count", "meaning": "m", "omitted": False}],
                                  "primary_encoding": {"element": "齿轮", "channel": "count", "direction": "more_means_larger"},
                                  "scene": {"layout": "container_units", "parts": [{"slot": "unit", "hint": "齿轮"}]}, "rationale": "r"})


def test_process_check_uses_rendered_frames(candidate):
    from analogy.gates import process_checks
    candidate.mapping[0].relation_type = "irreversible_depletion"
    kept = {"temporal_checks": [{"passed": True}]}
    moved = {"temporal_checks": [{"passed": False}]}
    assert process_checks(candidate, kept)["passed"]
    assert not process_checks(candidate, moved)["passed"]
    assert not process_checks(candidate, {"checks": [{"name": "nested_states", "max_violation": 0.0}]})["passed"]


def test_adaptation_rejects_source_surface_leak(tmp_path):
    from analogy.pipeline import adapt_structure
    structure = {"structure_id": "s", "abstract_description": "单元离开整体", "source_exemplars": ["ex"],
                 "relations": [{"role": "离开的单元", "relation_type": "irreversible_depletion", "channel": "count"}]}
    reply = Adaptation.model_validate({"target_description": "蒲公英种子一颗颗减少", "relations": [
        {"role": "离开的单元", "keep": True, "target_role": "剩余分钟单元", "dropped_detail": "无", "because": "递减"}]})

    class Client:
        def complete(self, *args, **kwargs):
            return reply

    record = adapt_structure(Client(), {"metric": "剩余时间", "attributes": [], "affect": []}, structure,
                             [{"exemplar_id": "ex", "source_surface": ["蒲公英"]}], tmp_path)
    assert any(error.startswith("source_surface_leak") for error in record["adaptation_errors"])
    assert record["relations"][0]["role"] == "离开的单元"
