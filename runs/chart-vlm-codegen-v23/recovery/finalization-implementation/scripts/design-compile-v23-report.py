from __future__ import annotations

import html
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.image_api import save_record
from chartmeta.screen import ocr_texts

OUT = ROOT / 'runs/chart-vlm-codegen-v23'
BASELINE = ROOT / 'runs/chart-vlm-codegen-v22'
PREVIEW_MAX_BYTES = 200 * 1024


def bounded_preview(source, destination, limit=960):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() == destination.resolve():
        raise ValueError('preview_must_preserve_source')
    with Image.open(source) as original:
        image = original.convert('RGB')
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    while True:
        for quality in [85, 75, 65]:
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=quality, optimize=True)
            if buffer.tell() <= PREVIEW_MAX_BYTES:
                destination.write_bytes(buffer.getvalue())
                return destination
        image = image.resize((max(1, image.width * 3 // 4), max(1, image.height * 3 // 4)), Image.Resampling.LANCZOS)


def finalize_acceptance(summary, inspections):
    for sample in summary['jobs']:
        folder = OUT / 'samples' / sample['job']
        plan = read(folder / 'plan/revised/response.json')
        sample['asset_acceptance_eligible'] = plan['ready_for_codegen']
        sample['visual_review'] = inspections.get(sample['job'], {})
        sample['accepted'] = next((stage for stage in sample['engineering_qualified']
                                   if plan['ready_for_codegen'] and sample['visual_review'].get(stage, {}).get('visual_pass')), None)
    return summary


def read(path):
    return json.loads(path.read_text())


def main():
    summary = read(OUT / 'summary.json')
    inspections = read(OUT / 'inspection.json') if (OUT / 'inspection.json').exists() else {}
    finalize_acceptance(summary, inspections)
    save_record(OUT / 'summary.json', summary)
    preview_records = []
    page = ['<!doctype html><meta charset="utf-8"><title>v23 素材编译验证</title>',
            '<style>body{font:16px sans-serif;margin:24px;background:#eee}.row{display:flex;gap:14px}figure{margin:0;flex:1;min-width:0}img{width:100%;max-width:420px}pre{white-space:pre-wrap}.status{background:white;padding:12px}</style>',
            '<h1>v23 素材编译验证</h1><p>原图 / v22 / v23诊断候选。候选不等于通过验收。缩略图长边≤960像素、单张≤200 KiB，懒加载；点击查看原尺寸。</p>']
    report = ['# v23 工程结果', '', '成图质量需结合 inspection.json；工程通过不等于图片质量合格。', '']
    for sample in summary['jobs']:
        job = sample['job']
        folder = OUT / 'samples' / job
        candidate = sample['candidate']
        report += [f'## {job}', '', f'展示候选：{candidate}；工程通过：{sample["engineering_qualified"]}；最终接受：{sample["accepted"]}。', '']
        page.append(f'<h2>{html.escape(job)}</h2><p class="status">工程通过：{html.escape(str(sample["engineering_qualified"]))}；接受：{html.escape(str(sample["accepted"]))}</p><div class="row">')
        images = []
        sources = [('A', folder / 'A/render.png'), ('v22', BASELINE / 'samples' / job / 'C/render.png')]
        sources += [(stage, folder / 'code' / stage / 'output/render.png') for stage in ['first', 'refined']
                    if sample['statuses'].get(stage, {}).get('render_success')]
        for name, source in sources:
            if not source.exists():
                continue
            destination = folder / 'gallery' / (name + '.jpg')
            thumbnail = bounded_preview(source, destination, 640)
            with Image.open(thumbnail) as opened:
                image = opened.copy()
            preview_records.append({'path': str(thumbnail.relative_to(OUT)), 'size': list(image.size), 'bytes': thumbnail.stat().st_size})
            images.append((name, image))
            if name == 'v22':
                full_link = '../chart-vlm-codegen-v22/samples/' + job + '/C/render.png'
            else:
                full_link = str(source.relative_to(OUT))
            page.append(f'<figure><figcaption>{name}</figcaption><a href="{full_link}"><img loading="lazy" src="{thumbnail.relative_to(OUT)}"></a></figure>')
        page.append('</div>')
        page.append('<p>资产验收资格：' + html.escape(str(sample['asset_acceptance_eligible'])) + '；以下为助手非盲缩略图观察。</p>')
        for stage, inspection in sample['visual_review'].items():
            page.append('<p>' + html.escape(stage + '：' + '；'.join(inspection.get('notes', []))) + '</p>')
        sheet = Image.new('RGB', (sum(image.width for _, image in images), 665), 'white')
        draw = ImageDraw.Draw(sheet)
        offset = 0
        for name, image in images:
            draw.text((offset + 4, 4), name, fill='black')
            sheet.paste(image, (offset, 25))
            offset += image.width
        sheet.save(folder / 'comparison.png')
        comparison = bounded_preview(folder / 'comparison.png', folder / 'comparison.jpg')
        with Image.open(comparison) as opened:
            preview_records.append({'path': str(comparison.relative_to(OUT)), 'size': list(opened.size), 'bytes': comparison.stat().st_size})
        for stage in ['first', 'refined']:
            target = folder / 'code' / stage
            if not (target / 'status.json').exists():
                continue
            status = read(target / 'status.json')
            report.append(f'- {stage}：执行{status.get("state")}，成图{status.get("render_success")}。')
            for original in [target / 'output/render.png', folder / 'verification' / stage / 'half_max/output/render.png',
                             folder / 'verification' / stage / 'reversed/output/render.png']:
                if not original.exists():
                    continue
                ocr_path = original.parent / 'ocr.json'
                if not ocr_path.exists():
                    try:
                        save_record(ocr_path, {'texts': ocr_texts(original), 'evidence': 'OCR_diagnostic_not_ground_truth'})
                    except Exception as error:
                        save_record(ocr_path, {'error': str(error)[:300]})
            if (target / 'audit.json').exists():
                audit = read(target / 'audit.json')
                report.append(f'  工程检查：{audit["structural_pass"]}；错误：{audit["errors"]}。')
            inspection = sample['visual_review'].get(stage)
            if inspection:
                report.append('  助手缩略图观察（非盲评）：' + '；'.join(inspection.get('notes', [])))
        for relative, title in [('assets/first/sheet.png', '初次资产'), ('assets/revised/sheet.png', '修订资产'),
                                ('assets/revised/mask-overlay.png', '分割遮罩'),
                                (f'verification/{candidate}/half_max/preview.png', '最大值减半'),
                                (f'verification/{candidate}/reversed/preview.png', '数值逆序')]:
            path = folder / relative
            if path.exists():
                page.append(f'<p><a href="{path.relative_to(OUT)}">{title}</a></p>')
        report.append('')
    completed = [call for call in summary['calls'] if call['state'] == 'completed']
    tokens = sum((call.get('usage') or {}).get('total_tokens', 0) for call in completed)
    seconds = sum(call.get('latency_s') or 0 for call in summary['calls'])
    report += [f'远端调用：{len(summary["calls"])}次，客户端标记完成{len(completed)}次；已记录tokens下界：{tokens}（schema失败请求未记录用量）；请求延迟合计：{seconds:.3f}秒。',
               '', '资产分割和LaMa修复为本地CPU执行；没有新增生图或付费独立评审。']
    save_record(OUT / 'preview-validation.json', {'max_long_edge': 960, 'max_bytes': PREVIEW_MAX_BYTES,
                'view_images_per_call': 1, 'images': preview_records,
                'valid': all(max(item['size']) <= 960 and item['bytes'] <= PREVIEW_MAX_BYTES for item in preview_records)})
    (OUT / 'review.html').write_text('\n'.join(page))
    (OUT / 'engineering-report.md').write_text('\n'.join(report))


if __name__ == '__main__':
    main()
