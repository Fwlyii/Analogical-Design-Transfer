from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.data import load_brief
from chartmeta.dynamic_codegen import GeneratedProgram, preview, run_program, sha256
from chartmeta.image_api import credential, save_record
from chartmeta.screen import mask_numbers, ocr_texts, shape_metrics
from chartmeta.vision_api import VisionJSONClient

SOURCE = ROOT.parent / 'Analogy-Based'
OUT = ROOT / 'runs/chart-vlm-codegen-v21'
JOBS = ['b-landuse-directlib1-r1', 'b-wind-directlib1-r1']
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')
REVIEW_MODEL = 'deepseek/deepseek-v4-pro'


def read(path):
    return json.loads(path.read_text())


def client(folder, reviewer=False):
    config = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    settings = dict(config['vlm'])
    settings['timeout_s'] = 300 if reviewer else 420
    if reviewer:
        settings['model'] = REVIEW_MODEL
    return VisionJSONClient(settings, credential(config['image'], SOURCE), folder)


def prepare():
    if (OUT / 'manifest.json').exists():
        return
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = read(SOURCE / 'runs/chart-design-v15/jobs.json')['jobs']
    manifest = {'date': '2026-11-30', 'kind': 'two_case_feasibility_not_generalization',
                'arms': {'A': 'archived_image_generation', 'B': 'VLM_code_from_brief',
                         'C': 'VLM_code_from_brief_and_A'}, 'samples': [], 'implementation': {}}
    for relative in ['docs/61-vlm-codegen-pilot.md', 'scripts/vlm-codegen-v21.py',
                     'scripts/codegen-sandbox.sh', 'src/chartmeta/dynamic_codegen.py',
                     'src/chartmeta/vision_api.py', 'src/chartmeta/screen.py',
                     'src/chartmeta/image_api.py', 'tests/test_dynamic_codegen.py']:
        target = OUT / 'implementation' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)
        manifest['implementation'][relative] = sha256(target)
    for job_id in JOBS:
        job = next(item for item in jobs if item['job_id'] == job_id)
        folder = OUT / 'samples' / job_id
        original = SOURCE / 'runs/chart-design-v15/images' / job_id
        (folder / 'A').mkdir(parents=True, exist_ok=True)
        brief = load_brief(job['brief_id'], SOURCE / 'data/chart-briefs')
        save_record(folder / 'brief.json', brief)
        (folder / 'requirements.txt').write_text(job['prompt'])
        shutil.copy2(original / 'raw.png', folder / 'A/render.png')
        save_record(folder / 'A/status.json', {'state': 'archived_input', 'source': str(original),
                                             'sha256': sha256(original / 'raw.png')})
        preview(folder / 'A/render.png', folder / 'A/vision.png')
        manifest['samples'].append({'job_id': job_id, 'brief_id': job['brief_id'],
                                    'source': str(original), 'image_sha256': sha256(folder / 'A/render.png'),
                                    'brief_sha256': sha256(folder / 'brief.json'),
                                    'requirements_sha256': sha256(folder / 'requirements.txt')})
    save_record(OUT / 'manifest.json', manifest)


def verify_inputs():
    manifest = read(OUT / 'manifest.json')
    for sample in manifest['samples']:
        folder = OUT / 'samples' / sample['job_id']
        for filename, field in [('A/render.png', 'image_sha256'), ('brief.json', 'brief_sha256'),
                                ('requirements.txt', 'requirements_sha256')]:
            if sha256(folder / filename) != sample[field]:
                raise RuntimeError('frozen_input_changed: ' + str(folder / filename))


