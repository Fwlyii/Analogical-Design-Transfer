from __future__ import annotations

import argparse
import copy
import html
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field, create_model, field_validator

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('scene_v29_base', ROOT / 'scripts/scene-data-v29.py')
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)
OLD = ROOT / 'runs/scene-data-v29'
OUT = ROOT / 'runs/scene-design-v30'
BASE.OUT = OUT
CAPS = {'image': 10, 'vlm': 36}
read, save, sha = BASE.read, BASE.save_record, BASE.sha
RAW_COMPLETE = BASE.complete
COMPACT = '\n源代码保持完整精炼，不超过8000字符、约160行，JSON不超过12000字符。不要省略函数或输出。'


class Asset(BaseModel):
    identifier: str = Field(pattern=r'^asset[0-4]$')
    kind: str = Field(pattern=r'^(backdrop|material|cutout)$')
    purpose: str
    prompt: str
    covered_elements: list[str]
    placement: str


class AssetPlan(BaseModel):
    shared_style: str
    visual_intent: str
    must_preserve: list[str]
    assets: list[Asset] = Field(min_length=3, max_length=5)
    data_role: str
    transform_rules: list[str]
    attachment_rules: list[str]
    label_rules: list[str]
    layout_rules: list[str]


class Critique(BaseModel):
    preserved_strengths: list[str]
    missing_scene_elements: list[str]
    concrete_changes: list[str]
    data_boundaries_to_protect: list[str]
    asset_limitations: list[str]


class DecimalRow(BASE.Row):
    @field_validator('printed_value', mode='before')
    @classmethod
    def number(cls, value):
        return numeric(value) if value is not None else None


Observation = create_model('DecimalObservation', __base__=BASE.Observation,
    rows=(list[DecimalRow], ...), **{name: (float, Field(ge=1, le=5))
    for name in ['composition', 'texture_quality', 'integration', 'visual_appeal', 'scene_expression']})
BASE.Observation = Observation


def numeric(value):
    text = str(value).strip()
    if ',' in text:
        if not re.fullmatch(r'[+-]?\d{1,3}(,\d{3})+(\.\d+)?', text):
            raise ValueError('invalid_thousands_number')
        text = text.replace(',', '')
    result = float(text)
    if not math.isfinite(result):
        raise ValueError('nonfinite_number')
    return result


def recover_json(answer, schema):
    decoder = json.JSONDecoder()
    valid = []
    for match in re.finditer(r'\{', answer):
        try:
            value, _ = decoder.raw_decode(answer[match.start():])
            parsed = schema.model_validate(value).model_dump()
            if parsed not in valid:
                valid.append(parsed)
        except (ValueError, TypeError):
            continue
    if len(valid) != 1:
        raise ValueError('no_unique_complete_schema_json')
    return valid[0]


def reserve(kind, path):
    if BASE.STOP.is_set():
        raise RuntimeError('stopped_access_or_credit_error')
    if path.exists():
        return
    ledger_path = OUT / 'reservations.json'
    ledger = read(ledger_path) if ledger_path.exists() else []
    relative = str(path.relative_to(OUT))
    if any(row['path'] == relative for row in ledger):
        raise RuntimeError('reserved_without_result_no_retry:' + relative)
    if sum(row['kind'] == kind for row in ledger) >= CAPS[kind]:
        raise RuntimeError('budget_exhausted:' + kind)
    ledger.append({'kind': kind, 'path': relative})
    save(ledger_path, ledger)


