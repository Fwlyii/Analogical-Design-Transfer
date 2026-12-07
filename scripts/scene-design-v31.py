from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('v30', ROOT / 'scripts/scene-design-v30.py')
PREVIOUS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREVIOUS)
BASE = PREVIOUS.BASE
OUT = ROOT / 'runs/scene-design-v31'
OLD = ROOT / 'runs/scene-design-v30'
PREVIOUS.OUT = OUT
BASE.OUT = OUT
PREVIOUS.CAPS = {'image': 0, 'vlm': 12}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    BASE.save_record(path, value)


def program_source(task):
    folder = ROOT / 'scripts/scene-design-v31'
    return (folder / 'common.py').read_text() + '\n' + (folder / f'{task}.py').read_text()


def render(task, candidate, variant='original', frozen=None):
    brief = BASE.read(OLD / task / 'c/first/input/brief.json')
    if variant in ['half_max', 'rotate']:
        brief = BASE.variants(brief)[variant]
    elif variant == 'zero':
        brief['values'] = [0.] * len(brief['values'])
        brief['display_source'] = '合成变化｜非真实统计'
    elif variant not in ['original', 'replay']:
        raise ValueError('Unknown variant')
    directory = OUT / task / candidate / variant
    input_dir, output_dir = directory / 'input', directory / 'output'
    source = (frozen / 'program.py').read_text() if frozen else program_source(task)
    if (input_dir / 'program.py').exists():
        if (input_dir / 'program.py').read_text() != source:
            raise ValueError('Immutable candidate source; use a new candidate ID')
    else:
        input_dir.mkdir(parents=True)
        (input_dir / 'program.py').write_text(source)
        save(input_dir / 'brief.json', brief)
        for index in range(4):
            shutil.copy2(OLD / task / f'assets-b/asset{index}.png', input_dir / f'asset{index}.png')
        shutil.copy2(OUT / 'resources/NotoSerifCJKsc-Bold.otf', input_dir / 'title.otf')
        save(directory / 'provenance.json', {'authorship': 'Codex directly authored and visually revised code; development, not unattended generation', 'candidate': candidate, 'variant': variant, 'input_hashes': {path.name: BASE.sha(path) for path in sorted(input_dir.iterdir())}, 'source_characters': len(source), 'new_image_calls': 0})
    result = BASE.run_program(input_dir, output_dir, BASE.SOURCE / '.venv', BASE.FONT, ROOT / 'scripts/codegen-sandbox-serial.sh', expected_size=(1024, 1024))
    if not result['render_success']:
        raise RuntimeError(json.dumps(result, ensure_ascii=False))
    BASE.preview(output_dir / 'render.png', output_dir / 'preview.jpg')
    audit = PREVIOUS.audit_scene(output_dir, brief)
    if not any(brief['values']):
        scene = BASE.read(output_dir / 'scene.json')
        audit = {'pass': all(row['value'] == 0 and row['start'][1] == row['end'][1] for row in scene['items']) and all(relation['ok'] for relation in scene['relations']), 'errors': [], 'evidence': 'self_report_zero_value_extension; normalized positive-height audit is undefined for all-zero input'}
    save(directory / 'audit.json', audit)
    print(task, candidate, variant, result['seconds'], 'seconds', flush=True)
    return directory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['render', 'validate', 'critique'])
    parser.add_argument('--task', required=True, choices=['water', 'wind'])
    parser.add_argument('--candidate', required=True)
    args = parser.parse_args()
    if args.action == 'render':
        render(args.task, args.candidate)
    elif args.action == 'validate':
        frozen = OUT / args.task / args.candidate / 'original/input'
        for variant in ['replay', 'half_max', 'rotate', 'zero']:
            render(args.task, args.candidate, variant, frozen)
        original = frozen.parent / 'output/render.png'
        replay = frozen.parents[1] / 'replay/output/render.png'
        save(frozen.parents[1] / 'replay-check.json', {'identical_png': BASE.sha(original) == BASE.sha(replay), 'original_sha256': BASE.sha(original), 'replay_sha256': BASE.sha(replay)})
    else:
        directory = OUT / args.task / args.candidate / 'development-critique'
        (directory / 'calls').mkdir(parents=True, exist_ok=True)
        (directory / 'offline-recovery').mkdir(exist_ok=True)
        brief = BASE.read(OLD / args.task / 'c/first/input/brief.json')
        prompt = f'''你是严格的杂志信息设计美术指导。这是一张开发候选，只看这张图，不知道它的制作方法。目标场景：{brief['scene']}。目标风格：{brief['style']}。
请指出真正影响精致感或数据辨识的问题，并给最多五项具体且能用合成代码完成的修改。注意标题与背景融合、材质光照、物件接触、文字/物件遮挡、下方场景是否平面；不要只说增强设计感。保留数值和真实数据边界，不能加高小值、移错台面。无需为了凑数编问题；图已足够好时说明剩余差距。不要评分。这是修改建议，不是最终测试。'''
        PREVIOUS.complete(directory, 'critique', prompt, PREVIOUS.Critique, None, [OUT / args.task / args.candidate / 'original/output/preview.jpg'], tokens=3000)


if __name__ == '__main__':
    main()
