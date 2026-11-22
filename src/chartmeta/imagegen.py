from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from analogy.core import write_json

FORBIDDEN = "No text, letters, numbers, charts, axes, logos, labels or watermark anywhere in the image."


def image_prompt(route: str, fillers: dict[str, str], style: str, encoding: str = "none") -> str:
    if route == "overlay":
        body = (f"{fillers['scene']}. Composition: the upper half of the image is a calm, nearly empty "
                f"{fillers['calm_zone']} with no objects and no strong texture; all main subjects stay in the lower half.")
    elif route == "replacement":
        shape = " The object is tall and slender (at least four times taller than wide) and fills the frame vertically." if encoding == "crop" else ""
        body = (f"A single complete {fillers['object']}, front view, centered, fully visible and not cropped,{shape} "
                "isolated on a transparent background (if transparency is unavailable, on a plain pure white background), "
                "no cast shadow, nothing else in the frame.")
    elif route == "fusion":
        body = (f"A seamless, evenly lit close-up texture of {fillers['material']}, filling the whole frame uniformly, "
                "no single main subject, no horizon, no perspective, no border.")
    else:
        raise ValueError(f"Unknown route {route}")
    return f"{body} Style: {style}. {FORBIDDEN}"


def export_image_job(job_dir: Path, raw_dir: Path, job_id: str, route: str, prompt: str) -> Path:
    output = raw_dir / f"{job_id}.png"
    raw_dir.mkdir(parents=True, exist_ok=True)
    request = job_dir / f"{job_id}.json"
    if not request.exists():
        write_json(request, {"job_id": job_id, "route": route, "model": "gpt-image-2", "size": "1024x1024",
                             "transparent_background": route == "replacement", "prompt": prompt,
                             "output_path": str(output.resolve()),
                             "rules": "One fresh image generation call per job. Save exactly one PNG at output_path. "
                                      "Never edit or retouch the result; never overwrite an existing file."})
    return output


def placeholder(route: str, seed: int, size: tuple[int, int] = (1024, 1024)) -> Image.Image:
    rng = np.random.default_rng(seed)
    width, height = size
    if route == "overlay":
        sky = np.linspace(200, 235, height // 2)[:, None, None] * np.ones((1, width, 3))
        sky[..., 2] += 15
        ground = rng.integers(40, 140, size=(height - height // 2, width, 3))
        return Image.fromarray(np.clip(np.concatenate([sky, ground]), 0, 255).astype(np.uint8))
    if route == "replacement":
        image = Image.new("RGB", size, (255, 255, 255))
        ImageDraw.Draw(image).rounded_rectangle([352, 192, 672, 832], radius=60, fill=(200, 60, 50))
        return image
    if route == "fusion":
        base = rng.integers(60, 200, size=(height // 16, width // 16, 3)).astype(np.uint8)
        return Image.fromarray(base).resize(size, Image.NEAREST)
    raise ValueError(f"Unknown route {route}")
