import numpy as np
from PIL import Image
import pytest

from analogy.composition import compose_program, render_composition
from analogy.core import Config, InvalidOutput, ROOT, load_vocab, read_json
from analogy.models import Candidate, Placement, SceneComposition
from analogy.protocol import numeric_contract, value_expectations
from analogy.render import check_frames, framed_preview


@pytest.fixture
def program():
    return SceneComposition.model_validate({
        "context_svg": '<svg><g/></svg>',
        "unit_svg": '<svg><circle cx="50" cy="50" r="35" fill="#B52338"/></svg>',
        "placements": [{"x": 1 + index * 20, "y": 40, "width": 18, "height": 18} for index in range(5)],
        "recognition_cues": ["可数单元"]})


@pytest.fixture
def brief():
    return read_json(ROOT / "data/briefs/01-remaining-time.json")


@pytest.fixture
def candidate(brief):
    return Candidate.model_validate({
        "imagery": "盘中饼干", "domain": "food.snack", "visual_description": "浅盘里放着有孔的圆饼干。",
        "mapping": [{"role": "完成后不恢复的剩余单元", "element": "饼干", "relation_type": "irreversible_depletion",
                     "channel": "count", "meaning": "每块十二分钟", "omitted": False}],
        "primary_encoding": {"element": "饼干", "channel": "count", "direction": "more_means_larger"},
        "scene": {"layout": "unit_grid", "parts": [{"slot": "unit", "hint": "一个有孔圆饼干"}]},
        "numeric_states": numeric_contract(brief)["states"], "rationale": "计数编码"})


def test_placement_cannot_extend_beyond_canvas():
    with pytest.raises(ValueError):
        Placement(x=90, y=10, width=20, height=20)


def test_frame_border_keeps_blank_state_and_native_pixels():
    blank = Image.new("RGB", (48, 48), "#F4F1EA")
    marked = blank.copy()
    marked.putpixel((12, 12), (181, 35, 56))
    preview = framed_preview([blank, marked], 48, "#F4F1EA")
    assert preview.size == (120, 60)
    assert np.array_equal(np.array(preview.crop((6, 6, 54, 54))), np.array(blank))
    assert np.array_equal(np.array(preview.crop((66, 6, 114, 54))), np.array(marked))
    assert preview.getpixel((2, 2)) == (136, 136, 136)
    with pytest.raises(ValueError):
        framed_preview([Image.new("RGB", (96, 96))], 48, "white")


def test_composition_keeps_exact_counts_and_depletion_masks(program):
    config = Config()
    palette = config.section("render")["palette"]
    result = check_frames(lambda amount, value_only: compose_program(program, amount, palette, value_only),
                          "count", 5, config, "decreasing")
    assert result["passed"], result
    assert all(item["passed"] for item in result["temporal_checks"])
    assert next(item for item in result["checks"] if item["name"] == "count_exact")["components"] == [0, 1, 2, 3, 4, 5]


def test_hidden_extra_units_do_not_pass_count_validation(program):
    program.unit_svg = '<svg><circle cx="25" cy="50" r="10" fill="#B52338"/><circle cx="75" cy="50" r="10" fill="#B52338"/></svg>'
    config = Config()
    result = check_frames(lambda amount, value_only: compose_program(program, amount, config.section("render")["palette"], value_only),
                          "count", 5, config)
    assert not result["passed"]
    assert not next(item for item in result["checks"] if item["name"] == "count_exact")["passed"]


def test_threshold_role_cannot_leak_into_static_numeric_judgment(candidate):
    candidate.mapping[0].role = "按成长值门槛逐次解锁的等级层级"
    candidate.mapping[0].meaning = "每达到下一成长门槛才增加一层"
    candidate.mapping[0].relation_type = "layered_accumulation"
    candidate.mapping.append(candidate.mapping[0].model_copy(update={"role": "累计等级数", "relation_type": "monotonic_increasing"}))
    projected = value_expectations(candidate, load_vocab())
    assert [item["role"] for item in projected] == ["value-1", "value-2"]
    assert "按成长值门槛" not in str(projected)
    assert "每达到下一成长门槛" not in str(projected)
    assert all(item["scope"] == "value" for item in projected)


def test_composition_rejects_wrong_capacity(tmp_path, program, candidate, brief):
    program.placements.pop()

    class Client:
        config = Config()

        def complete(self, *args, **kwargs):
            return program

    with pytest.raises(InvalidOutput, match="placement count"):
        render_composition(Client(), candidate, brief, tmp_path)


def test_rendered_program_uses_fixed_numeric_contract(tmp_path, program, candidate, brief):

    class Client:
        config = Config()

        def complete(self, *args, **kwargs):
            return program

    result = render_composition(Client(), candidate, brief, tmp_path)
    assert result["numeric_contract"] == numeric_contract(brief)
    assert [state["value"] for state in result["temporal_states"]] == [60, 48, 36, 24, 12, 0]
    assert Image.open(tmp_path / "preview-48.png").size == (360, 60)
    assert Image.open(tmp_path / "level-0-48.png").getbbox() == (0, 0, 48, 48)
    assert len(list(tmp_path.glob("level-*-48.png"))) == 6
