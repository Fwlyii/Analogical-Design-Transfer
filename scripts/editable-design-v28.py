from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import httpx
from PIL import Image
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.dynamic_codegen import run_program
from chartmeta.image_api import credential, generate_one, save_record
from chartmeta.reference_layout import bounded_preview
from chartmeta.vision_api import VisionJSONClient

OUT = ROOT / 'runs/editable-design-v28'
UPSTREAM = ROOT / 'runs/editable-design-v27/upstream/skills/editable-design'
PYTHON = Path('/home/wenli/science/Analogy-Based/.venv/bin/python')
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')
TASKS = [
    {'id': 'energy', 'title': 'CLEAN ENERGY', 'labels': ['Solar', 'Wind'], 'values': [9, 5], 'subjects': ['one complete solar panel with stand', 'one complete wind turbine with entire rotor and tower'], 'style': 'Premium tactile clay illustration; warm cream paper, dark navy type, amber and cool blue; elegant editorial hierarchy and subtle dimensional shadows.'},
    {'id': 'commute', 'title': 'CITY COMMUTE', 'labels': ['Bikes', 'Buses'], 'values': [7, 3], 'subjects': ['one complete side-view bicycle with two wheels', 'one complete side-view city bus'], 'style': 'Contemporary layered paper-cut illustration; coral and cobalt blue on ivory; geometric editorial composition, energetic but clear typography.'},
    {'id': 'reading', 'title': 'READ & REFUEL', 'labels': ['Books', 'Cups'], 'values': [5, 8], 'subjects': ['one single closed hardback book, not a stack', 'one complete coffee cup with handle, no saucer'], 'style': 'Vintage screen-print editorial illustration; burgundy and ochre on warm paper; restrained ink grain, confident serif display typography and refined spacing.'},
    {'id': 'forest', 'title': 'FOREST WATCH', 'labels': ['Foxes', 'Owls'], 'values': [4, 9], 'subjects': ['one complete seated fox including tail and ears', 'one complete perched owl including feet and wings'], 'style': 'Delicate watercolor natural-history editorial illustration; terracotta fox and indigo owl on ivory watercolor paper; airy botanical-journal composition and fine serif headings.'},
]
for task in TASKS:
    task.update(subtitle='Synthetic scenario - not real statistics', legend='One icon = one unit', unit='units', width=1024, height=1024)


class Plan(BaseModel):
    shared_style: str
    layout_notes: list[str]
    asset_prompts: list[str] = Field(min_length=2, max_length=2)


class Program(BaseModel):
    rationale: str
    python_source: str


class ObservedRow(BaseModel):
    label: str
    visible_icon_count: int | None
    printed_value: int | None
    counting_evidence: str


class Observation(BaseModel):
    readable_text: list[str]
    rows: list[ObservedRow]
    incomplete_or_obscured_icons: bool
    unreadable_or_overlapping_required_text: bool
    composition: int = Field(ge=1, le=5)
    style_fidelity: int = Field(ge=1, le=5)
    integration: int = Field(ge=1, le=5)
    visual_appeal: int = Field(ge=1, le=5)
    design_evidence: str
    defects: list[str]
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
    cfg = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    return cfg, credential(cfg['image'], ROOT.parent / 'Analogy-Based')


def client(folder):
    cfg, key = config()
    return VisionJSONClient(dict(cfg['vlm'], timeout_s=420), key, folder / 'calls')


def preview(source, target):
    display = target.with_suffix('.display.png')
    with Image.open(source) as original:
        image = original.convert('RGBA')
        Image.alpha_composite(Image.new('RGBA', image.size, '#f5f1e8'), image).convert('RGB').save(display)
    bounded_preview(display, target)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = OUT / 'manifest.json'
    if manifest.exists():
        for relative, expected in read(manifest)['frozen_files'].items():
            if sha(ROOT / relative) != expected:
                raise ValueError('frozen_file_changed: ' + relative)
        if read(manifest)['tasks'] != TASKS:
            raise ValueError('tasks_changed')
        return
    files = [Path(__file__), ROOT / 'scripts/editable-design-v28-browser.py', ROOT / 'tests/test_editable_design_v28.py', ROOT / 'docs/69-editable-design-expanded-comparison.md', ROOT / 'src/chartmeta/image_api.py', ROOT / 'src/chartmeta/vision_api.py', ROOT / 'src/chartmeta/dynamic_codegen.py', ROOT / 'src/chartmeta/reference_layout.py', ROOT / 'scripts/codegen-sandbox.sh', ROOT / 'scripts/codegen-sandbox-serial.sh']
    files.extend(path for path in UPSTREAM.rglob('*') if path.is_file())
    cfg, _ = config()
    save_record(manifest, {'date': '2026-12-03', 'kind': 'adapted_mechanism_replication_and_exploratory_comparison', 'tasks': TASKS, 'caps': {'image': 20, 'vlm': 32, 'total': 52}, 'image_model': cfg['image']['model'], 'vlm_model': cfg['vlm']['model'], 'direct_selection': 'oracle: strict_correct, correct_categories, design_mean, earliest_index', 'frozen_files': {str(path.relative_to(ROOT)): sha(path) for path in files}})


