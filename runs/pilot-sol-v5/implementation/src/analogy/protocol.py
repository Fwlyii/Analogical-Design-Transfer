from __future__ import annotations

from .models import Candidate


PROTOCOL_VERSION = 5


def numeric_contract(brief: dict, direction: str = "more_means_larger") -> dict:
    scale = brief["value_range"]
    levels = scale["levels"]
    step = (scale["max"] - scale["min"]) / levels
    states = [{"value": round(scale["min"] + index * step, 9),
               "visual_amount": index if direction == "more_means_larger" else levels - index}
              for index in range(levels + 1)]
    return {"intervals": levels, "frame_count": levels + 1, "maximum_visual_amount": levels,
            "unit": scale["unit"], "value_step": step, "states": states}


def value_expectations(candidate: Candidate, vocabulary: dict) -> list[dict]:
    expected = []
    for index, item in enumerate(candidate.mapping, start=1):
        if item.omitted:
            continue
        record = item.model_dump(exclude={"omitted"})
        record["scope"] = "value" if vocabulary[item.relation_type]["encodes_value"] else "narrative"
        if record["scope"] == "value":
            record["role"] = f"value-{index}"
            record["meaning"] = vocabulary[item.relation_type]["definition"]
            if item.relation_type == "layered_accumulation":
                record["meaning"] = "只评新增可数层和已有层保留；不评成长门槛、触发条件、单位周期或时间规律。"
        if item.relation_type in ("irreversible_depletion", "monotonic_decreasing"):
            record["source_relation_type"] = item.relation_type
            record["relation_type"] = "monotonic_increasing" if candidate.primary_encoding.direction == "more_means_larger" else "monotonic_decreasing"
            record["meaning"] = "只判断视觉量和指标数值的对应方向；时间消耗和不可逆性由独立过程检查评估。"
        expected.append(record)
    return expected
