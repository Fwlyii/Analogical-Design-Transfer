from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/scene-data-v29'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit():
    manifest = read(OUT / 'manifest.json')
    result = {'scope': 'offline_integrity_not_aesthetic_evidence', 'frozen_mismatches': [], 'programs': [], 'source_snapshots': [], 'previews': [], 'calls': [], 'historical_manifests': []}
    for relative, expected in manifest['frozen_files'].items():
        if sha(ROOT / relative) != expected:
            result['frozen_mismatches'].append(relative)
    for task in manifest['tasks']:
        folder = OUT / task['id']
        for original, expected in task['input_provenance'].items():
            snapshot = folder / 'source' / Path(original).name
            result['source_snapshots'].append({'path': str(snapshot.relative_to(OUT)), 'matches': sha(snapshot) == expected})
        for arm in ['free', 'contract']:
            for version, name in [('first', 'code'), ('revised', 'revision')]:
                source = folder / arm / version / 'input/program.py'
                response = folder / f'{arm}-{name}.json'
                if source.exists() and response.exists():
                    result['programs'].append({'task': task['id'], 'arm': arm, 'version': version, 'exact_model_source': source.read_text() == read(response)['python_source'],
                        'assets_unchanged': all(sha(folder / f'assets/{index}/asset.png') == sha(source.parent / f'asset{index}.png') for index in range(2))})
            selection = folder / arm / 'selection.json'
            if selection.exists():
                selected = read(selection)['selected']
                original = folder / arm / selected / 'input/program.py'
                for variant in ['replay', 'half_max', 'rotate']:
                    source = folder / arm / variant / 'input/program.py'
                    if source.exists():
                        result['programs'].append({'task': task['id'], 'arm': arm, 'version': variant, 'unchanged_program': sha(original) == sha(source)})
    for path in OUT.glob('**/*.jpg'):
        with Image.open(path) as image:
            result['previews'].append({'path': str(path.relative_to(OUT)), 'size': list(image.size), 'bytes': path.stat().st_size, 'valid': max(image.size) <= 900 and path.stat().st_size <= 200*1024})
    reservations = read(OUT / 'reservations.json') if (OUT / 'reservations.json').exists() else []
    totals = {'image': 0, 'vlm': 0, 'tokens_recorded': 0, 'usage_missing': 0}
    for reservation in reservations:
        path = OUT / reservation['path']
        record = read(path) if path.exists() else {}
        totals[reservation['kind']] += 1
        usage = record.get('usage')
        totals['tokens_recorded'] += usage.get('total_tokens', 0) if isinstance(usage, dict) else 0
        totals['usage_missing'] += not isinstance(usage, dict) or 'total_tokens' not in usage
        result['calls'].append({**reservation, 'state': record.get('state'), 'http_status': record.get('http_status'), 'returned_model': record.get('returned_model'), 'latency_s': record.get('latency_s'), 'usage': usage})
    totals['within_caps'] = totals['image'] <= manifest['caps']['image'] and totals['vlm'] <= manifest['caps']['vlm']
    result['totals'] = totals
    for name in ['editable-design-v27', 'editable-design-v28']:
        path = ROOT / 'runs' / name / 'manifest.json'
        old = read(path)
        frozen = old.get('frozen_files', {})
        mismatches = [relative for relative, expected in frozen.items() if not (ROOT / relative).exists() or sha(ROOT / relative) != expected]
        result['historical_manifests'].append({'name': name, 'checked': len(frozen), 'mismatches': mismatches})
    (OUT / 'integrity-audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps({'totals': totals, 'frozen_mismatches': result['frozen_mismatches'], 'programs_checked': len(result['programs']), 'previews_checked': len(result['previews']), 'historical_manifests': result['historical_manifests']}, ensure_ascii=False))


if __name__ == '__main__':
    audit()
