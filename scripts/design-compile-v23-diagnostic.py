from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('compile_v23', ROOT / 'scripts/design-compile-v23.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


def main():
    pilot.prepare()
    for job in pilot.JOBS:
        folder = pilot.OUT / 'samples' / job
        path = folder / 'plan/revised/response.json'
        if not path.exists():
            continue
        if (folder / 'code/refined/status.json').exists():
            continue
        plan = pilot.read(path)
        assets = pilot.read(folder / 'assets/revised/manifest.json')
        pilot.save_record(folder / 'diagnostic-continuation.json', {
            'reason': 'plan review evaluated first assets; revised tool outputs now exist, but readiness remains false',
            'protocol_deviation': 'use reserved code calls to inspect revised assets through diagnostic rendering; preserve veto and exclude from accepted results',
            'extra_calls_beyond_original_cap': 0, 'plan_modified': False,
            'acceptance_eligible': plan['ready_for_codegen']})
        first = pilot.generate_code(job, 'first', plan, assets)
        if first.get('render_success'):
            pilot.counterfactual(job, 'first')
        pilot.generate_code(job, 'refined', plan, assets)
    pilot.report()


if __name__ == '__main__':
    main()
