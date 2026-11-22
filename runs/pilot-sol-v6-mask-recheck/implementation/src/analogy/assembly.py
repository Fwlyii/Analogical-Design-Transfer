from __future__ import annotations

import io
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image

from .composition import compose_program
from .core import InvalidOutput, ModelClient, read_json, write_json
from .models import Candidate, Placement, SceneAssembly
from .protocol import PROTOCOL_VERSION, numeric_contract
from .render import check_frames, fit_box, framed_preview, glyph_inner, pixels, sanitize_svg, visible_bounds


def resolve_assembly(program: SceneAssembly) -> SceneAssembly:
    if program.mode != "stack":
        return program
    bottom = program.stack_bottom
    placements = []
    _, _, unit_width, unit_height = visible_bounds(glyph_inner(program.unit_svg))
    for item in program.placements:
        scale = min(item.width / unit_width, item.height / unit_height)
        width, height = unit_width * scale, unit_height * scale
        top = bottom - height
        placements.append(Placement(x=program.stack_center - width / 2, y=top, width=width, height=height))
        bottom = top - program.stack_gap
    if placements[-1].y < program.cap_height:
        raise ValueError("Stack leaves no room for its moving top part")
    return program.model_copy(update={"placements": placements})


def cap_layer(program: SceneAssembly, amount: int) -> str:
    if program.mode != "stack" or amount == 0 or program.cap_height == 0:
        return ""
    top = program.placements[amount - 1]
    cap = glyph_inner(program.cap_svg)
    _, _, cap_width, cap_height = visible_bounds(cap)
    scale = min(top.width / cap_width, program.cap_height / cap_height)
    width, height = cap_width * scale, cap_height * scale
    return fit_box(cap, top.x + (top.width - width) / 2, top.y - height, width, height)


def compose_assembly(program: SceneAssembly, amount: int, palette: list[str], value_only: bool = False) -> str:
    svg = compose_program(program, amount, palette, value_only)
    if not value_only:
        svg = svg.removesuffix("</svg>") + cap_layer(program, amount) + "</svg>"
    return svg


def layer_coverage(body: str, size: int, palette: list[str]) -> tuple[np.ndarray, np.ndarray]:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{body}</svg>'
    data = cairosvg.svg2png(bytestring=svg.encode(), output_width=size, output_height=size)
    rgba = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))
    background = np.array([int(palette[2][offset:offset + 2], 16) for offset in (1, 3, 5)])
    coverage = rgba[:, :, 3].astype(float) / 255
    contrast = np.max(np.abs(rgba[:, :, :3].astype(float) - background), axis=2) * coverage
    return contrast, coverage


def layer_masks(body: str, size: int, palette: list[str]) -> tuple[np.ndarray, np.ndarray]:
    contrast, coverage = layer_coverage(body, size, palette)
    return contrast > 40, coverage >= .5


def instance_visibility(program: SceneAssembly, sizes: list[int], palette: list[str], minimum_fraction: float,
                        mask_dir: Path | None = None) -> list[dict]:
    checks = []
    unit = glyph_inner(program.unit_svg)
    for size in sizes:
        layers = [layer_coverage(fit_box(unit, item.x, item.y, item.width, item.height), size, palette) for item in program.placements]
        if mask_dir is not None:
            mask_dir.mkdir(parents=True, exist_ok=True)
            for index, (contrast, coverage) in enumerate(layers, start=1):
                Image.fromarray((contrast > 40).astype("uint8") * 255).save(mask_dir / f"instance-{index:02d}-{size}-ink.png")
                Image.fromarray((coverage >= .5).astype("uint8") * 255).save(mask_dir / f"instance-{index:02d}-{size}-opaque.png")
                Image.fromarray(np.round(coverage * 255).astype("uint8")).save(mask_dir / f"instance-{index:02d}-{size}-alpha.png")
        states = []
        for amount in range(len(layers) + 1):
            _, cover = layer_coverage(cap_layer(program, amount), size, palette)
            fractions, pixel_counts = [], []
            for contrast, coverage in reversed(layers[:amount]):
                ink = contrast > 40
                visible = int((ink & (contrast * (1 - cover) > 40)).sum())
                ink_mass = contrast * ink
                fractions.insert(0, float((ink_mass * (1 - cover)).sum() / max(float(ink_mass.sum()), 1)))
                pixel_counts.insert(0, visible)
                cover = 1 - (1 - cover) * (1 - coverage)
            states.append({"visual_amount": amount, "visible_fractions": fractions, "visible_pixel_counts": pixel_counts})
        passed = all(all(fraction >= minimum_fraction and count >= 3 for fraction, count in zip(state["visible_fractions"], state["visible_pixel_counts"])) for state in states)
        checks.append({"name": "instance_visibility", "size": size, "passed": passed,
                       "mask_policy": "composited_contrast_with_fractional_alpha",
                       "fraction_measure": "remaining_contrast_mass_of_original_visible_ink",
                       "minimum_fraction": minimum_fraction, "states": states,
                       "limitation": "Measures declared unit instances, not semantic object count; independent blind counting is still required."})
    return checks


