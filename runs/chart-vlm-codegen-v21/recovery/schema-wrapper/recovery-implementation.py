from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.dynamic_codegen import GeneratedProgram, run_program, sha256
from chartmeta.image_api import save_record


def extract_schema_values(answer):
    decoder = json.JSONDecoder()
    extracted, spans = {}, {}
    for name in GeneratedProgram.model_fields:
        matches = list(re.finditer(r'(?<!\\)"' + re.escape(name) + r'"\s*:', answer))
        if len(matches) != 1:
            raise ValueError('ambiguous_or_missing_field: ' + name)
        tail_start = matches[0].end()
        marker = re.search(r'(?<!\\)"value"\s*:\s*', answer[tail_start:])
        if marker is None:
            raise ValueError('missing_schema_value: ' + name)
        value_start = tail_start + marker.end()
        value, end = decoder.raw_decode(answer[value_start:])
        extracted[name] = value
        spans[name] = {'start': value_start, 'end': value_start + end}
    validated = GeneratedProgram.model_validate(extracted).model_dump()
    compile(validated['code'], 'unchanged_model_program.py', 'exec')
    return validated, spans


def load_runner():
    spec = importlib.util.spec_from_file_location('v21_recovery_runner', ROOT / 'scripts/vlm-codegen-v21.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def recover():
    runner = load_runner()
    job, arm = 'b-wind-directlib1-r1', 'B'
    target = runner.OUT / 'samples' / job / arm / 'first'
    archive = runner.OUT / 'recovery/schema-wrapper'
    archive.mkdir(parents=True, exist_ok=True)
    if (archive / 'recovery.json').exists():
        return
    call = runner.OUT / 'calls/generation' / f'{job}-{arm}-first.json'
    original = runner.read(call)
    if original.get('http_status') != 200 or not original.get('answer'):
        raise ValueError('recovery_requires_saved_http200_answer')
    response, spans = extract_schema_values(original['answer'])
    shutil.copy2(call, archive / 'original-call.json')
    shutil.copy2(target / 'status.json', archive / 'original-status.json')
    shutil.copy2(Path(__file__), archive / 'recovery-implementation.py')
    save_record(target / 'response.json', response)
    input_dir = target / 'input'
    input_dir.mkdir(exist_ok=True)
    (input_dir / 'program.py').write_text(response['code'])
    shutil.copy2(target.parents[1] / 'brief.json', input_dir / 'brief.json')
    status = run_program(input_dir, target / 'output', runner.SOURCE / '.venv', runner.FONT, ROOT / 'scripts/codegen-sandbox.sh')
    status['response_recovery'] = 'schema_value_extraction_no_code_edits_no_new_request'
    save_record(target / 'status.json', status)
    recovered = dict(original)
    recovered.update(state='completed', response_json=response,
                     recovery='unambiguous_schema_value_extraction_from_saved_answer',
                     original_record='recovery/schema-wrapper/original-call.json')
    save_record(call, recovered)
    save_record(archive / 'recovery.json', {'job': job, 'arm': arm, 'stage': 'first',
                'new_api_requests': 0, 'manual_program_changes': 0, 'field_source_spans': spans,
                'program_sha256': sha256(input_dir / 'program.py'), 'render_success': status['render_success'],
                'missing_metadata': ['usage', 'returned_model'],
                'reason': 'Model emitted schema-shaped wrappers with literal value fields and unbalanced braces. Only JSON string/array values were decoded; program bytes were not edited.'})
    print('Recovered existing model program:', status['state'], status['render_success'], flush=True)


def resume():
    runner = load_runner()
    job, arm = 'b-wind-directlib1-r1', 'B'
    archive = runner.OUT / 'recovery/schema-wrapper'
    for relative in ['refined/status.json', 'selection.json']:
        path = runner.OUT / 'samples' / job / arm / relative
        if path.exists():
            record = runner.read(path)
            if record.get('state') == 'skipped' or record.get('selected', 'present') is None:
                shutil.move(str(path), str(archive / ('previous-' + relative.replace('/', '-'))))
    runner.generate_one(job, arm, 'refined')
    runner.select_final(job, arm)
    for relative in [f'{arm}/result.json', 'pair-BC/result.json']:
        path = runner.OUT / 'review' / job / relative
        if path.exists() and runner.read(path).get('state') == 'missing_image':
            shutil.move(str(path), str(archive / ('previous-review-' + relative.replace('/', '-'))))
    runner.geometry_review(job, arm)
    runner.appearance_review(job, 'BC', ['B', 'C'])
    runner.report()
    runner.validate()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['recover', 'resume'])
    args = parser.parse_args()
    (recover if args.action == 'recover' else resume)()


if __name__ == '__main__':
    main()
