import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import jsonschema
from PIL import Image


experiment = Path(__file__).resolve().parents[1]
bridge = experiment.parent / 'sol-bridge'
conditions = json.loads((experiment / 'conditions.json').read_text())
metrics = json.loads((experiment / 'metrics.json').read_text())
layout_counts = defaultdict(Counter)
consumed = Counter()
rows = []
for condition in conditions:
    folder = experiment / condition['directory']
    consumed.update(path.stem for path in (folder / 'session-consumed').glob('*.json'))
    for path in sorted((folder / 'evaluated').glob('*.json')):
        entry = json.loads(path.read_text())
        candidate = entry['candidate']
        gates = entry['gates']['results']
        layout = candidate['scene']['layout']
        layout_counts[layout].update(generated=1, valid=int(not entry['validation_errors']),
                                     render_pass=int(entry['render']['passed']), accepted=int(entry['eligible']))
        preview = folder / 's5-render' / entry['candidate_id'] / 'preview.png'
        assert preview.exists()
        assert Image.open(preview).size == (912, 144)
        rows.append({'condition': condition['directory'], 'candidate_id': entry['candidate_id'],
                     'imagery': candidate['imagery'], 'layout': layout, 'accepted': entry['eligible'],
                     'validation_errors': entry['validation_errors'],
                     'G1': gates['G1']['passed'], 'G2': gates['G2']['passed'],
                     'G3': gates['G3']['passed'], 'G5': gates['G5']['passed'],
                     'numeric_recovery': gates['G3']['recovery'],
                     'narrative_recovery': gates['G3']['narrative_recovery'],
                     'render_pass': entry['render']['passed'],
                     'render_failures': [item for item in entry['render']['checks'] if item['passed'] is False],
                     'preview': str(preview.relative_to(experiment))})
requests = []
for identifier, uses in sorted(consumed.items()):
    request_path = bridge / 'requests' / f'{identifier}.json'
    request = json.loads(request_path.read_text())
    response = json.loads(Path(request['output_path']).read_text())
    jsonschema.validate(response, request['output_schema'])
    requests.append({'job_id': identifier, 'task': request['task'], 'logical_consumptions': uses,
                     'request': str(request_path), 'response': request['output_path'],
                     'images': request.get('images', [])})
assert len(conditions) == metrics['conditions_completed'] == 6
assert len(rows) == 12
assert sum(row['accepted'] for row in rows) == sum(item['accepted'] for item in metrics['metrics'].values())
assert not json.loads((bridge / 'pending.json').read_text())
with (experiment / 'calibration.csv').open() as handle:
    calibration_rows = list(csv.DictReader(handle))
assert len(calibration_rows) == 12
assert sum(consumed.values()) == sum(item['model_calls'] for item in metrics['metrics'].values())
summary = {'conditions_completed': len(conditions), 'candidates': len(rows),
           'accepted': sum(row['accepted'] for row in rows), 'pending': 0,
           'layouts': {name: dict(counts) for name, counts in sorted(layout_counts.items())},
           'logical_consumptions': sum(consumed.values()), 'unique_requests': len(consumed),
           'unique_tasks': dict(Counter(item['task'] for item in requests)),
           'calibration_rows': len(calibration_rows), 'candidates_detail': rows, 'requests': requests}
(Path(__file__).parent / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({key: value for key, value in summary.items() if key not in ('requests', 'candidates_detail')}, ensure_ascii=False, indent=2))
