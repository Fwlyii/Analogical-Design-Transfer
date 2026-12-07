from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/scene-design-v31'
SELECTED = {'water': 'r03', 'wind': 'r05'}


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def groups(indices):
    return np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1) if len(indices) else []


def water_pixels(output, scene):
    pixels = np.asarray(Image.open(output / 'render.png').convert('RGB'), dtype=float)
    records = []
    for item in scene['items']:
        center = round(item['start'][0])
        strip = pixels[350:711, center - 4:center + 5]
        blue = (strip[:, :, 1] > strip[:, :, 0] + 20) & (strip[:, :, 2] > strip[:, :, 0] + 20)
        intervals = groups(np.flatnonzero(blue.mean(axis=1) >= .6))
        longest = max(intervals, key=len) if intervals else []
        height = len(longest)
        expected = item['start'][1] - item['end'][1]
        records.append({'label': item['label'], 'expected_height_px': expected, 'measured_height_px': height, 'measured_interval_y': [int(longest[0]) + 350, int(longest[-1]) + 351] if height else None, 'pass': (height == 0 if expected == 0 else height > 0 and abs(height - expected) <= 3)})
    return {'method': '9px center strip, fixed y=350:711, G and B > R+20, >=60% occupancy, longest contiguous cyan interval', 'limitations': ['center x from scene metadata', 'color-specific diagnostic', 'not an independent OCR or aesthetic measure'], 'items': records, 'pass': all(record['pass'] for record in records)}


def wind_pixels(output, scene):
    pixels = np.asarray(Image.open(output / 'render.png').convert('RGB'), dtype=float)
    records = []
    for item in scene['items']:
        center, top = item['end']
        measured = []
        for offset in [7, 13]:
            horizontal = round(center + offset)
            low, high = round(top) - 7, round(top) + 8
            strip = pixels[low:high, horizontal - 1:horizontal + 2]
            cream = (strip[:, :, 0] >= 245) & (strip[:, :, 1] >= 235) & (strip[:, :, 2] < 205) & (strip[:, :, 0] > strip[:, :, 2] + 32)
            intervals = groups(np.flatnonzero(cream.mean(axis=1) >= .6))
            band = min(intervals, key=lambda interval: abs(float(interval.mean()) + low - top)) if intervals else []
            measured.append(float(np.mean(band)) + low + .5 if len(band) else None)
        valid = all(value is not None and abs(value - top) <= 2 for value in measured)
        flat = valid and abs(measured[0] - measured[1]) <= 1
        records.append({'label': item['label'], 'expected_top_y': top, 'sample_x': [round(center + offset) for offset in [7, 13]], 'measured_cream_edge_center_y': measured, 'pass': bool(flat)})
    return {'method': 'two 3px strips in each horizontal tread; locate R>=245,G>=235,B<205 cream edge within reported y±7px', 'limitations': ['position-assisted local verification, not a blind endpoint detector', 'color threshold tightened after one warm-sky false positive in rotate; posthoc diagnostic', 'thin cream edge has nonzero stroke width', 'does not itself prove absence of other misleading contours'], 'items': records, 'pass': all(record['pass'] for record in records)}


