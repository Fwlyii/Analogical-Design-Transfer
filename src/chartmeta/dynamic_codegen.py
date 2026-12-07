from __future__ import annotations

import hashlib
import json
import math
import os
import resource
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image
from pydantic import BaseModel, Field

from .image_api import save_record


class GeneratedProgram(BaseModel):
    design_analysis: str
    rendering_strategy: str
    asset_reuse: str
    code: str = Field(min_length=50)
    limitations: list[str]
    revision_notes: list[str]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preview(source: Path, destination: Path, limit: int = 1200) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image = image.convert('RGB')
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        image.save(destination)
    return destination


def audit_geometry(path: Path, brief: dict) -> dict:
    if not path.is_file():
        return {'valid': False, 'reason': 'missing_geometry', 'evidence': 'model_self_report'}
    try:
        geometry = json.loads(path.read_text())
        items = geometry['items']
        if sorted(item['label'] for item in items) != sorted(brief['labels']):
            raise ValueError('labels_missing_or_duplicated')
        truth = dict(zip(brief['labels'], brief['values']))
        measures = [float(item['measure']) for item in items]
        if not all(math.isfinite(value) and value >= 0 for value in measures) or max(measures) <= 0:
            raise ValueError('invalid_measures')
        if any(not math.isclose(float(item['value']), truth[item['label']]) for item in items):
            raise ValueError('data_mismatch')
        if len({item['encoding'] for item in items}) != 1:
            raise ValueError('inconsistent_encoding')
        peak = max(truth.values())
        errors = [abs(measure / max(measures) - truth[item['label']] / peak) * 100
                  for item, measure in zip(items, measures)]
        return {'valid': max(errors) <= 0.5, 'mae_pp': sum(errors) / len(errors),
                'max_error_pp': max(errors), 'evidence': 'model_self_report_not_pixel_validation'}
    except (ValueError, KeyError, TypeError, ZeroDivisionError) as error:
        return {'valid': False, 'reason': str(error), 'evidence': 'model_self_report'}


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (100, 110))
    resource.setrlimit(resource.RLIMIT_AS, (4 * 1024 ** 3, 4 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 ** 2, 32 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_program(input_dir: Path, output_dir: Path, runtime: Path, font: Path,
                sandbox_script: Path, timeout_s: int = 120,
                expected_size: tuple[int, int] = (1024, 1536)) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    status_path = output_dir / 'execution.json'
    if status_path.exists():
        return json.loads(status_path.read_text())
    environment = {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
                   'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
                   'PYTHONDONTWRITEBYTECODE': '1', 'MPLCONFIGDIR': '/tmp/matplotlib',
                   'XDG_CACHE_HOME': '/tmp/cache'}
    started = time.monotonic()
    result = {'state': 'started', 'code_sha256': sha256(input_dir / 'program.py'),
              'network': 'isolated_namespace', 'credentials': 'not_inherited'}
    save_record(status_path, result)
    with tempfile.TemporaryDirectory(prefix='adt-codegen-sandbox-') as sandbox_root:
        command = ['unshare', '--user', '--map-root-user', '--mount', '--net', '--pid', '--fork',
                   'bash', str(sandbox_script.resolve()), sandbox_root, str(input_dir.resolve()),
                   str(output_dir.resolve()), str(runtime.resolve()), str(font.resolve())]
        with (output_dir / 'stdout.log').open('w') as stdout, (output_dir / 'stderr.log').open('w') as stderr:
            process = subprocess.Popen(command, env=environment, stdout=stdout, stderr=stderr,
                                       start_new_session=True, preexec_fn=_limits)
            try:
                process.wait(timeout=timeout_s)
                result.update(state='completed' if process.returncode == 0 else 'failed',
                              returncode=process.returncode)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                result.update(state='timeout', returncode=process.returncode)
    result['seconds'] = round(time.monotonic() - started, 3)
    result['stderr_tail'] = (output_dir / 'stderr.log').read_text(errors='replace')[-5000:]
    image_path = output_dir / 'render.png'
    result['image_valid'] = False
    if image_path.is_file():
        try:
            with Image.open(image_path) as image:
                result['size'] = list(image.size)
                image.verify()
            result['expected_size'] = list(expected_size)
            result['image_valid'] = result['size'] == list(expected_size)
            result['image_sha256'] = sha256(image_path)
        except (OSError, ValueError) as error:
            result['image_error'] = str(error)
    result['geometry'] = audit_geometry(output_dir / 'geometry.json', json.loads((input_dir / 'brief.json').read_text()))
    result['render_success'] = result['state'] == 'completed' and result['image_valid']
    save_record(status_path, result)
    return result
