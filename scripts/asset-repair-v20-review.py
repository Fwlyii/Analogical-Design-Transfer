"""串行评审修订图；复用 v19 估读记录，并明示其并非同批重新评审。"""
from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='r1', choices=['r1', 'r2', 'r3', 'r4'])
    parser.add_argument('--recover-recorded', action='store_true', help='Recover saved HTTP 200 answers offline; never issue a new request.')
    args = parser.parse_args()
    repair = load('asset_repair_runner', 'asset-repair-v20.py')
    review = load('asset_repair_reviewer', 'asset-assembly-v19-review.py')
    review.Geometry.model_rebuild(_types_namespace=vars(review))
    review.Pair.model_rebuild(_types_namespace=vars(review))
    root = repair.OUT / args.version
    review.OUT = root
    review.runner.JOBS = repair.JOBS
    snapshot = root / 'evaluation-implementation'
    for filename in ['scripts/asset-repair-v20-review.py', 'scripts/asset-assembly-v19-review.py',
                     'scripts/asset-assembly-v19.py', 'src/chartmeta/vision_api.py',
                     'src/chartmeta/image_api.py', 'src/chartmeta/screen.py']:
        target = snapshot / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(ROOT / filename, target)
    for job in repair.JOBS:
        source = repair.SOURCE / job
        folder = root / 'samples' / job
        if repair.read(folder / 'C/status.json')['status'] != 'repaired_unverified':
            raise ValueError('repair_not_ready:' + job)
        (folder / 'A/evaluation').mkdir(parents=True, exist_ok=True)
        for original, target in [('C/raw.png', 'A/raw.png'), ('C/evaluation/ocr.json', 'A/ocr.json'),
                                 ('C/evaluation/result.json', 'A/evaluation/result.json'),
                                 ('brief.json', 'brief.json')]:
            destination = folder / target
            if not destination.exists():
                shutil.copy2(source / original, destination)
    review.prepare()
    results = []
    for job in repair.JOBS:
        for arm in ['C', 'pair']:
            if args.recover_recorded:
                path = root / 'calls/review' / (job+'-'+arm+'.json')
                record = repair.read(path) if path.exists() else {}
                if record.get('state') != 'completed':
                    if record.get('http_status') != 200 or not record.get('answer'):
                        print('No recoverable answer', job, arm, flush=True)
                        results.append(False)
                        continue
                    schema = review.Pair if arm == 'pair' else review.Geometry
                    from chartmeta.vision_api import strip_fence
                    parsed = schema.model_validate_json(strip_fence(record['answer'])).model_dump()
                    archive = root / 'calls/review-before-schema-fix' / path.name
                    archive.parent.mkdir(parents=True, exist_ok=True)
                    if not archive.exists():
                        shutil.copy2(path, archive)
                    record.update(state='completed', response_json=parsed,
                                  recovery='offline validation after registering imported schema module; no additional API call',
                                  usage_unavailable_reason='Original namespace exception occurred before usage was recorded.')
                    repair.save_record(path, record)
            results.append(review.guarded((job, arm)))
    repair.save_record(root / 'evaluation-status.json', {
        'completed': sum(results), 'requested': len(results),
        'reviewer': 'deepseek/deepseek-v4-pro',
        'A_means': 'v19 code assembly, not the original image',
        'C_means': 'v20 development repair',
        'baseline_geometry': 'reused v19 records; not a simultaneous rerun',
        'limits': 'two seen development samples; no human blind review or significance test',
    })
    print('Completed', sum(results), '/', len(results), flush=True)


if __name__ == '__main__':
    main()