def render_assembly(client: ModelClient, candidate: Candidate, brief: dict, output: Path, sample: int = 0,
                    baseline: dict | None = None) -> dict:
    cached = output / "render.json"
    if cached.exists():
        result = read_json(cached)
        if result["implementation_version"] != PROTOCOL_VERSION:
            raise ValueError("Assembly renderer version mismatch")
        return result
    palette = client.config.section("render")["palette"]
    if candidate.primary_encoding.channel != "count":
        raise InvalidOutput("Assembly pilot supports count only")
    contract = numeric_contract(brief, candidate.primary_encoding.direction)
    raw_path = output / "assembly.json"
    expected_mode = "free" if baseline is not None else "stack" if candidate.scene.layout == "stacked_layers" else "rings" if candidate.scene.layout == "concentric_layers" else "free"
    if raw_path.exists():
        program = SceneAssembly.model_validate(read_json(raw_path))
    elif baseline is not None:
        program = SceneAssembly.model_validate({**baseline, "mode": "free"})
        write_json(raw_path, program.model_dump())
    else:
        program = client.complete("assemble", {"candidate": {key: candidate.model_dump()[key] for key in ("imagery", "visual_description", "primary_encoding", "scene")},
                                               "mode": expected_mode, "maximum_visual_amount": contract["maximum_visual_amount"], "palette": palette}, SceneAssembly, sample)
        write_json(raw_path, program.model_dump())
    if program.mode != expected_mode:
        raise InvalidOutput("Assembly mode does not match the candidate layout")
    if len(program.placements) != contract["maximum_visual_amount"]:
        raise InvalidOutput("Assembly capacity does not match the numeric contract")
    program = program.model_copy(update={"context_svg": sanitize_svg(program.context_svg, palette),
                                         "unit_svg": sanitize_svg(program.unit_svg, palette),
                                         "cap_svg": sanitize_svg(program.cap_svg, palette)})
    visible_bounds(glyph_inner(program.unit_svg))
    program = resolve_assembly(program)
    write_json(output / "assembly.resolved.json", program.model_dump())
    types = {item.relation_type for item in candidate.mapping if not item.omitted}
    temporal_direction = "decreasing" if "irreversible_depletion" in types else "increasing" if "layered_accumulation" in types else None
    settings = client.config.section("render")
    result = check_frames(lambda amount, value_only: compose_assembly(program, amount, palette, value_only),
                          "count", brief["value_range"]["levels"], client.config, temporal_direction, component_count_required=False)
    visibility = instance_visibility(program, settings["sizes"], palette, settings["minimum_instance_visibility"], output / "instance-masks")
    result["checks"].extend(visibility)
    result["passed"] = result["passed"] and all(check["passed"] for check in visibility)
    frames, small_frames = [], []
    for index, state in enumerate(contract["states"]):
        svg = compose_assembly(program, state["visual_amount"], palette)
        (output / f"level-{index}.svg").write_text(svg)
        frames.append(Image.fromarray(pixels(svg, 144)))
        small = Image.fromarray(pixels(svg, 48))
        small.save(output / f"level-{index}-48.png")
        small_frames.append(small)
    framed_preview(frames, 144, palette[2]).save(output / "preview.png")
    framed_preview(small_frames, 48, palette[2]).save(output / "preview-48.png")
    order = sorted(range(len(frames)), key=lambda index: contract["states"][index]["visual_amount"], reverse=temporal_direction == "decreasing")
    framed_preview([frames[index] for index in order], 144, palette[2]).save(output / "temporal-preview.png")
    result.update(implementation_version=PROTOCOL_VERSION, renderer="free_v5" if baseline is not None else "assembly",
                  glyph_fallback=False, numeric_contract=contract, preview="preview.png", preview_48="preview-48.png",
                  temporal_preview="temporal-preview.png", temporal_direction=temporal_direction,
                  temporal_states=[contract["states"][index] for index in order] if temporal_direction else [],
                  recognition_cues=program.recognition_cues, count_policy="declared_instance_visibility_plus_blind_count",
                  mode=program.mode, legacy_component_diagnostics=True)
    write_json(cached, result)
    return result
