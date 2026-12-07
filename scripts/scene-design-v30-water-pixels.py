from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'runs/scene-design-v30/water'


def read(path):
    return json.loads(path.read_text())


def main():
    records = []
    for arm in ['b', 'c']:
        selection = read(FOLDER / arm / 'selection.json')
        for version in [selection['selected'], 'half_max', 'rotate']:
            output = FOLDER / arm / version / 'output'
            scene_path = output / 'scene.json'
            if not scene_path.exists():
                continue
            scene = read(scene_path)
            image_path = output / 'render.png'
            pixels = np.asarray(Image.open(image_path).convert('RGB'), dtype=float)
            upper = max(0, int(min(item['end'][1] for item in scene['items'])) - 50)
            lower = min(pixels.shape[0], int(max(item['start'][1] for item in scene['items'])) + 11)
            items = []
            for item in scene['items']:
                center = round(item['start'][0])
                strip = pixels[upper:lower, center - 4:center + 5]
                blue = (strip[:, :, 1] > strip[:, :, 0] + 20) & (strip[:, :, 2] > strip[:, :, 0] + 20)
                visible = np.flatnonzero(blue.mean(axis=1) >= 0.6)
                if len(visible):
                    groups = np.split(visible, np.flatnonzero(np.diff(visible) > 1) + 1)
                    longest = max(groups, key=len)
                    boundary = [int(longest[0]) + upper, int(longest[-1]) + upper + 1]
                else:
                    boundary = None
                items.append({'label': item['label'], 'value': item['value'], 'scan_center_x': center,
                    'visible_blue_interval_y': boundary, 'height_px': boundary[1] - boundary[0] if boundary else 0,
                    'reported_height_px': abs(item['start'][1] - item['end'][1])})
            records.append({'arm': arm, 'version': version, 'image_sha256': hashlib.sha256(image_path.read_bytes()).hexdigest(),
                            'search_y_interval': [upper, lower], 'items': items})
    result = {'scope': 'posthoc_water_color_visibility_diagnostic_not_frozen_score_or_general_ground_truth',
        'method': '9px center strip; G and B exceed R by 20; at least 60% of strip cyan; longest contiguous interval',
        'limitations': ['search locations come from scene.json', 'threshold specific to cyan water',
            'glass highlights may split intervals', 'not an aesthetic measure', 'does not alter official scores'],
        'records': records}
    (FOLDER / 'water-pixel-visibility.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    for record in records:
        print(record['arm'], record['version'], [(item['label'], item['height_px']) for item in record['items']])


if __name__ == '__main__':
    main()
