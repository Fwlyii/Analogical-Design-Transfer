from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/scene-design-v30'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit():
    manifest = read(OUT / 'manifest.json')
    checks = []
    source_budgets = []
    for relative, expected in manifest['frozen_files'].items():
        checks.append({'kind': 'frozen_implementation', 'path': relative, 'pass': sha(ROOT / relative) == expected})
    for relative, expected in manifest['input_hashes'].items():
        checks.append({'kind': 'frozen_input', 'path': relative, 'pass': sha(OUT / relative) == expected})
    for task in manifest['tasks']:
        folder = OUT / task['id']
        for relative, expected in read(folder / 'provenance.json')['source_hashes'].items():
            checks.append({'kind': 'historical_source', 'path': relative, 'pass': sha(ROOT / relative) == expected})
        for arm in ['a', 'b', 'c']:
            assets = folder / ('assets-a' if arm == 'a' else 'assets-b')
            for version in ['first', 'engineering-repair']:
                source = folder / arm / version / 'input/program.py'
                response = folder / f'{arm}-{version}.json'
                if source.exists() and response.exists():
                    text = source.read_text()
                    source_budgets.append({'path': str(source.relative_to(OUT)), 'characters': len(text),
                        'lines': len(text.splitlines()), 'within_prompt_target': len(text) <= 8000 and len(text.splitlines()) <= 160,
                        'enforcement': 'prompt_target_not_hard_rejection'})
                    checks.append({'kind': 'exact_model_source', 'path': str(source.relative_to(OUT)),
                                   'pass': source.read_text() == read(response)['python_source']})
                    for asset in assets.glob('asset*.png'):
                        copied = source.parent / asset.name
                        checks.append({'kind': 'unchanged_asset', 'path': str(copied.relative_to(OUT)),
                                       'pass': copied.exists() and sha(copied) == sha(asset)})
            selection = folder / arm / 'selection.json'
            if selection.exists():
                source = folder / arm / read(selection)['selected'] / 'input/program.py'
                for version in ['replay', 'half_max', 'rotate']:
                    variant = folder / arm / version / 'input/program.py'
                    if variant.exists():
                        checks.append({'kind': 'unchanged_variant_source', 'path': str(variant.relative_to(OUT)),
                                       'pass': sha(source) == sha(variant)})
                replay = folder / arm / 'replay-check.json'
                if replay.exists():
                    checks.append({'kind': 'identical_replay_png', 'path': str(replay.relative_to(OUT)),
                                   'pass': read(replay)['same_png']})
    for path in OUT.glob('**/*.jpg'):
        with Image.open(path) as image:
            checks.append({'kind': 'bounded_preview', 'path': str(path.relative_to(OUT)),
                           'pass': max(image.size) <= 900 and path.stat().st_size <= 200 * 1024,
                           'size': list(image.size), 'bytes': path.stat().st_size})
    calls = []
    totals = {'image': 0, 'vlm': 0, 'tokens_recorded': 0, 'usage_missing': 0}
    ledger_path = OUT / 'reservations.json'
    for entry in read(ledger_path) if ledger_path.exists() else []:
        path = OUT / entry['path']
        record = read(path) if path.exists() else {}
        totals[entry['kind']] += 1
        usage = record.get('usage')
        totals['tokens_recorded'] += usage.get('total_tokens', 0) if isinstance(usage, dict) else 0
        totals['usage_missing'] += not isinstance(usage, dict) or 'total_tokens' not in usage
        calls.append({**entry, 'state': record.get('state'), 'http_status': record.get('http_status'),
                      'latency_s': record.get('latency_s'), 'usage': usage, 'returned_model': record.get('returned_model')})
        if entry['kind'] == 'image':
            checks.append({'kind': 'text_only_generation', 'path': entry['path'], 'pass': not record.get('reference_images')})
        else:
            images = record.get('request', {}).get('images', [])
            checks.append({'kind': 'single_attachment', 'path': entry['path'], 'pass': len(images) <= 1})
            for metadata in images:
                image_path = Path(metadata['path'])
                with Image.open(image_path) as image:
                    checks.append({'kind': 'bounded_unchanged_upload', 'path': str(image_path.relative_to(OUT)),
                        'pass': max(image.size) <= 900 and image_path.stat().st_size <= 200 * 1024
                                and sha(image_path) == metadata['sha256']})
    totals['within_caps'] = all(totals[kind] <= manifest['caps'][kind] for kind in ['image', 'vlm'])
    result = {'scope': 'offline_integrity_not_aesthetic_evidence', 'checks': checks, 'calls': calls, 'totals': totals,
              'source_budgets': source_budgets,
              'pass': all(check['pass'] for check in checks) and totals['within_caps']}
    (OUT / 'integrity-audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps({'pass': result['pass'], 'checks': len(checks), 'totals': totals,
                      'failed': [check for check in checks if not check['pass']]}, ensure_ascii=False))


if __name__ == '__main__':
    audit()
