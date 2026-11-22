import csv
import importlib.util

import numpy as np
import pytest

from analogy.assembly import cap_layer, compose_assembly, instance_visibility, layer_masks, render_assembly, resolve_assembly
from analogy.composition import compose_program
from analogy.core import Config, InvalidOutput, ROOT
from analogy.models import SceneAssembly
from analogy.render import check_frames, pixels, visible_bounds
from test_composition import brief, candidate


@pytest.fixture
def assembly():
    return SceneAssembly.model_validate({
        "mode": "free", "context_svg": "<svg><g/></svg>",
        "unit_svg": '<svg><rect x="10" y="10" width="80" height="80" fill="#B52338"/></svg>',
        "placements": [{"x": index * 20, "y": 40, "width": 17, "height": 17} for index in range(5)],
        "recognition_cues": ["单元轮廓"]})


def test_disconnected_marks_are_diagnostic_but_instances_stay_visible(assembly, tmp_path):
    assembly.unit_svg = '<svg><rect x="5" y="5" width="90" height="55" fill="#B52338"/><rect x="5" y="80" width="90" height="15" fill="#2E282A"/></svg>'
    config = Config(ROOT / "config.sol-v6.toml")
    palette = config.section("render")["palette"]
    report = check_frames(lambda amount, value_only: compose_assembly(assembly, amount, palette, value_only),
                          "count", 5, config, component_count_required=False)
    assert report["passed"]
    diagnostics = [item for item in report["checks"] if item["name"] == "count_exact_diagnostic"]
    assert all(item["passed"] is None and not item["exact"] for item in diagnostics)
    checks = instance_visibility(assembly, [48, 96], palette, .75, tmp_path)
    assert all(check["passed"] for check in checks)
    assert len(list(tmp_path.glob("*.png"))) == 30


def test_declared_instances_do_not_excuse_opaque_occlusion(assembly):
    assembly.placements = [item.model_copy(update={"x": 40, "y": 40}) for item in assembly.placements]
    palette = Config().section("render")["palette"]
    checks = instance_visibility(assembly, [48, 96], palette, .75)
    assert all(not check["passed"] for check in checks)
    assert max(checks[0]["states"][-1]["visible_fractions"][:-1]) < .75
    assert checks[0]["states"][-1]["visible_fractions"][-1] == 1


def test_background_colored_fill_is_still_an_occluder():
    palette = Config().section("render")["palette"]
    ink, opaque = layer_masks('<rect x="10" y="10" width="80" height="80" fill="#F4F1EA"/>', 48, palette)
    assert not ink.any()
    assert opaque.any()


def test_antialiased_thin_ink_matches_visible_composited_pixels(assembly):
    assembly.unit_svg = '<svg><circle cx="50" cy="50" r="48" fill="none" stroke="#2E282A" stroke-width="4"/></svg>'
    assembly.placements = [item.model_copy(update={"x": 38, "y": 38, "width": 24, "height": 24}) for item in assembly.placements[:2]]
    palette = Config().section("render")["palette"]
    checks = instance_visibility(assembly, [48], palette, .75)
    first = checks[0]["states"][1]
    assert first["visible_fractions"] == [1]
    assert first["visible_pixel_counts"][0] >= 3
    assert checks[0]["states"][2]["visible_fractions"][0] < .75
    assert not checks[0]["passed"]


def test_subpixel_coverage_matches_scene_contrast():
    palette = Config().section("render")["palette"]
    body = '<circle cx="50" cy="50" r="12" fill="none" stroke="#2E282A" stroke-width="0.96"/>'
    ink, opaque = layer_masks(body, 48, palette)
    scene = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="{palette[2]}"/>{body}</svg>'
    background = np.array([244, 241, 234])
    actual = np.max(np.abs(pixels(scene, 48).astype(float) - background), axis=2) > 40
    assert (ink & ~opaque).any()
    assert ink.sum() >= 3
    assert np.array_equal(ink, actual)


def test_stack_contacts_use_actual_fitted_shape_and_top_follows(assembly):
    assembly.mode = "stack"
    assembly.unit_svg = '<svg><rect x="0" y="0" width="100" height="10" fill="#B52338"/></svg>'
    assembly.placements = [item.model_copy(update={"width": 60, "height": 15}) for item in assembly.placements]
    assembly.cap_svg = '<svg><rect x="0" y="0" width="100" height="10" fill="#2E282A"/></svg>'
    assembly.cap_height = 15
    resolved = resolve_assembly(assembly)
    assert resolved.placements[0].height == pytest.approx(6, abs=.1)
    for lower, upper in zip(resolved.placements, resolved.placements[1:]):
        assert upper.y + upper.height == pytest.approx(lower.y)
    assert cap_layer(resolved, 0) == ""
    for amount in (1, 3, 5):
        _, cap_top, _, cap_height = visible_bounds(cap_layer(resolved, amount))
        assert cap_top + cap_height == pytest.approx(resolved.placements[amount - 1].y, abs=.3)
    palette = Config().section("render")["palette"]
    assert compose_assembly(resolved, 3, palette, True) == compose_program(resolved, 3, palette, True)


def test_stack_and_cap_cannot_extend_outside_canvas(assembly):
    assembly.mode = "stack"
    assembly.stack_bottom = 50
    with pytest.raises(ValueError):
        resolve_assembly(assembly)
    assembly.stack_bottom = 92
    assembly.cap_height = 25
    with pytest.raises(ValueError, match="no room"):
        resolve_assembly(assembly)


def test_free_baseline_retains_original_pixels(assembly):
    palette = Config().section("render")["palette"]
    baseline = assembly.model_dump(exclude={"mode", "stack_bottom", "stack_center", "stack_gap", "cap_svg", "cap_height"})
    resolved = resolve_assembly(SceneAssembly.model_validate({**baseline, "mode": "free"}))
    for amount in range(6):
        assert np.array_equal(pixels(compose_assembly(resolved, amount, palette), 48), pixels(compose_program(assembly, amount, palette), 48))


def test_assembly_capacity_is_required(assembly, candidate, brief, tmp_path):
    assembly.placements.pop()

    class Client:
        config = Config(ROOT / "config.sol-v6.toml")

        def complete(self, *args, **kwargs):
            return assembly

    with pytest.raises(InvalidOutput, match="capacity"):
        render_assembly(Client(), candidate, brief, tmp_path)


def calibration_function():
    spec = importlib.util.spec_from_file_location("audit_experiment", ROOT / "scripts/audit-experiment.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.update_calibration


def test_calibration_retains_labels_unknown_rows_and_extra_columns(tmp_path):
    path = tmp_path / "calibration.csv"
    path.write_text("case_id,arm,human_object_name,human_counts,human_notes,reviewer\nold,free_v5,冰块,012345,人工记录,甲\n")
    update = calibration_function()
    update(path, [{"case_id": "new", "arm": "assembly", "directory": "cases/new/assembly"}])
    update(path, [{"case_id": "old", "arm": "free_v5", "directory": "cases/old/free_v5"}])
    with path.open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]["human_object_name"] == "冰块"
    assert rows[0]["human_notes"] == "人工记录"
    assert rows[0]["reviewer"] == "甲"
    assert rows[0]["preview"] == "cases/old/free_v5/preview-48.png"


def test_calibration_duplicate_keys_rejected_before_write(tmp_path):
    path = tmp_path / "calibration.csv"
    original = "case_id,arm,human_notes\nold,assembly,first\nold,assembly,second\n"
    path.write_text(original)
    with pytest.raises(ValueError, match="Duplicate"):
        calibration_function()(path, [])
    assert path.read_text() == original
