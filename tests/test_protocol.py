import pytest

from analogy.core import Config, ROOT, Taxonomy, load_vocab, read_json
from analogy.gates import blind_check, validate_candidate
from analogy.models import Candidate
from analogy.protocol import numeric_contract, value_expectations
from analogy.render import FALLBACKS, render_candidate, test_levels as check_levels


@pytest.fixture
def brief():
    return read_json(ROOT / "data/briefs/01-remaining-time.json")


@pytest.fixture
def candidate(brief):
    return Candidate.model_validate({
        "imagery": "盘中饼干", "domain": "food.snack", "visual_description": "空心圆盘内放着带孔的小饼干。",
        "mapping": [{"element": "饼干", "role": "消耗后不恢复的剩余单元", "relation_type": "irreversible_depletion",
                     "channel": "count", "meaning": "每块十二分钟", "omitted": False}],
        "primary_encoding": {"element": "盘内饼干", "channel": "count", "direction": "more_means_larger"},
        "scene": {"layout": "container_units", "parts": [{"slot": "unit", "hint": "一块带孔圆饼干"},
                                                           {"slot": "container", "hint": "空心圆盘"}]},
        "numeric_states": numeric_contract(brief)["states"], "rationale": "数量承载剩余时长"})


def test_contract_uses_intervals_and_twelve_minute_step(brief):
    contract = numeric_contract(brief)
    assert contract["frame_count"] == 6
    assert contract["maximum_visual_amount"] == 5
    assert contract["value_step"] == 12
    assert [state["value"] for state in contract["states"]] == [0, 12, 24, 36, 48, 60]
    assert [state["visual_amount"] for state in numeric_contract(brief, "more_means_smaller")["states"]] == [5, 4, 3, 2, 1, 0]


def test_four_unit_fifteen_minute_contract_is_rejected(brief, candidate):
    candidate.numeric_states = candidate.numeric_states[:5]
    for index, state in enumerate(candidate.numeric_states):
        state.value = index * 15
    assert "numeric_contract_mismatch" in validate_candidate(candidate, brief, None, Taxonomy())


def test_shape_background_cannot_be_part_whole(brief, candidate):
    candidate.mapping[0].relation_type = "part_whole"
    candidate.mapping[0].channel = "shape"
    assert any(item.startswith("relation_channel_mismatch") for item in validate_candidate(candidate, brief, None, Taxonomy()))


def test_depletion_value_projection_does_not_require_irreversibility(candidate):
    expected = value_expectations(candidate, load_vocab())[0]
    assert expected["relation_type"] == "monotonic_increasing"
    assert expected["source_relation_type"] == "irreversible_depletion"
    assert expected["scope"] == "value"


@pytest.mark.parametrize("counts,object_hit,passes", [([0, 1, 2, 3, 4, 5], True, True),
                                                       ([0, 1, 2, 3, 4, 4], True, False),
                                                       ([0, 1, 2, 3, 4, 5], False, False)])
def test_count_readback_and_object_identity_are_independent(brief, candidate, counts, object_hit, passes):
    config = Config()
    config.data["generation"].update(decode_samples=1, primary_hits_min=1, decode_input="image", object_required=True)

    class Client:
        def __init__(self):
            self.config = config

        def complete(self, task, payload, output, sample=0, images=None):
            if task == "decode_visual":
                assert "metric" not in payload
                return output.model_validate({"element": "圆点", "direction": "more_means_larger", "readings": [],
                                              "confidence": 1, "visual_amounts": counts, "object_name": "圆点", "object_confidence": 1})
            return output.model_validate({"items": [{"role": payload["expected"][0]["role"], "recovered": True, "why": "数量方向一致"}],
                                          "primary_recovered": True, "object_recovered": object_hit, "object_reason": "独立物件判断"})

    result = blind_check(Client(), candidate, brief, image=ROOT / "unused.png")
    assert result["passed"] is passes
    assert result["primary_hits"] == 1
    assert result["object_hits"] == int(object_hit)
    assert result["count_exact_hits"] == int(counts == [0, 1, 2, 3, 4, 5])


def test_temporal_depletion_masks_only_remove_existing_units():
    config = Config()
    palette = config.section("render")["palette"]
    parts = {"unit": FALLBACKS["unit"].format(*palette[:2])}
    result = check_levels(parts, "unit_grid", "count", 5, config, "decreasing")
    assert all(item["passed"] for item in result["temporal_checks"])
    assert all(item["areas_in_time_order"][0] > item["areas_in_time_order"][-1] == 0 for item in result["temporal_checks"])


def test_container_content_area_cannot_cross_outline():
    config = Config()
    palette = config.section("render")["palette"]
    parts = {"unit": FALLBACKS["unit"].format(*palette[:2]),
             "container": '<circle cx="50" cy="50" r="25" fill="none" stroke="#2E282A" stroke-width="5"/>'}
    result = check_levels(parts, "container_units", "count", 5, config)
    assert not result["passed"]
    assert not next(item for item in result["checks"] if item["name"] == "container_interior_clear")["passed"]


def test_renderer_keeps_value_and_time_axes_separate(tmp_path, brief, candidate):
    config = Config()

    class Client:
        def __init__(self):
            self.config = config

        def complete(self, task, payload, output, sample=0, images=None):
            palette = config.section("render")["palette"]
            return output.model_validate({"parts": [{"slot": slot, "svg": '<svg>' + FALLBACKS[slot].format(*palette[:2]) + '</svg>'}
                                                    for slot in ("unit", "container")]})

    result = render_candidate(Client(), candidate, brief, tmp_path)
    assert [state["visual_amount"] for state in result["numeric_contract"]["states"]] == [0, 1, 2, 3, 4, 5]
    assert [state["visual_amount"] for state in result["temporal_states"]] == [5, 4, 3, 2, 1, 0]
    assert [state["value"] for state in result["temporal_states"]] == [60, 48, 36, 24, 12, 0]
    assert (tmp_path / "preview-48.png").exists()
    assert all(item["passed"] for item in result["temporal_checks"])
