"""冻结旧稿的 A/B/C 配对实验，支持逐阶段运行和断点续跑。"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import random
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ.setdefault('OMP_NUM_THREADS', '4')
os.environ.setdefault('MKL_NUM_THREADS', '4')

import httpx
from PIL import Image

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.data import load_brief
from chartmeta.image_api import credential, generate_one, save_record
from chartmeta.vision_api import VisionJSONClient

SOURCE = ROOT.parent / 'Analogy-Based'
OUT = ROOT / 'runs/chart-code-value-v18'
SEED = 20261129
_LEGACY = None


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def legacy():
    global _LEGACY
    if _LEGACY is not None:
        return _LEGACY
    spec = importlib.util.spec_from_file_location('v17_frozen_runner', OUT / 'implementation/correct-v17.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.source_dir = lambda job: OUT / 'samples' / job / 'A'
    module.brief_of = lambda job: read(OUT / 'samples' / job / 'brief.json')
    _LEGACY = module
    return module


def prepare():
    manifest_path = OUT / 'manifest.json'
    if manifest_path.exists():
        print('Existing frozen manifest:', manifest_path, flush=True)
        return
    jobs = read(SOURCE / 'runs/chart-design-v15/jobs.json')['jobs']
    pool = {}
    for job in jobs:
        if job['arm'] != 'direct-lib2':
            continue
        folder = SOURCE / 'runs/chart-design-v15/images' / job['job_id']
        if not (folder / 'raw.png').exists() or not (folder / 'ocr.json').exists():
            raise RuntimeError('Missing source files: ' + job['job_id'])
        pool.setdefault(job['brief_id'], []).append(job)
    briefs = {name: load_brief(name, SOURCE / 'data/chart-briefs') for name in pool}
    rng = random.Random(SEED)
    selected = []
    for is_time in (False, True):
        candidates = sorted(name for name, brief in briefs.items() if (brief['kind'] == 'time') == is_time)
        selected.extend(rng.sample(candidates, 6))
    OUT.mkdir(parents=True, exist_ok=True)
    implementation = OUT / 'implementation'
    implementation.mkdir(exist_ok=True)
    frozen = {}
    for source_name in ('scripts/correct-v17.py', 'src/chartmeta/correct.py', 'src/chartmeta/image_api.py',
                        'src/chartmeta/vision_api.py', 'docs/58-code-value-pilot-protocol.md'):
        source_path = ROOT / source_name
        shutil.copy2(source_path, implementation / source_path.name)
        frozen[source_name] = sha(source_path)
    samples = []
    for brief_id in selected:
        for job in rng.sample(sorted(pool[brief_id], key=lambda item: item['job_id']), 2):
            job_id = job['job_id']
            source_folder = SOURCE / 'runs/chart-design-v15/images' / job_id
            folder = OUT / 'samples' / job_id
            (folder / 'A').mkdir(parents=True, exist_ok=True)
            for filename in ('raw.png', 'ocr.json', 'request.json'):
                shutil.copy2(source_folder / filename, folder / 'A' / filename)
            save_record(folder / 'brief.json', briefs[brief_id])
            save_record(folder / 'source-job.json', job)
            samples.append({'job_id': job_id, 'brief_id': brief_id, 'kind': briefs[brief_id]['kind'],
                            'source': str(source_folder), 'image_sha256': sha(folder / 'A/raw.png'),
                            'brief_sha256': sha(folder / 'brief.json')})
    save_record(manifest_path, {'seed': SEED, 'source': str(SOURCE), 'frozen_sha256': frozen,
                               'pool': {key: sorted(job['job_id'] for job in value) for key, value in sorted(pool.items())},
                               'samples': samples})
    print(f'Frozen {len(samples)} samples across {len(selected)} briefs', flush=True)


def settings():
    config = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    config['vlm']['timeout_s'] = 240
    return config, credential(config['image'], SOURCE)


def verify():
    manifest = read(OUT / 'manifest.json')
    for filename, digest in manifest['frozen_sha256'].items():
        if sha(ROOT / filename) != digest:
            raise RuntimeError('Frozen implementation changed: ' + filename)
    for sample in manifest['samples']:
        folder = OUT / 'samples' / sample['job_id']
        if sha(folder / 'A/raw.png') != sample['image_sha256'] or sha(folder / 'brief.json') != sample['brief_sha256']:
            raise RuntimeError('Frozen input changed: ' + sample['job_id'])
    return manifest['samples']


def parse_one(sample):
    module = legacy()
    config, key = settings()
    client = VisionJSONClient(config['vlm'], key, OUT / 'calls/parse')
    result = module.parse_one(client, sample['job_id'])
    save_record(OUT / 'samples' / sample['job_id'] / 'parse.json', result)
    print('parsed', sample['job_id'], module.tier(result), result['encoding'], flush=True)


def edit_one(sample):
    folder = OUT / 'samples' / sample['job_id']
    brief = read(folder / 'brief.json')
    parsed = read(folder / 'parse.json') if (folder / 'parse.json').exists() else {'status': 'shared_parse_unavailable'}
    rows = '\n'.join(f'{label}: {value:g}' for label, value in zip(brief['labels'], brief['values']))
    ratios = '\n'.join(f'{label}: {value / max(brief["values"]) * 100:.4f}%' for label, value in zip(brief['labels'], brief['values']))
    prompt = ('编辑输入的设计稿，把数据表达校准到以下真实数据，同时尽量保持原图的构图、视觉隐喻、素材、颜色和质感。'
              '请输出修正后的完整海报。可以修正数据载体、标签和相关阴影，但不要换成普通统计图。\n'
              f'指标：{brief.get("metric", brief["brief_id"])}；单位：{brief["unit"]}\n真实数据：\n{rows}\n'
              f'目标视觉比例（最大者=100，仅供绘图，不额外印在海报上）：\n{ratios}\n'
              '高度或长度编码须按长度成比例，面积编码须按面积成比例，填充编码修正填充部分，保留容器；'
              '不要把图形上的正确数字当成形状已经准确的证据。保持年份顺序、类别对应和物件身份，避免拉坏文字。'
              '若原图已准确，不作无必要的重设计；不要添加无来源的数字。\n'
              '与代码处理组共享的视觉解析（可能有误，以实际图像为准）：\n' + json.dumps(parsed, ensure_ascii=False))
    config, key = settings()
    with Image.open(folder / 'A/raw.png') as image:
        config['image']['size'] = f'{image.width}x{image.height}'
    with httpx.Client(timeout=config['image']['timeout_s']) as client, httpx.Client(timeout=90) as download:
        result = generate_one(config['image'], {'job_id': sample['job_id'] + '-B', 'prompt': prompt},
                              folder / 'B', key, client, download, images=[folder / 'A/raw.png'])
    save_record(folder / 'B/status.json', {'status': result['state'], 'seconds': result.get('latency_s')})
    print('edited B', sample['job_id'], flush=True)


def fix(samples):
    import torch
    from chartmeta.correct import SamSegmenter, LamaInpainter
    torch.set_num_threads(4)
    segmenter = SamSegmenter(SOURCE / 'runtime/models/sam2/sam2.1-hiera-small')
    inpainter = LamaInpainter(SOURCE / 'runtime/models/lama/LaMa-ONNX/lama_fp32.onnx')
    module = legacy()
    for sample in samples:
        folder = OUT / 'samples' / sample['job_id']
        result_path = OUT / 'code' / sample['job_id'] / 'result.json'
        if result_path.exists():
            result = read(result_path)
        else:
            try:
                if not (folder / 'parse.json').exists():
                    raise RuntimeError('shared_parse_unavailable')
                result = module.fix_one(sample['job_id'], read(folder / 'parse.json'), segmenter, inpainter, OUT / 'code')
            except Exception as error:
                result_path.parent.mkdir(parents=True, exist_ok=True)
                result = {'status': 'failed', 'error': type(error).__name__ + ': ' + str(error)[:300]}
                save_record(result_path, result)
        (folder / 'C').mkdir(exist_ok=True)
        source = result_path.parent / 'corrected.png' if result['status'] == 'edited' else folder / 'A/raw.png'
        shutil.copy2(source, folder / 'C/raw.png')
        save_record(folder / 'C/status.json', result)
        print('C', sample['job_id'], result['status'], flush=True)


def guarded(function, sample):
    try:
        function(sample)
        return True
    except Exception as error:
        folder = OUT / 'failures'
        folder.mkdir(exist_ok=True)
        save_record(folder / f'{function.__name__}-{sample["job_id"]}.json',
                    {'error': type(error).__name__, 'message': str(error)[:400], 'time': time.time()})
        print('FAILED', function.__name__, sample['job_id'], type(error).__name__, str(error)[:180], flush=True)
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'parse', 'edit', 'fix'])
    parser.add_argument('--limit', type=int)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare()
        return
    samples = verify()
    if args.limit:
        samples = samples[:args.limit]
    if args.stage == 'fix':
        fix(samples)
        return
    function = parse_one if args.stage == 'parse' else edit_one
    legacy()
    if not guarded(function, samples[0]):
        raise SystemExit('First request failed; remaining calls stopped. Inspect saved response before retry.')
    with ThreadPoolExecutor(args.workers) as pool:
        outcomes = list(pool.map(lambda sample: guarded(function, sample), samples[1:]))
    print('Completed:', 1 + sum(outcomes), '/', len(samples), flush=True)


if __name__ == '__main__':
    main()
