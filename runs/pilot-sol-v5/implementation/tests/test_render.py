import numpy as np
import pytest

from analogy.core import Config
from analogy.models import LAYOUTS
from analogy.render import FALLBACKS, component_count, compose_scene, sanitize_svg, test_levels as check_levels


def fallback_parts(slots):
    palette = Config().section("render")["palette"]
    return {slot: FALLBACKS[slot].format(*palette[:2]) for slot in slots}


def test_svg_strips_scripts_external_resources_and_text():
    palette = Config().section("render")["palette"]
    cleaned = sanitize_svg('<svg><script>alert(1)</script><image href="https://example.org/a.png"/><text>not allowed</text><circle cx="50" cy="50" r="30" fill="red" onclick="alert(1)"/></svg>', palette)
    assert "script" not in cleaned and "href" not in cleaned and "onclick" not in cleaned and "text" not in cleaned
    assert palette[0] in cleaned


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
@pytest.mark.parametrize("agent", [False, True])
def test_every_layout_passes_with_default_parts(layout, agent):
    spec = LAYOUTS[layout]
    parts = fallback_parts(spec["required"] | spec["optional"] | ({"agent"} if agent else set()))
    for channel in spec["channels"]:
        result = check_levels(parts, layout, channel, 5, Config())
        assert result["passed"], result


def test_disconnected_unit_fails_exact_count():
    color = Config().section("render")["palette"][0]
    parts = {"unit": f'<circle cx="25" cy="50" r="12" fill="{color}"/><circle cx="75" cy="50" r="12" fill="{color}"/>'}
    result = check_levels(parts, "unit_grid", "count", 3, Config())
    assert not result["passed"]
    assert not next(check for check in result["checks"] if check["name"] == "count_exact")["passed"]


def test_layout_rejects_unsupported_channel():
    with pytest.raises(ValueError):
        compose_scene(fallback_parts({"core"}), "concentric_layers", "position", 2, 5, Config().section("render")["palette"])


def test_split_transfer_conserves_total_units():
    palette = Config().section("render")["palette"]
    for amount in range(6):
        svg = compose_scene(fallback_parts({"unit", "container"}), "split_transfer", "count", amount, 5, palette)
        assert svg.count("<circle") == 5


def test_depletion_frames_are_nested():
    result = check_levels(fallback_parts({"unit"}), "unit_grid", "count", 5, Config())
    assert all(check["max_violation"] == 0 for check in result["checks"] if check["name"] == "nested_states")


def test_length_template_preserves_the_unit_geometry():
    svg = compose_scene({"unit": '<polygon points="50,5 95,95 5,95"/>'}, "unit_grid", "length", 3, 5, Config().section("render")["palette"])
    assert svg.count("polygon") == 5
    assert 'clip-path="url(#length-mask)"' in svg


def test_components_use_eight_neighbor_connectivity():
    assert component_count(np.eye(3, dtype=bool), minimum=1) == 1
    assert component_count(np.zeros((3, 3), dtype=bool)) == 0