def complete(folder, name, prompt, schema, example, images=None, tokens=4500):
    if schema is AssetPlan:
        example = {'shared_style': '共同美术方向', 'visual_intent': '必须保留的设计意图',
            'must_preserve': ['视觉元素名称，须逐字出现在covered_elements中'],
            'assets': [{'identifier': 'asset0', 'kind': 'backdrop', 'purpose': '用途',
                'prompt': '完整英文生图提示', 'covered_elements': ['与must_preserve逐字相同的元素名称'],
                'placement': '画布位置及构图关系'}],
            'data_role': '实际定量边界', 'transform_rules': ['变形规则'],
            'attachment_rules': ['连接规则'], 'label_rules': ['文字规则'], 'layout_rules': ['布局规则']}
        prompt += '\nassets必须3—5项，覆盖列表中的名称逐字复用must_preserve，不只写近义词。'
    elif schema is Critique:
        example = {'preserved_strengths': ['保留的优点'], 'missing_scene_elements': [],
            'concrete_changes': ['最多五项具体修改'], 'data_boundaries_to_protect': ['不能改错的边界'],
            'asset_limitations': []}
    path = folder / 'calls' / f'{name}.json'
    recovery = folder / 'offline-recovery' / f'{name}.json'
    if recovery.exists():
        record = read(recovery)
        if record['original_sha256'] != sha(path):
            raise ValueError('recovery_source_changed')
        return schema.model_validate(record['response']).model_dump()
    try:
        return RAW_COMPLETE(folder, name, prompt, schema, example, images, tokens)
    except Exception:
        record = read(path) if path.exists() else {}
        if not record.get('answer'):
            raise
        response = recover_json(record['answer'], schema)
        save(recovery, {'original_sha256': sha(path), 'operation': 'extract_unique_complete_json',
                        'remote_calls_added': 0, 'response': response})
        save(folder / f'{name}.json', response)
        return response


BASE.reserve = reserve
BASE.complete = complete


def audit_scene(output, task):
    errors = []
    try:
        scene = read(output / 'scene.json')
        rows = scene['items']
        if sorted(row['label'] for row in rows) != sorted(task['labels']):
            raise ValueError('scene_labels')
        measures, boxes = [], []
        for label, value in zip(task['labels'], task['values']):
            row = next(row for row in rows if row['label'] == label)
            if not math.isclose(numeric(row['value']), value) or not math.isclose(numeric(row['value_text']), value):
                errors.append('stale_number:' + label)
            for point in [row['start'], row['end']]:
                if len(point) != 2 or any(not 0 <= numeric(coord) <= 1024 for coord in point):
                    raise ValueError('endpoint_outside')
            measures.append(abs(numeric(row['end'][1]) - numeric(row['start'][1])))
            box = [numeric(coord) for coord in row['text_box']]
            if len(box) != 4 or any(not 0 <= coord <= 1024 for coord in box) or box[2] <= box[0] or box[3] <= box[1]:
                errors.append('text_box_invalid:' + label)
            boxes.append(box)
        for index, first in enumerate(boxes):
            for second in boxes[index + 1:]:
                if min(first[2], second[2]) - max(first[0], second[0]) > 2 and min(first[3], second[3]) - max(first[1], second[1]) > 2:
                    errors.append('text_boxes_overlap')
        if max(measures) <= 0:
            raise ValueError('empty_geometry')
        peak_error = max(100 * abs(measure / max(measures) - value / max(task['values']))
                         for measure, value in zip(measures, task['values']))
        if peak_error > 1:
            errors.append('self_report_ratio_error')
        if not scene.get('asset_uses'):
            errors.append('no_asset_use_record')
        if any(item.get('ok') is not True for item in scene.get('relations', [])):
            errors.append('relation_report_failed')
        return {'pass': not errors, 'errors': errors, 'max_error_pp': peak_error,
                'evidence': 'model_self_report_not_pixel_truth'}
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as error:
        return {'pass': False, 'errors': errors + [str(error)], 'evidence': 'model_self_report'}