def program_prompt(folder, arm):
    brief = read(folder / 'brief.json')
    shared = '''你是视觉设计师兼绘图程序员。根据原始数据与设计要求，自主设计并输出一份完整可执行的 Python 程序。
由你逐例决定视觉隐喻、部件关系、布局、数据编码及绘制算法；没有任何物件专用模板或函数。
用数值计算实际可见数据载体的长度/高度/面积，不可以只改文字或只输出正确的几何报告。保持设计意味与可读性。
面积编码须按面积比例；时间数据按年份排列；禁止为小值设置破坏比例的最小长度。标签可以用独立引线保证可读。
若原始设计要求存在冲突，优先真实数值、同一编码和可比性，其次保持设计风格；不要印推算出来的新数字。
执行环境：Python3.10，Pillow、numpy、math、random、json、pathlib、cairosvg、matplotlib可用。无网络、没有其他模型/代码模板。
输入数据在 /input/brief.json，字体在 /fonts/NotoSansCJKsc-Regular.otf，可用 ImageFont.truetype 加载。
程序必须保存1024x1536像素的完整RGB海报到 /output/render.png。可以超采样绘制再缩小，但必须输出指定尺寸。
同时保存 /output/geometry.json：{"items":[{"label":"类别原文","value":真实值,"encoding":"height或length或area等统一编码","measure":实际用于绘图的长度或面积,"description":"如何从图中定位该量"}]}。
measure 必须来自实际绘制位置或形状参数，不得直接把原始数据抄成测量值；每个类别恰好一条。这个文件仅用于工程检查。
只能写 /output 和 /tmp；程序可读 /input。不得调用外部程序。固定随机种子，不需要交互。
绘图代码中不要加入解释性注释；设计推理放在design_analysis字段，复用原图方式放asset_reuse，已知限制放limitations。
code字段必须是完整Python源代码，不带Markdown围栏。revision_notes在初稿可为空。
真实数据（这是数值权威来源，不要从图片猜数值）：\n'''
    shared += json.dumps(brief, ensure_ascii=False) + '\n原始设计要求：\n' + (folder / 'requirements.txt').read_text()
    if arm == 'C':
        with Image.open(folder / 'A/render.png') as image:
            dimensions = list(image.size)
        shared += ('\n额外的视觉输入是生图模型已生成的设计参考，请先自主理解其设计，再生成程序重建或合成。'
                   '保留其有价值的隐喻、构图、材质与视觉语言，同时纠正不准确的几何。'
                   '你可以完全重绘，也可用Pillow裁剪、遮罩、变换和复用其中的素材；由你选择，并如实披露。'
                   '不得仅原样粘贴全图并覆盖数字冒充代码重建，数据载体必须由程序真实控制。'
                   f'完整原图位于 /input/design.png，原尺寸{dimensions}；本次视觉附件可能按比例缩到最长边1200。'
                   '所有原图裁剪坐标按原始尺寸计算。')
    else:
        shared += '\n没有参考图片，执行目录没有design.png。请仅按上述相同数据与要求自行设计并编程。'
    return shared


def generate_one(job, arm, stage):
    folder = OUT / 'samples' / job
    target = folder / arm / stage
    status_file = target / 'status.json'
    if status_file.exists():
        return read(status_file)
    target.mkdir(parents=True, exist_ok=True)
    prompt = program_prompt(folder, arm)
    images = [folder / 'A/vision.png'] if arm == 'C' else []
    if stage == 'refined':
        first = folder / arm / 'first'
        if not (first / 'response.json').exists():
            status = {'state': 'skipped', 'reason': 'first_generation_unavailable', 'render_success': False}
            save_record(status_file, status)
            return status
        previous = read(first / 'response.json')
        execution = read(first / 'output/execution.json') if (first / 'output/execution.json').exists() else {}
        if (first / 'output/render.png').exists():
            images.append(preview(first / 'output/render.png', first / 'output/vision.png'))
        prompt += ('\n这是唯一一次修订机会。检查初稿的实际输出与代码，重点检查几何是否真正可见、文字是否被挡住、'
                   '是否丢失视觉设计或出现拼接残留，修复明显问题；不需要为了修改而修改。返回完整最终程序。'
                   '\n附件顺序：' + ('第一张是原始设计参考；如有第二张，它是你的初稿。' if arm == 'C' else '如有附件，它是你的初稿。')
                   + '\n初稿程序与说明：\n' + json.dumps(previous, ensure_ascii=False)
                   + '\n本地运行检查（几何是自报，不能代替看图）：\n' + json.dumps(execution, ensure_ascii=False))
    (target / 'prompt.txt').write_text(prompt)
    print('GENERATE', job, arm, stage, 'images', len(images), flush=True)
    try:
        response = client(OUT / 'calls/generation').complete(f'{job}-{arm}-{stage}', prompt,
                    GeneratedProgram, images=images, max_tokens=18000)
        save_record(target / 'response.json', response)
        input_dir = target / 'input'
        input_dir.mkdir(exist_ok=True)
        (input_dir / 'program.py').write_text(response['code'])
        shutil.copy2(folder / 'brief.json', input_dir / 'brief.json')
        if arm == 'C':
            shutil.copy2(folder / 'A/render.png', input_dir / 'design.png')
        status = run_program(input_dir, target / 'output', SOURCE / '.venv', FONT, ROOT / 'scripts/codegen-sandbox.sh')
    except Exception as error:
        status = {'state': 'failed', 'error_type': type(error).__name__, 'error': str(error)[:500], 'render_success': False}
    save_record(status_file, status)
    print('RESULT', job, arm, stage, status.get('state'), status.get('render_success'), flush=True)
    return status


