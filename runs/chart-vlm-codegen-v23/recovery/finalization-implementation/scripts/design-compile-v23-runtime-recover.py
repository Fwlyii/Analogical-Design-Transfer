from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('compile_v23', ROOT / 'scripts/design-compile-v23.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
from chartmeta.design_compile import audit_render
from chartmeta.dynamic_codegen import GeneratedProgram, preview, run_program
from chartmeta.image_api import save_record


def main():
    pilot.prepare()
    recovery = pilot.OUT / 'recovery/program-runtime'
    recovery.mkdir(parents=True, exist_ok=True)
    for job in pilot.JOBS:
        folder = pilot.OUT / 'samples' / job
        for stage in ['first', 'refined']:
            target = folder / 'code' / stage
            status_path = target / 'status.json'
            if not status_path.exists() or pilot.read(status_path).get('render_success'):
                continue
            archive = recovery / job / stage
            if (archive / 'recovery.json').exists():
                continue
            archive.mkdir(parents=True, exist_ok=True)
            shutil.copy2(status_path, archive / 'original-status.json')
            response_path = target / 'response.json'
            if not response_path.exists():
                call = pilot.read(pilot.OUT / 'calls/code' / f'{job}-code-{stage}.json')
                text = call.get('answer', '')
                start, end = text.find('{'), text.rfind('}') + 1
                if start < 0 or end <= start:
                    save_record(archive / 'recovery.json', {'recovered': False, 'reason': 'no_complete_json'})
                    continue
                try:
                    response = GeneratedProgram.model_validate_json(text[start:end]).model_dump()
                    compile(response['code'], 'program.py', 'exec')
                except (ValueError, SyntaxError) as error:
                    save_record(archive / 'recovery.json', {'recovered': False, 'reason': str(error)[:400]})
                    continue
                save_record(response_path, response)
                save_record(archive / 'format-recovery.json', {'source_span': [start, end], 'removed_prefix': text[:start],
                                                             'code_modified': False, 'request_repeated': False})
            response = pilot.read(response_path)
            inputs = target / 'input'
            inputs.mkdir(exist_ok=True)
            (inputs / 'program.py').write_text(response['code'])
            shutil.copy2(folder / 'brief.json', inputs / 'brief.json')
            shutil.copy2(folder / 'A/render.png', inputs / 'design.png')
            if not (inputs / 'assets').exists():
                shutil.copytree(folder / 'assets/revised', inputs / 'assets')
            if (target / 'output').exists():
                shutil.move(str(target / 'output'), str(archive / 'original-output'))
            print('RUNTIME RECOVERY', job, stage, flush=True)
            status = run_program(inputs, target / 'output', pilot.SOURCE / '.venv', pilot.FONT,
                                 ROOT / 'scripts/codegen-sandbox-serial.sh', expected_size=pilot.Image.open(folder / 'A/render.png').size)
            save_record(status_path, status)
            if status.get('render_success'):
                save_record(target / 'audit.json', audit_render(folder / 'A/render.png', target / 'output/render.png',
                    inputs / 'assets/allowed_edit.png', target / 'output', pilot.read(folder / 'brief.json')))
                preview(target / 'output/render.png', target / 'vision.png')
            save_record(archive / 'recovery.json', {'recovered': status.get('render_success'), 'code_modified': False,
                'request_repeated': False, 'runtime_change': 'OPENCV_FOR_THREADS_NUM=1 via sandbox wrapper'})
    original_runner = pilot.run_program
    def serial_runner(inputs, output, runtime, font, sandbox_script, **kwargs):
        return original_runner(inputs, output, runtime, font, ROOT / 'scripts/codegen-sandbox-serial.sh', **kwargs)
    pilot.run_program = serial_runner
    pilot.report()


if __name__ == '__main__':
    main()
