import json
import math

import numpy as np
import pytest
from PIL import Image, ImageDraw

from chartmeta.charts import layout, nice_ceiling, value_from_y, zone_px
from chartmeta.compose import cutout, fusion, overlay, replacement, shape_mask
from chartmeta.data import compute_facts
from chartmeta.imagegen import export_image_job, image_prompt, placeholder
from chartmeta.pipeline import Pilot, candidate_problems, score_reading, select_candidate

TIME = {"kind": "time", "unit": "t", "labels": ["2000", "2010", "2020"], "values": [10.0, 30.0, 90.0]}
CATEGORY = {"kind": "category", "unit": "kg", "labels": ["甲", "乙", "丙"], "values": [99.48, 9.87, 3.16]}


def test_facts_trend_and_outlier():
    time = compute_facts(TIME)
    assert time["insight_type"] == "trend_increase" and time["monotonic"] == "increasing" and time["accelerating"]
    category = compute_facts(CATEGORY)
    assert category["insight_type"] == "comparison_outlier" and category["rank_desc"] == ["甲", "乙", "丙"]
    with pytest.raises(ValueError):
        compute_facts({**TIME, "values": [1.0, -2.0, 3.0]})


def test_nice_ceiling_and_geometry_round_trip():
    assert nice_ceiling(107) == 120 and nice_ceiling(0.9) == 1
    facts = compute_facts(TIME)
    geometry = layout(facts, "line", zone_px("overlay"))
    for mark in geometry["marks"]:
        assert value_from_y(geometry, mark["top_y"]) == pytest.approx(mark["value"])
    xs = [mark["cx"] for mark in geometry["marks"]]
    assert xs == sorted(xs) and (xs[1] - xs[0]) == pytest.approx(xs[2] - xs[1])


def test_overlay_adds_scrim_only_for_busy_background():
    facts = compute_facts(TIME)
    calm = Image.new("RGB", (1024, 1024), (210, 220, 235))
    _, _, report = overlay(calm, facts, "line")
    assert not report["scrim_applied"] and report["contrast_worst_after"] >= 4.5
    noisy = Image.fromarray(np.random.default_rng(0).integers(0, 255, (1024, 1024, 3), dtype=np.uint8))
    _, _, busy = overlay(noisy, facts, "line")
    assert busy["scrim_applied"] and busy["busyness_after"] < busy["busyness_before"]


@pytest.mark.parametrize("brief", [TIME, CATEGORY])
@pytest.mark.parametrize("route", ["overlay", "replacement", "fusion"])
def test_composition_reports_and_geometry_can_be_saved_as_json(brief, route):
    facts = compute_facts(brief)
    source = placeholder(route, 1)
    if route == "overlay":
        _, geometry, report = overlay(source, facts, "line" if brief["kind"] == "time" else "bar")
    elif route == "replacement":
        _, geometry, report = replacement(source, facts, "repeat")
    else:
        _, geometry, report = fusion(source, facts, "area" if brief["kind"] == "time" else "bar", "#F0EBE0")
    saved = json.loads(json.dumps({"geometry": geometry, "report": report}, allow_nan=False))
    assert saved["report"]["route"] == route
    assert len(saved["geometry"]["marks"]) == len(brief["values"])


def test_cutout_uses_alpha_or_border_color():
    transparent = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(transparent).ellipse([50, 40, 150, 160], fill=(200, 0, 0, 255))
    piece, report = cutout(transparent)
    assert report["cutout_method"] == "alpha" and piece.size == (101, 121)
    white = Image.new("RGB", (200, 200), (255, 255, 255))
    ImageDraw.Draw(white).rectangle([60, 20, 139, 179], fill=(30, 90, 200))
    piece, report = cutout(white)
    assert report["cutout_method"] == "border_color" and piece.size == (80, 160) and report["components"] == 1


def test_replacement_repeat_encodes_exact_units_without_overlap():
    facts = compute_facts(CATEGORY)
    _, geometry, report = replacement(placeholder("replacement", 0), facts, "repeat")
    assert report["unit_value"] == 10 and not report["objects_overlap"]
    assert [mark["units"] for mark in geometry["marks"]] == pytest.approx([9.948, 0.987, 0.316])
    heights = [geometry["baseline"] - mark["top_y"] for mark in geometry["marks"]]
    assert heights[0] / heights[2] == pytest.approx(99.48 / 3.16, rel=1e-6)


def test_replacement_crop_heights_are_proportional():
    facts = compute_facts(CATEGORY)
    _, geometry, report = replacement(placeholder("replacement", 0), facts, "crop")
    visible = [mark["visible_px"] for mark in geometry["marks"]]
    assert not report["objects_overlap"]
    for pixels, value in zip(visible, facts["values"]):
        assert abs(pixels - value * geometry["ppu"]) <= 1