def image_call(job_id, prompt, folder):
    cfg, key = config()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'prompt.txt').write_text(prompt)
    with httpx.Client(timeout=420) as transport, httpx.Client(timeout=120) as downloads:
        result = generate_one(dict(cfg['image'], size='1024x1024'), {'job_id': job_id, 'prompt': prompt}, folder, key, transport, downloads)
    preview(folder / 'raw.png', folder / 'preview.jpg')
    print(job_id, result['state'], flush=True)


def direct_prompt(task):
    return f'''Create a beautiful publication-quality square pictogram infographic, 1024x1024. This is the finished design. Exact title: {task['title']}. Exact subtitle: {task['subtitle']}. Exact legend: {task['legend']}. Two clearly separated labeled groups: {task['labels'][0]}: exactly {task['values'][0]} icons; {task['labels'][1]}: exactly {task['values'][1]} icons. Print the corresponding numeric total beside each category. Unit: units. Subjects in category order: {json.dumps(task['subjects'])}. Style: {task['style']} Each complete icon represents exactly one unit. Count the icons carefully, and make printed totals agree with actual visible icons. Each object must be separate, fully visible and recognizable. No overlapping subjects, fractional icons, additional subject illustrations in the title/background, or pictorial legend that adds an extra counted object. All required text must be spelled correctly and readable. Expressive typography, intentional composition, coherent illustration and generous margins. Do not sacrifice design quality to look like a spreadsheet.'''


def normalize(text):
    return re.sub(r'[^a-z0-9]', '', text.casefold())


def score(observation, task):
    rows = observation['rows']
    checks = []
    for label, value in zip(task['labels'], task['values']):
        matched = [row for row in rows if normalize(row['label']) == normalize(label)]
        checks.append(len(matched) == 1 and matched[0]['visible_icon_count'] == value and matched[0]['printed_value'] == value)
    text = normalize(' '.join(observation['readable_text']))
    missing = [task[key] for key in ['title', 'subtitle', 'legend'] if normalize(task[key]) not in text]
    strict = all(checks) and not missing and not observation['incomplete_or_obscured_icons'] and not observation['unreadable_or_overlapping_required_text']
    design = sum(observation[key] for key in ['composition', 'style_fidelity', 'integration', 'visual_appeal']) / 4
    return {'correct_categories': sum(checks), 'category_checks': checks, 'missing_text': missing, 'strict_correct': strict, 'design_mean': design, 'design_pass': design >= 4, 'joint_success': strict and design >= 4}


def observe(folder, name, image, task):
    prompt = f'''Observe this single infographic using only its visible pixels. Do not infer its production method. Category names: {json.dumps(task['labels'])}. Requested visual style: {task['style']} You are NOT given true counts. Independently count complete visible subjects in each group, then separately transcribe the printed numeric total. Never infer object count from printed numerals. Give row-by-row spatial counting evidence. If uncertain use null, do not guess. Transcribe all readable text in reading order, including titles, subtitle and legend, preserving exact words. Mark incomplete/occluded icons and unreadable/overlapping required text. Judge composition, fidelity to requested style, integration of illustrations and typography, and overall visual appeal on 1-5: 1 unusable, 2 poor, 3 adequate but visibly rough, 4 polished with minor issues, 5 excellent professional finish. Explain concrete visual evidence and defects. Do not reward technical editability; it is not observable. Return every schema field.'''
    example = {'readable_text': [], 'rows': [{'label': 'category name', 'visible_icon_count': None, 'printed_value': None, 'counting_evidence': 'spatial count from pixels'}], 'incomplete_or_obscured_icons': False, 'unreadable_or_overlapping_required_text': False, 'composition': 3, 'style_fidelity': 3, 'integration': 3, 'visual_appeal': 3, 'design_evidence': 'observations', 'defects': [], 'uncertainty': []}
    result = client(folder).complete(name, prompt, Observation, images=[image], max_tokens=3200, example=json.dumps(example))
    save_record(folder / f'{name}.json', {'observation': result, 'score': score(result, task)})
    print(task['id'], name, score(result, task), flush=True)
    return result