def select_final(job, arm):
    folder = OUT / 'samples' / job / arm
    selection = folder / 'selection.json'
    if selection.exists():
        return
    stages = {stage: read(folder / stage / 'status.json') for stage in ['first', 'refined']}
    selected = next((stage for stage in ['refined', 'first'] if stages[stage].get('render_success')), None)
    result = {'selected': selected, 'fallback_to_first': selected == 'first', 'stages': stages}
    if selected:
        shutil.copy2(folder / selected / 'output/render.png', folder / 'render.png')
        preview(folder / 'render.png', folder / 'vision.png')
    save_record(selection, result)


class Reading(BaseModel):
    label: str
    visual_percent: float | None = Field(ge=0, le=100)


class GeometryReview(BaseModel):
    encoding: str
    readings: list[Reading]
    number_mask_leak: bool
    unreadable: bool
    note: str


class Appearance(BaseModel):
    image_index: int = Field(ge=1, le=2)
    aesthetics: int = Field(ge=1, le=5)
    metaphor_strength: int = Field(ge=1, le=5)
    data_readability: int = Field(ge=1, le=5)
    labels_values_correct: bool
    defects: list[str]


class PairReview(BaseModel):
    images: list[Appearance]
    preferred_image: int | None = Field(ge=1, le=2)
    design_relationship: str
    note: str


def geometry_review(job, arm):
    folder = OUT / 'samples' / job
    target = OUT / 'review' / job / arm
    target.mkdir(parents=True, exist_ok=True)
    if (target / 'result.json').exists():
        return
    if not (folder / arm / 'render.png').exists():
        save_record(target / 'result.json', {'state': 'missing_image'})
        return
    brief = read(folder / 'brief.json')
    ocr_path = target / 'ocr.json'
    if not ocr_path.exists():
        save_record(ocr_path, {'texts': ocr_texts(folder / arm / 'render.png')})
    texts = read(ocr_path)['texts']
    masking = []
    for item in texts:
        copied = dict(item)
        for label in brief['labels']:
            if label.isdigit():
                copied['text'] = copied['text'].replace(label, '_' * len(label))
        masking.append(copied)
    masked, count = mask_numbers(Image.open(folder / arm / 'render.png'), masking)
    masked.save(target / 'masked.png')
    save_record(target / 'mask.json', {'count': count, 'preserved_numeric_category_labels': [label for label in brief['labels'] if label.isdigit()]})
    attached = preview(target / 'masked.png', target / 'vision.png')
    prompt = ('只根据附件实际可见的图形估读各类别的相对数值，最大可见数据载体记为100。'
              '不根据主题常识回忆数据，也不要读取或推断被遮住的数值；只评估最终图形，不知道其制作方式。'
              '若高度/长度编码比长度；面积编码比实际面积，不可把面积误当半径。'
              '说明你判断的编码和起点；无法分辨的类别给null，不要强猜。'
              '若还有可见的数据数值，number_mask_leak=true；年份类别名不算数值泄漏。'
              '类别按输入顺序每个一条：' + json.dumps(brief['labels'], ensure_ascii=False))
    try:
        response = client(OUT / 'calls/review', reviewer=True).complete(f'{job}-{arm}-geometry', prompt,
                    GeometryReview, images=[attached], max_tokens=12000)
        complete = sorted(item['label'] for item in response['readings']) == sorted(brief['labels'])
        metrics = shape_metrics(response['readings'], brief['labels'], brief['values'])
        usable = complete and metrics['n'] == len(brief['labels']) and not response['number_mask_leak'] and not response['unreadable']
        save_record(target / 'result.json', {'state': 'completed', 'review': response, 'metrics': metrics,
                                           'usable': usable, 'evidence': 'single_model_visual_estimate'})
    except Exception as error:
        save_record(target / 'result.json', {'state': 'failed', 'error': str(error)[:500]})
    print('GEOMETRY', job, arm, read(target / 'result.json')['state'], flush=True)


