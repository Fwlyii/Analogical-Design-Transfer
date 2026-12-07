from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('v31_eval', ROOT / 'scripts/scene-design-v31-evaluate.py')
EVAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVAL)
RUN, BASE, PREVIOUS, OUT = EVAL.RUN, EVAL.BASE, EVAL.PREVIOUS, EVAL.OUT


def main():
    initial = BASE.read(OUT / 'evaluation/results.json')
    if len(initial) != 10:
        raise ValueError('Finish the first serial evaluation stage before starting the repair stage')
    PREVIOUS.CAPS = {'image': 0, 'vlm': 15}
    folder = OUT / 'evaluation-repair'
    (folder / 'calls').mkdir(parents=True, exist_ok=True)
    (folder / 'offline-recovery').mkdir(exist_ok=True)
    files = [Path(__file__), OUT / 'repair-stage.json']
    for task, candidate in [('water', 'r03'), ('wind', 'r05')]:
        for variant in ['original', 'half_max', 'rotate', 'zero', 'replay']:
            directory = OUT / task / candidate / variant
            files.extend(sorted((directory / 'input').iterdir()))
            files.extend([directory / 'output/render.png', directory / 'output/preview.jpg', directory / 'output/scene.json'])
    hashes = {str(path.relative_to(ROOT)): BASE.sha(path) for path in files}
    manifest_path = OUT / 'selected-freeze.json'
    manifest = {'selected': {'water': 'r03', 'wind': 'r05'}, 'hashes': hashes, 'reason': 'wind unit-plaque clearance repair after visual stress check; retain original stage in evaluation/'}
    if manifest_path.exists() and BASE.read(manifest_path) != manifest:
        raise ValueError('Selected files changed')
    RUN.save(manifest_path, manifest)
    prompt_record = BASE.read(OUT / 'evaluation/calls/sample-03.json')
    prompt = prompt_record['request']['prompt'].split('\n只输出一个 JSON 对象，不要 Markdown，不要解释。字段与下面的示例完全相同，把示例中的值换成你的判断：\n')[0]
    example = dict(BASE.OBS_EXAMPLE, target_structure_confirmed=True, structure_evidence='具体可见形状证据')
    results = []
    for index, variant in enumerate(['original', 'half_max', 'rotate']):
        brief = BASE.read(OUT / 'wind/r05' / variant / 'input/brief.json')
        observation = PREVIOUS.complete(folder, f'check-{index + 1:02d}', prompt, EVAL.StructureObservation, example, [OUT / 'wind/r05' / variant / 'output/preview.jpg'], tokens=5500)
        score = BASE.score(observation, brief)
        score['target_structure_confirmed'] = observation['target_structure_confirmed']
        if not observation['target_structure_confirmed']:
            score['errors'].append('target_structure_not_confirmed')
            score['data_pass'] = False
            score['joint_pass'] = False
        record = {'sample': f'check-{index + 1:02d}', 'task': 'wind', 'method': 'v31', 'candidate': 'r05', 'variant': variant, 'score': score}
        results.append(record)
        RUN.save(folder / 'results.json', results)
        print(json.dumps(record, ensure_ascii=False), flush=True)
    RUN.save(OUT / 'wind/selection.json', {'selected': 'r05', 'reason': 'fix unit plaque overlap seen in r04 rotated-data render, with unchanged data geometry', 'previous': 'r04', 'stage': 'development repair; all prior results retained'})


if __name__ == '__main__':
    main()
