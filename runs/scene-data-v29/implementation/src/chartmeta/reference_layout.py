from __future__ import annotations

import base64
from html import escape
import io
from pathlib import Path
from typing import Literal

import cairosvg
import cv2
import numpy as np
from PIL import Image, ImageColor, ImageFont
from pydantic import BaseModel, Field, field_validator, model_validator


class LayoutPlan(BaseModel):
    title: str
    subtitle: str
    design_features: list[str]
    design_changes: list[str]
    variant: Literal["coin_stack", "glass_column"]
    background: str
    title_color: str
    text_color: str
    body_color: str
    outline_color: str
    highlight_color: str
    title_box: list[float] = Field(min_length=4, max_length=4)
    illustration_box: list[float] = Field(min_length=4, max_length=4)
    chart_box: list[float] = Field(min_length=4, max_length=4)
    illustration_prompt: str

    @field_validator("background", "title_color", "text_color", "body_color", "outline_color", "highlight_color")
    @classmethod
    def color(cls, value):
        if len(value) != 7 or not value.startswith("#"):
            raise ValueError("hex_rgb_required")
        ImageColor.getrgb(value)
        return value

    @field_validator("title_box", "illustration_box", "chart_box")
    @classmethod
    def box(cls, value):
        if not all(np.isfinite(value)) or min(value) < 0 or min(value[2:]) <= 0:
            raise ValueError("invalid_box")
        if value[0] + value[2] > 1 or value[1] + value[3] > 1:
            raise ValueError("box_outside_canvas")
        return value

    @model_validator(mode="after")
    def regions(self):
        boxes = [self.title_box, self.illustration_box, self.chart_box]
        for index, first in enumerate(boxes):
            for second in boxes[index + 1:]:
                overlap = min(first[0] + first[2], second[0] + second[2]) > max(first[0], second[0]) and min(first[1] + first[3], second[1] + second[3]) > max(first[1], second[1])
                if overlap:
                    raise ValueError("overlapping_layout_regions")
        if self.chart_box[1] + self.chart_box[3] > 0.85:
            raise ValueError("reserve_space_for_category_labels_and_source")
        if self.chart_box[1] < 0.28 or self.chart_box[3] < 0.35:
            raise ValueError("chart_requires_header_clearance_and_legible_height")
        return self