def appearance_review(job, pair, order):
    folder = OUT / 'samples' / job
    target = OUT / 'review' / job / f'pair-{pair}'
    target.mkdir(parents=True, exist_ok=True)
    if (target / 'result.json').exists():
        return
    if any(not (folder / arm / 'render.png').exists() for arm in order):
        save_record(target / 'result.json', {'state': 'missing_image', 'order': order})
        return
    brief = read(folder / 'brief.json')
    prompt = ('附件为同一数据任务的两张候选海报；不知道制作方法。独立判断每张美观、隐喻表现、数据可读性（1差至5好），'
              '核对标签数值并指出明确可见的问题，特别是数据载体不完整、数值被挡住、几何难比较、物件断开或重复残留。'
              '不能因为画面漂亮就忽略缺陷。选整体更适合传达该数据的一张；无明确偏好填null。'
              '描述两图是否保持同一种设计语言及损失了什么，不要假定它们理应相同。'
              '每张一项，image_index严格为1和2。真实数据：' + json.dumps(list(zip(brief['labels'], brief['values'])), ensure_ascii=False)
              + '\n设计目标：' + brief.get('plain_message', brief.get('message', '')))
    save_record(target / 'order.json', {'order': order})
    try:
        response = client(OUT / 'calls/review', reviewer=True).complete(f'{job}-{pair}-appearance', prompt,
                    PairReview, images=[folder / arm / 'vision.png' for arm in order], max_tokens=12000)
        if sorted(item['image_index'] for item in response['images']) != [1, 2]:
            raise ValueError('missing_or_duplicate_image_ratings')
        preferred = order[response['preferred_image'] - 1] if response['preferred_image'] else None
        save_record(target / 'result.json', {'state': 'completed', 'order': order, 'review': response, 'preferred_arm': preferred})
    except Exception as error:
        save_record(target / 'result.json', {'state': 'failed', 'order': order, 'error': str(error)[:500]})
    print('APPEARANCE', job, pair, read(target / 'result.json')['state'], flush=True)


