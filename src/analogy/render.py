from __future__ import annotations

import io
import math
import xml.etree.ElementTree as ET
from collections import deque
from functools import lru_cache
from pathlib import Path

import cairosvg
import numpy as np
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from PIL import Image, ImageDraw

from .core import Config, InvalidOutput, ModelClient, read_json, write_json
from .models import LAYOUTS, Candidate, SceneGlyphs
from .protocol import PROTOCOL_VERSION, numeric_contract


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)

ELEMENTS = {"svg", "g", "path", "circle", "ellipse", "rect", "polygon", "polyline", "line"}
ATTRIBUTES = {"d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "points", "x1", "y1", "x2", "y2", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "transform", "opacity", "viewBox"}


def sanitize_svg(source: str, palette: list[str]) -> str:
    if len(source.encode()) > 16000:
        raise ValueError("Glyph too large")
    root = fromstring(source)
    if root.tag.split("}")[-1] != "svg":
        raise ValueError("Expected SVG root")

    def clean(element):
        element.tag = element.tag.split("}")[-1]
        element.text, element.tail = None, None
        for key, value in list(element.attrib.items()):
            if key not in ATTRIBUTES or "url(" in value.lower():
                del element.attrib[key]
            elif key in ("fill", "stroke") and value not in palette + ["none"]:
                element.set(key, palette[0])
        for child in list(element):
            if child.tag.split("}")[-1] not in ELEMENTS:
                element.remove(child)
            else:
                clean(child)
    clean(root)
    root.set("viewBox", "0 0 100 100")
    root.set("xmlns", "http://www.w3.org/2000/svg")
    if not list(root):
        raise ValueError("Empty glyph")
    return ET.tostring(root, encoding="unicode")


def glyph_inner(svg: str) -> str:
    root = fromstring(svg)
    return "".join(ET.tostring(child, encoding="unicode") for child in root)


def place(inner: str, x: float, y: float, size: float, opacity: float | None = None) -> str:
    extra = f' opacity="{opacity}"' if opacity is not None else ""
    return f'<g transform="translate({x:.2f} {y:.2f}) scale({size / 100:.4f})"{extra}>{inner}</g>'


def place_box(inner: str, x: float, y: float, width: float, height: float) -> str:
    return f'<g transform="translate({x:.2f} {y:.2f}) scale({width / 100:.4f} {height / 100:.4f})">{inner}</g>'


@lru_cache(maxsize=256)
def visible_bounds(inner: str) -> tuple[float, float, float, float]:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{inner}</svg>'
    image = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=100, output_height=100))).convert("RGBA")
    bounds = image.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError("Invisible glyph")
    left, top, right, bottom = bounds
    return left, top, right - left, bottom - top


def fit_box(inner: str, x: float, y: float, width: float, height: float) -> str:
    left, top, visible_width, visible_height = visible_bounds(inner)
    scale = min(width / visible_width, height / visible_height)
    offset_x = x + (width - visible_width * scale) / 2
    offset_y = y + (height - visible_height * scale) / 2
    return f'<g transform="translate({offset_x:.3f} {offset_y:.3f}) scale({scale:.5f}) translate({-left:.3f} {-top:.3f})">{inner}</g>'