def code_prompt(task, plan):
    return f'''Implement a refined, fully editable infographic using native HTML/CSS and the two supplied generated raster assets. Brief: {json.dumps(task)}. Visual plan: {json.dumps(plan)}. Attached board shows the concept at left and both assets at right in category order. Retain the concept's design ambition, typography hierarchy, visual rhythm and atmosphere, while correcting its data if necessary.
Return a COMPLETE Python3 program reading /input/brief.json, /input/asset0.png and /input/asset1.png and writing /output/index.html. Python stdlib and Pillow available, no network. Embed assets as PNG data URLs. Use full assets unchanged for all subject imagery, no SVG/CSS replacement subjects, emoji or external assets. CSS background shapes/textures and typography are allowed. No added subject decorations. Dynamically use brief labels and values, never hardcode counts or swap labels. Program will be rerun with the two values swapped. Each icon represents one unit; repeat separate complete assets of consistent size. Reserve generous spacing without occlusion, including for counts up to 9.
The canvas root must have data-canvas-width="1024" data-canvas-height="1024", fixed width:1024px;height:1024px;position:relative. Body margin:0. Each repeated img must have data-category equal to its brief label, data-layer-type="image", unique data-layer-id and data-layer-label. All required text must be independently editable native text with data-layer-type="text", unique data-layer-id and data-layer-label. Include exact title, subtitle, legend, category labels and numeric totals. Use local DejaVu Sans/Serif or Liberation Sans/Serif. No JS, animation, external requests, remote fonts or media queries. Keep every subject and text layer inside the canvas. Write index.html, optionally layout.json; do not write render.png. You choose the design and assembly algorithm; there is no supplied drawing template.'''


def execute(folder, stage, source, task):
    inputs, outputs = folder / stage / 'input', folder / stage / 'output'
    inputs.mkdir(parents=True, exist_ok=True)
    (inputs / 'program.py').write_text(source)
    save_record(inputs / 'brief.json', task)
    for index in range(2):
        shutil.copy2(folder / f'assets/{index}/cropped.png', inputs / f'asset{index}.png')
    status = run_program(inputs, outputs, PYTHON.parent.parent, FONT, ROOT / 'scripts/codegen-sandbox-serial.sh', expected_size=(1024, 1024))
    if status['state'] != 'completed' or not (outputs / 'index.html').exists():
        return {'pass': False, 'execution': status}
    subprocess.run(['/tmp/pwenv/bin/python', str(ROOT / 'scripts/editable-design-v28-browser.py'), str(outputs / 'index.html'), str(inputs / 'brief.json')], check=True, timeout=90, capture_output=True)
    preview(outputs / 'render.png', outputs / 'preview.jpg')
    audit = read(outputs / 'browser-audit.json')
    save_record(outputs / 'html-execution.json', {'program_completed': True, 'browser_rendered': True, 'browser_checks_pass': audit['pass'], 'legacy_execution_note': 'execution.json image_valid predates browser rendering; use this record and browser-audit.json'})
    return audit


