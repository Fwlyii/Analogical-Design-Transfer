import math

import numpy as np
import pytest
from PIL import Image, ImageDraw

from chartmeta.contour import SIDES, extract_silhouette, render_contour_skeleton

LABELS = ["乍得", "尼日利亚", "阿富汗", "印度", "中国", "日本"]
VALUES = [1063.5, 1047.2, 620.4, 102.7, 23.0, 4.3]
YEARS = [str(year) for year in (1950, 1960, 1970, 1980, 1990, 2000, 2010, 2019)]
PLASTIC = [2, 8, 35, 70, 120, 213, 313, 460]


def figure():
    image = Image.new("RGB", (600, 900), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((200, 60, 380, 240), fill="black")
    draw.ellipse((140, 230, 470, 820), fill="black")
    return extract_silhouette(image)


def test_extract_silhouette_keeps_largest_shape_and_rejects_blank():
    mask = figure()
    assert mask.dtype == bool and mask.shape[0] > mask.shape[1]
    with pytest.raises(ValueError):
        extract_silhouette(Image.new("RGB", (100, 100), "white"))


@pytest.mark.parametrize("side", SIDES)
def test_contour_rays_are_proportional_and_start_outside_silhouette(side):
    mask = figure()
    labels, values = LABELS, VALUES
    image, geometry = render_contour_skeleton(mask, labels, values, side, "标题", "单位", "来源", "说明")
    assert image.size == (1024, 1536)
    longest = max(mark["length_px"] for mark in geometry["marks"])
    for mark, value in zip(geometry["marks"], values):
        assert abs(mark["length_px"] / longest - value / max(values)) < 0.01
        dx, dy = mark["end"][0] - mark["start"][0], mark["end"][1] - mark["start"][1]
        assert abs(math.hypot(dx, dy) - mark["length_px"]) < 1
    assert geometry["layout_problems"] == 0
    pixels = np.asarray(image)
    for mark in geometry["marks"]:
        x, y = (round(item) for item in mark["start"])
        outward = (math.cos(math.radians(mark["angle_deg"])), math.sin(math.radians(mark["angle_deg"])))
        probe = (round(x + outward[0] * 4), round(y + outward[1] * 4))
        assert tuple(pixels[probe[1], probe[0]]) != (215, 215, 215)


def test_overlay_draws_proportional_rays_on_illustration():
    from chartmeta.contour import extract_subject, overlay_contour_data
    image = Image.new("RGB", (1024, 1536), (226, 220, 210))
    draw = ImageDraw.Draw(image)
    draw.ellipse((180, 300, 330, 450), fill=(60, 50, 45))
    draw.ellipse((120, 430, 420, 1300), fill=(70, 60, 52))
    subject = extract_subject(image)
    assert subject[800, 270] and not subject[800, 800]
    result, geometry = overlay_contour_data(image, subject, LABELS, VALUES, "right", "标题", "单位", "来源", "说明")
    assert result.size == (1024, 1536) and geometry["layout_problems"] == 0
    longest = max(mark["length_px"] for mark in geometry["marks"])
    for mark, value in zip(geometry["marks"], VALUES):
        assert abs(mark["length_px"] / longest - value / max(VALUES)) < 0.01


def test_overlay_crossing_counter():
    from chartmeta.contour import _crossings
    marks = [{"start": [0, 0], "end": [10, 10]}, {"start": [0, 10], "end": [10, 0]}, {"start": [20, 0], "end": [30, 0]}]
    assert _crossings(marks) == 1


def test_overlay_tick_style_with_prior_and_scale_bar():
    from chartmeta.contour import extract_subject, overlay_contour_data
    image = Image.new("RGB", (1024, 1536), (40, 36, 34))
    draw = ImageDraw.Draw(image)
    for row in range(0, 1536, 8):
        draw.line([(0, row), (1024, row)], fill=(40 + row % 50, 36, 34))
    draw.ellipse((120, 430, 420, 1300), fill=(200, 170, 140))
    prior = np.zeros((1536, 1024), bool)
    prior[450:1280, 140:400] = True
    subject = extract_subject(image, prior=prior)
    assert subject[860, 270] and not subject[860, 800]
    result, geometry = overlay_contour_data(image, subject, LABELS, VALUES, "right", "标题", "单位", "来源", "说明",
                                            marker="tick", scale_value=500, halo=True)
    assert geometry["marker"] == "tick" and geometry["layout_problems"] == 0