def main():
    checks, pixels, executions = [], [], []
    for task, candidate in SELECTED.items():
        folder = OUT / task / candidate
        original = folder / 'original/input'
        for variant in ['original', 'replay', 'half_max', 'rotate', 'zero']:
            directory = folder / variant
            output = directory / 'output'
            scene, brief = read(output / 'scene.json'), read(directory / 'input/brief.json')
            execution = read(output / 'execution.json')
            executions.append({'task': task, 'variant': variant, 'render_success': execution['render_success'], 'seconds': execution['seconds']})
            checks.append({'name': f'{task}/{variant}/render', 'pass': execution['render_success']})
            for path in sorted(original.iterdir()):
                if path.name == 'brief.json':
                    continue
                checks.append({'name': f'{task}/{variant}/unchanged/{path.name}', 'pass': sha(path) == sha(directory / 'input' / path.name)})
            checks.append({'name': f'{task}/{variant}/same_fixed_scale', 'pass': brief['scale_max'] == read(original / 'brief.json')['scale_max']})
            for item, name, value in zip(scene['items'], brief['labels'], brief['values']):
                expected = value / brief['scale_max'] * scene['geometry']['max_depth']
                checks.append({'name': f'{task}/{variant}/linear/{name}', 'pass': item['label'] == name and item['value'] == value and float(item['value_text']) == value and abs(item['start'][1] - item['end'][1] - expected) < 1e-7})
            if task == 'wind':
                positions = [item['start'][0] for item in scene['items']]
                normalized = (np.asarray(positions) - min(positions)) / (max(positions) - min(positions))
                source = np.asarray(brief['x'], dtype=float)
                checks.append({'name': f'{task}/{variant}/time_spacing', 'pass': bool(np.max(abs(normalized - (source - source.min()) / np.ptp(source))) < 1e-8)})
                turbine_boxes = [use['box'] for use in scene['asset_uses'] if use['asset'] == 'asset2.png']
                checks.append({'name': f'{task}/{variant}/same_turbine_size', 'pass': max(box[3] - box[1] for box in turbine_boxes) - min(box[3] - box[1] for box in turbine_boxes) < 1e-8})
                unit_box = next(record['box'] for record in scene['text'] if record['text'].startswith('发电量'))
                checks.append({'name': f'{task}/{variant}/unit_clear_of_turbines', 'pass': all(unit_box[3] < box[1] for box in turbine_boxes)})
            diagnosis = water_pixels(output, scene) if task == 'water' else wind_pixels(output, scene)
            pixels.append({'task': task, 'candidate': candidate, 'variant': variant, **diagnosis})
        checks.append({'name': f'{task}/identical_replay', 'pass': sha(folder / 'original/output/render.png') == sha(folder / 'replay/output/render.png')})
    previews = []
    for path in sorted(OUT.rglob('preview.jpg')):
        with Image.open(path) as image:
            record = {'path': str(path.relative_to(OUT)), 'size': list(image.size), 'bytes': path.stat().st_size, 'pass': max(image.size) <= 900 and path.stat().st_size <= 200 * 1024}
        previews.append(record)
    freeze = read(OUT / 'final-freeze.json')
    for relative, expected in freeze['hashes'].items():
        checks.append({'name': 'provisional_freeze/' + relative, 'pass': sha(ROOT / relative) == expected})
    old_manifest = read(ROOT / 'runs/scene-design-v30/manifest.json')
    for relative, expected in old_manifest['frozen_files'].items():
        checks.append({'name': 'v30_frozen/' + relative, 'pass': sha(ROOT / relative) == expected})
    for relative, expected in old_manifest['input_hashes'].items():
        checks.append({'name': 'v30_input/' + relative, 'pass': sha(ROOT / 'runs/scene-design-v30' / relative) == expected})
    for relative, expected in read(OUT / 'selected-freeze.json')['hashes'].items():
        checks.append({'name': 'selected_freeze/' + relative, 'pass': sha(ROOT / relative) == expected})
    calls = []
    for reservation in read(OUT / 'reservations.json'):
        record = read(OUT / reservation['path'])
        attachments = record['request'].get('images', [])
        bounded = len(attachments) == 1
        for attachment in attachments:
            path = Path(attachment['path'])
            with Image.open(path) as image:
                bounded = bounded and max(image.size) <= 900 and path.stat().st_size <= 200 * 1024 and sha(path) == attachment['sha256']
        calls.append({'path': reservation['path'], 'state': record['state'], 'bounded_unchanged_attachment': bounded, 'total_tokens': record.get('usage', {}).get('total_tokens'), 'latency_s': record.get('latency_s')})
        checks.append({'name': 'request/' + reservation['path'], 'pass': record['state'] == 'completed' and bounded})
    result = {'checks': checks, 'all_checks_pass': all(check['pass'] for check in checks), 'preview_limits': previews, 'all_previews_bounded': all(record['pass'] for record in previews), 'pixel_diagnostics': pixels, 'all_pixel_diagnostics_pass': all(record['pass'] for record in pixels), 'executions': executions, 'calls': calls, 'recorded_total_tokens': sum(call['total_tokens'] or 0 for call in calls)}
    (OUT / 'integrity-audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps({'checks': len(checks), 'failed_checks': [check['name'] for check in checks if not check['pass']], 'previews': len(previews), 'pixel_failures': [{'task': record['task'], 'variant': record['variant'], 'items': [item for item in record['items'] if not item['pass']]} for record in pixels if not record['pass']]}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