def report():
    rows, sections, summary = [], [], {'samples': [], 'request_counts': {}}
    for job in JOBS:
        folder = OUT / 'samples' / job
        brief = read(folder / 'brief.json')
        cards = []
        sample = {'job_id': job, 'arms': {}, 'pairs': {}}
        contact = Image.new('RGB', (1050, 565), '#eeeeee')
        drawer = ImageDraw.Draw(contact)
        for index, arm in enumerate(['A', 'B', 'C']):
            path = folder / arm / 'render.png'
            stats = {'available': path.exists()}
            if arm != 'A' and (folder / arm / 'selection.json').exists():
                stats['selection'] = read(folder / arm / 'selection.json')
            review_path = OUT / 'review' / job / arm / 'result.json'
            if review_path.exists():
                stats['geometry_review'] = read(review_path)
            sample['arms'][arm] = stats
            geometry = stats.get('geometry_review', {})
            mae = geometry.get('metrics', {}).get('mae') if geometry.get('usable') else None
            stage = '存档原图' if arm == 'A' else stats.get('selection', {}).get('selected') or '未成图'
            rows.append(f'| {job} | {arm} | {stage} | {mae if mae is not None else "缺失/不可用"} |')
            if path.exists():
                thumb = preview(path, folder / arm / 'preview.jpg', 525)
                relative = thumb.relative_to(OUT).as_posix()
                link = path.relative_to(OUT).as_posix()
                cards.append(f'<figure><figcaption>{arm}: {html.escape(str(stage))}</figcaption><a href="{link}"><img loading="lazy" width="350" src="{relative}"></a></figure>')
                with Image.open(thumb) as image:
                    image.thumbnail((340, 510))
                    contact.paste(image, (index * 350 + 5, 32))
                drawer.text((index * 350 + 8, 8), arm, fill='black')
        contact.save(folder / 'comparison.jpg', quality=85)
        for pair in ['AC', 'BC']:
            path = OUT / 'review' / job / f'pair-{pair}/result.json'
            if path.exists():
                sample['pairs'][pair] = read(path)
        summary['samples'].append(sample)
        sections.append(f'<section><h2>{html.escape(brief.get("metric",job))}</h2><p>{html.escape(job)}</p><div class="row">{"".join(cards)}</div></section>')
    for kind in ['generation', 'review']:
        calls = [read(path) for path in sorted((OUT / 'calls' / kind).glob('*.json'))] if (OUT / 'calls' / kind).exists() else []
        summary['request_counts'][kind] = {'total': len(calls), 'completed': sum(item['state'] == 'completed' for item in calls),
                                           'states': [item['state'] for item in calls],
                                           'offline_recovered': sum(bool(item.get('recovery')) for item in calls),
                                           'calls_with_usage': sum(bool(item.get('usage')) for item in calls),
                                           'latency_s': round(sum(item.get('latency_s', 0) for item in calls), 2),
                                           'reported_total_tokens': sum(item.get('usage', {}).get('total_tokens', 0) for item in calls)}
    save_record(OUT / 'summary.json', summary)
    lines = ['# v21：VLM 动态编程小规模验证', '', '日期：2026-11-30。两例存档设计，新流程试验，不代表泛化结论。', '',
             '先读[结果解读](interpretation.md)；[图片对照](review.html)；[模型生成代码入口](README.md)。', '',
             'A=原始生图；B=数据与要求→VLM代码；C=相同输入加A参考图→VLM代码。B/C均各一次初稿和一次看图修订。没有人工修改模型输出的绘图代码。', '',
             '## 最终图片遮数估读', '', '| 样例 | 组别 | 最终版本 | MAE（百分点，越低越好） |', '|---|---|---|---|', *rows, '',
             'MAE来自单次独立模型估读，缺失/泄漏不算通过；程序自报几何不作最终准确性证据。', '', '## 外观配对预评', '',
             '以下保留模型原始判断，不等于最终结论。风电BC评审把“二十年”误读为“三十年”；其偏好理由不可靠，详见[evaluation-audit.json](evaluation-audit.json)。', '']
    for sample in summary['samples']:
        for pair, result in sample['pairs'].items():
            lines.append(f'- {sample["job_id"]} {pair}: {result.get("state")}; 偏好 {result.get("preferred_arm") or "无/缺失"}。')
            if result.get('review'):
                lines.append('  ' + result['review']['note'])
    lines += ['', '## 调用与限制', '', '```json', json.dumps(summary['request_counts'], ensure_ascii=False, indent=2), '```', '',
              '首次与修订稿、全部代码、提示词、模型说明、执行日志和评审失败均保留。查看各样例B/C的selection.json确认是否回退。',
              '两例为有目的选择的既有设计；未收集人工盲评。本次两例C均自行选择完整重绘、未复用原图像素，素材提取和组合的效果尚未检验；历史A与B/C总成本不等。',
              '风电原图1199×1312，B/C统一1024×1536，A/C外观差异还受画幅影响。',
              '8份程序中1份由已保存的HTTP200回答离线恢复结构；没有修改代码或重发请求。生成token用量只覆盖7/8次，评审用量只覆盖收到正常回答的8/10次，不是完整账单。',
              '剩余评审的输出额度在出现明确推理token耗尽错误后提高至12000。见[恢复说明](recovery/README.md)，原始失败记录和初始实现均保留。']
    (OUT / 'report.md').write_text('\n'.join(lines) + '\n')
    (OUT / 'review.html').write_text('<!doctype html><meta charset="utf-8"><title>v21 VLM生成绘图程序</title><style>body{font-family:sans-serif;max-width:1140px;margin:24px auto;background:#f5f4ef}section{margin:36px 0}.row{display:flex;gap:12px;flex-wrap:wrap}figure{margin:0}img{max-width:100%;height:auto}figcaption{padding:12px}</style><h1>VLM动态生成绘图程序：两例验证</h1><p>A：生图原稿；B：仅数据与要求；C：数据、要求与原稿。每组点击缩略图查看全图。每次只需查看一例。</p><p>这是公开组别的开发查看页，不是已完成的人工盲评。</p>' + ''.join(sections))


