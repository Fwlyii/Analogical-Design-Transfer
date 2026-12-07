"""对可用成图统一遮数估读与视觉预评；缺失 B 时不宣称三组比较完成。"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.image_api import save_record
from chartmeta.screen import mask_numbers, ocr_texts, shape_metrics
from chartmeta.vision_api import VisionJSONClient

spec = importlib.util.spec_from_file_location('v18_runner', ROOT / 'scripts/code-value-v18.py')
runner = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = runner
spec.loader.exec_module(runner)
OUT = runner.OUT
RETRY_FORMAT = False
RETRY_TRANSPORT = False


class Reading(BaseModel):
    label: str
    visual_percent: float | None = Field(ge=0, le=100)


class Geometry(BaseModel):
    encoding: str
    readings: list[Reading]
    readable: bool
    number_mask_leak: bool
    note: str


class Visual(BaseModel):
    labels_values_correct: bool
    shape_contradiction: bool
    aesthetics: int = Field(ge=1, le=5)
    obvious_design_damage: bool
    notes: str


def complete(client, name, prompt, schema, images):
    path = client.folder / f'{name}.json'
    if RETRY_TRANSPORT and path.exists():
        record = runner.read(path)
        if record['state'] == 'outcome_uncertain' and not record.get('http_status') and not record.get('answer'):
            retry_client = VisionJSONClient({**client.config, 'timeout_s': 600}, client.key,
                                           OUT / 'calls/review-transport-retry')
            return retry_client.complete(name, prompt, schema, images=images, max_tokens=16000)
    if RETRY_FORMAT and path.exists():
        record = runner.read(path)
        if record['state'] == 'outcome_uncertain':
            try:
                answer = json.loads(record.get('answer', ''))
            except (TypeError, ValueError):
                answer = None
            if isinstance(answer, dict) and 'properties' in answer and 'required' in answer:
                retry_client = VisionJSONClient(client.config, client.key, OUT / 'calls/review-format-retry')
                example = ({'labels_values_correct': False, 'shape_contradiction': False, 'aesthetics': 3,
                            'obvious_design_damage': False, 'notes': '填写基于图片的判断依据'} if schema is Visual else
                           {'encoding': '填写实际编码方式', 'readings': [{'label': '填写类别', 'visual_percent': None}],
                            'readable': False, 'number_mask_leak': False, 'note': '填写实际判断'})
                return retry_client.complete(name, prompt, schema, images=images, max_tokens=16000,
                                             example=json.dumps(example, ensure_ascii=False))
    return client.complete(name, prompt, schema, images=images, max_tokens=16000)


def tasks():
    outputs = []
    seen = set()
    for sample in runner.verify():
        folder = OUT / 'samples' / sample['job_id']
        for arm in ('A', 'B', 'C'):
            image = folder / arm / 'raw.png'
            if not image.exists():
                continue
            identifier = runner.sha(image) + '-' + sample['brief_sha256']
            if identifier in seen:
                continue
            seen.add(identifier)
            target = OUT / 'evaluation' / identifier
            target.mkdir(parents=True, exist_ok=True)
            if not (target / 'ocr.json').exists():
                texts = runner.read(folder / 'A/ocr.json')['ocr'] if arm == 'A' else ocr_texts(image)
                save_record(target / 'ocr.json', {'ocr': texts})
                masked, count = mask_numbers(Image.open(image), texts)
                masked.save(target / 'masked.png')
                save_record(target / 'mask.json', {'masked_spans': count})
            outputs.append({'id': identifier, 'folder': folder, 'image': image, 'target': target})
    return outputs


def review_one(task):
    config, key = runner.settings()
    config['vlm']['model'] = 'deepseek/deepseek-v4-pro'
    client = VisionJSONClient(config['vlm'], key, OUT / 'calls/review')
    brief = runner.read(task['folder'] / 'brief.json')
    target = task['target']
    identifier = task['id']
    geometry_prompt = ('这是一张遮住数字的数据图。仅根据可见的数据图形估读大小，不要凭常识推测真实数据。'
                       '先识别用高度、长度、面积、填充还是数量表示数据，最大的可见编码量记为100，'
                       '逐一估计其它类别相对它的百分比。面积编码比较面积，不要比较高度。'
                       '不看数字，不能从物件身份或国家常识猜值；看不清的填null。'
                       '年份可能被遮住，时间数据按图中时间顺序对应所给年份。'
                       'number_mask_leak 表示数据数值仍可读（类别年份不算）；若泄露，如实指出。\n'
                       '需要估读的类别：' + json.dumps(brief['labels'], ensure_ascii=False))
    geometry = complete(client, identifier + '-geometry', geometry_prompt, Geometry,
                        images=[target / 'masked.png'])
    save_record(target / 'geometry.json', geometry)
    rows = '\n'.join(f'{label}: {value:g}' for label, value in zip(brief['labels'], brief['values']))
    original = task['folder'] / 'A/raw.png'
    same = runner.sha(original) == runner.sha(task['image'])
    visual_prompt = ('评价第一张完整数据海报。检查类别与印出的数字对应是否正确，不能仅因OCR或排版误读判错。'
                     '正确的年份、刻度或来源年份不是多余数字错误。'
                     'shape_contradiction只记录明显反序、缺少数据图形或误导性编码，不把轻微比例偏差当作矛盾。'
                     'aesthetics按1至5评价整体设计美观。obvious_design_damage表示相对原稿出现明显变形、'
                     '文字重影、拼接痕迹或构图损伤，而不是数据比例的合理变化。\n'
                     + ('第一张就是原稿，design_damage应为false。\n' if same else '第二张是原始设计，仅作为设计保留的比较参考。\n')
                     + f'真实数据（单位：{brief["unit"]}）：\n{rows}')
    images = [task['image']] if same else [task['image'], original]
    visual = complete(client, identifier + '-visual', visual_prompt, Visual, images=images)
    save_record(target / 'visual.json', visual)
    metrics = shape_metrics(geometry['readings'], brief['labels'], brief['values'])
    readings_complete = (len(geometry['readings']) == len(brief['labels'])
                and sorted(item['label'] for item in geometry['readings']) == sorted(brief['labels'])
                and metrics['n'] == len(brief['labels']))
    passed = (readings_complete and geometry['readable'] and not geometry['number_mask_leak']
              and visual['labels_values_correct'] and not visual['shape_contradiction']
              and metrics['mae'] is not None and metrics['mae'] <= 5)
    save_record(target / 'result.json', {'status': 'model_preliminary', 'metrics': metrics,
                                       'data_pass': passed, 'joint_pass': passed and not visual['obvious_design_damage'],
                                       'geometry': geometry, 'visual': visual})
    print('reviewed', task['folder'].name, task['image'].parent.name, metrics['mae'], passed, flush=True)


def guarded(task):
    try:
        review_one(task)
        return True
    except Exception as error:
        save_record(task['target'] / 'error.json', {'error': type(error).__name__, 'message': str(error)[:400]})
        print('review failed', task['folder'].name, str(error)[:160], flush=True)
        return False


def main():
    global RETRY_FORMAT, RETRY_TRANSPORT
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--retry-format', action='store_true')
    parser.add_argument('--retry-transport', action='store_true')
    args = parser.parse_args()
    RETRY_FORMAT = args.retry_format
    RETRY_TRANSPORT = args.retry_transport
    items = tasks()
    if args.limit:
        items = items[:args.limit]
    print('Unique available images:', len(items), flush=True)
    if not items or not guarded(items[0]):
        raise SystemExit('Reviewer probe failed; remaining calls stopped.')
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(guarded, items[1:]))
    print('Reviewed', 1 + sum(results), '/', len(items), flush=True)


if __name__ == '__main__':
    main()
