from __future__ import annotations

import math
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw
from pydantic import BaseModel, Field, model_validator

from .charts import font
from .compose import cutout

SIZE = (1280, 1280)
CONDITIONS = ("plain", "surface", "relation")
TEMPLATES = ("attached_receipt", "cast_shadow")


class RelationEvidence(BaseModel):
    subject: str
    predicate: str
    target: str
    visible_evidence: str


class MechanismCard(BaseModel):
    chart_type: Literal["bar", "line", "pie", "other"]
    supports_category_intensity: bool
    visible_relations: list[RelationEvidence]
    quantitative_rule: str
    semantic_mechanism: str
    metaphor_confidence: int = Field(ge=1, le=5)
    preserved_relations: list[str]
    replaceable_elements: list[str]
    forbidden_surface_copies: list[str]
    uncertainty: str


class VisibleCue(BaseModel):
    description: str
    realized_by: Literal["food_atlas", "paper_asset", "mark_geometry", "relation_layout"]


class RelationshipPlan(BaseModel):
    template: Literal["attached_receipt", "cast_shadow"]
    reference_card_id: str | None
    reference_contribution: Literal["layout_relation", "metaphor_mechanism", "none"]
    retrieval_reason: str
    metaphor_name: str
    source_domain_mechanism: str
    target_interpretation: str
    actor: str
    carrier: str
    action: str
    quantitative_binding: str
    required_visible_cues: list[VisibleCue] = Field(min_length=2, max_length=5)
    first_read_prediction: str
    misreading_risk: str
    art_direction: str


class PlanBatch(BaseModel):
    plans: list[RelationshipPlan] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def distinct_templates(self):
        if {plan.template for plan in self.plans} != set(TEMPLATES):
            raise ValueError("Provide exactly one plan for each supported relation template")
        return self


class DraftAudit(BaseModel):
    subject_visible: bool
    carrier_visible: bool
    relationship_visible: bool
    observed_relationship: str
    quantitative_start_and_end_clear: bool
    value_labels_unobscured: bool
    small_marks_visible: bool
    blocking_reasons: list[str] = Field(description="仅列本阶段可见的结构缺陷；未生成正式素材、未验证审美或含义，不算结构缺陷")
    deferred_asset_checks: list[str] = Field(description="正式素材阶段再检查的识别度、纸张外观或隐喻理解；不阻断结构检查")
    pass_structure: bool
    reasons: list[str]


class AtlasAudit(BaseModel):
    cell_descriptions: list[str] = Field(min_length=6, max_length=6)
    six_cells_complete: bool
    category_order_plausible: bool
    has_readable_text: bool
    notes: str


class PairwiseReview(BaseModel):
    aesthetics_order: list[str]
    readability_order: list[str]
    meaning_order: list[str]
    ties: list[list[str]]
    visual_evidence: str
    limitations: str


class FailureDiagnosis(BaseModel):
    recognized_carrier: str
    intended_carrier_recovered: bool
    relationship_recovered: bool
    primary_failure: Literal["carrier_identity", "layout_relation", "semantic_mapping", "data_reading", "none"]
    evidence_from_blind_read: str
    supported_repair: Literal["receipt_print_cues", "none"]
    preserve_requirements: list[str]


class DimensionRanking(BaseModel):
    order: list[str]
    ties: list[list[str]]
    evidence: str


class Interpretation(BaseModel):
    image_id: str
    visible_carrier: str
    inferred_meaning: str


class MeaningComparison(BaseModel):
    interpretations: list[Interpretation]
    aesthetics: DimensionRanking
    data_correspondence: DimensionRanking
    metaphor: DimensionRanking
    limitations: str


def validate_reference_bindings(plans: list[dict], cards: list[dict]) -> None:
    by_id = {card["card_id"]: card for card in cards}
    for plan in plans:
        identifier = plan["reference_card_id"]
        if identifier is None:
            if plan["reference_contribution"] != "none":
                raise ValueError("An invented mechanism must declare no reference contribution")
            continue
        if identifier not in by_id or plan["reference_contribution"] == "none":
            raise ValueError("Unknown or inconsistent reference binding")
        card = by_id[identifier]
        if card["chart_type"] == "pie" or not card["supports_category_intensity"]:
            raise ValueError("Part-to-whole references cannot encode per-food intensity")
        if plan["reference_contribution"] == "metaphor_mechanism" and card["metaphor_confidence"] < 3:
            raise ValueError("A low-confidence source cannot establish a metaphor mechanism")


def layout(template: str, facts: dict) -> dict:
    if template not in TEMPLATES or len(facts["values"]) != 6:
        raise ValueError("The pilot supports two templates and exactly six nonnegative categories")
    values = facts["values"]
    if any(not math.isfinite(value) or value <= 0 for value in values):
        raise ValueError("Positive finite values are required")
    marks = []
    for index, (label, value) in enumerate(zip(facts["labels"], values)):
        if template == "attached_receipt":
            center = 180 + index * 184
            pixels = max(1, round(570 * value / max(values)))
            box = [center - 50, 445, center + 50, 445 + pixels]
        else:
            center = 290 + index * 143
            pixels = max(1, round(790 * value / max(values)))
            box = [300, center + 8, 300 + pixels, center + 48]
        marks.append({"index": index, "label": label, "value": value, "box": box, "pixels": pixels})
    return {"template": template, "size": list(SIZE), "channel": "height" if template == "attached_receipt" else "width",
            "maximum_value": max(values), "maximum_pixels": 570 if template == "attached_receipt" else 790,
            "marks": marks}


