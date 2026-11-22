import copy

import pytest

from chartmeta.relations import CONDITIONS, TEMPLATES, audit_masks, layout, placeholder_actors, render, validate_reference_bindings


FACTS = {"labels": ["牛肉", "羊肉", "奶酪", "禽肉", "大米", "豆腐"],
         "values": [99.48, 39.72, 23.88, 9.87, 4.45, 3.16]}


@pytest.mark.parametrize("template", TEMPLATES)
def test_data_geometry_preserves_extreme_ratios_within_raster_tolerance(template):
    geometry = layout(template, FACTS)
    for mark in geometry["marks"]:
        recovered = mark["pixels"] / geometry["maximum_pixels"] * max(FACTS["values"])
        assert abs(recovered - mark["value"]) <= max(FACTS["values"]) / geometry["maximum_pixels"]
    assert geometry["marks"][-1]["pixels"] > 15


@pytest.mark.parametrize("template", TEMPLATES)
def test_paired_conditions_have_same_values_and_no_actor_occlusion(template):
    actors = placeholder_actors()
    boxes, masks_by_condition = {}, {}
    for condition in CONDITIONS:
        _, geometry, masks = render(template, condition, FACTS, actors)
        boxes[condition] = [mark["box"] for mark in geometry["marks"]]
        report = audit_masks(geometry, masks)
        assert report["all_within_two_pixels"] and report["no_actor_occlusion"]
        masks_by_condition[condition] = [mask.tobytes() for mask in masks]
    assert boxes["plain"] == boxes["surface"] == boxes["relation"]
    assert masks_by_condition["surface"] == masks_by_condition["relation"]


def test_receipt_relationship_changes_link_without_changing_numeric_marks():
    actors = placeholder_actors()
    surface, geometry, masks = render("attached_receipt", "surface", FACTS, actors)
    relation, other_geometry, other_masks = render("attached_receipt", "relation", FACTS, actors)
    assert surface.getpixel((180, 405)) != relation.getpixel((180, 405))
    assert [mask.tobytes() for mask in masks] == [mask.tobytes() for mask in other_masks]
    assert all(mark["actor_occlusion_pixels"] == 0 for mark in other_geometry["marks"])


def test_shadow_relationship_closes_the_gap_using_same_actors_and_masks():
    actors = placeholder_actors()
    _, disconnected, masks = render("cast_shadow", "surface", FACTS, actors)
    _, connected, other_masks = render("cast_shadow", "relation", FACTS, actors)
    for before, after in zip(disconnected["marks"], connected["marks"]):
        assert after["actor_box"][0] - before["actor_box"][0] == 28
        assert before["box"] == after["box"]
    assert [mask.tobytes() for mask in masks] == [mask.tobytes() for mask in other_masks]


def test_actual_occlusion_cannot_be_reported_as_passing():
    _, geometry, masks = render("attached_receipt", "relation", FACTS, placeholder_actors())
    geometry["marks"][0]["actor_occlusion_pixels"] = 1
    assert not audit_masks(geometry, masks)["no_actor_occlusion"]


@pytest.mark.parametrize("invalid", [0, -1, float("nan")])
def test_unsupported_quantitative_data_is_rejected(invalid):
    facts = copy.deepcopy(FACTS)
    facts["values"][2] = invalid
    with pytest.raises(ValueError):
        layout("cast_shadow", facts)


def test_reference_selection_cannot_invent_support_from_pie_or_weak_metaphor():
    plan = {"reference_card_id": "ref", "reference_contribution": "layout_relation"}
    card = {"card_id": "ref", "chart_type": "pie", "supports_category_intensity": False, "metaphor_confidence": 1}
    with pytest.raises(ValueError):
        validate_reference_bindings([plan], [card])
    card.update(chart_type="bar", supports_category_intensity=True)
    validate_reference_bindings([plan], [card])
    plan["reference_contribution"] = "metaphor_mechanism"
    with pytest.raises(ValueError):
        validate_reference_bindings([plan], [card])
    validate_reference_bindings([{"reference_card_id": None, "reference_contribution": "none"}], [card])


def test_carrier_cue_repair_preserves_masks_values_and_relationship_layout():
    actors = placeholder_actors()
    for condition in ("surface", "relation"):
        original, geometry, masks = render("attached_receipt", condition, FACTS, actors)
        repaired, other, repaired_masks = render("attached_receipt", condition, FACTS, actors, receipt_style="ticket")
        assert original.tobytes() != repaired.tobytes()
        assert geometry == other
        assert [mask.tobytes() for mask in masks] == [mask.tobytes() for mask in repaired_masks]