def prepare():
    manifest_path = OUT / 'manifest.json'
    if manifest_path.exists():
        manifest = read(manifest_path)
        for relative, expected in manifest['frozen_files'].items():
            if sha(ROOT / relative) != expected:
                raise ValueError('frozen_file_changed:' + relative)
        for relative, expected in manifest['input_hashes'].items():
            if sha(OUT / relative) != expected:
                raise ValueError('frozen_input_changed:' + relative)
        return manifest['tasks']
    OUT.mkdir(parents=True, exist_ok=True)
    tasks = [task for task in read(OLD / 'manifest.json')['tasks'] if task['id'] in ['water', 'wind']]
    input_paths = []
    for task in tasks:
        folder, previous = OUT / task['id'], OLD / task['id']
        folder.mkdir(exist_ok=True)
        save(folder / 'brief.json', task)
        selected = read(previous / 'direct-selection.json')['selected']
        sources = [(previous / f'direct/{selected}/raw.png', folder / 'concept/raw.png'),
                   (previous / f'direct/{selected}/preview.jpg', folder / 'concept/preview.jpg'),
                   (previous / 'plan.json', folder / 'assets-a/plan.json')]
        for index in range(2):
            sources.append((previous / f'assets/{index}/asset.png', folder / f'assets-a/asset{index}.png'))
        for source, destination in sources:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            input_paths.append(destination)
        input_paths.append(folder / 'brief.json')
        save(folder / 'provenance.json', {'concept_selected_in_v29': selected,
            'source_hashes': {str(source.relative_to(ROOT)): sha(source) for source, _ in sources}})
    files = [Path(__file__), ROOT / 'scripts/scene-data-v29.py', ROOT / 'docs/72-scene-design-v30-protocol.md',
             ROOT / 'tests/test_scene_design_v30.py', ROOT / 'src/chartmeta/vision_api.py',
             ROOT / 'src/chartmeta/image_api.py', ROOT / 'src/chartmeta/dynamic_codegen.py',
             ROOT / 'src/chartmeta/reference_layout.py', ROOT / 'scripts/codegen-sandbox-serial.sh',
             ROOT / 'scripts/codegen-sandbox.sh', ROOT / 'tests/test_scene_data_v29.py', BASE.MATTER]
    for path in files:
        target = OUT / 'implementation' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    settings, _ = BASE.config()
    save(manifest_path, {'date': '2026-12-04', 'tasks': tasks, 'caps': CAPS,
        'image_model': settings['image']['model'], 'vlm_model': settings['vlm']['model'],
        'frozen_files': {str(path.relative_to(ROOT)): sha(path) for path in files},
        'input_hashes': {str(path.relative_to(OUT)): sha(path) for path in input_paths},
        'human_blind_review': 'not_run', 'execution': 'serial_one_bounded_attachment'})
    return tasks


