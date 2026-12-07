from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import hashlib
import html
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading

import httpx
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.data import load_brief
from chartmeta.dynamic_codegen import run_program
from chartmeta.image_api import credential, generate_one, save_record
from chartmeta.reference_layout import bounded_preview
from chartmeta.vision_api import VisionJSONClient

OUT = ROOT / 'runs/scene-data-v29'
SOURCE = ROOT.parent / 'Analogy-Based'
PYTHON = SOURCE / '.venv/bin/python'
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')
MATTER = ROOT / 'runs/editable-design-v27/upstream/skills/editable-design/scripts/remove-chroma-key.py'
REMOTE_LOCK = threading.Lock()
STOP = threading.Event()
SPECS = [
    ('electricity', 'b-elecaccess', 'length', '电力抵达的高度', '灯杆的可见直杆高度表示用电比例，完整灯头位于杆顶；六个场景物件共同构成夜色街景。', 'object-bars', '精致黏土与磨砂金属质感；暖奶油纸底、午夜蓝、琥珀灯光；克制而有叙事感的编辑式排版。'),
    ('wealth', 'b-gdppc', 'length', '财富的高度', '金币堆的高度表示人均GDP；相同宽度，装饰性端头不计入高度，不把金币层数另作数值。', 'material-scale', '复古金融杂志插画；墨绿、旧金、暖白纸；细腻铜版纹理与优雅衬线字，实体有重量感。'),
    ('water', 'b-water', 'fill', '食物背后的水', '六个等尺寸透明储水容器的液面高度表示不同食物用水量；水本身就是数据，食物名称与容器对应。', 'filled-container', '自然科学杂志视觉；陶土色、清澈青蓝、米白纸；玻璃轮廓与细腻水纹，精致标本式排版。'),
    ('renewables', 'b-renew', 'fill', '电力中的可再生份额', '六个等尺寸储能容器的有色填充高度表示可再生电力百分比；0到100统一量程，保持容器身份与清楚液面。', 'filled-container', '当代能源设计；奶油白、深蓝、橘红能源材质；轻微丝网印刷颗粒、漂亮留白与鲜明层次。'),
    ('wind', 'b-wind', 'trend', '风电的二十年', '连续地形台阶的绝对高度表示各年发电量，共同水平零点；小风机附着于地形但自身尺寸不编码，年份按真实时间间距排列。', 'terrain-profile', '青绿纸雕地景、暖金落日、深青文字；细腻层次和建筑模型般质感，叙事海报构图。'),
    ('plastic', 'b-plastic', 'trend', '塑料产量的轨迹', '材料台阶的绝对高度表示各年塑料产量，共同水平零点；完整小塑料物件附着于台阶，年份按真实时间间距排列。', 'isometric-steps', '当代环保编辑插画；珊瑚红、蓝灰、奶油白；再生塑料颗粒质感与纸张层次，整体精致但严肃。'),
]


class Plan(BaseModel):
    shared_style: str
    visual_intent: str
    material_prompt: str
    object_prompt: str
    material_use: str
    object_use: str
    data_role: str
    transform_rules: list[str]
    attachment_rules: list[str]
    label_rules: list[str]
    layout_rules: list[str]


class Program(BaseModel):
    rationale: str
    python_source: str
    limitations: list[str]


class Row(BaseModel):
    label: str
    start: list[float] | None
    end: list[float] | None
    printed_value: float | None
    identifiable: bool
    evidence: str


class Observation(BaseModel):
    rows: list[Row]
    readable_text: list[str]
    correct_encoding: bool
    severe_occlusion_or_missing: bool
    severe_visual_damage: bool
    composition: int = Field(ge=1, le=5)
    texture_quality: int = Field(ge=1, le=5)
    integration: int = Field(ge=1, le=5)
    visual_appeal: int = Field(ge=1, le=5)
    scene_expression: int = Field(ge=1, le=5)
    defects: list[str]
    uncertainty: list[str]


PLAN_EXAMPLE = {'shared_style': '具体的共同风格', 'visual_intent': '设计保留目标', 'material_prompt': '英文纯文字材质生成提示', 'object_prompt': '英文纯文字完整物件生成提示', 'material_use': '材质用途', 'object_use': '物件用途', 'data_role': '哪个可见边界表示数值', 'transform_rules': ['哪些可变形'], 'attachment_rules': ['对象跟随什么'], 'label_rules': ['标签绑定'], 'layout_rules': ['动态布局要求']}
PROGRAM_EXAMPLE = {'rationale': '实现思路', 'python_source': '完整可运行Python程序', 'limitations': []}
OBS_EXAMPLE = {'rows': [{'label': '实际类别', 'start': [100, 800], 'end': [100, 400], 'printed_value': 25, 'identifiable': True, 'evidence': '实际可见端点，不按数字推算'}], 'readable_text': ['实际文字'], 'correct_encoding': True, 'severe_occlusion_or_missing': False, 'severe_visual_damage': False, 'composition': 4, 'texture_quality': 4, 'integration': 4, 'visual_appeal': 4, 'scene_expression': 4, 'defects': [], 'uncertainty': []}


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def config():
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib
    settings = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    return settings, credential(settings['image'], SOURCE)


