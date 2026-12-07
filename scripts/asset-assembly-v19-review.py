"""对三张开发样例进行描述性预评，并生成可检查的对照页。"""
from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.image_api import save_record
from chartmeta.screen import mask_numbers, ocr_texts, shape_metrics
from chartmeta.vision_api import VisionJSONClient

spec = importlib.util.spec_from_file_location('asset_runner', ROOT / 'scripts/asset-assembly-v19.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
OUT = runner.OUT


def review_image(source):
    target = source.with_name(source.stem + '.review.png')
    with Image.open(source) as original:
        preview = original.convert('RGB')
        preview.thumbnail((1200, 1200))
        preview.save(target, optimize=True)
    return target


class Reading(BaseModel):
    label: str
    visual_percent: float | None = Field(ge=0, le=100)


class Geometry(BaseModel):
    encoding: str
    readings: list[Reading]
    number_mask_leak: bool
    note: str


class Appearance(BaseModel):
    image_index: int = Field(ge=1, le=2)
    aesthetics: int = Field(ge=1, le=5)
    labels_values_correct: bool
    defects: list[str]


class Pair(BaseModel):
    images: list[Appearance]
    identity_preserved: bool
    preferred_image: int | None = Field(ge=1, le=2)
    note: str


def prepare():
    for job in runner.JOBS:
        folder = OUT / 'samples' / job
        for arm in ['A', 'C']:
            image_path = folder / arm / 'raw.png'
            if not image_path.exists():
                raise ValueError('Missing output: ' + str(image_path))
            target = folder / arm / 'evaluation'
            target.mkdir(exist_ok=True)
            if (target / 'mask.json').exists():
                continue
            texts = runner.read(folder / 'A/ocr.json')['ocr'] if arm == 'A' else ocr_texts(image_path)
            save_record(target / 'ocr.json', {'ocr': texts})
            masked, count = mask_numbers(Image.open(image_path), texts)
            masked.save(target / 'masked.png')
            save_record(target / 'mask.json', {'masked_spans': count, 'source_sha256': runner.sha(image_path)})


def review_task(task, retry_502=False):
    job, arm = task
    folder = OUT / 'samples' / job
    settings, key = runner.config()
    settings['vlm']['model'] = 'deepseek/deepseek-v4-pro'
    call_folder = OUT / 'calls/review'
    previous = call_folder / (job + '-' + arm + '.json')
    if retry_502 and previous.exists():
        record = runner.read(previous)
        if record.get('state') == 'rejected' and record.get('http_status') == 502:
            call_folder = OUT / 'calls/review-retry-1'
    client = VisionJSONClient(settings['vlm'], key, call_folder)
    brief = runner.read(folder / 'brief.json')
    if arm == 'pair':
        order = ['A', 'C'] if int(hashlib.sha256(job.encode()).hexdigest(), 16) % 2 else ['C', 'A']
        images = [review_image(folder / item / 'raw.png') for item in order]
        prompt = ('比较两张海报，不知道它们由什么方法制作。分别按1至5分评价整体美观，列出拼接、'
                  '物件变形、断开连接、残留影子、透视等实际缺陷；检查类别与印出数值是否对应。'
                  '不要仅因为图形高度变化就判定美观变差。判断两图的设计素材身份是否保留，'
                  '选择更好看的图片编号1或2；相当填null。只作描述性预评。数据：'
                  + json.dumps(list(zip(brief['labels'], brief['values'])), ensure_ascii=False))
        example = {'images': [{'image_index': index, 'aesthetics': 3, 'labels_values_correct': True,
                              'defects': []} for index in [1, 2]], 'identity_preserved': True,
                   'preferred_image': None, 'note': '填写判断依据'}
        result = client.complete(job + '-pair', prompt, Pair, images=images,
                                 max_tokens=12000, example=json.dumps(example, ensure_ascii=False))
        if sorted(item['image_index'] for item in result['images']) != [1, 2]:
            raise ValueError('invalid_pair_indices')
        save_record(folder / 'pair-review.json', {'order': order, 'result': result})
    else:
        target = folder / arm / 'evaluation'
        prompt = ('图中数字已故意遮住。只观察最终成图的数据形状，按最大类别为100估读各类别相对比例。'
                  '金币只看金币堆，不含顶部地标；水位只看液体高度，不看食物和容器总高；'
                  '灯杆从各自底部到杆顶，不把光晕计入高度。说明透视、遮挡或极小形状造成的不确定性。'
                  '能估读就填visual_percent；无法找到边界才填null。缺少印出的数字不是无法估读的理由。'
                  '不得用常识猜真实数据。number_mask_leak仅指还能看到数据数值；年份不算。类别：'
                  + json.dumps(brief['labels'], ensure_ascii=False))
        example = {'encoding': '说明实际编码', 'readings': [{'label': label, 'visual_percent': None}
                   for label in brief['labels']], 'number_mask_leak': False, 'note': '填写判断依据'}
        geometry = client.complete(job + '-' + arm, prompt, Geometry,
                                   images=[review_image(target / 'masked.png')],
                                   max_tokens=12000, example=json.dumps(example, ensure_ascii=False))
        complete = sorted(item['label'] for item in geometry['readings']) == sorted(brief['labels'])
        metrics = shape_metrics(geometry['readings'], brief['labels'], brief['values'])
        valid = complete and metrics['n'] == len(brief['labels']) and not geometry['number_mask_leak']
        save_record(target / 'result.json', {'geometry': geometry, 'metrics': metrics,
                                           'usable_estimates': valid, 'status': 'model_preliminary'})
    print('Reviewed', job, arm, flush=True)


def guarded(task, retry_502=False):
    try:
        review_task(task, retry_502=retry_502)
        return True
    except Exception as error:
        error_folder = OUT / 'review-errors'
        error_folder.mkdir(parents=True, exist_ok=True)
        save_record(error_folder / ('-'.join(task) + '.json'),
                    {'error': type(error).__name__, 'message': str(error)[:300]})
        print('Review unavailable', task, type(error).__name__, flush=True)
        return False


def report():
    rows, sections, metrics_rows = [], [], []
    notes_path = OUT / 'inspection.json'
    notes = runner.read(notes_path) if notes_path.exists() else {}
    contact = Image.new('RGB', (1120, 620 * len(runner.JOBS)), '#e8e8e8')
    draw = ImageDraw.Draw(contact)
    arm_names = {'A': 'A：原设计稿', 'B': 'B：模型直接编辑', 'C': 'C：代码素材组装'}
    for index, job in enumerate(runner.JOBS):
        folder = OUT / 'samples' / job
        panels = []
        summary = {'job_id': job, 'B': 'unavailable', 'C': runner.read(folder / 'C/status.json')}
        summary['review_errors'] = {}
        for task_arm in ['A', 'C', 'pair']:
            error_path = OUT / 'review-errors' / (job + '-' + task_arm + '.json')
            if error_path.exists():
                summary['review_errors'][task_arm] = runner.read(error_path)
        values = {}
        for column, arm in enumerate(['A', 'B', 'C']):
            image = folder / arm / 'raw.png'
            draw.text((column * 370 + 10, index * 620 + 8), f'{arm} / {job}', fill='black')
            if image.exists():
                preview = Image.open(image).convert('RGB')
                preview.thumbnail((360, 570))
                contact.paste(preview, (column * 370 + 10, index * 620 + 35))
                relative = image.relative_to(OUT).as_posix()
                preview_path = image.with_name('preview.jpg')
                preview.save(preview_path, quality=85)
                preview_relative = preview_path.relative_to(OUT).as_posix()
                panels.append(f'<div><b>{arm_names[arm]}</b><a href="{relative}"><img loading="lazy" '
                              f'src="{preview_relative}"></a></div>')
            else:
                draw.text((column * 370 + 20, index * 620 + 220), 'B unavailable: no image returned', fill='black')
                panels.append('<div><b>B：模型直接编辑</b><p>接口未返回图片，不能比较。</p></div>')
            result_path = folder / arm / 'evaluation/result.json'
            if result_path.exists():
                result = runner.read(result_path)
                summary[arm + '_evaluation'] = result
                values[arm] = str(result['metrics']['mae']) if result['usable_estimates'] else '不可用'
            elif arm in summary['review_errors']:
                values[arm] = '评审失败'
        pair_path = folder / 'pair-review.json'
        pair = runner.read(pair_path) if pair_path.exists() else None
        summary['pair_review'] = pair
        summary['inspection'] = notes.get(job, [])
        aesthetics = {}
        if pair:
            for item in pair['result']['images']:
                aesthetics[pair['order'][item['image_index'] - 1]] = item['aesthetics']
        elif 'pair' in summary['review_errors']:
            aesthetics = {'A': '评审失败', 'C': '评审失败'}
        metrics_rows.append(f'| {job} | {values.get("A", "待评")} | {values.get("C", "待评")} | '
                            f'{aesthetics.get("A", "待评")} / {aesthetics.get("C", "待评")} |')
        details = html.escape(json.dumps(summary, ensure_ascii=False, indent=2))
        sections.append(f'<section><h2>{html.escape(job)}</h2><div class="panels">{"".join(panels)}</div>'
                        f'<p>{html.escape("；".join(notes.get(job, [])))}</p>'
                        f'<a href="samples/{job}/C/scene.json">场景与素材索引</a> · '
                        f'<a href="samples/{job}/C/layout.json">数据布局</a>'
                        f'<details><summary>逐图记录与预评</summary><pre>{details}</pre></details></section>')
        rows.append(summary)
    completed_readings = sum(arm + '_evaluation' in row for row in rows for arm in ['A', 'C'])
    completed_pairs = sum(row['pair_review'] is not None for row in rows)
    contact.save(OUT / 'comparison.jpg', quality=90)
    save_record(OUT / 'summary.json', {'date': '2026-11-30', 'scope': 'three_seen_development_samples',
                                      'comparison_complete': False, 'human_evaluation': 'pending', 'samples': rows})
    (OUT / 'review.html').write_text('<!doctype html><meta charset="utf-8"><title>素材组装开发试验</title>'
        '<style>body{font-family:sans-serif;margin:24px;background:#eee}.panels{display:flex;gap:12px}'
        '.panels>div{flex:1;min-width:0;background:white;padding:8px}img{width:100%}pre{white-space:pre-wrap}'
        'section{margin-bottom:32px}@media(max-width:700px){.panels{flex-direction:column}}'
        '</style><h1>原图 / 模型编辑 / 代码素材组装</h1>'
        '<p>三张已看过的开发样例。B 无图片输出，完整对比尚未成立。模型预评不是人工结论；'
        '布局参数准确不代表最终视觉准确。点击图片看原尺寸。</p>'
        '<p><a href="report.md">结果报告</a> · <a href="summary.json">结构化结果</a> · '
        '<a href="comparison.jpg">缩略总览</a></p>'
        f'<p>遮数估读完成 {completed_readings}/6；外观对比完成 {completed_pairs}/3。</p>' + ''.join(sections))
    (OUT / 'report.md').write_text('# 素材组装开发试验（2026-11-30）\n\n'
        '本轮完成三张已看过样例的 A/C 开发验证。B 接口没有返回图片，不能声称优于模型编辑。'
        '思路库固定，未重做上游实验。\n\n'
        'A 为原设计稿；B 为同稿的模型编辑；C 为分割素材、按数据计算高度、独立移动装饰并合成。'
        'C 仍使用局部纹理伸缩，新增的是分层与跟随关系，不是完整场景重建。\n\n'
        f'评审完成度：单图遮数估读 {completed_readings}/6，成对外观预评 {completed_pairs}/3。'
        '接口等错误显示“评审失败”，尚未完成显示“待评”；有结果但数值泄露、类别不全或不能估读时显示“不可用”。'
        'MAE 是各类估读百分比与输入数据相对最大值百分比的平均绝对误差，越低越好。\n\n'
        '| 样例 | A 遮数估读 MAE（百分点） | C 遮数估读 MAE（百分点） | A / C 美观（1–5） |\n'
        '|---|---:|---:|---:|\n' + '\n'.join(metrics_rows) + '\n\n'
        '预评使用 DeepSeek Pro：各图独立遮数估读；美观成对评审，顺序按样例哈希固定，'
        '不告知制作方法。请求串行执行，每次至多两张图，评审图片长边不超过1200像素。'
        '没有人工盲评、重复评审或显著性检验。不得把3张开发图推广为总体效果。\n\n'
        '水位原图的首轮估读遇到 HTTP 502，保留原记录后限次重试，仍返回502；'
        '未将缺失评审当作合格或零误差。请求和重试分别保存在 calls/review 与 calls/review-retry-1。\n\n'
        '## 开发观察与下一步\n\n'
        '金币样例较好保留了设计与独立地标；水位样例存在旧边界残留；灯杆样例出现明显断裂。'
        '这些观察说明，保留素材可以减少重新绘制造成的风格变化，但当前分层和合成还不能稳定保住画面。'
        '本轮不能证明“生图模型＋代码”优于原图或模型编辑。\n\n'
        '下一次开发应先解决旧载体及光影的清除、液体与玻璃边界的分离、灯杆与灯头及连线的连接关系；'
        '改动后的输出应另建版本，与本轮首次输出分开记录。补齐可用的 B 编辑入口后，'
        '再用未参与开发的样例比较最终图片准确性与美观。\n\n'
        + '\n'.join(f'## {job}\n\n' + '\n'.join('- ' + text for text in notes.get(job, []))
                    for job in runner.JOBS)
        + '\n\n## 编辑接口限制\n\n'
        '第一张真实编辑请求 HTTP 200，但没有 image_generation_call 图像结果，'
        '返回内容表示没有可调用的图片编辑工具。其余两张未重复请求。'
        '这说明当前所测路由未提供所需能力，不能据此判定所有模型或平台均不支持编辑。\n\n'
        '原请求见第一张的 B/request.json；未以文本重新生图冒充编辑基线。\n\n'
        '查看 review.html 或 comparison.jpg；每张 C/scene.json 与透明素材支持无模型重渲染。'
        '源数据沿用已有 brief，未在本轮核验外部数据集；比例准确指相对于该输入数据。\n')
    validation_path = OUT / 'local-validation.json'
    if validation_path.exists():
        validation = runner.read(validation_path)
        with (OUT / 'report.md').open('a') as handle:
            handle.write('\n## 本地验证\n\n'
                         f'相关单元测试通过 {validation["tests"]["passed"]} 项。'
                         '各图的源图片与数据哈希、场景重渲染像素一致性结果见 local-validation.json。'
                         '这些仅检验数据留存与渲染可复现性，不替代最终图像评审。\n')
    snapshot = OUT / 'implementation'
    for relative in ['scripts/asset-assembly-v19.py', 'scripts/asset-assembly-v19-review.py',
                     'src/chartmeta/assembly.py', 'src/chartmeta/correct.py',
                     'src/chartmeta/screen.py', 'src/chartmeta/vision_api.py', 'src/chartmeta/image_api.py',
                     'tests/test_chart_asset_assembly.py', 'tests/test_asset_assembly_review.py',
                     'docs/59-asset-assembly-pilot.md']:
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)
    hashes = {path.relative_to(OUT).as_posix(): runner.sha(path) for path in sorted(OUT.rglob('*'))
              if path.is_file() and path.name != 'artifacts-sha256.json' and path.suffix != '.log'}
    save_record(OUT / 'artifacts-sha256.json', hashes)
    print('Report:', OUT / 'review.html', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'review', 'report'])
    parser.add_argument('--retry-502', action='store_true', help='Retry recorded HTTP 502 once in a separate call folder.')
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare()
    elif args.stage == 'report':
        report()
    else:
        tasks = [(job, arm) for job in runner.JOBS for arm in ['A', 'C', 'pair']]
        if not guarded(tasks[0], retry_502=args.retry_502):
            report()
            raise SystemExit('Reviewer probe failed; remaining calls stopped.')
        results = [guarded(task, retry_502=args.retry_502) for task in tasks[1:]]
        print('Completed', 1 + sum(results), '/', len(tasks), flush=True)
        report()


if __name__ == '__main__':
    main()