def placeholder_actors() -> list[Image.Image]:
    actors = []
    for index in range(6):
        image = Image.new("RGBA", (180, 180))
        draw = ImageDraw.Draw(image)
        draw.ellipse((4, 4, 176, 176), fill="#ede9de", outline="#77786e", width=4)
        draw.rounded_rectangle((45, 58, 135, 122), radius=12, fill="#888b7e")
        draw.text((90, 90), str(index + 1), font=font(28), fill="white", anchor="mm")
        actors.append(image)
    return actors


def extract_actors(atlas: Image.Image, directory: Path) -> list[Image.Image]:
    directory.mkdir(parents=True, exist_ok=True)
    actors = []
    for index in range(6):
        column, row = index % 3, index // 3
        box = (round(column * atlas.width / 3), round(row * atlas.height / 2),
               round((column + 1) * atlas.width / 3), round((row + 1) * atlas.height / 2))
        actor, report = cutout(atlas.crop(box))
        actor.save(directory / f"food-{index}.png")
        actors.append(actor)
    return actors


def paste_actor(canvas: Image.Image, actor: Image.Image, center: tuple[int, int], diameter: int,
                right_anchor: tuple[int, int] | None = None) -> tuple[int, int, int, int]:
    image = actor.copy()
    image.thumbnail((diameter, diameter), Image.Resampling.LANCZOS)
    left, top = center[0] - image.width // 2, center[1] - image.height // 2
    if right_anchor is not None:
        alpha = np.asarray(image.getchannel("A"))
        rows, columns = np.nonzero(alpha >= 8)
        edge = columns.max()
        edge_rows = np.where(alpha[:, edge] >= 8)[0]
        left = right_anchor[0] - int(edge) - 1
        top = right_anchor[1] - int(round(edge_rows.mean()))
    canvas.alpha_composite(image, (left, top))
    return left, top, left + image.width, top + image.height


def mark_mask(geometry: dict, mark: dict, actor: Image.Image, condition: str) -> Image.Image:
    left, top, right, bottom = mark["box"]
    width, height = right - left, bottom - top
    if geometry["template"] == "attached_receipt" or condition == "plain":
        return Image.new("L", (width, height), 255)
    alpha = actor.convert("RGBA").getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None:
        raise ValueError("Empty actor silhouette")
    return alpha.crop(bounds).resize((width, height), Image.Resampling.LANCZOS)