def hybrid(task, folder):
    plan_prompt = f'''Plan an Editable Visual Design reconstruction of the attached concept. Exact brief {json.dumps(task)}. Propose a shared detailed style and layout notes, then exactly TWO asset generation prompts in the brief's category order. Each prompt is for ONE isolated complete object, not an infographic. These independent image calls will receive only text, not this reference. State consistent materials, palette, camera angle and lighting. Assets must be attractive and countable at small sizes. Use flat pure #00FF00 background with no green subject parts, ground plane, cast shadow, text or numbers. Do not create multiple subjects in one asset. Preserve the intended visual style and detailed illustration character.'''
    plan = client(folder).complete('plan', plan_prompt, Plan, images=[folder / 'direct/0/preview.jpg'], max_tokens=2500, example=json.dumps({'shared_style': 'detailed shared style', 'layout_notes': [], 'asset_prompts': ['complete subject zero prompt', 'complete subject one prompt']}))
    save_record(folder / 'plan.json', plan)
    for index in range(2):
        asset_folder = folder / f'assets/{index}'
        prompt = plan['shared_style'] + '\n' + plan['asset_prompts'][index] + '\nExactly ONE complete isolated subject. Flat #00FF00 background. No green subject parts, text, numerals, cast shadow or extra objects.'
        image_call(f"v28-{task['id']}-asset{index}", prompt, asset_folder)
        transparent = asset_folder / 'transparent.png'
        if not transparent.exists():
            subprocess.run([str(PYTHON), str(UPSTREAM / 'scripts/remove-chroma-key.py'), '--input', str(asset_folder / 'raw.png'), '--out', str(transparent), '--key-color', '#00ff00', '--despill'], check=True, timeout=60, capture_output=True)
        with Image.open(transparent) as opened:
            bounds = opened.getbbox()
            if bounds is None:
                raise ValueError('empty_asset')
            opened.crop(bounds).save(asset_folder / 'cropped.png')
        save_record(asset_folder / 'preparation.json', {'method': 'author_chroma_key_then_alpha_crop', 'bounds': bounds, 'source_sha256': sha(asset_folder / 'raw.png')})
        preview(asset_folder / 'cropped.png', asset_folder / 'asset.preview.jpg')
    board = Image.new('RGB', (900, 600), '#f5f1e8')
    with Image.open(folder / 'direct/0/preview.jpg') as image:
        image.thumbnail((600, 600))
        board.paste(image, (0, 0))
    for index in range(2):
        with Image.open(folder / f'assets/{index}/cropped.png') as opened:
            image = opened.convert('RGBA')
            image.thumbnail((270, 270))
            board.paste(image, (600 + (300-image.width)//2, index*300+(300-image.height)//2), image)
    board.save(folder / 'board.png')
    bounded_preview(folder / 'board.png', folder / 'board.preview.jpg')
    prompt = code_prompt(task, plan)
    program = client(folder).complete('code', prompt, Program, images=[folder / 'board.preview.jpg'], max_tokens=8000, example=json.dumps({'rationale': 'design rationale', 'python_source': 'complete Python program'}))
    save_record(folder / 'program.json', program)
    source = program['python_source']
    audit = execute(folder, 'first', source, task)
    observation = None
    if (folder / 'first/output/preview.jpg').exists():
        observation = observe(folder, 'internal-review', folder / 'first/output/preview.jpg', task)
    needs_revision = not audit['pass'] or observation is None or not score(observation, task)['joint_success']
    selected = 'first'
    if needs_revision:
        revision_prompt = prompt + '\nMake one final revision of your complete program using these concrete findings and the screenshot. Preserve the supplied generated assets.\n' + json.dumps({'audit': audit, 'observation': observation, 'ground_truth': task, 'previous_source': source})
        image = folder / 'first/output/preview.jpg' if observation else folder / 'board.preview.jpg'
        revised = client(folder).complete('revision', revision_prompt, Program, images=[image], max_tokens=8000, example=json.dumps({'rationale': 'specific repairs', 'python_source': 'complete revised Python program'}))
        save_record(folder / 'revised-program.json', revised)
        source = revised['python_source']
        selected = 'revised'
        audit = execute(folder, selected, source, task)
    save_record(folder / 'selection.json', {'selected': selected, 'revision_triggered': needs_revision, 'rule': 'one_revision_if_execution_or_dom_or_internal_joint_success_fails', 'final_audit_pass': audit['pass']})
    execute(folder, 'replay', source, task)
    execute(folder, 'counterfactual', source, dict(task, values=list(reversed(task['values']))))
    final = folder / selected / 'output'
    if (final / 'index.html').exists():
        subprocess.run(['/tmp/eleme-tools/node-v22.16.0-linux-x64/bin/node', str(UPSTREAM / 'scripts/wire-editor.mjs'), str(final / 'index.html')], check=True, timeout=60, capture_output=True)


def run_task(task):
    folder = OUT / task['id']
    folder.mkdir(parents=True, exist_ok=True)
    save_record(folder / 'brief.json', task)
    failures = []
    for index in range(3):
        try:
            image_call(f"v28-{task['id']}-direct{index}", direct_prompt(task), folder / f'direct/{index}')
        except Exception as error:
            failures.append({'stage': f'direct{index}', 'error': str(error)[:1000]})
    try:
        hybrid(task, folder)
    except Exception as error:
        failures.append({'stage': 'hybrid', 'error': str(error)[:1000]})
    candidates = [(f'direct{index}', folder / f'direct/{index}/preview.jpg') for index in range(3)]
    if (folder / 'selection.json').exists():
        candidates.append(('hybrid', folder / read(folder / 'selection.json')['selected'] / 'output/preview.jpg'))
    for name, image in candidates:
        if image.exists():
            try:
                observe(folder, 'evaluation-' + name, image, task)
            except Exception as error:
                failures.append({'stage': 'evaluation-' + name, 'error': str(error)[:1000]})
    save_record(folder / 'failures.json', {'failures': failures})
    print(task['id'], 'FINISHED', failures, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'run'])
    args = parser.parse_args()
    prepare()
    if args.stage == 'run':
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(run_task, task) for task in TASKS]
            for future in as_completed(pending):
                future.result()


if __name__ == '__main__':
    main()