def plan_assets(task, folder):
    prompt = f'''把附件设计转成可换数据的完整场景。任务：{json.dumps(BASE.public_brief(task), ensure_ascii=False)}。
先明确必须保留的主题、物件、前后景、质感、标题层次。规划3到5张纯文字生图素材，identifier依次asset0等。
material为无字连续材质，cutout为统一纯#FF00FF底的完整主体或有明确顺序的一组主体，主体不能有品红色；backdrop为完整连续静态场景。
只拆开确实需要随数据变化或移动的内容。静态的光照、场景与物件组合尽可能一起生成，避免一堆风格不一致的小碎片。
每条英文prompt要独立完整、含共同视角光照色彩与构图位置，不写“参考附件”，生图模型只能收到文字。
所有图不含文字数字、不画固定数据高度。背景不能预画后续要变的数据物件；主体区域要留足对比与空间。
填充任务需要等高且内腔足够高的完整容器，可将外壳与水纹分开，保留全部食物类别，可把按类别顺序的食物摆台作为一组素材。
地形任务保留纸雕远近景和完整风机，数据轮廓由代码裁剪材质，风机只移动不拉伸。
每个must_preserve项必须出现在assets.covered_elements中。写清楚放置意图和数据边界、连接、标签规则；不提供绘图源码。'''
    plan = complete(folder, 'asset-plan', prompt, AssetPlan, None, [folder / 'concept/preview.jpg'], tokens=6500)
    if [item['identifier'] for item in plan['assets']] != [f'asset{index}' for index in range(len(plan['assets']))]:
        raise ValueError('asset_identifiers_not_sequential')
    covered = {element for item in plan['assets'] for element in item['covered_elements']}
    missing = set(plan['must_preserve']) - covered
    save(folder / 'asset-coverage.json', {'pass': not missing, 'missing': sorted(missing)})
    if missing:
        raise ValueError('asset_plan_missing_elements:' + str(sorted(missing)))
    for item in plan['assets']:
        destination = folder / 'assets-b' / item['identifier']
        destination.mkdir(parents=True, exist_ok=True)
        prompt = plan['shared_style'] + '\n' + item['prompt'] + '\nNo text, labels, numbers, or fixed quantitative chart geometry.'
        if item['kind'] == 'cutout':
            prompt += '\nUniform pure #FF00FF chroma-key backdrop. No magenta in the subject. Complete uncropped silhouettes with clean padding.'
        (destination / 'prompt.txt').write_text(prompt)
        request = destination / 'request.json'
        reserve('image', request)
        settings, key = BASE.config()
        print('IMAGE', task['id'], item['identifier'], flush=True)
        try:
            with BASE.httpx.Client(timeout=480) as transport, BASE.httpx.Client(timeout=120) as downloads:
                BASE.generate_one(dict(settings['image'], size='1024x1024'),
                    {'job_id': f"v30-{task['id']}-{item['identifier']}", 'prompt': prompt}, destination, key, transport, downloads)
        except Exception as error:
            BASE.handle_error(request, error)
            raise
        asset = folder / 'assets-b' / f"{item['identifier']}.png"
        if item['kind'] == 'cutout':
            subprocess.run([str(BASE.PYTHON), str(BASE.MATTER), '--input', str(destination / 'raw.png'),
                '--out', str(asset), '--key-color', '#ff00ff', '--despill'], check=True, capture_output=True, timeout=60)
        else:
            shutil.copy2(destination / 'raw.png', asset)
        BASE.preview(asset, destination / 'preview.jpg')
        with Image.open(asset) as opened:
            if opened.getbbox() is None:
                raise ValueError('empty_prepared_asset')
            save(destination / 'prepared.json', {'sha256': sha(asset), 'size': list(opened.size),
                'operation': 'chroma_key_keep_canvas' if item['kind'] == 'cutout' else 'unchanged'})
    save(folder / 'assets-b/plan.json', plan)
    return plan


def make_board(folder, asset_group):
    board = Image.new('RGB', (900, 900), '#f5f1e8')
    draw = ImageDraw.Draw(board)
    font = ImageFont.truetype(str(BASE.FONT), 18)
    entries = [('DESIGN', folder / 'concept/raw.png', (0, 25, 560, 560))]
    paths = sorted((folder / f'assets-{asset_group}').glob('asset*.png'))
    boxes = [(590, 25, 290, 260), (590, 320, 290, 260), (0, 615, 280, 260),
             (305, 615, 280, 260), (610, 615, 280, 260)]
    entries.extend((path.stem, path, box) for path, box in zip(paths, boxes))
    for caption, path, box in entries:
        with Image.open(path) as source:
            image = source.convert('RGBA')
            image.thumbnail((box[2], box[3]), Image.Resampling.LANCZOS)
            board.paste(image, (box[0], box[1]), image)
        draw.text((box[0], box[1] - 23), caption, font=font, fill='#202020')
    target = folder / f'board-{asset_group}.png'
    board.save(target)
    return BASE.preview(target, target.with_suffix('.jpg'))


