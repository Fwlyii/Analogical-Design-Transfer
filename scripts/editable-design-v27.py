from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import httpx
from PIL import Image
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.dynamic_codegen import run_program
from chartmeta.image_api import credential, generate_one, save_record
from chartmeta.reference_layout import bounded_preview
from chartmeta.vision_api import VisionJSONClient

OUT = ROOT / "runs/editable-design-v27"
UPSTREAM = OUT / "upstream/skills/editable-design"
BRIEF = {"title": "SUN & WIND", "subtitle": "Synthetic scenario - not real statistics", "labels": ["Solar", "Wind"], "values": [6, 4], "unit": "sites", "legend": "One icon = one site", "width": 1024, "height": 1024}
PYTHON = Path('/home/wenli/science/Analogy-Based/.venv/bin/python')
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')


class Plan(BaseModel):
    shared_style: str
    layout_notes: list[str]
    solar_prompt: str
    wind_prompt: str


class Program(BaseModel):
    rationale: str
    python_source: str


class Review(BaseModel):
    readable_text: list[str]
    observed_solar_count: int | None
    observed_wind_count: int | None
    defects: list[str]
    needs_revision: bool
    uncertainty: list[str]


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def config():
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib
    cfg = tomllib.loads((ROOT / "config.thuvis.toml").read_text())
    return cfg, credential(cfg["image"], ROOT.parent / "Analogy-Based")


def client():
    cfg, key = config()
    return VisionJSONClient(dict(cfg['vlm'], timeout_s=360), key, OUT / 'calls')


def preview(source, target):
    display = target.with_suffix('.display.png')
    with Image.open(source) as original:
        image = original.convert('RGBA')
        Image.alpha_composite(Image.new('RGBA', image.size, '#f5f1e8'), image).convert('RGB').save(display)
    bounded_preview(display, target)


def image_call(job_id, prompt, folder):
    cfg, key = config()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'prompt.txt').write_text(prompt)
    with httpx.Client(timeout=400) as transport, httpx.Client(timeout=120) as downloads:
        result = generate_one(dict(cfg['image'], size='1024x1024'), {'job_id': job_id, 'prompt': prompt}, folder, key, transport, downloads)
    preview(folder / 'raw.png', folder / 'preview.jpg')
    print(job_id, result['state'], flush=True)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / 'manifest.json'
    if manifest_path.exists():
        for relative, digest in read(manifest_path)['frozen_files'].items():
            if sha(ROOT / relative) != digest:
                raise ValueError('frozen_file_changed: ' + relative)
        return
    save_record(OUT / 'brief.json', BRIEF)
    files = [Path(__file__), ROOT / 'scripts/editable-design-v27-browser.py', ROOT / 'docs/68-editable-visual-design-small-reproduction.md', ROOT / 'src/chartmeta/image_api.py', ROOT / 'src/chartmeta/vision_api.py', ROOT / 'scripts/codegen-sandbox.sh', ROOT / 'scripts/codegen-sandbox-serial.sh'] + sorted(path for path in (OUT / 'upstream').rglob('*') if path.is_file())
    save_record(manifest_path, {'date': '2026-12-03', 'kind': 'single_case_adapted_mechanism_reproduction', 'upstream_commit': 'fadd9d99e4bc93be5a73d36db9f1cd0a312b1815', 'brief': BRIEF, 'caps': {'images': 3, 'vlm': 4}, 'frozen_files': {str(path.relative_to(ROOT)): sha(path) for path in files}})