def render(template: str, condition: str, facts: dict, actors: list[Image.Image], paper: Image.Image | None = None,
           draft: bool = False, receipt_style: str = "ruled") -> tuple[Image.Image, dict, list[Image.Image]]:
    if condition not in CONDITIONS or len(actors) != 6:
        raise ValueError("Unknown condition or missing food actors")
    geometry = layout(template, facts)
    canvas = Image.new("RGBA", SIZE, "#f4f2eb")
    draw = ImageDraw.Draw(canvas)
    draw.text((64, 55), "每千克食物的温室气体排放", font=font(41), fill="#24332d")
    draw.text((66, 119), "单位：kg CO2e / kg 食物", font=font(24), fill="#53635b")
    direction = "从同一零点向下，长度与排放量成正比" if template == "attached_receipt" else "从同一零点向右，长度与排放量成正比"
    draw.text((66, 160), direction, font=font(21), fill="#68776b")
    if draft:
        draw.text((1020, 55), "结构草图", font=font(23), fill="#68776b")
    if template == "attached_receipt":
        for start in range(80, 1200, 18):
            draw.line((start, 444, min(start + 9, 1200), 444), fill="#a5aea1", width=1)
        draw.text((60, 435), "0", font=font(19), fill="#53635b")
    masks = []
    for mark, actor in zip(geometry["marks"], actors):
        index = mark["index"]
        left, top, right, bottom = mark["box"]
        width, height = right - left, bottom - top
        mask = mark_mask(geometry, mark, actor, condition)
        complete_mask = Image.new("L", SIZE)
        complete_mask.paste(mask, (left, top))
        masks.append(complete_mask)
        if condition == "plain":
            surface = Image.new("RGBA", (width, height), "#53695e")
        elif template == "attached_receipt":
            surface = paper.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS) if paper is not None else Image.new("RGBA", (width, height), "#fffdf8")
            printer = ImageDraw.Draw(surface)
            printer.line((0, 0, 0, height - 1), fill="#d1cbbd", width=1)
            printer.line((width - 1, 0, width - 1, height - 1), fill="#d1cbbd", width=1)
            if receipt_style == "ruled":
                for line_y in range(12, max(13, height - 7), 18):
                    printer.line((10, line_y, width - 11, line_y), fill="#bdc0b5", width=2)
            elif receipt_style == "ticket":
                if height > 65:
                    printer.rectangle((26, 8, width - 27, 11), fill="#8e978b")
                    printer.rectangle((34, 16, width - 35, 18), fill="#bdc0b5")
                for row, line_y in enumerate(range(32 if height > 65 else 8, max(9, height - 38), 21)):
                    printer.rectangle((10, line_y, 30 + row % 3 * 7, line_y + 2), fill="#a0a99c")
                    printer.rectangle((width - 24, line_y, width - 11, line_y + 2), fill="#a0a99c")
                if height > 90:
                    printer.line((10, height - 30, width - 11, height - 30), fill="#a0a99c", width=1)
                    for column in range(12, width - 10, 4):
                        printer.rectangle((column, height - 20, column + 1 + column % 3 // 2, height - 8), fill="#7e8a7c")
            else:
                raise ValueError("Unsupported receipt cue style")
            printer.line((0, height - 1, width - 1, height - 1), fill="#a6aa9d", width=2)
        else:
            surface = Image.new("RGBA", (width, height), "#353f3b")
        canvas.paste(surface, (left, top), mask)
        draw = ImageDraw.Draw(canvas)
        value = f"{mark['value']:.2f}".rstrip("0").rstrip(".")
        if template == "attached_receipt":
            center = (left + right) // 2
            actor_layer = Image.new("RGBA", SIZE)
            actor_box = paste_actor(actor_layer, actor, (center, 303), 138)
            canvas.alpha_composite(actor_layer)
            draw = ImageDraw.Draw(canvas)
            if condition == "relation":
                draw.line((center, actor_box[3] - 1, center, 444), fill="#59665d", width=3)
                draw.rounded_rectangle((center - 10, 429, center + 10, 444), radius=4, fill="#747d74")
                draw.line((center - 6, 439, center + 6, 439), fill="#e6e9df", width=2)
            draw.text((center, 210), mark["label"], font=font(27), fill="#24332d", anchor="mt")
            draw.text((center, bottom + 12), value, font=font(27), fill="#24332d", anchor="mt")
        else:
            center_y = 290 + index * 143
            reference_mask = np.asarray(mark_mask(geometry, mark, actor, "surface"))
            edge_rows, edge_columns = np.nonzero(reference_mask >= 8)
            edge_column = int(edge_columns.min())
            touching_rows = np.where(reference_mask[:, edge_column] >= 8)[0]
            anchor = (left + edge_column - (0 if condition == "relation" else 28), top + int(round(touching_rows.mean())))
            actor_layer = Image.new("RGBA", SIZE)
            actor_box = paste_actor(actor_layer, actor, (240, center_y + 28), 120, right_anchor=anchor)
            canvas.alpha_composite(actor_layer)
            draw = ImageDraw.Draw(canvas)
            draw.text((90, center_y - 17), mark["label"], font=font(27), fill="#24332d", anchor="lm")
            draw.line((299, top - 4, 299, bottom + 4), fill="#a0aa9f", width=1)
            draw.text((right + 14, (top + bottom) // 2), value, font=font(27), fill="#24332d", anchor="lm")
        mark["actor_box"] = list(actor_box)
        mark["actor_occlusion_pixels"] = int(((np.asarray(actor_layer.getchannel("A")) >= 8) & (np.asarray(complete_mask) >= 8)).sum())
    draw = ImageDraw.Draw(canvas)
    draw.text((65, 1174), "数据：Our World in Data · Poore & Nemecek (2018)", font=font(20), fill="#667569")
    draw.text((65, 1210), "同口径比较六类食物；图形长度是指标映射，不是实物尺寸。", font=font(19), fill="#667569")
    return canvas.convert("RGB"), geometry, masks


def audit_masks(geometry: dict, masks: list[Image.Image]) -> dict:
    readings = []
    for mark, image in zip(geometry["marks"], masks):
        pixels = np.asarray(image)
        rows, columns = np.nonzero(pixels >= 8)
        measured = int(rows.max() - rows.min() + 1) if geometry["channel"] == "height" else int(columns.max() - columns.min() + 1)
        recovered = measured / geometry["maximum_pixels"] * geometry["maximum_value"]
        tolerance = geometry["maximum_value"] / geometry["maximum_pixels"]
        readings.append({"label": mark["label"], "expected": mark["value"], "measured_pixels": measured,
                         "recovered_from_mask": recovered, "within_one_pixel": abs(recovered - mark["value"]) <= tolerance,
                         "within_two_pixels": abs(recovered - mark["value"]) <= 2 * tolerance})
    return {"all_within_one_pixel": all(item["within_one_pixel"] for item in readings),
            "all_within_two_pixels": all(item["within_two_pixels"] for item in readings),
            "no_actor_occlusion": all(mark["actor_occlusion_pixels"] == 0 for mark in geometry["marks"]), "readings": readings,
            "scope": "Measured saved data-mask pixels; does not certify a viewer's perceptual reading or an occluded final mark"}
