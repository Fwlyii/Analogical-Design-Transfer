import numpy as np
import pytest

from chartmeta.correct import (Correction, Element, correct, extent, fit_scale, from_up, headroom, measure,
                               relative_error, self_check, stretch_cutout, to_up)


def bar_image(heights, width=20, gap=20, size=(300, 200), base=280):
    image = np.full(size + (3,), 230, np.uint8)
    masks = []
    for index, height in enumerate(heights):
        x0 = 10 + index * (width + gap)
        mask = np.zeros(size, bool)
        mask[base - height + 1:base + 1, x0:x0 + width] = True
        image[mask] = (40 + 30 * index, 90, 160)
        image[base - height + 1:base - height + 4, x0:x0 + width] = (250, 20, 20)
        masks.append(mask)
    return image, masks


def keep(image, hole):
    out = image.copy()
    out[hole] = 230
    return out


def test_orientation_roundtrip():
    array = np.arange(12).reshape(3, 4)
    for direction in ("up", "down", "left", "right"):
        assert np.array_equal(from_up(to_up(array, direction), direction), array)


def test_measure_height_and_length():
    mask = np.zeros((50, 60), bool)
    mask[10:40, 5:15] = True
    assert measure(mask, "height", "up") == 30
    assert measure(mask, "length", "right") == 10
    assert measure(mask, "area") == 300


def test_extent_ignores_thin_tip():
    mask = np.zeros((60, 30), bool)
    mask[20:50, 5:25] = True
    mask[10:20, 14:15] = True
    assert extent(mask) == (20, 49)


def test_fit_scale_weighted_median_and_cap():
    assert fit_scale([100, 50, 30], [100, 50, 10]) == pytest.approx(1.0)
    assert fit_scale([100, 50, 30], [100, 50, 10], cap=0.8) == pytest.approx(0.8)


def test_stretch_keeps_caps():
    rgb = np.zeros((40, 4, 3), np.float32)
    rgb[:6] = 255
    alpha = np.ones((40, 4), np.float32)
    new_rgb, new_alpha = stretch_cutout(rgb, alpha, 80)
    assert new_rgb.shape[0] == 80 and new_alpha.shape[0] == 80
    assert (new_rgb[:6] == 255).all() and (new_rgb[6:] == 0).all()


def test_correct_fixes_wrong_bar_and_keeps_others():
    image, masks = bar_image([200, 100, 120])
    elements = [Element(label, value, mask) for label, value, mask in zip("abc", [100, 50, 20], masks)]
    result = correct(image, elements, "height", "up", keep)
    assert result.status == "edited"
    assert [element.edited for element in elements] == [False, False, True]
    assert measure(elements[2].new_mask, "height", "up") == pytest.approx(40, abs=1)
    untouched = ~result.changed
    assert np.array_equal(result.image[untouched], image[untouched])
    tip = np.nonzero(elements[2].new_mask.any(axis=1))[0].min()
    assert tuple(result.image[tip + 1, 100]) == (250, 20, 20)


def test_correct_grows_short_bar_within_headroom():
    image, masks = bar_image([200, 30])
    elements = [Element("a", 100, masks[0]), Element("b", 50, masks[1])]
    result = correct(image, elements, "height", "up", keep)
    assert measure(elements[1].new_mask, "height", "up") == pytest.approx(100, abs=1)
    remeasured = [measure(e.new_mask if e.edited else e.mask, "height", "up") for e in elements]
    assert self_check(result, remeasured)["pass"]


def test_headroom_stops_at_text_above():
    mask = np.zeros((300, 100), bool)
    mask[200:281, 10:30] = True
    assert headroom(mask, [[0, 50, 90, 80]], "up") == 281 - 90
    assert headroom(mask, [[50, 50, 90, 80]], "up") == 281


def test_unsupported_encoding_abandons():
    image, masks = bar_image([100])
    result = correct(image, [Element("a", 1, masks[0])], "count", "up", keep)
    assert result.status == "abandoned" and result.reasons == ["unsupported_encoding:count"]


def test_self_check_and_relative_error():
    result = Correction(np.zeros((1, 1, 3), np.uint8), [Element("a", 1, None, target=100), Element("b", 1, None, target=50)],
                        1.0, "edited", np.zeros((1, 1), bool), [])
    assert self_check(result, [100, 52])["pass"]
    assert not self_check(result, [100, 60])["pass"]
    assert relative_error([100, 60], [100, 50]) == 5.0
