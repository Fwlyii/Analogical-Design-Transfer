"""三张开发样例：原图、图像模型编辑、素材分层后的代码组装。"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Literal

os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ.setdefault('OMP_NUM_THREADS', '4')
os.environ.setdefault('MKL_NUM_THREADS', '4')

import httpx
import numpy as np
from PIL import Image
from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.image_api import credential, save_record, numeric_usage
from chartmeta.vision_api import VisionJSONClient

SOURCE = ROOT.parent / 'Analogy-Based'
OUT = ROOT / 'runs/chart-asset-assembly-v19'
JOBS = ['b-gdppc-directlib1-r1', 'b-water-directlib3-r2', 'b-elecaccess-directlib2-r2']


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def config():
    settings = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    settings['vlm']['timeout_s'] = 300
    return settings, credential(settings['image'], SOURCE)


def prepare():
    if (OUT / 'manifest.json').exists():
        return
    manifest = []
    for job in JOBS:
        old = ROOT / 'runs/chart-code-value-v18/samples' / job
        folder = OUT / 'samples' / job
        (folder / 'A').mkdir(parents=True, exist_ok=True)
        for name in ['raw.png', 'ocr.json']:
            shutil.copy2(old / 'A' / name, folder / 'A' / name)
        shutil.copy2(old / 'brief.json', folder / 'brief.json')
        manifest.append({'job_id': job, 'image_sha256': sha(folder / 'A/raw.png'),
                         'brief_sha256': sha(folder / 'brief.json'), 'source': str(old)})
    save_record(OUT / 'manifest.json', {'date': '2026-11-30', 'kind': 'purposeful_development', 'samples': manifest})


class Follower(BaseModel):
    name: str = ''
    bbox: list[int]
    anchor: Literal['top', 'fraction']


class Layer(BaseModel):
    label: str
    body_bbox: list[int]
    top_y: int
    baseline_y: int
    followers: list[Follower]
    foreground_bboxes: list[list[int]]


class Plan(BaseModel):
    encoding: Literal['height', 'fill_level']
    perspective: bool
    description: str
    layers: list[Layer]
    risks: list[str]


def parse(job):
    folder = OUT / 'samples' / job
    settings, key = config()
    brief = read(folder / 'brief.json')
    image = Image.open(folder / 'A/raw.png')
    prompt = ('把这张海报分解成可以由代码重新组装的素材层。所有坐标都是原图像素，左上原点。'
              f'尺寸{image.width}x{image.height}。真实数据：' + json.dumps(list(zip(brief['labels'], brief['values'])), ensure_ascii=False)
              + '\n只处理竖直高度或填充高度。逐类输出label、承载数值的body_bbox、实际编码起点baseline_y和顶部top_y。'
              '金币柱只把金币堆计入高度，地标是独立followers；灯杆把数据高度定义为从底部到灯杆顶的距离，'
              '灯头作为独立followers，灯杆可变形但灯头不可拉伸；填充图只计液体高度，不能把食物作为液体材质。'
              'followers是必须跟随数据图形移动但不变形的独立部件：顶部装饰anchor=top，'
              '杆上挂牌anchor=fraction，保持其在数据高度中的相对位置。bbox必须包含完整物件/挂牌，不能只框文字。'
              'foreground_bboxes是保持原位置及形状、遮挡在数据材质前的物体，例如容器内的食物。'
              '填充图的容器轮廓和顶部标签保持原位，不把整个容器列为foreground；body_bbox只框内部液体。'
              '如果有透视如实标注。不要为使代码成功隐藏风险。所有类别必须各一项。')
    example = {'encoding': 'height', 'perspective': False, 'description': '说明实际编码',
               'layers': [{'label': brief['labels'][0], 'body_bbox': [10, 20, 100, 200], 'top_y': 20,
                           'baseline_y': 200, 'followers': [], 'foreground_bboxes': []}], 'risks': []}
    client = VisionJSONClient(settings['vlm'], key, OUT / 'calls/parse')
    prior_path = OUT / 'calls/parse' / f'{job}.json'
    prior = read(prior_path) if prior_path.exists() else None
    if prior and prior.get('answer'):
        result = Plan.model_validate_json(prior['answer']).model_dump()
        if prior['state'] != 'completed':
            save_record(folder / 'parse-recovery.json', {'reason': 'Optional follower display name absent; recovered existing response without another API call.',
                                                       'source': str(prior_path), 'source_sha256': sha(prior_path)})
    else:
        result = client.complete(job, prompt, Plan, images=[folder / 'A/raw.png'], max_tokens=16000,
                                 example=json.dumps(example, ensure_ascii=False))
    if sorted(layer['label'] for layer in result['layers']) != sorted(brief['labels']):
        raise ValueError('layer_labels_mismatch')
    save_record(folder / 'plan.json', result)
    print('parsed', job, result['encoding'], flush=True)


def edit(job):
    folder = OUT / 'samples' / job
    output = folder / 'B'
    output.mkdir(exist_ok=True)
    path = output / 'request.json'
    if path.exists():
        record = read(path)
        if record['state'] == 'generated':
            return
        raise RuntimeError('Prior attempt recorded; no automatic retry: ' + record['state'])
    settings, key = config()
    brief = read(folder / 'brief.json')
    plan = read(folder / 'plan.json')
    rows = [{'label': label, 'value': value, 'relative_percent': value / max(brief['values']) * 100}
            for label, value in zip(brief['labels'], brief['values'])]
    prompt = ('请实际调用图片编辑工具修改输入的海报，返回编辑后的图片。不要只写修改建议，不要用Python或代码绘图。'
              '保持原来的风格、构图、背景、光照、材质以及物件身份。按真实数据修正数据形状的比例，'
              '保留地标、灯头、食物等素材不变形；调整数据载体后，让相连物件和挂牌跟随到正确位置。'
              '数字和类别对应必须正确，所有原图中正确的文字保留。不要新增统计信息。'
              f'单位：{brief["unit"]}。数据与目标比例（比例只供作图不印出）：'
              + json.dumps(rows, ensure_ascii=False) + '\n共有的结构分析（可能有误，应结合原图）：'
              + json.dumps(plan, ensure_ascii=False))
    payload = {'model': settings['vlm']['model'],
               'input': [{'role': 'user', 'content': [
                   {'type': 'input_text', 'text': prompt},
                   {'type': 'input_image', 'image_url': 'data:image/png;base64,' + base64.b64encode((folder / 'A/raw.png').read_bytes()).decode()}]}],
               'tools': [{'type': 'image_generation', 'action': 'edit', 'model': 'gpt-image-2'}],
               'tool_choice': {'type': 'image_generation'}}
    record = {'state': 'attempt_started', 'endpoint': '/responses', 'outer_model': settings['vlm']['model'],
              'tools': payload['tools'], 'prompt': prompt, 'source_sha256': sha(folder / 'A/raw.png'),
              'payload_sha256': hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()}
    save_record(path, record)
    started = time.monotonic()
    try:
        with httpx.Client(timeout=600, follow_redirects=False) as client:
            response = client.post(settings['image']['base_url'].rstrip('/') + '/responses',
                                   headers={'Authorization': 'Bearer ' + key}, json=payload)
        record['http_status'] = response.status_code
        if not response.is_success:
            record.update(state='rejected', response=response.text.replace(key, '[REDACTED]')[:3000])
            return
        body = response.json()
        record['usage'] = numeric_usage(body.get('usage'))
        record['returned_model'] = body.get('model')
        outputs = body.get('output', [])
        images = [item for item in outputs if item.get('type') == 'image_generation_call' and item.get('result')]
        record['output_types'] = [item.get('type') for item in outputs]
        if len(images) != 1:
            record.update(state='no_image_returned', response=json.dumps(body, ensure_ascii=False).replace(key, '[REDACTED]')[:6000])
            return
        image_bytes = base64.b64decode(images[0]['result'], validate=True)
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.convert('RGB').save(output / 'raw.png')
        record.update(state='generated', output_sha256=sha(output / 'raw.png'), image_call={name: value for name, value in images[0].items() if name != 'result'})
    except Exception as error:
        record.update(state='failed', error=type(error).__name__, message=str(error).replace(key, '[REDACTED]')[:300])
    finally:
        record['seconds'] = round(time.monotonic() - started, 2)
        save_record(path, record)
        print('B', job, record['state'], record.get('http_status'), flush=True)


def assemble(job, segmenter, inpainter):
    from chartmeta.assembly import quantitative_layout, render_scene
    from chartmeta.correct import dilate
    folder = OUT / 'samples' / job
    output = folder / 'C'
    if (output / 'status.json').exists():
        print('C cached', job, flush=True)
        return
    output.mkdir(exist_ok=True)
    started = time.monotonic()
    image = np.asarray(Image.open(folder / 'A/raw.png').convert('RGB'))
    plan = read(folder / 'plan.json')
    brief = read(folder / 'brief.json')
    values = dict(zip(brief['labels'], brief['values']))
    layout = quantitative_layout(plan['layers'], values, image.shape[0])
    scene = {'background': 'background.png', 'bodies': [], 'followers': [], 'foregrounds': [], 'fixed_text': []}
    all_holes = []
    claimed = np.zeros(image.shape[:2], bool)
    text_boxes = read(folder / 'A/ocr.json')['ocr']

    def box_mask(bounds):
        left, top, right, bottom = bounds
        if not (0 <= left < right <= image.shape[1] and 0 <= top < bottom <= image.shape[0]):
            raise ValueError('invalid_asset_box')
        mask = np.zeros(image.shape[:2], bool)
        mask[top:bottom, left:right] = True
        return mask

    def save_asset(name, rgb, mask, bounds):
        left, top, right, bottom = bounds
        rgba = np.dstack([rgb[top:bottom, left:right], mask[top:bottom, left:right].astype(np.uint8) * 255])
        if not rgba[..., 3].any():
            raise ValueError('empty_asset:' + name)
        Image.fromarray(rgba).save(output / name)

    for index, (layer, target) in enumerate(zip(plan['layers'], layout)):
        body_box = layer['body_bbox']
        left, _, right, _ = body_box
        body_box = [left, layer['top_y'], right, layer['baseline_y']]
        window = box_mask(body_box)
        body_mask = segmenter(image, [body_box])[0] & window
        if body_mask.sum() < 50:
            raise ValueError('body_segmentation_too_small')
        foreground_mask = np.zeros(image.shape[:2], bool)
        follower_mask = np.zeros(image.shape[:2], bool)
        for part_index, bounds in enumerate(layer['foreground_bboxes']):
            mask = segmenter(image, [bounds])[0] & box_mask(bounds)
            foreground_mask |= mask
            name = f'foreground-{index}-{part_index}.png'
            save_asset(name, image, mask, bounds)
            scene['foregrounds'].append({'asset': name, 'left': bounds[0], 'top': bounds[1]})
        for part_index, follower in enumerate(target['followers']):
            bounds = follower['bbox']
            mask = segmenter(image, [bounds])[0] & box_mask(bounds)
            follower_mask |= mask
            name = f'follower-{index}-{part_index}.png'
            save_asset(name, image, mask, bounds)
            scene['followers'].append({'asset': name, 'left': bounds[0], 'top': bounds[1] + follower['delta_y'],
                                       'label': layer['label'], 'anchor': follower['anchor']})
        texture = image.copy()
        exclusions = (foreground_mask | follower_mask) & window
        if exclusions.any():
            texture = inpainter(texture, dilate(exclusions, 3))
        body_mask |= foreground_mask & window
        body_mask &= ~follower_mask
        name = f'body-{index}.png'
        save_asset(name, texture, body_mask, body_box)
        scene['bodies'].append({'asset': name, 'left': left, 'top': target['top_y'], 'height': target['height'],
                                'label': layer['label'], 'value': target['value']})
        hole = (body_mask | follower_mask) & ~foreground_mask
        all_holes.append(hole)
        claimed |= follower_mask
    background = image.copy()
    for hole in all_holes:
        background = inpainter(background, dilate(hole, 3))
    Image.fromarray(background).save(output / 'background.png')
    for index, item in enumerate(text_boxes):
        bounds = item['box']
        text_mask = box_mask(bounds)
        if (text_mask & claimed).sum() > 0.3 * text_mask.sum():
            continue
        name = f'text-{index}.png'
        save_asset(name, image, text_mask, bounds)
        scene['fixed_text'].append({'asset': name, 'left': bounds[0], 'top': bounds[1]})
    save_record(output / 'layout.json', {'encoding': plan['encoding'], 'layers': layout, 'interpretation_risks': plan['risks']})
    save_record(output / 'scene.json', scene)
    render_scene(output, output / 'raw.png')
    residuals = [abs(item['height'] - item['scale'] * item['value']) for item in layout]
    save_record(output / 'status.json', {'status': 'assembled_unverified', 'seconds': round(time.monotonic() - started, 2),
                                        'max_target_rounding_px': max(residuals), 'perspective': plan['perspective'],
                                        'note': 'Layout precision is not independent final-image or semantic accuracy.'})
    print('C assembled', job, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'parse', 'edit', 'assemble'])
    parser.add_argument('--job', choices=JOBS)
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare()
        return
    if args.stage == 'assemble':
        import torch
        from chartmeta.correct import SamSegmenter, LamaInpainter
        torch.set_num_threads(4)
        segmenter = SamSegmenter(SOURCE / 'runtime/models/sam2/sam2.1-hiera-small')
        inpainter = LamaInpainter(SOURCE / 'runtime/models/lama/LaMa-ONNX/lama_fp32.onnx')
        for job in [args.job] if args.job else JOBS:
            try:
                assemble(job, segmenter, inpainter)
            except Exception as error:
                folder = OUT / 'samples' / job / 'C'
                folder.mkdir(exist_ok=True)
                save_record(folder / 'status.json', {'status': 'failed', 'error': type(error).__name__, 'message': str(error)[:300]})
                shutil.copy2(OUT / 'samples' / job / 'A/raw.png', folder / 'raw.png')
                print('C failed', job, str(error), flush=True)
        return
    for job in [args.job] if args.job else JOBS:
        (parse if args.stage == 'parse' else edit)(job)
        if args.stage == 'edit' and read(OUT / 'samples' / job / 'B/request.json')['state'] != 'generated':
            break


if __name__ == '__main__':
    main()