def code_prompt(task, folder, asset_group):
    plan = read(folder / f'assets-{asset_group}/plan.json')
    if asset_group == 'a':
        descriptions = [{'identifier': 'asset0', 'purpose': plan['material_use']},
                        {'identifier': 'asset1', 'purpose': plan['object_use']}]
    else:
        descriptions = [{key: item[key] for key in ['identifier', 'kind', 'purpose', 'covered_elements', 'placement']}
                        for item in plan['assets']]
    short = {'shared_style': plan['shared_style'], 'visual_intent': plan['visual_intent'],
             'material_use': '见全部素材清单', 'object_use': '见全部素材清单'}
    prompt = BASE.code_prompt(task, short, 'free')
    prompt = prompt.replace('/input/asset0.png是材质，/input/asset1.png是去底完整物件；', '素材按以下清单命名并位于/input/；')
    return prompt + '\n素材清单：' + json.dumps(descriptions, ensure_ascii=False) + '''
附件为受控素材联系表。所有PNG保留各自画布，使用alpha边界判断实际主体位置。
完整保留可用素材中的主题内容、场景关系与材质，不要把生成素材只是放在普通图表背景。自行安排主体、标签、标题和景深。
同一主题所有数据载体有共同零点和单位长度，轮廓与标签不能被装饰遮住。避免额外写死数值。不要伪造scene.json来绕过检查。''' + COMPACT


def execute(task, folder, arm, version, source):
    target = folder / arm / version
    inputs, output = target / 'input', target / 'output'
    inputs.mkdir(parents=True, exist_ok=True)
    program = inputs / 'program.py'
    if program.exists() and program.read_text() != source:
        raise ValueError('program_changed')
    program.write_text(source)
    save(inputs / 'brief.json', task)
    asset_group = 'a' if arm == 'a' else 'b'
    for asset in (folder / f'assets-{asset_group}').glob('asset*.png'):
        shutil.copy2(asset, inputs / asset.name)
    shutil.copy2(folder / 'concept/raw.png', inputs / 'design.png')
    status = BASE.run_program(inputs, output, BASE.PYTHON.parent.parent, BASE.FONT,
        ROOT / 'scripts/codegen-sandbox-serial.sh', expected_size=(1024, 1024))
    audit = audit_scene(output, task) if status.get('render_success') else {'pass': False, 'errors': ['render_failed'], 'execution': status}
    save(target / 'audit.json', audit)
    if status.get('render_success'):
        BASE.preview(output / 'render.png', output / 'preview.jpg')
    return status, audit


def generate_program(task, folder, arm, prompt, image):
    selection_path = folder / arm / 'selection.json'
    if selection_path.exists():
        return read(selection_path)
    chosen = None
    failures = []
    previous_source = None
    for attempt, name in enumerate(['first', 'engineering-repair']):
        request_prompt = prompt
        if attempt:
            if not failures:
                break
            request_prompt += '\n一次工程修复：只修格式、运行、数字和几何错误，保留设计。\n' + json.dumps(
                {'previous_source_or_answer': previous_source, 'engineering_errors': failures}, ensure_ascii=False)
        try:
            result = complete(folder, f'{arm}-{name}', request_prompt, BASE.Program, BASE.PROGRAM_EXAMPLE,
                              [image], tokens=10500)
            previous_source = result['python_source']
            status, audit = execute(task, folder, arm, name, previous_source)
            if status.get('render_success'):
                chosen = {'selected': name, 'audit': audit, 'render_success': True}
            if audit['pass']:
                break
            failures = [audit]
        except Exception as error:
            BASE.record_failure(folder, f'{arm}-{name}', error)
            record_path = folder / 'calls' / f'{arm}-{name}.json'
            record = read(record_path) if record_path.exists() else {}
            if not record.get('answer') or BASE.STOP.is_set():
                raise
            previous_source = record['answer']
            failures = [{'response_error': str(error)}]
    if chosen is None:
        raise RuntimeError('no_successful_render:' + arm)
    chosen.update(rule='latest_successful_render_after_at_most_one_engineering_repair_no_score_selection',
                  source_group='a' if arm == 'a' else 'b')
    save(selection_path, chosen)
    return chosen


def render_path(folder, arm):
    selection = read(folder / arm / 'selection.json')
    return folder / arm / selection['selected']


