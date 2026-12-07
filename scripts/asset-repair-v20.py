"""v20 开发修订；保留 v19 输入和输出，只在新版本目录写入。"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import shutil
import sys
import time
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ.setdefault('OMP_NUM_THREADS', '4')
os.environ.setdefault('MKL_NUM_THREADS', '4')

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.assembly import quantitative_layout
from chartmeta.asset_repair import box_mask, label_position, render_scene, resize_with_cap, tapered_stem, text_owner, trace_stem
from chartmeta.correct import dilate
from chartmeta.image_api import save_record

SOURCE = ROOT / 'runs/chart-asset-assembly-v19/samples'
OUT = ROOT / 'runs/chart-asset-repair-v20'
JOBS = ['b-water-directlib3-r2', 'b-elecaccess-directlib2-r2']


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_layer(output, scene, name, asset, left, top, **metadata):
    asset.convert('RGBA').save(output / name)
    scene['layers'].append({'asset': name, 'left': int(left), 'top': int(top), **metadata})


def cutout(image, mask, bounds):
    left, top, right, bottom = bounds
    alpha = np.clip(mask[top:bottom, left:right] * 255, 0, 255).astype(np.uint8)
    if not alpha.any():
        raise ValueError('empty_asset')
    return Image.fromarray(np.dstack([image[top:bottom, left:right], alpha]))


def water(image, plan, layout, output, previous, inpainter):
    scene = {'background': 'background.png', 'layers': []}
    cleanup = np.zeros(image.shape[:2], bool)
    foregrounds = []
    geometry = []
    for index, (layer, target) in enumerate(zip(plan['layers'], layout)):
        print('Water layer', layer['label'], flush=True)
        left, old_top, right, _ = layer['body_bbox']
        baseline = layer['baseline_y']
        bounds = [left, old_top, right, baseline]
        fixed_mask = np.zeros(image.shape[:2], bool)
        for part, foreground_box in enumerate(layer['foreground_bboxes']):
            asset = Image.open(previous / f'foreground-{index}-{part}.png').convert('RGBA')
            foreground_left, foreground_top, foreground_right, foreground_bottom = foreground_box
            fixed_mask[foreground_top:foreground_bottom, foreground_left:foreground_right] |= np.asarray(asset)[..., 3] > 0
            foregrounds.append((f'food-{index}-{part}.png', asset, foreground_left, foreground_top, layer['label']))
        texture = inpainter(image, dilate(fixed_mask & box_mask(image.shape, bounds), 2))
        alpha = box_mask(image.shape, bounds).astype(float)
        asset = cutout(texture, alpha, bounds)
        crest_offset = layer['top_y'] - old_top
        height = target['height'] + crest_offset
        cap_height = min(2*crest_offset+4, height-1, asset.height-1)
        resized = resize_with_cap(asset, height, cap_height)
        save_layer(output, scene, f'water-{index}.png', resized, left, target['top_y']-crest_offset,
                   role='liquid', label=layer['label'])
        cleanup |= box_mask(image.shape, bounds, padding=3) & ~fixed_mask
        geometry.append({'label': layer['label'], 'old_crest_top': old_top,
                         'new_crest_top': target['top_y']-crest_offset,
                         'surface_center': target['top_y'], 'baseline': baseline,
                         'height': target['height'], 'crest_offset': crest_offset})
    background = inpainter(image, cleanup)
    Image.fromarray(background).save(output / 'background.png')
    for name, asset, left, top, label in foregrounds:
        save_layer(output, scene, name, asset, left, top, role='fixed_food', label=label)
    return scene, cleanup, {'liquid_geometry': geometry,
                            'limitations': ['玻璃反射、食物的水下色彩尚未物理重建；食物可能挡住极低水位。']}


def stem_interval(asset):
    alpha = np.asarray(asset)[..., 3] > 127
    rows = alpha[int(alpha.shape[0]*0.72):int(alpha.shape[0]*0.84)]
    intervals = []
    for row in rows:
        columns = np.flatnonzero(row)
        if len(columns):
            intervals.append((int(columns[0]), int(columns[-1])+1))
    if not intervals:
        raise ValueError('missing_straight_stem')
    return tuple(int(value) for value in np.median(intervals, axis=0))


def cable_overlay(shape, anchors):
    overlay = Image.new('RGBA', (shape[1], shape[0]))
    draw = ImageDraw.Draw(overlay)
    for start, end in zip(anchors, anchors[1:]):
        sag = min(45, abs(end[0]-start[0])*0.18)
        points = []
        for fraction in np.linspace(0, 1, 80):
            horizontal = start[0]*(1-fraction)+end[0]*fraction
            vertical = start[1]*(1-fraction)+end[1]*fraction+4*sag*fraction*(1-fraction)
            points.append((horizontal, vertical))
        draw.line(points, fill=(52, 41, 31, 210), width=2)
    return overlay


def lamps(image, plan, layout, output, previous, segmenter, inpainter):
    scene = {'background': 'background.png', 'layers': []}
    cleanup = np.zeros(image.shape[:2], bool)
    parts, signs, old_anchors, anchors, geometry = [], [], [], [], []
    for index, (layer, target) in enumerate(zip(plan['layers'], layout)):
        print('Lamp layer', layer['label'], flush=True)
        body_left, _, body_right, _ = layer['body_bbox']
        old_top, baseline = layer['top_y'], layer['baseline_y']
        head = next(item for item in layer['followers'] if item['anchor'] == 'top')
        sign = next(item for item in layer['followers'] if item['anchor'] == 'fraction')
        cap_bounds = [body_left, old_top, min(image.shape[1], max(body_right, head['bbox'][2])+2), head['bbox'][3]+2]
        cap_height = cap_bounds[3]-old_top
        if cap_height >= target['height']:
            raise ValueError('target_too_short_for_lamp_head')
        original_body = Image.open(previous / f'body-{index}.png').convert('RGBA')
        stem_left, stem_right = stem_interval(original_body)
        stem_left, stem_right = stem_left+body_left, stem_right+body_left
        neck_bounds = [max(0, stem_left-20), old_top, min(image.shape[1], stem_right+6),
                       min(sign['bbox'][1]-4, cap_bounds[3]+24)]
        neck_mask = trace_stem(image, neck_bounds, (stem_left+stem_right)/2)
        cap_mask = segmenter(image, [cap_bounds])[0] & box_mask(image.shape, cap_bounds)
        cap_mask |= neck_mask & box_mask(image.shape, cap_bounds)
        luminance = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        light = (luminance > 170) & (image[..., 0].astype(float) > image[..., 2]*1.12)
        cap_mask |= light & box_mask(image.shape, head['bbox'])
        cap_alpha = np.asarray(Image.fromarray((cap_mask*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))) / 255
        cap_asset = cutout(image, cap_alpha, cap_bounds)
        parts.append((f'head-{index}.png', cap_asset, cap_bounds[0], target['top_y'], 'rigid_head', layer['label']))
        neck_columns = np.flatnonzero(neck_mask[cap_bounds[3]-5:cap_bounds[3]].sum(axis=0) >= 3)
        if not len(neck_columns):
            raise ValueError('missing_head_stem_connection')
        neck_left, neck_right = int(neck_columns[0]), int(neck_columns[-1])+1
        old_height = baseline-old_top
        sample_top = baseline-max(8, round(old_height*0.23))
        sample_bottom = baseline-max(4, round(old_height*0.17))
        shaft = Image.fromarray(image[sample_top:sample_bottom, stem_left:stem_right]).convert('RGBA')
        foot_source_height = max(6, min(40, round(old_height*0.04)))
        foot_height = min(foot_source_height, max(1, target['height']-cap_height-1))
        stem_height = target['height']-cap_height-foot_height
        shaft, shaft_left = tapered_stem(shaft, stem_height+2, (neck_left, neck_right), (stem_left, stem_right))
        parts.append((f'stem-{index}.png', shaft, shaft_left, target['top_y']+cap_height-1, 'straight_stem', layer['label']))
        foot = original_body.crop((0, original_body.height-foot_source_height, original_body.width, original_body.height))
        foot = foot.resize((foot.width, foot_height), Image.Resampling.LANCZOS)
        parts.append((f'foot-{index}.png', foot, body_left, baseline-foot_height, 'foot', layer['label']))
        sign_index = next(part for part, follower in enumerate(layer['followers']) if follower['anchor'] == 'fraction')
        sign_asset = Image.open(previous / f'follower-{index}-{sign_index}.png').convert('RGBA')
        shift = target['followers'][sign_index]['delta_y']
        sign_top, attached = label_position(sign['bbox'][1]+shift, sign_asset.height,
                                            target['top_y']+cap_height, baseline, foot_height)
        signs.append((f'sign-{index}.png', sign_asset, sign['bbox'][0], sign_top, 'sign', layer['label']))
        cleanup |= box_mask(image.shape, cap_bounds, padding=12)
        cleanup |= box_mask(image.shape, [min(neck_left,stem_left), old_top, max(neck_right,stem_right), baseline], padding=7)
        cleanup |= box_mask(image.shape, [body_left, baseline-foot_source_height, body_right, baseline], padding=5)
        cleanup |= box_mask(image.shape, sign['bbox'], padding=6)
        stem_center = (stem_left+stem_right)/2
        old_anchors.append((stem_center, old_top+cap_height*0.5))
        anchors.append((stem_center, target['top_y']+cap_height*0.5))
        geometry.append({'label': layer['label'], 'height': target['height'], 'cap_height': cap_height,
                         'stem_height': stem_height, 'foot_height': foot_height,
                         'sign_attached': attached, 'sign_top': sign_top,
                         'source_sign_box': sign['bbox'], 'cap_top': target['top_y'], 'baseline': baseline})
        geometry[-1]['neck_interval'] = [neck_left, neck_right]
        geometry[-1]['base_stem_interval'] = [stem_left, stem_right]
        geometry[-1]['neck_detection'] = 'local_color_contrast_continuity'
    corridor = np.zeros(image.shape[:2], np.uint8)
    for start, end in zip(old_anchors[:4], old_anchors[1:4]):
        span = abs(end[0]-start[0])
        vertices = np.array([[start[0],start[1]-span*.35], [end[0],end[1]-span*.35],
                             [end[0],end[1]+span*.5], [start[0],start[1]+span*.5]],np.int32)
        cv2.fillConvexPoly(corridor,vertices,1)
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    dark_lines = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((11, 11), np.uint8)) > 9
    cleanup |= dilate(dark_lines & corridor.astype(bool), 2)
    background = inpainter(image, cleanup)
    Image.fromarray(background).save(output / 'background.png')
    save_layer(output, scene, 'cables.png', cable_overlay(image.shape, anchors[:4]), 0, 0, role='connections')
    for name, asset, left, top, role, label in parts+signs:
        save_layer(output, scene, name, asset, left, top, role=role, label=label)
    text_decisions = []
    sign_boxes = [item['source_sign_box'] for item in geometry]
    for item in read(previous.parent / 'A/ocr.json')['ocr']:
        text_decisions.append({'box': item['box'], 'moving_sign_owner': text_owner(item['box'], sign_boxes)})
    return scene, cleanup, {'lamp_geometry': geometry, 'text_ownership': text_decisions,
                            'connection_anchors': anchors[:4],
                            'limitations': ['原光照、地面阴影和透视仍未完整重建；极短灯杆的挂牌移至基线下方。']}


def assemble(version, job, segmenter, inpainter):
    source = SOURCE / job
    output = OUT / version / 'samples' / job / 'C'
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'status.json').exists():
        print('Cached', job, flush=True)
        return
    started = time.monotonic()
    inputs = {name: sha(source / name) for name in ['A/raw.png', 'C/raw.png', 'plan.json', 'brief.json']}
    save_record(output / 'inputs.json', {'source': str(source), 'sha256': inputs})
    try:
        image = np.asarray(Image.open(source / 'A/raw.png').convert('RGB'))
        plan, brief = read(source / 'plan.json'), read(source / 'brief.json')
        layout = quantitative_layout(plan['layers'], dict(zip(brief['labels'], brief['values'])), image.shape[0])
        if job == JOBS[0]:
            scene, cleanup, diagnostics = water(image, plan, layout, output, source/'C', inpainter)
        else:
            scene, cleanup, diagnostics = lamps(image, plan, layout, output, source/'C', segmenter, inpainter)
        save_record(output / 'scene.json', scene)
        save_record(output / 'layout.json', {'layers': layout, **diagnostics})
        Image.fromarray((cleanup*255).astype(np.uint8)).save(output / 'cleanup-mask.png')
        result = render_scene(output)
        result.save(output / 'raw.png')
        assert np.array_equal(np.asarray(result), np.asarray(render_scene(output)))
        assert all(sha(source/name) == digest for name, digest in inputs.items())
        save_record(output / 'status.json', {'status': 'repaired_unverified', 'seconds': round(time.monotonic()-started,2),
                                            'source_hashes_unchanged': True, 'rerender_pixel_identical': True,
                                            'cleanup_share': float(cleanup.mean()), 'human_evaluation': 'pending'})
        print('Saved', output / 'raw.png', flush=True)
    except Exception as error:
        save_record(output / 'status.json', {'status': 'failed', 'error': type(error).__name__, 'message': str(error)[:300]})
        raise


def report(version):
    root = OUT / version
    sections, summaries = [], []
    for job in JOBS:
        folder = root / 'samples' / job
        if not (folder/'C/status.json').exists():
            continue
        panels = []
        contact = Image.new('RGB',(1080,570),'#eee')
        draw = ImageDraw.Draw(contact)
        for index, (name, source) in enumerate([('Original',SOURCE/job/'A/raw.png'),('v19',SOURCE/job/'C/raw.png'),
                                                (version,folder/'C/raw.png')]):
            if not source.exists():
                panels.append('<div>修订失败，见状态记录</div>')
                continue
            preview = Image.open(source).convert('RGB')
            preview.thumbnail((350,525))
            preview.save(folder/f'{name}.jpg',quality=87)
            contact.paste(preview,(index*360+5,30))
            draw.text((index*360+5,8),name,fill='black')
            relative = os.path.relpath(source,root)
            panels.append(f'<div><b>{name}</b><a href="{html.escape(relative)}"><img loading="lazy" '
                          f'src="samples/{job}/{name}.jpg"></a></div>')
        contact.save(folder/'comparison.jpg',quality=88)
        status = read(folder/'C/status.json')
        summaries.append({'job':job, **status})
        sections.append(f'<h2>{job}</h2><div class="panels">{"".join(panels)}</div>'
                        f'<p><a href="samples/{job}/C/layout.json">布局与限制</a> · '
                        f'<a href="samples/{job}/C/scene.json">可重渲染素材</a></p>')
    (root/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>v20 开发修订</title>'
        '<style>body{font-family:sans-serif;background:#eee;margin:24px}.panels{display:flex;gap:12px}'
        '.panels>div{flex:1;min-width:0}img{width:100%}@media(max-width:700px){.panels{flex-direction:column}}</style>'
        '<h1>原图 / v19 / v20 开发修订</h1><p>两张已看过的开发图，不是正式验证。点击缩略图看原尺寸。</p>'
        '<p><a href="report.md">结果报告</a> · <a href="inspection.json">逐图观察</a> · '
        '<a href="validation.json">工程验证</a></p>'
        + ''.join(sections))
    save_record(root/'summary.json',{'version':version,'scope':'two_seen_development_samples','samples':summaries})
    print('Report',root/'review.html',flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',choices=['assemble','report'])
    parser.add_argument('--version',default='r1',choices=['r1','r2','r3','r4'])
    parser.add_argument('--job',choices=JOBS)
    args = parser.parse_args()
    root = OUT/args.version
    root.mkdir(parents=True,exist_ok=True)
    if args.stage == 'report':
        report(args.version)
        return
    snapshot = root/'implementation'
    if not snapshot.exists():
        for name in ['scripts/asset-repair-v20.py','src/chartmeta/asset_repair.py','src/chartmeta/assembly.py',
                     'src/chartmeta/correct.py','tests/test_asset_repair.py','docs/60-asset-repair-development.md']:
            target = snapshot/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(ROOT/name,target)
    import torch
    from chartmeta.correct import LamaInpainter, SamSegmenter
    torch.set_num_threads(4)
    model_root = ROOT.parent/'Analogy-Based/runtime/models'
    inpainter = LamaInpainter(model_root/'lama/LaMa-ONNX/lama_fp32.onnx')
    segmenter = SamSegmenter(model_root/'sam2/sam2.1-hiera-small') if args.job != JOBS[0] else None
    for job in [args.job] if args.job else JOBS:
        assemble(args.version,job,segmenter,inpainter)
    report(args.version)


if __name__ == '__main__':
    main()