def generate():
    prepare()
    concept = f'''Design a beautiful square editorial infographic concept, 1024x1024. Exact content: {json.dumps(BRIEF)}. Two clearly distinct pictogram groups: six complete solar-panel icons, four complete wind-turbine icons. One icon is one site, no perspective quantity encoding. Premium warm cream paper background, dark navy typography, amber and cool blue technical clay illustration palette, elegant numbered rows and strong title hierarchy. Keep every turbine rotor whole and every panel whole. This is explicitly synthetic. Count precisely. Make the two topic illustrations harmonious but distinguishable.'''
    image_call('v27-concept', concept, OUT / 'concept')
    prompt = f'''Plan an editable HTML/CSS version of the attached imagined design for {json.dumps(BRIEF)}. Use the concept for visual direction only. Two separate generated assets will be replicated by code, one whole solar panel and one whole wind turbine. Return shared_style (camera, palette, material, lighting), layout_notes, solar_prompt and wind_prompt. Each asset is a single complete standalone object, substantial clean padding, orthographic front view, no text/numbers/legend or infographic. Specify uniform pure #00FF00 green background, absolutely no green on the subject, no ground plane or cast shadow, no scenery. The model receives only text, not a reference image. Keep each turbine rotor attached and uncut.'''
    plan = client().complete('plan', prompt, Plan, images=[OUT / 'concept/preview.jpg'], max_tokens=2600, example=json.dumps({'shared_style': 'replace', 'layout_notes': ['replace'], 'solar_prompt': 'replace', 'wind_prompt': 'replace'}))
    save_record(OUT / 'plan.json', plan)
    for name in ['solar', 'wind']:
        prompt = plan['shared_style'] + '\n' + plan[name + '_prompt'] + '\nOne isolated complete subject only. Flat solid #00FF00 background. No green subject parts, text, numbers, cast shadow or additional icons.'
        folder = OUT / 'assets' / name
        image_call('v27-' + name, prompt, folder)
        asset = folder / 'transparent.png'
        if not asset.exists():
            subprocess.run([str(PYTHON), str(UPSTREAM / 'scripts/remove-chroma-key.py'), str(folder / 'raw.png'), '--out', str(asset), '--key-color', '#00ff00', '--despill'], check=True)
        with Image.open(asset) as opened:
            bounds = opened.getbbox()
            if bounds is None:
                raise ValueError('empty_asset')
            opened.crop(bounds).save(folder / 'cropped.png')
        save_record(folder / 'preparation.json', {'method': 'unmodified_author_chroma_key_script_then_alpha_bbox_crop', 'crop': list(bounds), 'input_sha256': sha(folder / 'raw.png')})
        preview(folder / 'cropped.png', folder / 'asset.preview.jpg')


def code_prompt():
    return f'''Implement the Editable Visual Design method using native HTML/CSS and separate generated assets. Brief: {json.dumps(BRIEF)}. Plan: {json.dumps(read(OUT / 'plan.json'))}.
Output a COMPLETE Python3 program. It reads /input/brief.json and /input/solar.png, /input/wind.png, writes /output/index.html. Embed PNGs as data URLs so HTML is standalone. Program runs with no network. Python stdlib and Pillow available. Use only generated raster imagery for subject icons; don't replace with SVG/CSS drawings, emoji, or external assets. Assemble all data from brief labels and values, never hardcode 6 or 4. One icon represents one site; code repeats full assets, same-size within each category, using object-fit:contain. Counterfactual values will be [3,7], and layout must stay readable. Root must have data-canvas-width="1024" data-canvas-height="1024", width:1024px;height:1024px;position:relative. CSS px units for positions and dimensions. Each repeated icon img must carry data-category="Solar" or "Wind" and a unique data-layer-id; text independently editable with unique data-layer-id, data-layer-type="text" and data-layer-label. No JS, animation, external requests, font downloads, media queries. Use locally available DejaVu Sans or Liberation Sans. Strong designed editorial typography, distinct topic rows, light cream background and visual rhythm. Include all exact brief text, per-category numerical site totals, and the legend. Ensure every rotor and panel is visible, labels don't overlap icons. Keep substantial margins. Write only index.html, optional layout.json. Don't create a placeholder render.png. All illustration and typography layout decisions are yours; no provided drawing template. Attached contact preview shows the two real cropped transparent assets over neutral background.'''


