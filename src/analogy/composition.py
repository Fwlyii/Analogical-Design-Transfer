from __future__ import annotations

from pathlib import Path

from PIL import Image

from .core import InvalidOutput, ModelClient, read_json, write_json
from .models import Candidate, SceneComposition
from .protocol import PROTOCOL_VERSION, numeric_contract
from .render import check_frames, fit_box, framed_preview, glyph_inner, pixels, sanitize_svg, visible_bounds


def compose_program(program: SceneComposition, amount: int, palette: list[str], value_only: bool = False) -> str:
    if not 0 <= amount <= len(program.placements):
        raise ValueError("Invalid visual amount")
    body = "" if value_only else glyph_inner(program.context_svg)
    unit = glyph_inner(program.unit_svg)
    for placement in program.placements[:amount]:
        body += fit_box(unit, placement.x, placement.y, placement.width, placement.height)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="{palette[2]}"/>{body}</svg>'


def render_composition(client: ModelClient, candidate: Candidate, brief: dict, output: Path, sample: int = 0) -> dict:
    cached = output / "render.json"
    if cached.exists():
        report = read_json(cached)
        if report["implementation_version"] != PROTOCOL_VERSION:
            raise ValueError("Composition version mismatch; choose a new output directory")
        return report
    if candidate.primary_encoding.channel != "count":
        raise InvalidOutput("Composition pilot supports count only")
    palette = client.config.section("render")["palette"]
    contract = numeric_contract(brief, candidate.primary_encoding.direction)
    path = output / "composition.json"
    if path.exists():
        program = SceneComposition.model_validate(read_json(path))
    else:
        program = client.complete("compose", {"candidate": {key: candidate.model_dump()[key] for key in ("imagery", "visual_description", "primary_encoding", "scene")},
                                               "maximum_visual_amount": contract["maximum_visual_amount"], "palette": palette}, SceneComposition, sample)
        write_json(path, program.model_dump())
    if len(program.placements) != contract["maximum_visual_amount"]:
        raise InvalidOutput("Composition placement count does not match the numeric contract")
    program = program.model_copy(update={"context_svg": sanitize_svg(program.context_svg, palette),
                                         "unit_svg": sanitize_svg(program.unit_svg, palette)})
    visible_bounds(glyph_inner(program.unit_svg))
    write_json(output / "composition.cleaned.json", program.model_dump())
    types = {item.relation_type for item in candidate.mapping if not item.omitted}
    temporal_direction = "decreasing" if "irreversible_depletion" in types else "increasing" if "layered_accumulation" in types else None
    checks = check_frames(lambda amount, value_only: compose_program(program, amount, palette, value_only),
                          "count", brief["value_range"]["levels"], client.config, temporal_direction)
    frames, small_frames = [], []
    for index, state in enumerate(contract["states"]):
        svg = compose_program(program, state["visual_amount"], palette)
        (output / f"level-{index}.svg").write_text(svg)
        frames.append(Image.fromarray(pixels(svg, 144)))
        small = Image.fromarray(pixels(svg, 48))
        small.save(output / f"level-{index}-48.png")
        small_frames.append(small)
    framed_preview(frames, 144, palette[2]).save(output / "preview.png")
    framed_preview(small_frames, 48, palette[2]).save(output / "preview-48.png")
    time_indices = sorted(range(len(frames)), key=lambda index: contract["states"][index]["visual_amount"], reverse=temporal_direction == "decreasing")
    framed_preview([frames[index] for index in time_indices], 144, palette[2]).save(output / "temporal-preview.png")
    report = {**checks, "implementation_version": PROTOCOL_VERSION, "renderer": "composition", "glyph_fallback": False,
              "numeric_contract": contract, "preview": "preview.png", "preview_48": "preview-48.png",
              "temporal_preview": "temporal-preview.png", "temporal_direction": temporal_direction,
              "temporal_states": [contract["states"][index] for index in time_indices] if temporal_direction else [],
              "recognition_cues": program.recognition_cues,
              "limitation": "Only count layouts are covered. Context identity and semantic consistency need separate visual audit."}
    write_json(cached, report)
    return report