def revise_design(task, folder):
    if (folder / 'c/selection.json').exists():
        return read(folder / 'c/selection.json')
    initial = render_path(folder, 'b')
    plan = read(folder / 'assets-b/plan.json')
    prompt = f'''你是信息设计美术编辑，只看附件实际成图，指出可执行的设计修改。任务：{json.dumps(BASE.public_brief(task), ensure_ascii=False)}。
必须保留：{json.dumps(plan['must_preserve'], ensure_ascii=False)}。
检查场景完整、视觉中心、物件比例、前后层次、字体层级、留白、阴影、材质接缝、主题表达。
最多提出5项具体可执行改动，优先修最大视觉损失；不要只说“更高级”。不得为美观改变真实数据比例或最小值高度。
只有现有素材，不可生新素材，缺素材就列asset_limitations，不能假装靠代码补出复杂插画。'''
    critique = complete(folder, 'design-critique', prompt, Critique, None,
                        [initial / 'output/preview.jpg'], tokens=3500)
    revision = code_prompt(task, folder, 'b') + '\n这是唯一一次专门的视觉设计修改，保持数据正确、复用同一批素材。\n' + json.dumps(
        {'critique': critique, 'previous_source': (initial / 'input/program.py').read_text()}, ensure_ascii=False)
    return generate_program(task, folder, 'c', revision, initial / 'output/preview.jpg')


def evaluate(task, folder, arm):
    if arm == 'direct':
        image = folder / 'concept/preview.jpg'
    else:
        image = render_path(folder, arm) / 'output/preview.jpg'
    observation = BASE.observe(folder, f'final-{arm}', image, task)
    save(folder / arm / 'final-score.json', BASE.score(observation, task))
    if arm == 'direct':
        return
    initial = render_path(folder, arm)
    source = (initial / 'input/program.py').read_text()
    execute(task, folder, arm, 'replay', source)
    replay = folder / arm / 'replay/output/render.png'
    save(folder / arm / 'replay-check.json', {'same_png': replay.exists() and sha(replay) == sha(initial / 'output/render.png'),
        'same_source': sha(folder / arm / 'replay/input/program.py') == sha(initial / 'input/program.py')})
    if arm == 'a':
        return
    for name, variant in BASE.variants(task).items():
        status, _ = execute(variant, folder, arm, name, source)
        if status.get('render_success'):
            observation = BASE.observe(folder, f'variant-{arm}-{name}', folder / arm / name / 'output/preview.jpg', variant)
            save(folder / arm / name / 'score.json', BASE.score(observation, variant))


