import base64
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/editable-design-v27'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []

    def handle_starttag(self, tag, attributes):
        if tag == 'img':
            self.images.append(dict(attributes))


def main():
    manifest = read(OUT / 'manifest.json')
    mismatches = [relative for relative, digest in manifest['frozen_files'].items() if sha(ROOT / relative) != digest]
    if mismatches:
        raise ValueError(mismatches)
    selected = read(OUT / 'selection.json')['selected']
    folder = OUT / selected / 'output'
    parser = Assets()
    parser.feed((folder / 'index.html').read_text())
    lineage = []
    for item in parser.images:
        category = item.get('data-category')
        encoded = item['src'].split(',', 1)[1]
        image = Image.open(io.BytesIO(base64.b64decode(encoded))).convert('RGBA')
        image = image.crop(image.getbbox())
        source_path = OUT / 'assets' / category.lower() / 'cropped.png'
        with Image.open(source_path) as source:
            source = source.convert('RGBA')
            same = source.size == image.size and source.tobytes() == image.tobytes()
        lineage.append({'layer': item.get('data-layer-id'), 'category': category, 'visible_source_pixels_equal': same})
    requests = []
    for path in sorted(list((OUT / 'calls').glob('*.json')) + list(OUT.glob('concept/request.json')) + list(OUT.glob('assets/*/request.json'))):
        record = read(path)
        requests.append({'path': str(path.relative_to(OUT)), 'state': record.get('state'), 'http_status': record.get('http_status'), 'endpoint': record.get('endpoint', record.get('request', {}).get('endpoint')), 'model': record.get('requested_model', record.get('request', {}).get('model')), 'usage': record.get('usage'), 'latency_s': record.get('latency_s')})
    previews = []
    for path in sorted(OUT.rglob('*.jpg')):
        with Image.open(path) as image:
            previews.append({'path': str(path.relative_to(OUT)), 'size': list(image.size), 'bytes': path.stat().st_size})
    actual_sizes = {}
    for path in [OUT / 'concept/raw.png', OUT / 'assets/solar/raw.png', OUT / 'assets/wind/raw.png', folder / 'render.png']:
        with Image.open(path) as image:
            actual_sizes[str(path.relative_to(OUT))] = list(image.size)
    program = read(OUT / ('revised-program.json' if selected == 'revised' else 'program.json'))
    result = {
        'kind': 'single_case_mechanism_reproduction_not_paper_benchmark',
        'selected': selected,
        'frozen_files_checked': len(manifest['frozen_files']),
        'frozen_files_mismatched': mismatches,
        'program_exactly_from_model': (OUT / selected / 'input/program.py').read_text() == program['python_source'],
        'original': read(folder / 'browser-audit.json'),
        'counterfactual': read(OUT / 'counterfactual/output/browser-audit.json'),
        'replay_html_identical': sha(folder / 'index.html') == sha(OUT / 'replay/output/index.html'),
        'replay_png_identical': sha(folder / 'render.png') == sha(OUT / 'replay/output/render.png'),
        'counterfactual_png_changed': sha(folder / 'render.png') != sha(OUT / 'counterfactual/output/render.png'),
        'asset_lineage': lineage,
        'image_model_reference_inputs': 0,
        'requests': requests,
        'request_count': len(requests),
        'reported_total_tokens': sum((record['usage'] or {}).get('total_tokens', 0) for record in requests),
        'missing_usage': [record['path'] for record in requests if record['usage'] is None],
        'cost': None,
        'native_sizes': actual_sizes,
        'previews': previews,
        'preview_valid': all(max(item['size']) <= 900 and item['bytes'] <= 204800 for item in previews),
        'internal_model_review': read(OUT / 'review.json'),
        'editor_smoke': read(OUT / 'editor-smoke.json') if (OUT / 'editor-smoke.json').exists() else None,
        'human_blind_review': 'not_run',
        'superiority_to_direct_generation': 'not_tested',
        'assistant_visual_check': {'original': {'Solar': 6, 'Wind': 4}, 'counterfactual': {'Solar': 3, 'Wind': 7}, 'scope': 'nonblind_manual_preview_inspection_not_independent_human_evaluation'},
    }
    (OUT / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    page = ['<!doctype html><html lang="zh"><meta charset="utf-8"><title>Editable Visual Design v27</title><style>body{font:16px sans-serif;max-width:1100px;margin:32px auto;background:#f5f1e8;color:#24313c}section{display:flex;gap:20px;flex-wrap:wrap}figure{margin:12px 0;max-width:480px}img{width:100%;height:auto}p{line-height:1.6}</style><h1>文字生素材 → 模型代码拼装</h1><p>单例机制复现：Solar 6 / Wind 4；换数据后3 / 7。构想图不是预算匹配的对照。图片均为≤900px/200KiB预览。</p>', f'<p><a href="report.md">完整报告</a> · <a href="sources/research.md">论文核对</a> · <a href="{selected}/output/editor.html">打开可编辑版本</a> · <a href="summary.json">验证记录</a></p><section>']
    for label, path in [('生成的视觉构想（不交付其像素）', 'concept/preview.jpg'), ('模型代码拼装：6与4', f'{selected}/output/preview.jpg'), ('同代码换数据：3与7', 'counterfactual/output/preview.jpg'), ('独立生成太阳能板素材', 'assets/solar/asset.preview.jpg'), ('独立生成风机素材', 'assets/wind/asset.preview.jpg')]:
        page.append(f'<figure><figcaption>{label}</figcaption><img loading="lazy" src="{path}"></figure>')
    page.append('</section></html>')
    (OUT / 'review.html').write_text('\n'.join(page))
    print(json.dumps({'requests': result['request_count'], 'tokens': result['reported_total_tokens'], 'frozen_files': result['frozen_files_checked'], 'previews': len(previews), 'preview_valid': result['preview_valid'], 'asset_instances_preserved': sum(item['visible_source_pixels_equal'] for item in lineage), 'replay_equal': result['replay_png_identical']}))


if __name__ == '__main__':
    main()