def test_fusion_bar_mask_matches_geometry():
    facts = compute_facts(CATEGORY)
    _, geometry, report = fusion(placeholder("fusion", 0), facts, "bar", "#F0EBE0")
    expected = sum((math.floor(mark["x1"]) - math.ceil(mark["x0"]) + 1) * (geometry["baseline"] - mark["top_y"])
                   for mark in geometry["marks"])
    actual = int((np.asarray(shape_mask(geometry)) > 0).sum())
    assert actual == pytest.approx(expected, rel=0.03)
    assert report["background"] == [240, 235, 224]


def test_candidate_validation_and_selection():
    good = {"fillers": {"object": "a pencil"}, "encoding": "crop"}
    assert candidate_problems("replacement", good) == []
    assert candidate_problems("replacement", {"fillers": {"object": "x"}, "encoding": "none"})
    assert candidate_problems("fusion", {"fillers": {"material": "sand", "background_color": "beige"}, "encoding": "none"})
    screens = [{"candidate_index": 0, "constraints_ok": True, "cliche": True, "misread_risk": "low", "score": 5},
               {"candidate_index": 1, "constraints_ok": True, "cliche": False, "misread_risk": "low", "score": 3},
               {"candidate_index": 2, "constraints_ok": True, "cliche": False, "misread_risk": "high", "score": 5}]
    assert select_candidate([[], [], []], screens) == (1, False)
    assert select_candidate([[], ["bad"], []], screens) == (0, True)


def test_score_reading_ordinal_and_exact():
    facts = compute_facts(TIME)
    reading = {"items": [{"label": "2000年", "value": 10}, {"label": "2010", "value": 31}, {"label": "2020", "value": 90}],
               "order_largest_to_smallest": ["2020", "2010", "2000"]}
    score = score_reading(facts, reading)
    assert score["ordinal_ok"] and score["exact_ok"] and not score["missing"]
    reading["items"][1]["value"] = None
    assert score_reading(facts, reading)["missing"] == ["2010"]


def test_image_job_export_is_idempotent(tmp_path):
    prompt = image_prompt("replacement", {"object": "a pencil"}, "flat", "crop")
    assert "transparent" in prompt and "No text" in prompt and "slender" in prompt
    output = export_image_job(tmp_path / "jobs", tmp_path / "raw", "j1", "replacement", prompt)
    first = (tmp_path / "jobs" / "j1.json").read_text()
    export_image_job(tmp_path / "jobs", tmp_path / "raw", "j1", "replacement", "changed")
    assert (tmp_path / "jobs" / "j1.json").read_text() == first and not output.exists()


def test_pipeline_end_to_end_with_canned_responses(tmp_path, monkeypatch):
    config = tmp_path / "config.toml"
    config.write_text(f'[llm]\nbackend = "session"\nsession_dir = "{tmp_path / "bridge"}"\nmodel = "m"\nseed = 1\n'
                      'max_calls = 50\nvision = true\ntimeout_s = 10\n\n[chart]\nbriefs = ["b-food"]\n'
                      'routes = ["replacement"]\nseeds = 1\n')
    pilot = Pilot(config, tmp_path / "run")
    candidate = {"fillers": {"object": "a pencil"}, "encoding": "repeat", "style": "flat", "key_action": "k",
                 "constraint_reasons": ["r"], "binding_explanation": "b", "first_read": "f"}
    canned = {
        "chart/transfer": {"candidates": [candidate] * 3},
        "chart/screen": {"screens": [{"candidate_index": index, "constraints_ok": True, "constraint_notes": "",
                                      "reader_read": "", "misread_risk": "low", "cliche": False, "score": 3}
                                     for index in range(3)]},
        "chart/raw_audit": {"description": "d", "has_text": False, "text_seen": "", "single_complete_object": True,
                            "upper_half_calm": True, "uniform_texture": False, "background": "white"},
        "chart/read_values": {"chart_type": "bar", "unit": "", "legibility_problems": "无",
                              "items": [{"label": "牛肉", "value": 99.48}],
                              "order_largest_to_smallest": ["牛肉", "羊肉", "奶酪", "禽肉", "大米", "豆腐"]},
        "chart/blind_read": {"objects_seen": "pencils", "chart_type": "bar", "conclusion": "c",
                             "object_data_relation": "r", "unclear": "无"},
        "chart/judge_read": {"conclusion_correct": True, "carrier_named": True, "metaphor_understood": 1, "notes": ""},
    }
    monkeypatch.setattr(pilot, "ask", lambda task, payload, output, images=None: canned[task])
    first = pilot.run()
    assert first["pending_images"] == ["b-food-replacement-s1"] and first["results"] == []
    job = json.loads((tmp_path / "run" / "image-jobs" / "b-food-replacement-s1.json").read_text())
    placeholder("replacement", 0).save(job["output_path"])
    pilot.pending_images.clear()
    second = pilot.run()
    result = second["results"][0]
    assert result["data_score"]["ordinal_ok"] and result["data_score"]["missing"]
    assert (tmp_path / "run" / "units" / "b-food-replacement" / "eval-s1.png").exists()