def validate():
    verify_inputs()
    checks = {'inputs_unchanged': True, 'model_code_unmodified': [], 'B_has_no_reference_image': [],
              'remote_images': [], 'implementation_snapshot_unchanged': {}}
    manifest = read(OUT / 'manifest.json')
    for relative, digest in manifest['implementation'].items():
        checks['implementation_snapshot_unchanged'][relative] = sha256(OUT / 'implementation' / relative) == digest
    for job in JOBS:
        for arm in ['B', 'C']:
            for stage in ['first', 'refined']:
                target = OUT / 'samples' / job / arm / stage
                if (target / 'response.json').exists():
                    checks['model_code_unmodified'].append({'sample': job, 'arm': arm, 'stage': stage,
                        'equal': (target / 'input/program.py').read_text() == read(target / 'response.json')['code']})
                if arm == 'B':
                    checks['B_has_no_reference_image'].append(not (target / 'input/design.png').exists())
    for path in sorted((OUT / 'calls').rglob('*.json')):
        record = read(path)
        images = record.get('request', {}).get('images', [])
        sizes = []
        for item in images:
            with Image.open(item['path']) as image:
                sizes.append(list(image.size))
        checks['remote_images'].append({'request': str(path.relative_to(OUT)), 'count': len(images),
                                       'sizes': sizes, 'valid': len(images) <= 2 and all(max(size) <= 1200 for size in sizes)})
    save_record(OUT / 'validation.json', checks)
    hashes = {str(path.relative_to(OUT)): sha256(path) for path in sorted(OUT.rglob('*'))
              if path.is_file() and path.name != 'artifacts-sha256.json'}
    save_record(OUT / 'artifacts-sha256.json', {'files': hashes})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'generate', 'review', 'report', 'all'])
    args = parser.parse_args()
    prepare()
    verify_inputs()
    if args.stage in ['all', 'generate']:
        for index, job in enumerate(JOBS):
            for arm in (['B', 'C'] if index % 2 == 0 else ['C', 'B']):
                for stage in ['first', 'refined']:
                    generate_one(job, arm, stage)
                select_final(job, arm)
                report()
    if args.stage in ['all', 'review']:
        for index, job in enumerate(JOBS):
            for arm in ['A', 'B', 'C']:
                geometry_review(job, arm)
                report()
            for pair_index, pair in enumerate(['AC', 'BC']):
                order = list(pair) if (index + pair_index) % 2 == 0 else list(reversed(pair))
                appearance_review(job, pair, order)
                report()
    report()
    validate()
    print('Report:', OUT / 'report.md', flush=True)


if __name__ == '__main__':
    main()
