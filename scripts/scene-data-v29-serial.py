from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('scene_v29_serial_resume', ROOT / 'scripts/scene-data-v29-resume.py')
RESUME = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = RESUME
SPEC.loader.exec_module(RESUME)
BASE = RESUME.BASE
ORIGINAL_RUN_ARM = BASE.run_arm


def run_arm(task, folder, arm, plan):
    selection_path = folder / arm / 'selection.json'
    response_path = folder / f'{arm}-revision.json'
    execution_path = folder / arm / 'revised/output/execution.json'
    internal_path = folder / 'calls' / f'{arm}-internal.json'
    if not selection_path.exists() and response_path.exists() and execution_path.exists() and internal_path.exists():
        response = BASE.read(response_path)
        execution = BASE.read(execution_path)
        internal = BASE.read(internal_path)
        if execution.get('render_success') and internal.get('state') == 'attempt_started' and not internal.get('answer'):
            source_path = folder / arm / 'revised/input/program.py'
            if source_path.read_text() != response['python_source']:
                raise ValueError('saved_revision_source_mismatch')
            result = {'selected': 'revised', 'render_success': True, 'audit': BASE.read(folder / arm / 'revised/audit.json'),
                'revision_used': True, 'internal_observation': 'interrupted_unknown_not_repeated',
                'rule': 'retain_already_rendered_single_revision_no_more_code_changes', 'execution_amendment': 'serial-continuation.json'}
            BASE.save_record(selection_path, result)
            print('RECOVER_RENDERED_REVISION', task['id'], arm, flush=True)
            return result
    return ORIGINAL_RUN_ARM(task, folder, arm, plan)


BASE.run_arm = run_arm


def main():
    tasks = BASE.prepare()
    amendment = {'date': '2026-12-04', 'adapter_sha256': BASE.sha(Path(__file__)),
        'prior_adapter_sha256': BASE.sha(Path(RESUME.__file__)), 'workers': 1, 'max_concurrent_remote_requests': 1,
        'max_images_per_request': 1, 'preview_long_edge_px': 900, 'preview_bytes': 204800,
        'handling': 'Keep completed revision after interrupted internal review; use its already planned final evaluation and data variants. Do not repeat uncertain requests.',
        'caps_and_scoring_unchanged': True}
    path = BASE.OUT / 'serial-continuation.json'
    if path.exists() and BASE.read(path) != amendment:
        raise ValueError('serial_adapter_changed')
    BASE.save_record(path, amendment)
    for index, task in enumerate(tasks):
        try:
            BASE.run_task(task, index)
        except Exception as error:
            BASE.record_failure(BASE.OUT / task['id'], 'serial-task', error)
        BASE.report(tasks)
        if BASE.STOP.is_set():
            break
    BASE.report(tasks)


if __name__ == '__main__':
    main()
