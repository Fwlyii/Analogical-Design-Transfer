"""Acceptance rules for preservation-first image repairs."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any


@dataclass(frozen=True)
class RepairDecision:
    accepted: bool
    mode: str
    reasons: tuple[str, ...]


def decide_repair(record: dict[str, Any], *, visual_pass: bool | None = None,
                  geometry_pass: bool | None = None, text_pass: bool | None = None) -> RepairDecision:
    """Combine trusted audit results; this function does not inspect images."""
    reasons: list[str] = []
    status = record.get("status")
    if status != "edited":
        reasons.append("original_repair_not_eligible")
    if record.get("self_check", {}).get("pass") is not True:
        reasons.append("original_self_check_not_passed")
    if record.get("outside_identical") is not True:
        reasons.append("protected_pixels_changed")
    changed_share = record.get("changed_share")
    if (type(changed_share) not in {int, float} or not math.isfinite(changed_share)
            or not 0 <= changed_share <= 0.25):
        reasons.append("invalid_or_excessive_changed_area")
    for name, passed in [("geometry", geometry_pass), ("text", text_pass), ("visual", visual_pass)]:
        if passed is None:
            reasons.append(name + "_review_pending")
        elif passed is not True:
            reasons.append(name + "_review_failed")
    if reasons:
        mode = "candidate_pending_review" if all(reason.endswith("_pending") for reason in reasons) else "fallback_original"
        return RepairDecision(False, mode, tuple(reasons))
    return RepairDecision(True, "accepted_repair", ())