def preview(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.display.png')
    with Image.open(source) as opened:
        rgba = opened.convert('RGBA')
        Image.alpha_composite(Image.new('RGBA', rgba.size, '#f5f1e8'), rgba).convert('RGB').save(temporary)
    bounded_preview(temporary, target)
    temporary.unlink()
    return target


def normalize(value):
    return re.sub(r'[^\w]', '', str(value)).casefold()


def score(observation, task):
    errors = []
    measures = []
    values = task['values']
    if len(observation['rows']) != len(task['labels']):
        errors.append('row_count')
    for label, value in zip(task['labels'], values):
        rows = [row for row in observation['rows'] if normalize(row['label']) == normalize(label)]
        if len(rows) != 1:
            errors.append('missing_or_duplicate:' + label)
            continue
        row = rows[0]
        if row['printed_value'] is None or not math.isclose(row['printed_value'], value, rel_tol=1e-7, abs_tol=1e-6):
            errors.append('wrong_number:' + label)
        points = [row['start'], row['end']]
        if not row['identifiable'] or any(point is None or len(point) != 2 or any(not math.isfinite(coord) or coord < 0 or coord > 1000 for coord in point) for point in points):
            errors.append('unmeasurable:' + label)
            continue
        measure = abs(points[1][1] - points[0][1])
        if measure == 0 and value > 0:
            errors.append('invisible_positive:' + label)
        measures.append(measure)
    mae = peak_error = None
    if len(measures) == len(values) and max(measures) > 0:
        differences = [100 * abs(measure / max(measures) - value / max(values)) for measure, value in zip(measures, values)]
        mae, peak_error = sum(differences) / len(differences), max(differences)
        if mae > 5 or peak_error > 10:
            errors.append('visible_proportion_error')
    else:
        errors.append('incomplete_geometry')
    if not observation['correct_encoding']:
        errors.append('wrong_encoding')
    if observation['severe_occlusion_or_missing']:
        errors.append('occlusion_or_missing')
    data_pass = not errors
    text = normalize(' '.join(observation['readable_text']))
    missing_text = [task[key] for key in ['title', 'display_source'] if normalize(task[key]) not in text]
    design = sum(observation[key] for key in ['composition', 'texture_quality', 'integration', 'visual_appeal']) / 4
    design_pass = design >= 4 and observation['scene_expression'] >= 4 and not observation['severe_visual_damage']
    return {'data_pass': data_pass, 'design_pass': design_pass, 'joint_pass': data_pass and design_pass and not missing_text,
            'design_mean': design, 'scene_expression': observation['scene_expression'], 'mae_pp': mae, 'max_error_pp': peak_error,
            'errors': errors, 'missing_text': missing_text, 'evidence': 'unmasked_single_model_endpoint_observation_not_human_or_pixel_ground_truth'}


def audit_scene(output, task):
    errors = []
    path = output / 'scene.json'
    if not path.exists():
        return {'pass': False, 'errors': ['missing_scene_record'], 'evidence': 'model_self_report'}
    try:
        scene = read(path)
        rows = scene['items']
        if sorted(row['label'] for row in rows) != sorted(task['labels']):
            raise ValueError('scene_labels')
        measures, expected, boxes = [], [], []
        for label, value in zip(task['labels'], task['values']):
            row = next(row for row in rows if row['label'] == label)
            if not math.isclose(float(row['value']), value) or not math.isclose(float(row['value_text']), value):
                errors.append('stale_number:' + label)
            for point in [row['start'], row['end']]:
                if len(point) != 2 or any(not math.isfinite(float(coord)) or not 0 <= coord <= 1024 for coord in point):
                    raise ValueError('endpoint_outside')
            measures.append(abs(row['end'][1] - row['start'][1]))
            expected.append(value)
            box = row['text_box']
            if len(box) != 4 or any(not math.isfinite(float(coord)) or not 0 <= coord <= 1024 for coord in box) or box[2] <= box[0] or box[3] <= box[1]:
                errors.append('text_box_invalid:' + label)
            boxes.append(box)
        for index, first in enumerate(boxes):
            for second in boxes[index + 1:]:
                if min(first[2], second[2]) - max(first[0], second[0]) > 2 and min(first[3], second[3]) - max(first[1], second[1]) > 2:
                    errors.append('text_boxes_overlap')
        if max(measures) <= 0:
            raise ValueError('empty_geometry')
        max_error = max(100 * abs(measure / max(measures) - value / max(expected)) for measure, value in zip(measures, expected))
        if max_error > 1:
            errors.append('self_report_ratio_error')
        if not scene.get('asset_uses'):
            errors.append('no_asset_use_record')
        if any(item.get('ok') is not True for item in scene.get('relations', [])):
            errors.append('relation_report_failed')
        return {'pass': not errors, 'errors': errors, 'max_error_pp': max_error, 'evidence': 'model_self_report_not_final_pixel_truth'}
    except (ValueError, TypeError, KeyError, StopIteration, IndexError) as error:
        return {'pass': False, 'errors': errors + [str(error)], 'evidence': 'model_self_report'}


def reserve(kind, path):
    if STOP.is_set():
        raise RuntimeError('batch_stopped_access_or_credit_error')
    if path.exists():
        return
    with REMOTE_LOCK:
        ledger_path = OUT / 'reservations.json'
        ledger = read(ledger_path) if ledger_path.exists() else []
        relative = str(path.relative_to(OUT))
        if any(row['path'] == relative for row in ledger):
            raise RuntimeError('reserved_request_without_result_inspect_before_retry:' + relative)
        cap = {'image': 24, 'vlm': 96}[kind]
        if sum(row['kind'] == kind for row in ledger) >= cap:
            raise RuntimeError('budget_exhausted:' + kind)
        ledger.append({'kind': kind, 'path': relative})
        save_record(ledger_path, ledger)


def handle_error(path, error):
    text = str(error)
    if path.exists():
        record = read(path)
        text += str(record.get('provider_error', ''))
        if record.get('http_status') in [401, 402, 403]:
            STOP.set()
    if any(word in text.lower() for word in ['insufficient_quota', 'insufficient balance', 'credit exhausted', 'account suspended']):
        STOP.set()
    if STOP.is_set():
        save_record(OUT / 'stop.json', {'request': str(path.relative_to(OUT)), 'reason': 'access_or_credit_error'})


def complete(folder, name, prompt, schema, example, images=None, tokens=4500):
    images = images or []
    if len(images) > 1:
        raise ValueError('one_bounded_attachment_only')
    for image in images:
        with Image.open(image) as opened:
            if max(opened.size) > 900 or image.stat().st_size > 200 * 1024:
                raise ValueError('oversize_attachment')
    path = folder / 'calls' / f'{name}.json'
    reserve('vlm', path)
    settings, key = config()
    print('VLM', folder.name, name, flush=True)
    try:
        result = VisionJSONClient(dict(settings['vlm'], timeout_s=480), key, folder / 'calls').complete(name, prompt, schema, images=images, max_tokens=tokens, example=json.dumps(example, ensure_ascii=False))
        save_record(folder / f'{name}.json', result)
        return result
    except Exception as error:
        handle_error(path, error)
        raise


def image_call(task, name, prompt, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'prompt.txt').write_text(prompt)
    path = folder / 'request.json'
    reserve('image', path)
    settings, key = config()
    print('IMAGE', task['id'], name, flush=True)
    try:
        with httpx.Client(timeout=480) as transport, httpx.Client(timeout=120) as downloads:
            generate_one(dict(settings['image'], size='1024x1024'), {'job_id': f"v29-{task['id']}-{name}", 'prompt': prompt}, folder, key, transport, downloads)
        preview(folder / 'raw.png', folder / 'preview.jpg')
    except Exception as error:
        handle_error(path, error)
        raise


def task_briefs():
    patterns_path = SOURCE / 'library/reference-v2/patterns.json'
    patterns = {item['pattern_id']: item for item in read(patterns_path)['patterns']}
    tasks = []
    for identifier, brief_id, family, title, scene, pattern, style in SPECS:
        brief_path = SOURCE / f'data/chart-briefs/{brief_id}.json'
        task = load_brief(brief_id, brief_path.parent)
        task.update(id=identifier, family=family, title=title, scene=scene, style=style, reference=patterns[pattern],
                    display_source='历史数据快照｜开发实验', scale_max=100 if identifier in ['electricity', 'renewables'] else max(task['values']))
        task['input_provenance'] = {str(path): sha(path) for path in [brief_path, brief_path.parent / task['data'], patterns_path]}
        tasks.append(task)
    return tasks


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / 'manifest.json'
    if manifest_path.exists():
        manifest = read(manifest_path)
        for relative, expected in manifest['frozen_files'].items():
            if sha(ROOT / relative) != expected:
                raise ValueError('frozen_file_changed:' + relative)
        return manifest['tasks']
    tasks = task_briefs()
    files = [Path(__file__), ROOT / 'docs/70-scene-data-code-development.md', ROOT / 'tests/test_scene_data_v29.py',
             ROOT / 'src/chartmeta/image_api.py', ROOT / 'src/chartmeta/vision_api.py', ROOT / 'src/chartmeta/dynamic_codegen.py',
             ROOT / 'src/chartmeta/reference_layout.py', ROOT / 'scripts/codegen-sandbox.sh', ROOT / 'scripts/codegen-sandbox-serial.sh', MATTER]
    settings, _ = config()
    for task in tasks:
        folder = OUT / task['id']
        folder.mkdir(exist_ok=True)
        save_record(folder / 'brief.json', task)
        for source in task['input_provenance']:
            path = Path(source)
            destination = folder / 'source' / path.name
            destination.parent.mkdir(exist_ok=True)
            shutil.copy2(path, destination)
    snapshot = OUT / 'implementation'
    for path in files:
        destination = snapshot / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    save_record(manifest_path, {'date': '2026-12-03', 'tasks': tasks, 'caps': {'image': 24, 'vlm': 96, 'total': 120},
        'image_model': settings['image']['model'], 'vlm_model': settings['vlm']['model'],
        'frozen_files': {str(path.relative_to(ROOT)): sha(path) for path in files}, 'human_review': 'not_run'})
    return tasks


def public_brief(task):
    return {key: task[key] for key in ['title', 'labels', 'values', 'x', 'unit', 'family', 'scene', 'style', 'reference', 'scale_max', 'display_source']}


def direct_prompt(task):
    return f'''请制作一张高设计感的1024×1024中文信息海报，成品可用于编辑设计展示。
共同任务：{json.dumps(public_brief(task), ensure_ascii=False)}
场景本身承载数据，不要普通条形图旁边贴插画。借鉴参考库的表现手法，自主决定版式、材质、光照、文字层级，保留漂亮的细节、叙事氛围与合理留白。
全部类别/年份和原值必须完整且对应；数值按原样印刷，不自加统计结论、倍数或装饰数字。标题和display_source逐字显示，单位正确。使用统一水平零点与线性高度比例，填充容器等高；极小值可很细，但不得人为放大。台阶各位置的绝对高度而非每级落差表示数值。无需数字刻度。时间位置遵循实际年份间距。
避免遮挡、标签互盖、旧对象残影。主体与台阶/杆身/容器构成连贯完整设计，装饰不能伪装成另一组数据。只输出最终图片。'''


def observe(folder, name, image, task):
    prompt = f'''观察这张信息设计图片。只根据可见画面，先逐项定位真实数据载体的零点与终点，再转录印刷数字。不得根据印刷数字反推端点。
类别顺序：{json.dumps(task['labels'], ensure_ascii=False)}。目标表达：{task['scene']}。目标风格：{task['style']}。
坐标统一为0到1000：图片左上(0,0)，右下(1000,1000)。每个类别start是杆身/柱身/液体/台阶从共同水平零点开始的位置；end是该项可见定量上边界。端头、灯头、阴影、风机不算高度。液体从容器内底至液面，台阶从共同零点至台面。无法可靠区分写null且identifiable=false，不猜测。数值如12,345允许转录为12345；小数要准确。所有类别都要有一行，不能把装饰当类别。
转录标题、来源、类别和值等实际文字。检查编码是否按要求清楚可比，是否有遮挡/缺项/误导轮廓、断裂接缝、主体变形。各设计项按1很差至5优秀，允许小数差异通过均分体现；不要因为数据规整就给美观满分。scene_expression衡量物件本身承载数据、主题隐喻是否完整。给出具体缺陷和不确定性。这不是让你修图。'''
    return complete(folder, name, prompt, Observation, OBS_EXAMPLE, [image], tokens=5000)


def build_assets(task, folder, selected):
    prompt = f'''你是视觉素材规划师。附件是选中的设计草稿。共同任务：{json.dumps(public_brief(task), ensure_ascii=False)}。
把这张设计转成可随数据变化的场景：计划恰好两份文字生图素材，所有生成请求只能看到文字，不能看到参考图。
material_prompt：正视、无透视、无字无数字的材质样本，整个方形画面填满连续可裁剪/平铺材质。它要实际用于数据载体，不画整张图表，不包含硬编码的数据几何。
object_prompt：一个完整独立的身份部件/端头/物件，纯#00FF00背景，主体没有绿色，不带投影/地面/文字，不生成多个独立物件。用共同风格详细描述。填充任务可选一个完整容器轮廓，空腔用同样绿底便于去底，透明区域不能画成白色实心。
写明材质与物件用途。另写一份简短而具体的部件约定：数据由哪一可见边界表示；哪些部件只能刚性移动/等比缩放；哪部分能裁剪/重复；连接锚点如何随动；标签如何随运行时数值更新；零/极小值与换数据时的布局如何处理。不提供硬编码坐标或绘图源码。造型可比、连接完整、场景质感都要考虑。'''
    plan = complete(folder, 'plan', prompt, Plan, PLAN_EXAMPLE, [folder / f'direct/{selected}/preview.jpg'], tokens=4000)
    prompts = [plan['material_prompt'] + '\nFull square continuous texture swatch. No text, numbers, frame or objects. No fixed data geometry.',
               plan['object_prompt'] + '\nONE complete isolated object. Uniform pure #00FF00 backdrop. No green subject parts. No text, numbers, cast shadow or floor.']
    for index, prompt in enumerate(prompts):
        destination = folder / f'assets/{index}'
        image_call(task, f'asset{index}', plan['shared_style'] + '\n' + prompt, destination)
        prepared = destination / 'asset.png'
        if index == 0:
            shutil.copy2(destination / 'raw.png', prepared)
        else:
            transparent = destination / 'transparent.png'
            if not transparent.exists():
                subprocess.run([str(PYTHON), str(MATTER), '--input', str(destination / 'raw.png'), '--out', str(transparent), '--key-color', '#00ff00', '--despill'], check=True, capture_output=True, timeout=60)
            with Image.open(transparent) as opened:
                bounds = opened.getbbox()
                if bounds is None:
                    raise ValueError('empty_object_asset')
                opened.crop(bounds).save(prepared)
        preview(prepared, destination / 'asset.preview.jpg')
        save_record(destination / 'preparation.json', {'operation': 'unchanged_texture' if index == 0 else 'author_green_removal_alpha_crop', 'raw_sha256': sha(destination / 'raw.png'), 'asset_sha256': sha(prepared)})
    board = Image.new('RGB', (900, 600), '#f5f1e8')
    font = ImageFont.truetype(str(FONT), 16)
    draw = ImageDraw.Draw(board)
    for source, box, caption in [(folder / f'direct/{selected}/preview.jpg', (0, 25, 570, 570), 'DESIGN'), (folder / 'assets/0/asset.png', (600, 25, 280, 245), 'asset0: MATERIAL'), (folder / 'assets/1/asset.png', (600, 330, 280, 245), 'asset1: OBJECT')]:
        with Image.open(source) as opened:
            image = opened.convert('RGBA')
            image.thumbnail((box[2], box[3]))
            board.paste(image, (box[0], box[1]), image)
        draw.text((box[0], box[1] - 22), caption, font=font, fill='#222222')
    board.save(folder / 'board.png')
    preview(folder / 'board.png', folder / 'board.preview.jpg')
    return plan


def code_prompt(task, plan, arm):
    asset_info = {key: plan[key] for key in ['shared_style', 'visual_intent', 'material_use', 'object_use']}
    prompt = f'''你是擅长高质量信息设计和Python图像合成的设计师。附件左侧是设计方向，右侧是实际素材。把它制作成能换数据重渲染的漂亮海报。
任务：{json.dumps(public_brief(task), ensure_ascii=False)}。
素材说明：{json.dumps(asset_info, ensure_ascii=False)}。
请自主写完整Python程序。必须运行时读/input/brief.json的labels、values、x、scale_max，不能硬编码本次值。/input/asset0.png是材质，/input/asset1.png是去底完整物件；/input/design.png仅作视觉参考，不得整图贴回或使用其带数值的像素。素材必须实质用于数据主体的材质或组成物件；不能用纯代码普通图表替换设计，不能把素材仅放角落当装饰。不得画emoji替代素材。
保留参考的构图意图、材质、视觉层次和主题，字体、细节可以自主设计。输出1024×1024的/output/render.png。可用Pillow、NumPy、CairoSVG、Matplotlib，不能联网或调用外部模型。字体/fonts/NotoSansCJKsc-Regular.otf，系统/usr/share/fonts也可用。运行时仅/input只读、/output和/tmp可写。建议Pillow合成，可用高分辨率抗锯齿后缩小；总内存4GiB，CPU100秒。不得只输出HTML。
数据按线性竖直高度表示，统一零点和scale_max；极小值不得夸大，时间横向位置遵循x。所有文字绑定输入，标题title和display_source逐字显示，单位unit可清楚换行。不要让文字压住数据。请自动检查并使不同输入也可渲染。
同时输出/output/scene.json，记录你实际绘制的坐标，不可伪造几何：
{{"items":[{{"label":"类别","value":1,"value_text":"1","start":[100,800],"end":[100,400],"text_box":[60,820,150,880]}}],"asset_uses":[{{"asset":"asset0.png","role":"实际用途","box":[0,0,100,100]}}],"relations":[{{"name":"你实际检查的连接/保护关系","ok":true}}]}}
items顺序与labels一致；start/end为实际1024图中可见数据载体下上端点，不含装饰；text_box包含该项类别及数字的实际范围。必须按最终坐标导出。代码本身实现数值与图形同步。'''
    if arm == 'contract':
        contract = {key: plan[key] for key in ['data_role', 'transform_rules', 'attachment_rules', 'label_rules', 'layout_rules']}
        prompt += '\n本组额外执行以下生成前部件约定，并在scene.json的relations逐项报告检查。规则冲突时以真实数据、可见完整主体和清楚编码为准，说明未满足项：\n' + json.dumps(contract, ensure_ascii=False)
    return prompt


def execute(task, folder, arm, version, source):
    target = folder / arm / version
    inputs, outputs = target / 'input', target / 'output'
    inputs.mkdir(parents=True, exist_ok=True)
    source_path = inputs / 'program.py'
    if source_path.exists() and source_path.read_text() != source:
        raise ValueError('program_changed')
    source_path.write_text(source)
    save_record(inputs / 'brief.json', task)
    for index in range(2):
        shutil.copy2(folder / f'assets/{index}/asset.png', inputs / f'asset{index}.png')
    selected = read(folder / 'direct-selection.json')['selected']
    shutil.copy2(folder / f'direct/{selected}/raw.png', inputs / 'design.png')
    status = run_program(inputs, outputs, PYTHON.parent.parent, FONT, ROOT / 'scripts/codegen-sandbox-serial.sh', expected_size=(1024, 1024))
    audit = audit_scene(outputs, task) if status.get('render_success') else {'pass': False, 'errors': ['render_failed'], 'execution': status}
    save_record(target / 'audit.json', audit)
    if status.get('render_success'):
        preview(outputs / 'render.png', outputs / 'preview.jpg')
    return status, audit


def run_arm(task, folder, arm, plan):
    selection_path = folder / arm / 'selection.json'
    if selection_path.exists():
        return read(selection_path)
    prompt = code_prompt(task, plan, arm)
    program = complete(folder, f'{arm}-code', prompt, Program, PROGRAM_EXAMPLE, [folder / 'board.preview.jpg'], tokens=10500)
    status, audit = execute(task, folder, arm, 'first', program['python_source'])
    image = folder / arm / 'first/output/preview.jpg'
    observation = observe(folder, f'{arm}-internal', image, task) if image.exists() else None
    selected = 'first'
    if not audit['pass'] or observation is None or not score(observation, task)['joint_pass']:
        revision_prompt = prompt + '\n这是唯一一次修订机会。修复已报告问题，保留高质量素材和设计；返回完整程序。\n' + json.dumps({'previous_source': program['python_source'], 'engineering': audit, 'visual': observation}, ensure_ascii=False)
        program = complete(folder, f'{arm}-revision', revision_prompt, Program, PROGRAM_EXAMPLE, [image if image.exists() else folder / 'board.preview.jpg'], tokens=10500)
        revised_status, revised_audit = execute(task, folder, arm, 'revised', program['python_source'])
        if revised_status.get('render_success'):
            selected, status, audit = 'revised', revised_status, revised_audit
    result = {'selected': selected, 'render_success': status.get('render_success', False), 'audit': audit, 'rule': 'revision_if_rendered_else_first_no_final_score_selection'}
    save_record(selection_path, result)
    return result


def variants(task):
    half = copy.deepcopy(task)
    peak = max(range(len(task['values'])), key=task['values'].__getitem__)
    half['values'][peak] /= 2
    rotated = copy.deepcopy(task)
    rotated['values'] = task['values'][-1:] + task['values'][:-1]
    for variant in [half, rotated]:
        variant['display_source'] = '合成变化｜非真实统计'
    return {'half_max': half, 'rotate': rotated}


def evaluate_and_replay(task, folder, arm, selection):
    source_dir = folder / arm / selection['selected']
    image = source_dir / 'output/preview.jpg'
    if not image.exists():
        return
    observation = observe(folder, f'final-{arm}', image, task)
    save_record(folder / arm / 'final-score.json', score(observation, task))
    source = (source_dir / 'input/program.py').read_text()
    status, audit = execute(task, folder, arm, 'replay', source)
    replay_path = folder / arm / 'replay/output/render.png'
    save_record(folder / arm / 'replay-check.json', {'same_png': replay_path.exists() and sha(replay_path) == sha(source_dir / 'output/render.png'), 'program_unchanged': sha(folder / arm / 'replay/input/program.py') == sha(source_dir / 'input/program.py')})
    for name, variant in variants(task).items():
        try:
            status, audit = execute(variant, folder, arm, name, source)
            image = folder / arm / name / 'output/preview.jpg'
            if image.exists():
                observation = observe(folder, f'variant-{arm}-{name}', image, variant)
                save_record(folder / arm / name / 'score.json', score(observation, variant))
        except Exception as error:
            record_failure(folder, f'{arm}-{name}', error)


def record_failure(folder, stage, error):
    path = folder / 'failures.json'
    failures = read(path) if path.exists() else []
    row = {'stage': stage, 'error': str(error)[:1200]}
    if row not in failures:
        failures.append(row)
    save_record(path, failures)
    print('FAILED', folder.name, stage, str(error)[:200], flush=True)


def run_task(task, task_index):
    folder = OUT / task['id']
    direct_scores = []
    for index in range(2):
        try:
            image_call(task, f'direct{index}', direct_prompt(task), folder / f'direct/{index}')
            observation = observe(folder, f'direct-internal-{index}', folder / f'direct/{index}/preview.jpg', task)
            result = score(observation, task)
            save_record(folder / f'direct/{index}/internal-score.json', result)
            direct_scores.append((index, result))
        except Exception as error:
            record_failure(folder, f'direct{index}', error)
    if not direct_scores:
        return
    selected = max(direct_scores, key=lambda entry: (entry[1]['data_pass'], entry[1]['design_mean'], -entry[0]))[0]
    selection_path = folder / 'direct-selection.json'
    selection = {'selected': selected, 'scores': direct_scores, 'rule': 'internal_data_pass_then_design_then_earliest'}
    if selection_path.exists() and read(selection_path)['selected'] != selected:
        raise ValueError('direct_selection_changed')
    save_record(selection_path, selection)
    try:
        plan = build_assets(task, folder, selected)
    except Exception as error:
        record_failure(folder, 'assets', error)
        plan = None
    selections = {}
    if plan is not None:
        for arm in (['free', 'contract'] if task_index % 2 == 0 else ['contract', 'free']):
            try:
                selections[arm] = run_arm(task, folder, arm, plan)
            except Exception as error:
                record_failure(folder, arm, error)
    try:
        observation = observe(folder, 'final-direct', folder / f'direct/{selected}/preview.jpg', task)
        save_record(folder / 'direct-final-score.json', score(observation, task))
    except Exception as error:
        record_failure(folder, 'final-direct', error)
    for arm, selected_arm in selections.items():
        try:
            evaluate_and_replay(task, folder, arm, selected_arm)
        except Exception as error:
            record_failure(folder, f'evaluate-{arm}', error)
    save_record(folder / 'finished.json', {'state': 'finished_with_preserved_failures', 'arms': list(selections)})
    print('FINISHED', task['id'], flush=True)


def report(tasks):
    rows, gallery = [], []
    for task in tasks:
        folder = OUT / task['id']
        for arm in ['direct', 'free', 'contract']:
            score_path = folder / ('direct-final-score.json' if arm == 'direct' else f'{arm}/final-score.json')
            result = read(score_path) if score_path.exists() else {'data_pass': False, 'design_pass': False, 'joint_pass': False, 'missing_evaluation': True}
            rows.append({'task': task['id'], 'arm': arm, **result})
        for path in sorted(folder.rglob('preview.jpg')):
            if '/replay/' in str(path):
                continue
            gallery.append({'name': str(path.relative_to(OUT)), 'path': str(path.relative_to(OUT))})
    calls = []
    for reservation in read(OUT / 'reservations.json') if (OUT / 'reservations.json').exists() else []:
        path = OUT / reservation['path']
        record = read(path) if path.exists() else {}
        calls.append({**reservation, 'state': record.get('state', 'reserved_without_record'), 'http_status': record.get('http_status'), 'usage': record.get('usage'), 'seconds': record.get('latency_s')})
    summary = {'kind': 'six_task_development_not_confirmatory', 'rows': rows, 'calls': calls,
               'counts': {arm: {'data': sum(row['data_pass'] for row in rows if row['arm'] == arm), 'joint': sum(row['joint_pass'] for row in rows if row['arm'] == arm), 'denominator': 6} for arm in ['direct', 'free', 'contract']},
               'variants': [], 'previews': [], 'limitations': ['same_model_generation_and_evaluation', 'unmasked_endpoint_estimates', 'shared_assets_and_concept', 'no_human_blind_review', 'development_tasks_only']}
    for task in tasks:
        for arm in ['free', 'contract']:
            for name in ['half_max', 'rotate']:
                path = OUT / task['id'] / arm / name / 'score.json'
                summary['variants'].append({'task': task['id'], 'arm': arm, 'variant': name, 'score': read(path) if path.exists() else None})
    for path in OUT.glob('**/*.jpg'):
        with Image.open(path) as image:
            summary['previews'].append({'path': str(path.relative_to(OUT)), 'size': list(image.size), 'bytes': path.stat().st_size, 'bounded': max(image.size) <= 900 and path.stat().st_size <= 200*1024})
    manifest = read(OUT / 'manifest.json')
    summary['frozen_mismatches'] = [relative for relative, expected in manifest['frozen_files'].items() if sha(ROOT / relative) != expected]
    save_record(OUT / 'summary.json', summary)
    lines = ['# v29 场景数据三组开发实验', '', '六例固定历史任务；数据和设计均为模型代理检查，尚无人类盲评。缺评保持未知，不冒充已评失败或成功。', '', '|任务|方法|数据通过|设计均分|联合通过|比例MAE|', '|---|---|---|---|---|---|']
    for row in rows:
        lines.append(f"|{row['task']}|{row['arm']}|{row.get('data_pass')}|{row.get('design_mean', '—')}|{row.get('joint_pass')}|{row.get('mae_pp', '—')}|")
    lines += ['', '## 换数据', '', '|任务|方法|变化|联合通过|', '|---|---|---|---|']
    for row in summary['variants']:
        lines.append(f"|{row['task']}|{row['arm']}|{row['variant']}|{row['score']['joint_pass'] if row['score'] else '未知'}|")
    lines += ['', f"记录请求{len(calls)}；图片{sum(row['kind']=='image' for row in calls)}，VLM{sum(row['kind']=='vlm' for row in calls)}。", '', '原始观测/候选/失败均保留；最终评价不能触发修订。F/C共享规划产生的资产，比较只识别显式部件规则交给代码模型的增量。D含两张候选的自动选择；所有组成本分别报告。', '', '程序导出的scene.json仅是自报；本报告端点为模型从未遮数字的最终预览估测，存在印刷数字暗示与量测误差。结论必须结合逐图检查。']
    (OUT / 'report.md').write_text('\n'.join(lines) + '\n')
    options = ''.join(f'<option value="{html.escape(item["path"])}">{html.escape(item["name"])}</option>' for item in gallery)
    page = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><title>v29 场景数据实验</title><style>body{{font:16px sans-serif;margin:24px;background:#f5f1e8}}img{{display:block;max-width:min(900px,95vw);max-height:85vh;margin-top:16px}}select{{max-width:95vw;padding:10px}}</style><h1>v29 场景数据实验</h1><p>一次只加载一张受控预览；候选与失败全部保留。</p><select id="pick">{options}</select><img id="image" alt="实验图片"><script>const pick=document.getElementById('pick'),image=document.getElementById('image');function show(){{image.src=pick.value;}}pick.onchange=show;if(pick.options.length)show();</script></html>'''
    (OUT / 'review.html').write_text(page)
    print(json.dumps(summary['counts'], ensure_ascii=False), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'run', 'report'])
    parser.add_argument('--task', choices=[spec[0] for spec in SPECS])
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    tasks = prepare()
    if args.command == 'run':
        jobs = [(index, task) for index, task in enumerate(tasks) if args.task is None or task['id'] == args.task]
        with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 2))) as pool:
            pending = {pool.submit(run_task, task, index): task for index, task in jobs}
            for future in as_completed(pending):
                task = pending[future]
                try:
                    future.result()
                except Exception as error:
                    record_failure(OUT / task['id'], 'task', error)
                report(tasks)
    if args.command in ['run', 'report']:
        report(tasks)


if __name__ == '__main__':
    main()
