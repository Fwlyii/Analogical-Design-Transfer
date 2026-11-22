import pytest

from chartmeta.figurative import LAYOUTS, render_skeleton, score_reading, spearman, win_rates

LABELS = ["乍得", "尼日利亚", "阿富汗", "印度", "中国", "日本"]
VALUES = [1063.5, 1047.2, 620.4, 102.7, 23.0, 4.3]


@pytest.mark.parametrize("layout", LAYOUTS)
def test_skeleton_lengths_are_proportional(layout):
    image, geometry = render_skeleton(layout, LABELS, VALUES, "标题", "单位", "来源")
    assert image.size == (1024, 1536)
    lengths = [mark["length_px"] for mark in geometry["marks"]]
    longest = max(lengths)
    for length, value in zip(lengths, VALUES):
        assert abs(length / longest - value / max(VALUES)) < 0.01


def test_skeleton_rejects_bad_input():
    with pytest.raises(ValueError):
        render_skeleton("spiral", LABELS, VALUES, "t", "u", "s")
    with pytest.raises(ValueError):
        render_skeleton("vertical", LABELS, [-1] * 6, "t", "u", "s")


def test_score_reading_matches_labels_and_ranks():
    items = [{"label": "乍得", "printed_value": 1063.5, "visual_percent": 100},
             {"label": "尼日利亚 ", "printed_value": 1047, "visual_percent": 95},
             {"label": "阿富汗", "printed_value": 900, "visual_percent": 60},
             {"label": "印度", "printed_value": None, "visual_percent": 10},
             {"label": "中国", "printed_value": 23.0, "visual_percent": 3}]
    result = score_reading(items, LABELS, VALUES)
    assert result["labels_found"] == 5 and result["printed_correct"] == 3
    assert result["visual_rank_correlation"] == 1.0


def test_spearman_and_win_rates():
    assert spearman([1, 2, 3], [3, 2, 1]) == -1.0
    pairs = [{"first": "a", "second": "b", "overall": "1"}, {"first": "a", "second": "c", "overall": "tie"}]
    assert win_rates(pairs, {"a": "lib", "b": "free", "c": "direct"}, "overall") == {"direct": 0.5, "free": 0.0, "lib": 0.75}