def report(tasks):
    rows, gallery = [], []
    for task in tasks:
        folder = OUT / task['id']
        for arm in ['direct', 'a', 'b', 'c']:
            score_path = folder / arm / 'final-score.json'
            result = read(score_path) if score_path.exists() else {}
            rows.append({'task': task['id'], 'arm': arm, **result})
            if arm == 'direct':
                image = folder / 'concept/preview.jpg'
            elif (folder / arm / 'selection.json').exists():
                image = render_path(folder, arm) / 'output/preview.jpg'
            else:
                continue
            if image.exists():
                gallery.append((f"{task['id']} {arm}", str(image.relative_to(OUT))))
        for arm in ['b', 'c']:
            for name in BASE.variants(task):
                score_path = folder / arm / name / 'score.json'
                if score_path.exists():
                    rows.append({'task': task['id'], 'arm': arm, 'variant': name, **read(score_path)})
                    gallery.append((f"{task['id']} {arm} {name}", str((folder / arm / name / 'output/preview.jpg').relative_to(OUT))))
    ledger = read(OUT / 'reservations.json') if (OUT / 'reservations.json').exists() else []
    calls = []
    for entry in ledger:
        record_path = OUT / entry['path']
        record = read(record_path) if record_path.exists() else {}
        calls.append({**entry, 'state': record.get('state', 'reserved_without_record'),
                      'seconds': record.get('latency_s'), 'usage': record.get('usage')})
    previews = []
    for path in OUT.glob('**/*.jpg'):
        with Image.open(path) as image:
            previews.append({'path': str(path.relative_to(OUT)), 'bounded': max(image.size) <= 900 and path.stat().st_size <= 200 * 1024})
    save(OUT / 'results.json', {'rows': rows, 'calls': calls, 'previews': previews,
        'human_blind_review': 'not_run', 'limitations': ['two_selected_development_cases', 'single_model_visual_evaluation',
        'extra_asset_and_revision_budget', 'no_claim_of_full_PiCCL_or_DesignAsCode_reproduction']})
    lines = ['# v30：场景素材与视觉修改开发实验', '', '仅两道已知失败开发题；下表为模型代理评价，不是人工盲评。A两素材；B完整素材计划；C复用B增加一次视觉修改。', '',
             '|任务|方法|版本|数据通过|设计均分|联合通过|', '|---|---|---|---|---|---|']
    for row in rows:
        lines.append(f"|{row['task']}|{row['arm']}|{row.get('variant', 'original')}|{row.get('data_pass', '未知')}|{row.get('design_mean', '未知')}|{row.get('joint_pass', '未知')}|")
    lines += ['', f"图片请求：{sum(entry['kind'] == 'image' for entry in ledger)}；模型请求：{sum(entry['kind'] == 'vlm' for entry in ledger)}。", '',
              '复用了v29选中设计和A素材，历史成本未计入本轮新增调用。B/C共用素材；C增加一次视觉修改及必要工程修复。最终评价不触发修改。']
    (OUT / 'results.md').write_text('\n'.join(lines) + '\n')
    options = ''.join(f'<option value="{html.escape(path)}">{html.escape(label)}</option>' for label, path in gallery)
    (OUT / 'review.html').write_text(f'''<!doctype html><html lang="zh"><meta charset="utf-8"><title>v30</title><style>body{{font:16px sans-serif;margin:24px;background:#f5f1e8}}img{{display:block;max-width:min(900px,95vw);max-height:85vh;margin-top:16px}}select{{padding:12px}}</style><h1>场景素材与设计修改</h1><p>一次只加载一张受控预览。A两素材，B完整素材，C专门设计修改。</p><select id="pick">{options}</select><img id="image" alt="实验成图"><script>const pick=document.getElementById('pick'),image=document.getElementById('image');function show(){{image.src=pick.value;}}pick.onchange=show;if(pick.options.length)show();</script></html>''')


def run_task(task, tasks):
    folder = OUT / task['id']
    make_board(folder, 'a')
    steps = [('assets', lambda: plan_assets(task, folder)),
             ('a', lambda: generate_program(task, folder, 'a', code_prompt(task, folder, 'a'), folder / 'board-a.jpg')),
             ('b', lambda: generate_program(task, folder, 'b', code_prompt(task, folder, 'b'), make_board(folder, 'b'))),
             ('c', lambda: revise_design(task, folder))]
    for stage, action in steps:
        try:
            action()
        except Exception as error:
            BASE.record_failure(folder, stage, error)
            if BASE.STOP.is_set():
                raise
        report(tasks)
    for arm in ['direct', 'a', 'b', 'c']:
        try:
            evaluate(task, folder, arm)
        except Exception as error:
            BASE.record_failure(folder, 'evaluate-' + arm, error)
            if BASE.STOP.is_set():
                raise
        report(tasks)
    save(folder / 'finished.json', {'state': 'processed_with_preserved_failures'})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'run', 'report'])
    parser.add_argument('--task', choices=['water', 'wind'])
    args = parser.parse_args()
    tasks = prepare()
    if args.command == 'run':
        for task in tasks:
            if args.task is None or task['id'] == args.task:
                run_task(task, tasks)
    report(tasks)


if __name__ == '__main__':
    main()