def execute(stage, source, brief):
    folder = OUT / stage
    inputs, outputs = folder / 'input', folder / 'output'
    inputs.mkdir(parents=True, exist_ok=True)
    (inputs / 'program.py').write_text(source)
    save_record(inputs / 'brief.json', brief)
    for name in ['solar', 'wind']:
        shutil.copy2(OUT / f'assets/{name}/cropped.png', inputs / f'{name}.png')
    status = run_program(inputs, outputs, PYTHON.parent.parent, FONT, ROOT / 'scripts/codegen-sandbox-serial.sh', expected_size=(1024, 1024))
    if (outputs / 'index.html').exists():
        subprocess.run(['/tmp/pwenv/bin/python', str(ROOT / 'scripts/editable-design-v27-browser.py'), str(outputs / 'index.html'), str(inputs / 'brief.json')], check=True, timeout=90)
        preview(outputs / 'render.png', outputs / 'preview.jpg')
    print(stage, status['state'], flush=True)


def code():
    prepare()
    board = Image.new('RGB', (800, 400), '#f5f1e8')
    for index, name in enumerate(['solar', 'wind']):
        with Image.open(OUT / f'assets/{name}/cropped.png') as opened:
            image = opened.convert('RGBA'); image.thumbnail((350, 350))
            board.paste(image, (index * 400 + (400-image.width)//2, (400-image.height)//2), image)
    board.save(OUT / 'assets/contact.png')
    bounded_preview(OUT / 'assets/contact.png', OUT / 'assets/contact.preview.jpg')
    result = client().complete('code', code_prompt(), Program, images=[OUT / 'assets/contact.preview.jpg'], max_tokens=7000, example=json.dumps({'rationale': 'your explanation', 'python_source': 'complete Python program'}))
    save_record(OUT / 'program.json', result)
    execute('first', result['python_source'], BRIEF)


def review():
    prepare()
    folder = OUT / 'first/output'
    prompt = f'''Inspect actual rendered infographic. Ground truth: {json.dumps(BRIEF)}. Count complete visible solar panels and wind turbines independently; do not just copy numeric labels. Transcribe legible text. Identify clipped subjects, ugly green fringes, seams, overlap or missing text. This is internal self-review, not independent human evaluation. Unknown counts must be null. Recommend revision only for concrete defects.'''
    result = client().complete('review', prompt, Review, images=[folder / 'preview.jpg'], max_tokens=2200, example=json.dumps({'readable_text': [], 'observed_solar_count': None, 'observed_wind_count': None, 'defects': [], 'needs_revision': False, 'uncertainty': []}))
    save_record(OUT / 'review.json', result)
    source = read(OUT / 'program.json')['python_source']; selected = 'first'
    checks = read(folder / 'browser-audit.json')
    if result['needs_revision'] or not checks['pass']:
        prompt = code_prompt() + '\nRevise your program using the actual screenshot and findings. Keep existing assets.\n' + json.dumps({'review': result, 'checks': checks, 'previous_source': source})
        revised = client().complete('revision', prompt, Program, images=[folder / 'preview.jpg'], max_tokens=7000, example=json.dumps({'rationale': 'specific repairs', 'python_source': 'complete revised Python program'}))
        save_record(OUT / 'revised-program.json', revised)
        source = revised['python_source']; selected = 'revised'
        execute(selected, source, BRIEF)
    save_record(OUT / 'selection.json', {'selected': selected, 'rule': 'one_revision_if_internal_review_or_browser_check_fails', 'not_independent_evaluation': True})
    execute('replay', source, BRIEF)
    execute('counterfactual', source, dict(BRIEF, values=[3, 7]))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('stage', choices=['prepare','generate','code','review']); args=parser.parse_args()
    globals()[args.stage]()


if __name__ == '__main__':
    main()