def bounded_preview(source: Path, destination: Path) -> Path:
    if source.resolve() == destination.resolve():
        raise ValueError("preserve_original")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as original:
        image = original.convert("RGB")
        image.thumbnail((900, 900), Image.Resampling.LANCZOS)
    while True:
        for quality in [85, 75, 65, 45]:
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=quality, optimize=True)
            if buffer.tell() <= 200 * 1024:
                destination.write_bytes(buffer.getvalue())
                return destination
        image = image.resize((max(1, image.width * 3 // 4), max(1, image.height * 3 // 4)), Image.Resampling.LANCZOS)


def transparent_asset(source: Path, destination: Path) -> dict:
    with Image.open(source) as original:
        pixels = np.asarray(original.convert("RGBA")).copy()
    white = np.min(pixels[:, :, :3], axis=2) >= 245
    pixels[white, 3] = 0
    asset = Image.fromarray(pixels)
    bounds = asset.getbbox()
    if bounds is None:
        raise ValueError("empty_asset")
    asset.crop(bounds).save(destination)
    return {"method": "white_key_like_upstream_not_semantic_segmentation", "crop": list(bounds), "warning": "white_subject_parts_can_become_transparent"}


def text_block(text: str, box: list[float], color: str, bold: bool, size_limit: int) -> str:
    left, top, width, height = [value * 1024 for value in box]
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    for size in range(size_limit, 11, -1):
        font = ImageFont.truetype(font_path, size)
        lines = [""]
        for word in text.split():
            candidate = (lines[-1] + " " + word).strip()
            if font.getlength(candidate) > width and lines[-1]:
                lines.append(word)
            else:
                lines[-1] = candidate
        if len(lines) * size * 1.23 <= height and all(font.getlength(line) <= width for line in lines):
            break
    else:
        raise ValueError("text_does_not_fit")
    weight = "bold" if bold else "normal"
    return "".join(f'<text x="{left + width / 2}" y="{top + size + index * size * 1.23}" text-anchor="middle" font-family="DejaVu Sans" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(line)}</text>' for index, line in enumerate(lines))


def render(plan: LayoutPlan, brief: dict, asset: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    values = brief["values"]
    if len(values) != len(brief["labels"]) or not values or min(values) <= 0:
        raise ValueError("this_pilot_requires_positive_values_and_complete_labels")
    left, top, width, height = [value * 1024 for value in plan.chart_box]
    baseline = top + height
    slot = width / len(values)
    diameter = min(slot * 0.62, 128)
    radius_y = diameter * 0.15
    maximum_height = height - 55
    if min(values) / max(values) * maximum_height <= diameter * 0.6:
        raise ValueError("unrepresentable_cylinder_at_this_resolution")
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1024" height="1024" viewBox="0 0 1024 1024">',
             f'<rect width="1024" height="1024" fill="{plan.background}"/>',
             f'<defs><linearGradient id="body"><stop offset="0" stop-color="{plan.outline_color}"/><stop offset="0.22" stop-color="{plan.highlight_color}"/><stop offset="0.5" stop-color="{plan.body_color}"/><stop offset="0.84" stop-color="{plan.body_color}"/><stop offset="1" stop-color="{plan.outline_color}"/></linearGradient></defs>']
    title = plan.title_box
    parts.append(text_block(plan.title, [title[0], title[1], title[2], title[3] * 0.70], plan.title_color, True, 58))
    parts.append(text_block(plan.subtitle, [title[0], title[1] + title[3] * 0.73, title[2], title[3] * 0.27], plan.text_color, False, 26))
    encoded = base64.b64encode(asset.read_bytes()).decode()
    image_left, image_top, image_width, image_height = [value * 1024 for value in plan.illustration_box]
    parts.append(f'<image x="{image_left}" y="{image_top}" width="{image_width}" height="{image_height}" preserveAspectRatio="xMidYMid meet" xlink:href="data:image/png;base64,{encoded}"/>')
    for index, (label, value) in enumerate(zip(brief["labels"], values)):
        center = left + (index + 0.5) * slot
        bar_height = value / max(values) * maximum_height
        bar_top = baseline - bar_height
        body_top = bar_top + radius_y
        body_bottom = baseline - radius_y
        bar_left = center - diameter / 2
        parts += [f'<ellipse cx="{center + 4}" cy="{baseline + 12}" rx="{diameter * 0.49}" ry="5" fill="{plan.outline_color}" opacity="0.12"/>',
                  f'<rect x="{bar_left}" y="{body_top}" width="{diameter}" height="{body_bottom - body_top}" fill="url(#body)"/>',
                  f'<ellipse cx="{center}" cy="{body_bottom}" rx="{diameter / 2}" ry="{radius_y}" fill="url(#body)" stroke="{plan.outline_color}" stroke-width="2"/>']
        if plan.variant == "coin_stack":
            for ridge in np.arange(body_bottom - 16, body_top, -16):
                parts.append(f'<path d="M {bar_left} {ridge} A {diameter / 2} {radius_y} 0 0 0 {bar_left + diameter} {ridge}" fill="none" stroke="{plan.outline_color}" stroke-width="1.4" opacity="0.7"/>')
            for fraction in [0.15, 0.30, 0.50, 0.70, 0.85]:
                ridge_x = bar_left + diameter * fraction
                parts.append(f'<path d="M {ridge_x} {body_top} V {body_bottom}" stroke="{plan.outline_color}" opacity="0.45"/>')
        else:
            parts.append(f'<rect x="{bar_left + diameter * 0.09}" y="{body_top}" width="{diameter * 0.08}" height="{body_bottom - body_top}" fill="#ffffff" opacity="0.35"/>')
        parts += [f'<path d="M {bar_left} {body_top} V {body_bottom} M {bar_left + diameter} {body_top} V {body_bottom}" fill="none" stroke="{plan.outline_color}" stroke-width="2"/>',
                  f'<ellipse cx="{center}" cy="{body_top}" rx="{diameter / 2}" ry="{radius_y}" fill="{plan.highlight_color}" stroke="{plan.outline_color}" stroke-width="2"/>']
        formatted = f"{value:g}%" if brief["unit"] == "%" else f"{value:,.0f}"
        parts.append(text_block(formatted, [(center - slot / 2) / 1024, (bar_top - 42) / 1024, slot / 1024, 35 / 1024], plan.text_color, True, 27))
        parts.append(text_block(label, [(center - slot / 2) / 1024, (baseline + 24) / 1024, slot / 1024, 68 / 1024], plan.text_color, True, 25))
    parts.append(text_block("SYNTHETIC DATA - NOT ACTUAL STATISTICS | Height encodes value", [0.05, 0.954, 0.90, 0.04], plan.text_color, False, 16))
    parts.append("</svg>")
    svg = "".join(parts)
    (output / "render.svg").write_text(svg, encoding="utf-8")
    cairosvg.svg2png(bytestring=svg.encode(), write_to=str(output / "render.png"))
    bounded_preview(output / "render.png", output / "preview.jpg")


def measure_columns(image_path: Path, values: list[float]) -> dict:
    with Image.open(image_path) as opened:
        pixels = np.asarray(opened.convert("RGB"))
    height, width = pixels.shape[:2]
    corners = np.concatenate([pixels[:15, :15].reshape(-1, 3), pixels[:15, -15:].reshape(-1, 3), pixels[-15:, :15].reshape(-1, 3), pixels[-15:, -15:].reshape(-1, 3)])
    background = np.median(corners, axis=0)
    foreground = (np.max(abs(pixels.astype(float) - background), axis=2) > 24).astype(np.uint8)
    component_count, labels, stats, centroids = cv2.connectedComponentsWithStats(foreground)
    candidates = []
    for stat in stats[1:]:
        left, top, region_width, region_height, area = [int(value) for value in stat]
        if region_width >= width * 0.035 and region_height >= height * 0.08 and region_height > region_width * 1.05 and area / (region_width * region_height) > 0.45:
            candidates.append([left, top, region_width, region_height])
    groups = [[box for box in candidates if abs(box[1] + box[3] - anchor[1] - anchor[3]) <= height * 0.012] for anchor in candidates]
    valid = [group for group in groups if len(group) == len(values)]
    if not valid:
        return {"pass": None, "reason": "could_not_identify_all_common_baseline_columns", "candidates": candidates, "evidence": "final_png_components_no_renderer_coordinates"}
    boxes = sorted(max(valid, key=lambda group: sum(box[2] * box[3] for box in group)))
    measures = [box[3] for box in boxes]
    errors = [abs(measure / max(measures) - value / max(values)) * 100 for measure, value in zip(measures, values)]
    return {"pass": max(errors) <= 2, "max_error_pp": max(errors), "mae_pp": sum(errors) / len(errors), "boxes": boxes, "measured_heights": measures, "evidence": "final_png_components_no_renderer_coordinates", "limitation": "requires_visual_confirmation_of_column_identity_and_label_binding"}