def grid(inner: str, amount: int, capacity: int, x: float, y: float, width: float, height: float | None = None, columns: int | None = None) -> str:
    height = width if height is None else height
    columns = columns or min(capacity, 3)
    rows = math.ceil(capacity / columns)
    cell = min(width / columns, height / rows)
    origin_x = x + (width - columns * cell) / 2
    origin_y = y + (height - rows * cell) / 2
    return "".join(place(inner, origin_x + (index % columns) * cell + cell * 0.1, origin_y + (index // columns) * cell + cell * 0.1, cell * 0.8)
                   for index in range(amount))


def compose_scene(parts: dict[str, str], layout: str, channel: str, amount: int, levels: int, palette: list[str], value_only: bool = False) -> str:
    if not 0 <= amount <= levels or levels < 2:
        raise ValueError("Invalid level")
    if channel not in LAYOUTS[layout]["channels"]:
        raise ValueError(f"Layout {layout} cannot encode {channel}")
    x, y, size = (4, 20, 78) if "agent" in parts else (7, 7, 86)
    body = ""
    if layout == "unit_grid" and channel == "count":
        body = grid(parts["unit"], amount, levels, x, y, size)
    elif layout == "unit_grid":
        unit = size / levels
        pattern = "".join(place(parts["unit"], x + index * unit, y + size / 2 - unit / 2, unit) for index in range(levels))
        body = (f'<defs><clipPath id="length-mask"><rect x="{x}" y="{y}" width="{size * amount / levels:.2f}" height="{size}"/></clipPath></defs>'
                f'<g clip-path="url(#length-mask)">{pattern}</g>')
        if not value_only:
            body = f'<rect x="{x}" y="{y + size / 2 - unit / 2}" width="{size}" height="{unit}" rx="3" fill="none" stroke="{palette[1]}"/>' + body
    elif layout == "container_units":
        inset = size * 0.20
        if not value_only:
            body += place(parts["container"], x, y, size)
        body += grid(parts["unit"], amount, levels, x + inset, y + inset, size - 2 * inset)
    elif layout == "split_transfer":
        left, top, width, height = (4, 28, 92, 68) if "agent" in parts else (x, y, size, size)
        half = width / 2
        inset = half * 0.12
        columns = 2
        if not value_only:
            body += place_box(parts["container"], left, top, half, height) + place_box(parts["container"], left + half, top, half, height)
            body += grid(parts["unit"], levels - amount, levels, left + half + inset, top + inset, half - 2 * inset, height - 2 * inset, columns)
        body += grid(parts["unit"], amount, levels, left + inset, top + inset, half - 2 * inset, height - 2 * inset, columns)
    elif layout == "container_fill":
        inset = size * 0.18
        height = (size - 2 * inset) * amount / levels
        body += f'<rect x="{x + inset:.2f}" y="{y + size - inset - height:.2f}" width="{size - 2 * inset:.2f}" height="{height:.2f}" fill="{palette[0]}"/>'
        if not value_only:
            body += place(parts["container"], x, y, size)
    elif layout == "concentric_layers":
        center_x, center_y = x + size / 2, y + size / 2
        core = size * 0.08
        step = (size * 0.40 - core) / levels
        body += "".join(f'<circle cx="{center_x:.2f}" cy="{center_y:.2f}" r="{core + step * (index + 0.5):.2f}" fill="none" stroke="{palette[0]}" stroke-width="{step * 0.4:.2f}"/>'
                        for index in range(amount))
        if not value_only:
            body += place(parts["core"], center_x - core / 0.8, center_y - core / 0.8, 2 * core / 0.8)
            if "shell" in parts:
                body += place(parts["shell"], x, y, size)
    elif layout == "stacked_layers":
        base = size * 0.16 if "core" in parts else 0
        layer = (size - base) / levels
        if base and not value_only:
            body += fit_box(parts["core"], x + size * 0.08, y + size - base, size * 0.84, base)
        for index in range(amount):
            top = y + size - base - (index + 1) * layer + layer * 0.1
            body += fit_box(parts["layer"], x + size * 0.1, top, size * 0.8, layer * 0.72)
    elif layout == "track_marker":
        marker = size * 0.3
        line = y + size * 0.62
        if not value_only:
            body += f'<line x1="{x + size * 0.05:.2f}" x2="{x + size * 0.95:.2f}" y1="{line:.2f}" y2="{line:.2f}" stroke="{palette[1]}" stroke-width="2"/>'
        body += place(parts["marker"], x + (size - marker) * amount / levels, line - marker, marker)
    else:
        raise ValueError(f"Unsupported layout: {layout}")
    if "agent" in parts and not value_only:
        body += place(parts["agent"], 74, 2, 24)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="{palette[2]}"/>{body}</svg>'


def pixels(svg: str, size: int) -> np.ndarray:
    data = cairosvg.svg2png(bytestring=svg.encode(), output_width=size, output_height=size)
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


def component_count(mask: np.ndarray, minimum: int = 3) -> int:
    remaining = set(zip(*np.nonzero(mask)))
    components = 0
    while remaining:
        queue = deque([remaining.pop()])
        area = 0
        while queue:
            row, column = queue.popleft()
            area += 1
            for row_step in (-1, 0, 1):
                for column_step in (-1, 0, 1):
                    neighbor = row + row_step, column + column_step
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        queue.append(neighbor)
        components += area >= minimum
    return components


def framed_preview(frames: list[Image.Image], size: int, background: str) -> Image.Image:
    cell = size + 12
    preview = Image.new("RGB", (len(frames) * cell, cell), background)
    draw = ImageDraw.Draw(preview)
    for index, frame in enumerate(frames):
        if frame.size != (size, size):
            raise ValueError("Preview must use native-sized frames")
        draw.rectangle((index * cell + 2, 2, (index + 1) * cell - 3, cell - 3), outline="#888888", width=1)
        preview.paste(frame.convert("RGB"), (index * cell + 6, 6))
    return preview


def check_frames(draw_scene, channel: str, levels: int, config: Config, temporal_direction: str | None = None,
                 component_count_required: bool = True) -> dict:
    settings = config.section("render")
    palette = settings["palette"]
    background = np.array([int(palette[2][offset:offset + 2], 16) for offset in (1, 3, 5)])
    checks = []
    temporal_checks = []
    for size in settings["sizes"]:
        values, components, masks, scenes = [], [], [], []
        for amount in range(levels + 1):
            array = pixels(draw_scene(amount, True), size)
            mask = np.max(np.abs(array.astype(float) - background), axis=2) > 40
            masks.append(mask)
            values.append(float(np.nonzero(mask)[1].mean() / size) if channel == "position" and mask.any() else float(mask.mean()))
            components.append(component_count(mask))
            scene = pixels(draw_scene(amount, False), size)
            scenes.append(np.max(np.abs(scene.astype(float) - background), axis=2) > 40)
        delta = np.diff(values)
        differences = [float(np.mean(first != second)) for first, second in zip(masks, masks[1:])]
        scene_differences = [float(np.mean(first != second)) for first, second in zip(scenes, scenes[1:])]
        nested = [float((first & ~second).sum() / max(first.sum(), 1)) for first, second in zip(masks, masks[1:])]
        checks.append({"size": size, "name": "monotonic", "passed": bool(np.all(delta > 0)), "values": values})
        checks.append({"size": size, "name": "distinguishable", "passed": min(differences) >= settings["min_adjacent_diff"], "differences": differences})
        checks.append({"size": size, "name": "scene_distinguishable", "passed": min(scene_differences) >= settings["min_adjacent_diff"], "differences": scene_differences})
        checks.append({"size": size, "name": "nested_states", "passed": None, "max_violation": max(nested)})
        if channel == "count":
            exact = components == list(range(levels + 1))
            required = component_count_required and size >= settings.get("count_exact_min_size", 0)
            checks.append({"size": size, "name": "count_exact" if required else "count_exact_diagnostic", "passed": exact if required else None, "exact": exact, "components": components})
        if temporal_direction is not None:
            ordered_masks = list(reversed(masks)) if temporal_direction == "decreasing" else masks
            violations = [float((second & ~first).sum() / max(second.sum(), 1)) if temporal_direction == "decreasing"
                          else float((first & ~second).sum() / max(first.sum(), 1))
                          for first, second in zip(ordered_masks, ordered_masks[1:])]
            areas = [int(mask.sum()) for mask in ordered_masks]
            differences_in_time = np.diff(areas)
            correct_direction = bool(np.all(differences_in_time < 0 if temporal_direction == "decreasing" else differences_in_time > 0))
            temporal_checks.append({"size": size, "name": "temporal_units_leave" if temporal_direction == "decreasing" else "temporal_layers_added",
                                    "passed": correct_direction and max(violations) <= 0.02,
                                    "areas_in_time_order": areas, "max_new_or_lost_fraction": max(violations)})
    return {"passed": all(check["passed"] for check in checks if check["passed"] is not None), "checks": checks,
            "temporal_checks": temporal_checks,
            "limitation": "Pixel tests cover the value-bearing layer and frame differences, not recognition of the metaphor."}


def test_levels(parts: dict[str, str], layout: str, channel: str, levels: int, config: Config, temporal_direction: str | None = None) -> dict:
    palette = config.section("render")["palette"]
    result = check_frames(lambda amount, value_only: compose_scene(parts, layout, channel, amount, levels, palette, value_only),
                          channel, levels, config, temporal_direction)
    if layout == "container_units":
        container = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="{palette[2]}"/>{parts["container"]}</svg>'
        background = np.array([int(palette[2][offset:offset + 2], 16) for offset in (1, 3, 5)])
        interior = pixels(container, 100)[20:80, 20:80]
        ink = float((np.max(np.abs(interior.astype(float) - background), axis=2) > 40).mean())
        result["checks"].insert(0, {"name": "container_interior_clear", "passed": ink == 0, "ink_fraction": ink})
        result["passed"] = result["passed"] and ink == 0
    return result


FALLBACKS = {
    "shell": '<circle cx="50" cy="50" r="47" fill="none" stroke="{1}" stroke-width="3"/>',
    "unit": '<circle cx="50" cy="50" r="35" fill="{0}"/>',
    "core": '<circle cx="50" cy="50" r="35" fill="{0}"/>',
    "marker": '<circle cx="50" cy="50" r="35" fill="{0}"/>',
    "layer": '<rect x="10" y="30" width="80" height="40" fill="{0}"/>',
    "container": '<rect x="6" y="6" width="88" height="88" rx="12" fill="none" stroke="{1}" stroke-width="5"/>',
    "agent": '<polygon points="20,80 50,15 80,80" fill="{1}"/>',
}


def outline(svg: str, palette: list[str]) -> str:
    root = fromstring(svg)
    for element in root.iter():
        if element.tag in ("svg", "g"):
            continue
        if element.get("fill", "") != "none":
            element.set("fill", "none")
            if element.get("stroke", "none") == "none":
                element.set("stroke", palette[1])
            if not element.get("stroke-width"):
                element.set("stroke-width", "5")
    return ET.tostring(root, encoding="unicode")


def scene_parts(client: ModelClient, candidate: Candidate, output: Path) -> tuple[dict[str, str], list[str]]:
    folder = output / "parts"
    manifest = folder / "manifest.json"
    palette = client.config.section("render")["palette"]
    slots = [part.slot for part in candidate.scene.parts]
    if manifest.exists():
        record = read_json(manifest)
        return {slot: (folder / f"{slot}.svg").read_text() for slot in slots}, record["fallback_slots"]
    generated: dict[str, str] = {}
    try:
        response = client.complete("glyph", {"imagery": candidate.imagery, "visual_description": candidate.visual_description,
                                             "layout": candidate.scene.layout,
                                             "parts": [{**part.model_dump(), "outline_only": part.slot in ("container", "shell")} for part in candidate.scene.parts],
                                             "palette": palette}, SceneGlyphs)
        generated = {part.slot: part.svg for part in response.parts}
    except InvalidOutput:
        generated = {}
    cleaned, fallback = {}, []
    for slot in slots:
        try:
            svg = sanitize_svg(generated[slot], palette)
            visible_bounds(glyph_inner(svg))
            cleaned[slot] = outline(svg, palette) if slot in ("container", "shell") else svg
        except (KeyError, ValueError, ET.ParseError, DefusedXmlException):
            fallback.append(slot)
            cleaned[slot] = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{FALLBACKS[slot].format(palette[0], palette[1])}</svg>'
        write_text(folder / f"{slot}.svg", cleaned[slot])
    write_json(manifest, {"fallback_slots": fallback})
    return cleaned, fallback


def render_candidate(client: ModelClient, candidate: Candidate, brief: dict, output: Path) -> dict:
    report_path = output / "render.json"
    if report_path.exists():
        cached = read_json(report_path)
        if cached.get("implementation_version") != PROTOCOL_VERSION:
            raise ValueError("Renderer protocol changed; use a new experiment output directory.")
        return cached
    output.mkdir(parents=True, exist_ok=True)
    palette = client.config.section("render")["palette"]
    svgs, fallback = scene_parts(client, candidate, output)
    parts = {slot: glyph_inner(svg) for slot, svg in svgs.items()}
    layout, channel = candidate.scene.layout, candidate.primary_encoding.channel
    levels = brief["value_range"]["levels"]
    types = {item.relation_type for item in candidate.mapping if not item.omitted}
    temporal_direction = "decreasing" if "irreversible_depletion" in types else "increasing" if "layered_accumulation" in types else None
    checks = test_levels(parts, layout, channel, levels, client.config, temporal_direction)
    contract = numeric_contract(brief, candidate.primary_encoding.direction)
    previews, small_previews = [], []
    for level, state in enumerate(contract["states"]):
        amount = state["visual_amount"]
        svg = compose_scene(parts, layout, channel, amount, levels, palette)
        (output / f"level-{level}.svg").write_text(svg)
        previews.append(Image.fromarray(pixels(svg, 144)))
        small = Image.fromarray(pixels(svg, 48))
        small.save(output / f"level-{level}-48.png")
        small_previews.append(small)
    preview = Image.new("RGB", ((levels + 1) * 152, 144), palette[2])
    for index, image in enumerate(previews):
        preview.paste(image, (index * 152, 0))
    preview.save(output / "preview.png")
    small_preview = Image.new("RGB", ((levels + 1) * 56, 48), palette[2])
    for index, image in enumerate(small_previews):
        small_preview.paste(image, (index * 56, 0))
    small_preview.save(output / "preview-48.png")
    time_indices = sorted(range(levels + 1), key=lambda index: contract["states"][index]["visual_amount"], reverse=temporal_direction == "decreasing")
    temporal = Image.new("RGB", preview.size, palette[2])
    for index, source in enumerate(time_indices):
        temporal.paste(previews[source], (index * 152, 0))
    temporal.save(output / "temporal-preview.png")
    result = {**checks, "glyph_fallback": bool(fallback), "fallback_slots": fallback, "layout": layout, "template": channel,
              "implementation_version": PROTOCOL_VERSION, "preview": "preview.png", "preview_48": "preview-48.png", "numeric_contract": contract,
              "temporal_preview": "temporal-preview.png", "temporal_direction": temporal_direction,
              "temporal_states": [contract["states"][index] for index in time_indices] if temporal_direction else [],
              "frame_order": "left_to_right_metric_min_to_max",
              "template_preserves": "layout roles: " + ", ".join(sorted(parts))}
    write_json(report_path, result)
    return result
