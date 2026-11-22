from PIL import Image, ImageDraw

from chartmeta.screen import _digit_spans, check_numbers, mask_numbers, screen_verdict, shape_metrics

LABELS = ["乍得", "尼日利亚", "日本"]
VALUES = [1063.5, 1047.2, 4.3]


def test_check_numbers_flags_missing_and_extra():
    texts = [{"text": "乍得 1063.5"}, {"text": "尼日利亚1047.2"}, {"text": "2020年 约250倍"}]
    result = check_numbers(texts, VALUES, {"2020"})
    assert result["values_found"] == ["1047.2", "1063.5"]
    assert result["values_missing"] == ["4.3"]
    assert result["extra_numbers"] == ["250"]


def test_digit_spans_cover_number_suffix():
    (start, end), = _digit_spans("乍得1063.5")
    assert 0.3 < start < 0.5 and end == 1.0


def test_mask_numbers_paints_only_digits():
    image = Image.new("RGB", (400, 100), "white")
    ImageDraw.Draw(image).rectangle([200, 30, 300, 60], fill="black")
    masked, count = mask_numbers(image, [{"text": "乍得1063.5", "box": [100, 30, 300, 60]}])
    assert count == 1
    assert masked.getpixel((250, 45)) == (255, 255, 255)


def test_verdict_requires_all_checks():
    numbers = {"values_found": ["1", "2", "3"], "values_missing": [], "extra_numbers": []}
    good = shape_metrics([{"label": label, "visual_percent": value / 1063.5 * 100} for label, value in zip(LABELS, VALUES)], LABELS, VALUES)
    assert screen_verdict(numbers, {"a": good, "b": good}, 3)["pass"]
    bad = shape_metrics([{"label": "乍得", "visual_percent": 100}, {"label": "尼日利亚", "visual_percent": 60},
                         {"label": "日本", "visual_percent": 50}], LABELS, VALUES)
    verdict = screen_verdict(numbers, {"a": good, "b": bad}, 3)
    assert not verdict["pass"] and any("误差" in reason for reason in verdict["reasons"])


def test_strip_ratios_drops_multiplier_clauses():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("screen_pilot", Path(__file__).resolve().parents[1] / "scripts/screen-pilot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    text = "六道门槛排成一列，光从门外照入；底部写“最高与最低相差247倍”。整体暖灰。"
    assert module.strip_ratios(text) == "六道门槛排成一列，光从门外照入；整体暖灰。"


def test_check_numbers_strips_year_labels_before_reading_values():
    texts = [{"text": "19502"}, {"text": "1960 8"}, {"text": "1950-19601970"}]
    result = check_numbers(texts, [2, 8], set(), ["1950", "1960", "1970"])
    assert result["values_missing"] == [] and result["extra_numbers"] == []


def test_anchor_text_uses_chinese_numerals_only():
    from chartmeta.screen import anchor_text, chinese_number
    assert chinese_number(4) == "四" and chinese_number(12) == "十二" and chinese_number(25) == "二十五"
    text = anchor_text([str(year) for year in (1950, 1960, 1970, 1980, 1990, 2000, 2010, 2019)], [2, 8, 35, 70, 120, 213, 313, 460])
    digits = [token for token in __import__("re").findall(r"\d+", text) if token not in {"1950", "1960", "1970", "1980", "1990", "2000", "2010", "2019"}]
    assert not digits and "约四分之一" in text and "七成" in text


def test_acceleration_flags_uniform_drawing():
    from chartmeta.screen import acceleration
    labels = [str(index) for index in range(8)]
    values = [2, 8, 35, 70, 120, 213, 313, 460]
    uniform = [{"label": label, "visual_percent": value} for label, value in zip(labels, [2, 8, 22, 40, 55, 70, 87, 100])]
    faithful = [{"label": label, "visual_percent": value / 4.6} for label, value in zip(labels, values)]
    assert not acceleration(uniform, labels, values)["kept"]
    assert acceleration(faithful, labels, values)["kept"]


def test_trend_rule_and_shape_check_for_decline():
    from chartmeta.screen import acceleration, trend_rule
    labels = [str(year) for year in range(1950, 2030, 10)]
    child = [24.7, 20.2, 14.2, 11.9, 9.4, 7.7, 5.1, 3.9]
    assert "下降逐渐放缓" in trend_rule(labels, child)
    assert "越往后增长越快" in trend_rule(labels, [2, 5, 20, 97, 256, 575, 1054, 2143])
    faithful = [{"label": label, "visual_percent": value / 24.7 * 100} for label, value in zip(labels, child)]
    linear = [{"label": label, "visual_percent": 100 - index * 12} for index, label in enumerate(labels)]
    steep_late = [{"label": label, "visual_percent": value} for label, value in zip(labels, [100, 98, 95, 90, 70, 45, 25, 15])]
    assert acceleration(faithful, labels, child)["kept"]
    assert not acceleration(linear, labels, child)["kept"]
    assert not acceleration(steep_late, labels, child)["kept"]


def test_trend_share_tolerates_small_early_values():
    from chartmeta.screen import trend_share
    labels = [str(year) for year in range(2003, 2027, 3)]
    solar = [2, 5, 20, 97, 256, 575, 1054, 2143]
    close = [{"label": label, "visual_percent": value} for label, value in zip(labels, [1, 2, 3, 7, 15, 30, 55, 100])]
    flat = [{"label": label, "visual_percent": value} for label, value in zip(labels, [5, 15, 28, 40, 55, 70, 85, 100])]
    assert trend_share(close, labels, solar)["kept"]
    assert not trend_share(flat, labels, solar)["kept"]


def test_breaker_trips_only_on_moderation_or_auth():
    import importlib.util
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("formal_pilot_test", root / "scripts/formal-pilot.py")
    module = importlib.util.module_from_spec(spec)
    old_argv, sys.argv = sys.argv, ["x"]
    try:
        spec.loader.exec_module(module)
    finally:
        sys.argv = old_argv
    blocked = {"provider_error": {"code": "moderation_blocked", "message": "rejected by the safety system"}}
    assert module.should_trip("http_400", blocked)
    assert module.should_trip("http_401", {})
    assert not module.should_trip("http_400", {"provider_error": {"message": "invalid size"}})
    assert not module.should_trip("http_500", blocked)


def test_trend_rule_examples_match_all_four_shapes():
    from chartmeta.screen import trend_rule
    labels = [str(year) for year in range(8)]
    assert "越来越陡的坡道" in trend_rule(labels, [1, 2, 4, 8, 16, 32, 64, 128])
    assert "渐趋平台" in trend_rule(labels, [46, 48, 56, 60, 64, 66, 70, 72])
    assert "越来越平缓的下坡" in trend_rule(labels, [24.7, 20.2, 14.2, 11.9, 9.4, 7.7, 5.1, 3.9])
    rule = trend_rule(labels, [43, 39, 36, 28, 21, 13, 11, 10])
    assert "落差越来越大" in rule and "越来越平缓" not in rule


def test_check_numbers_accepts_trailing_zero_decimal():
    result = check_numbers([{"text": "日本 84.0"}, {"text": "印度 72.0"}], [84.0, 72.0], set())
    assert result["values_missing"] == [] and result["extra_numbers"] == []
