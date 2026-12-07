from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib.util
import json
from pathlib import Path
import sys

from pydantic import Field, create_model

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('scene_v29_resume_base', ROOT / 'scripts/scene-data-v29.py')
BASE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = BASE
SPEC.loader.exec_module(BASE)

DecimalObservation = create_model('DecimalObservation', __base__=BASE.Observation, **{
    name: (float, Field(ge=1, le=5)) for name in ['composition', 'texture_quality', 'integration', 'visual_appeal', 'scene_expression']
})
ORIGINAL_COMPLETE = BASE.complete
BASE.Observation = DecimalObservation
COMPACT = '\n输出长度要求：保持漂亮设计，但程序源代码总长度不得超过8000字符、约160行；整个JSON不得超过12000字符。使用精炼函数，避免冗长逐对象重复代码。先确保render.png和scene.json完整输出；不要输出未结束的字符串，不写注释或冗长分析。'


def recovered_complete(folder, name, prompt, schema, example, images=None, tokens=4500):
    path = folder / 'calls' / f'{name}.json'
    if path.exists():
        record = BASE.read(path)
        if record.get('state') == 'completed':
            response = schema.model_validate(record['response_json']).model_dump()
            BASE.save_record(folder / f'{name}.json', response)
            return response
        if record.get('answer'):
            try:
                response = schema.model_validate_json(record['answer']).model_dump()
            except ValueError:
                raise RuntimeError('saved_answer_incomplete_or_not_valid:' + name) from None
            recovery = folder / 'offline-recovery' / f'{name}.json'
            recovery.parent.mkdir(parents=True, exist_ok=True)
            BASE.save_record(recovery, {'original_record': str(path.relative_to(BASE.OUT)), 'original_record_sha256': BASE.sha(path), 'operation': 'accept_existing_fractional_scores_without_rounding', 'remote_calls_added': 0, 'response_json': response})
            BASE.save_record(folder / f'{name}.json', response)
            print('OFFLINE_RECOVERY', folder.name, name, flush=True)
            return response
        raise RuntimeError('previous_request_without_saved_answer_no_retry:' + name)
    return ORIGINAL_COMPLETE(folder, name, prompt, schema, example, images, tokens)


BASE.complete = recovered_complete


def run_arm(task, folder, arm, plan):
    selection_path = folder / arm / 'selection.json'
    if selection_path.exists():
        return BASE.read(selection_path)
    prompt = BASE.code_prompt(task, plan, arm) + COMPACT
    used_revision = False
    selected = 'first'
    try:
        program = BASE.complete(folder, f'{arm}-code', prompt, BASE.Program, BASE.PROGRAM_EXAMPLE, [folder / 'board.preview.jpg'], tokens=10500)
    except Exception:
        record_path = folder / 'calls' / f'{arm}-code.json'
        record = BASE.read(record_path) if record_path.exists() else {}
        if not record.get('answer'):
            raise
        BASE.record_failure(folder, f'{arm}-first-code', RuntimeError('saved_first_answer_truncated_or_invalid; use the single planned revision'))
        revision_prompt = prompt + '\n首份回答未形成完整可解析程序，以下是收到的原始回答。请使用唯一一次修订机会返回完整、简短、可运行的程序。\n' + record['answer']
        program = BASE.complete(folder, f'{arm}-revision', revision_prompt, BASE.Program, BASE.PROGRAM_EXAMPLE, [folder / 'board.preview.jpg'], tokens=10500)
        used_revision, selected = True, 'revised'
    status, audit = BASE.execute(task, folder, arm, selected, program['python_source'])
    image = folder / arm / selected / 'output/preview.jpg'
    observation = BASE.observe(folder, f'{arm}-internal', image, task) if image.exists() else None
    if not used_revision and (not audit['pass'] or observation is None or not BASE.score(observation, task)['joint_pass']):
        revision_prompt = prompt + '\n这是唯一一次修订机会。修复已报告问题，保留素材、场景和设计。返回完整程序。\n' + json.dumps({'previous_source': program['python_source'], 'engineering': audit, 'visual': observation}, ensure_ascii=False)
        program = BASE.complete(folder, f'{arm}-revision', revision_prompt, BASE.Program, BASE.PROGRAM_EXAMPLE, [image if image.exists() else folder / 'board.preview.jpg'], tokens=10500)
        revised_status, revised_audit = BASE.execute(task, folder, arm, 'revised', program['python_source'])
        used_revision = True
        if revised_status.get('render_success'):
            selected, status, audit = 'revised', revised_status, revised_audit
    result = {'selected': selected, 'render_success': status.get('render_success', False), 'audit': audit, 'revision_used': used_revision,
              'rule': 'revision_if_rendered_else_first_no_final_score_selection', 'execution_amendment': 'resume-amendment.json'}
    BASE.save_record(selection_path, result)
    return result


BASE.run_arm = run_arm


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--task', choices=[spec[0] for spec in BASE.SPECS])
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    tasks = BASE.prepare()
    path = BASE.OUT / 'resume-amendment.json'
    amendment = {'date': '2026-12-03', 'status': 'development_execution_amendment_not_confirmatory_protocol',
        'frozen_original_unchanged': True, 'adapter_sha256': BASE.sha(Path(__file__)),
        'changes': ['Accept original 1..5 fractional ratings without rounding; original failed records remain intact.',
                    'Require compact complete program JSON for future code calls in both arms to avoid observed truncation.',
                    'Known truncated first code answer may consume the already budgeted single revision; never more than two code calls per arm.',
                    'Requests without saved responses are never repeated; two baseline-image slots and one code slot remain uncertain.'],
        'thresholds_unchanged': True, 'caps_unchanged': {'image': 24, 'vlm': 96}, 'human_blind_review': 'not_run'}
    if path.exists() and BASE.read(path) != amendment:
        raise ValueError('resume_adapter_changed')
    BASE.save_record(path, amendment)
    for task in tasks:
        folder = BASE.OUT / task['id']
        for request in sorted((folder / 'calls').glob('*.json')):
            record = BASE.read(request)
            if record.get('state') != 'completed' and record.get('answer') and not any(key in request.stem for key in ['code', 'revision', 'plan']):
                try:
                    recovered_complete(folder, request.stem, '', DecimalObservation, BASE.OBS_EXAMPLE)
                except ValueError:
                    pass
    jobs = [(index, task) for index, task in enumerate(tasks) if args.task is None or task['id'] == args.task]
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 2))) as pool:
        pending = {pool.submit(BASE.run_task, task, index): task for index, task in jobs}
        for future in as_completed(pending):
            task = pending[future]
            try:
                future.result()
            except Exception as error:
                BASE.record_failure(BASE.OUT / task['id'], 'resume-task', error)
            BASE.report(tasks)
    BASE.report(tasks)


if __name__ == '__main__':
    main()
