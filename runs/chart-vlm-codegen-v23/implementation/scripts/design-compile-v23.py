from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.correct import LamaInpainter, SamSegmenter
from chartmeta.design_compile import CompilePlan, audit_render, prepare_assets
from chartmeta.dynamic_codegen import GeneratedProgram, preview, run_program, sha256
from chartmeta.image_api import credential, save_record
from chartmeta.vision_api import VisionJSONClient

SOURCE = ROOT.parent / 'Analogy-Based'
BASELINE = ROOT / 'runs/chart-vlm-codegen-v21'
OUT = ROOT / 'runs/chart-vlm-codegen-v23'
JOBS = ['b-landuse-directlib1-r1', 'b-wind-directlib1-r1']
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')

PLAN_EXAMPLE = json.dumps({
    'design_analysis': '原图的数据载体、视觉资产和关系',
    'encoding': '一个统一、可测量的编码及可见起点',
    'assets': [{'id': 'main_object', 'name': '完整主体', 'role': 'object', 'method': 'sam',
                'box': [0, 0, 100, 100], 'polygon': [], 'remove_from_scene': True, 'relation': '与载体的关系'}],
    'erasures': [{'name': '主体旧位置', 'polygon': [[0, 0], [100, 0], [100, 100]], 'target': 'both'}],
    'edit_regions': [[[0, 0], [100, 0], [100, 100], [0, 100]]],
    'protected_regions': [[0, 0, 20, 20]], 'relationships': ['主体与载体的接触或遮挡'],
    'asset_issues': [], 'ready_for_codegen': True, 'limitations': []
}, ensure_ascii=False)

CODE_EXAMPLE = json.dumps({
    'design_analysis': '资产和数据载体分析', 'rendering_strategy': '背景、资产、数据几何和文字分层合成',
    'asset_reuse': '使用/input/assets中的哪些资产', 'code': '完整可执行Python源代码',
    'limitations': [], 'revision_notes': []
}, ensure_ascii=False)


def read(path):
    return json.loads(path.read_text())


def client(folder):
    config = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    settings = dict(config['vlm'], timeout_s=420)
    return VisionJSONClient(settings, credential(config['image'], SOURCE), folder)


def original_prompt(folder):
    brief = read(folder / 'brief.json')
    size = Image.open(folder / 'A/render.png').size
    return f'''你是视觉资产编译规划师。附件是一张生图模型完成的设计稿，尺寸{size[0]}x{size[1]}。
你的工作不是重新设计海报，也不是直接写绘图代码，而是把它拆成可以被程序安全重组的资产和数据关系。
真实数据以brief.json为准：{json.dumps(brief, ensure_ascii=False)}

请识别：
- 哪些形状是真正承载数据、可以按真实值改变；用一个统一且可测量的encoding说明方向、基准和可见范围。
- 哪些主体、装饰、树木、动物、风机、食物、阴影和标签必须整体保护，不能被拉伸、分裂或复制。
- 哪些主体需要完整分割，哪些只应作为纹理或背景保留；一个主体尽量只有一个asset，保持部件关系。
- 哪些区域必须从原图清除旧载体/旧文字，哪些区域必须保持原像素。清除区域允许后续用LaMa补全，但不能用大片纯色盖住场景。

坐标按原图像素，左上角为0。每个asset用box给出大致完整包围框；SAM优先用于可独立分离的物件，polygon用于不规则载体或你能可靠圈出的主体，rect只用于标签牌/纹理等矩形层。polygon必须给出至少3个点。
通用工具会提取assets中的RGBA；remove_from_scene=true会用LaMa从原场景去除该物件。erasures里target=both会从清洁纹理和背景都擦除（适合旧数值和文字）；target=background只从背景擦除，清洁纹理仍保留该区域（适合数据载体）。
texture角色的资产不应remove_from_scene，动物/风机等可移动主体通常需要remove_from_scene。载体与主体分开清除：先清主体和文字，再清载体背景。原始资产旁另存-clean.png，是同一遮罩下清除旧字/主体后的版本，适合空白牌子和纹理。
protected_regions用矩形声明必须完全保留的区域，edit_regions用多边形声明允许修改的所有范围（包括移动目的地、清除区域及足够的边缘缓冲），不得将全页都列成可编辑。
资产计划必须能让代码保持原画幅，同时根据运行时brief.json修改数据几何。不要把标题、天空或纯背景算作核心语义资产。若单层位图无法可靠拆分，写入asset_issues并将ready_for_codegen=false。
输出一个JSON对象，字段必须完全按示例：{PLAN_EXAMPLE}'''


def plan_revision_prompt(folder, first_plan, asset_dir):
    brief = read(folder / 'brief.json')
    return f'''你是资产质量审查员。第1张图是原始设计，第2张图是根据上一份计划提取/清除后的资产总览。
数据权威：{json.dumps(brief, ensure_ascii=False)}
上一份资产计划：{json.dumps(first_plan, ensure_ascii=False)}
资产目录清单：{json.dumps(read(asset_dir / 'manifest.json'), ensure_ascii=False)}

检查每个核心物件是否完整、是否带入不该有的背景、是否出现重复主体；检查清除后的背景有无明显空洞、纹理接缝或把文字残留当背景；检查数据载体是否仍能作为统一几何编辑区域。
只做必要的计划修改。保留完整主体优先于把它切成碎片。如果SAM结果不可靠，改用polygon或扩大box并明确限制；如果不能安全复用，ready_for_codegen=false。
返回完整CompilePlan JSON，字段和格式完全按示例：{PLAN_EXAMPLE}'''


def code_prompt(folder, plan, manifest):
    brief = read(folder / 'brief.json')
    size = Image.open(folder / 'A/render.png').size
    return f'''你是执行视觉资产编译的Python程序员。你收到原始设计、真实数据、资产计划和已处理资产。
目标是输出与原稿同尺寸{size[0]}x{size[1]}的高质量海报：复杂视觉由/input/assets提供，程序只负责可靠合成、数据几何和动态文字。不要从头重画整张海报，不要把资产换成普通条形图。

真实数据（运行时读取，不能硬编码）：{json.dumps(brief, ensure_ascii=False)}
资产计划：{json.dumps(plan, ensure_ascii=False)}
资产清单：{json.dumps(manifest, ensure_ascii=False)}

必须遵守：
1. 从/input/brief.json读取labels和values；从/input/assets读取background.png、texture_clean.png及资产文件。资产具体选择由你依据计划和原图决定。
2. 保持原始画布尺寸和背景质量。受保护区域不能被改写；编辑限定在计划的edit_regions及数据载体关联区域。
3. 每个数据类别建立一个全画布carrier mask并写入/output/raster.json，字段为label、encoding（height/width/area）、mask。mask必须是最终实际可见载体的轮廓，不得把文字、装饰或背景算进去。统一编码的比例相对误差必须≤1个百分点，不得用不可见的geometry自报代替mask。
4. 每个标签从brief运行时格式化，写入/output/text.json，字段label、value_text、box；旧数值不能残留。标签应保持原设计位置、字号和层级，必要时只作局部移动，不能整页重新排版。
5. 保持主体和其关系：完整物件只能刚性平移或等比缩放；不把风机叶片、动物、食物和树木拉伸到载体尺寸；不能留下旧主体、双重标签、悬空或穿插的物件。使用资产透明遮罩合成，并让载体与物件接触。
6. 输出/output/render.png（RGB）、/output/raster.json、/output/text.json、/output/geometry.json，以及可选的/output/notes.json。geometry.json必须包含真实数据和实际绘制measure，但独立检查以raster mask为准。
7. 禁止网络、外部命令、其他模型和手写本例数据；只写/output和/tmp。字体在/fonts/NotoSansCJKsc-Regular.otf。代码不带Markdown围栏，不加解释性注释。

geometry.json格式为{{"items":[{{"label":"原类别","value":真实值,"encoding":"统一编码","measure":实际绘制量,"description":"测量位置"}}]}}。raster.json格式为{{"items":[{{"label":"原类别","encoding":"area或width或height","mask":"carrier-0.png"}}]}}。text.json格式为{{"items":[{{"label":"原类别","value_text":"实际绘制的数字字符串","box":[左,上,右,下]}}]}}。所有载体mask与完整画布同尺寸。
assets/allowed_edit.png是编辑许可遮罩；可在最后用它把保护区域恢复为/input/design.png，但不能因此把错误文字或旧载体藏回去。原始资产.png可能带有旧文字；牌子应使用-clean.png或清洁纹理，重新写入动态数值。
程序还会用原最大值减半、values逆序而labels不变两组数据运行。必须更新文字和几何，保证载体与文字都不越界、对象关系仍成立。不要将某个固定类别永远当最大尺度。无需画坐标轴、网格或新的推算数字。
如果资产计划本身有不可修复问题，不得偷偷全页重构；在limitations写明，并尽量输出最小编辑结果。返回完整GeneratedProgram JSON，字段和格式完全按示例：{CODE_EXAMPLE}'''


def refine_prompt(folder, plan, manifest, prior, diagnostics):
    return code_prompt(folder, plan, manifest) + f'''\n这是唯一一次程序修订。附件第二张是初稿渲染图。请根据初稿实际可见问题修订代码：重点清除重影/残留、保持主体完整、同步更新文字、修复越界和标签遮挡。不要增加新的整页视觉系统。
初稿运行状态：{json.dumps(diagnostics, ensure_ascii=False)}
初稿回答：{json.dumps(prior, ensure_ascii=False)}
'''


def copy_tree(source, target):
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / 'manifest.json').exists():
        frozen = read(OUT / 'manifest.json')
        for section, base in [('inputs', OUT), ('implementation', ROOT)]:
            for relative, expected in frozen[section].items():
                if sha256(base / relative) != expected:
                    raise RuntimeError('frozen_file_changed: ' + relative)
        return
    manifest = {'date': '2026-11-30', 'kind': 'asset_plan_compile_quality_pilot', 'jobs': JOBS,
                'max_calls': 8, 'review_calls': 0, 'inputs': {}, 'implementation': {}}
    for job in JOBS:
        source = BASELINE / 'samples' / job
        folder = OUT / 'samples' / job
        for relative in ['brief.json', 'requirements.txt', 'A/render.png']:
            destination = folder / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / relative, destination)
        preview(folder / 'A/render.png', folder / 'A/vision.png')
        for path in folder.rglob('*'):
            if path.is_file():
                manifest['inputs'][str(path.relative_to(OUT))] = sha256(path)
    for relative in ['scripts/design-compile-v23.py', 'scripts/codegen-sandbox.sh', 'src/chartmeta/design_compile.py',
                     'src/chartmeta/dynamic_codegen.py', 'src/chartmeta/vision_api.py', 'src/chartmeta/correct.py',
                     'src/chartmeta/image_api.py', 'docs/64-design-compile-pilot.md', 'tests/test_design_compile.py']:
        destination = OUT / 'implementation' / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, destination)
        manifest['implementation'][relative] = sha256(destination)
    save_record(OUT / 'manifest.json', manifest)


def generate_plan(job, stage, segmenter, inpainter):
    folder = OUT / 'samples' / job
    target = folder / 'plan' / stage
    if (target / 'response.json').exists():
        return read(target / 'response.json')
    target.mkdir(parents=True, exist_ok=True)
    if stage == 'first':
        prompt = original_prompt(folder)
        images = [folder / 'A/vision.png']
    else:
        first = read(folder / 'plan/first/response.json')
        assets = folder / 'assets/first'
        prompt = plan_revision_prompt(folder, first, assets)
        images = [folder / 'A/vision.png', assets / 'sheet.png']
    (target / 'prompt.txt').write_text(prompt)
    print('PLAN', job, stage, 'images', len(images), flush=True)
    response = client(OUT / 'calls/plan').complete(f'{job}-plan-{stage}', prompt, CompilePlan,
                                                     images=images, max_tokens=12000, example=PLAN_EXAMPLE)
    save_record(target / 'response.json', response)
    return response


def build_assets(job, stage, plan, segmenter, inpainter):
    folder = OUT / 'samples' / job
    output = folder / 'assets' / stage
    if (output / 'manifest.json').exists():
        return read(output / 'manifest.json')
    print('ASSETS', job, stage, flush=True)
    result = prepare_assets(folder / 'A/render.png', CompilePlan.model_validate(plan), output,
                            segmenter, inpainter, FONT)
    print('ASSETS DONE', job, stage, 'assets', len(result['assets']), 'failures', result['failures'], flush=True)
    return result


def generate_code(job, stage, plan, assets):
    folder = OUT / 'samples' / job
    target = folder / 'code' / stage
    if (target / 'status.json').exists():
        return read(target / 'status.json')
    target.mkdir(parents=True, exist_ok=True)
    prior = folder / 'code/first'
    if stage == 'first':
        prompt = code_prompt(folder, plan, assets)
        images = [folder / 'A/vision.png', folder / 'assets/revised/sheet.png']
    else:
        diagnostics = {'execution': read(prior / 'status.json')}
        if (prior / 'audit.json').exists():
            diagnostics['audit'] = read(prior / 'audit.json')
        check = folder / 'verification/first/result.json'
        if check.exists():
            diagnostics['counterfactual'] = read(check)
        previous = read(prior / 'response.json') if (prior / 'response.json').exists() else {}
        prompt = refine_prompt(folder, plan, assets, previous, diagnostics)
        images = [folder / 'A/vision.png']
        if (prior / 'vision.png').exists():
            images.append(prior / 'vision.png')
    (target / 'prompt.txt').write_text(prompt)
    schema = GeneratedProgram
    print('CODE', job, stage, 'images', len(images), flush=True)
    try:
        response = client(OUT / 'calls/code').complete(f'{job}-code-{stage}', prompt, schema,
                                                        images=images, max_tokens=18000, example=CODE_EXAMPLE)
    except Exception as error:
        status = {'state': 'failed', 'render_success': False, 'error': str(error)[:500]}
        save_record(target / 'status.json', status)
        return status
    save_record(target / 'response.json', response)
    inputs = target / 'input'
    inputs.mkdir(exist_ok=True)
    (inputs / 'program.py').write_text(response['code'])
    shutil.copy2(folder / 'brief.json', inputs / 'brief.json')
    shutil.copy2(folder / 'A/render.png', inputs / 'design.png')
    copy_tree(folder / 'assets/revised', inputs / 'assets')
    status = run_program(inputs, target / 'output', SOURCE / '.venv', FONT,
                         ROOT / 'scripts/codegen-sandbox.sh', expected_size=Image.open(folder / 'A/render.png').size)
    if status.get('render_success'):
        save_record(target / 'audit.json', audit_render(folder / 'A/render.png', target / 'output/render.png',
                                                        inputs / 'assets/allowed_edit.png', target / 'output', read(folder / 'brief.json')))
        preview(target / 'output/render.png', target / 'vision.png')
    save_record(target / 'status.json', status)
    print('CODE DONE', job, stage, status.get('render_success'), flush=True)
    return status


def run_one(job, segmenter, inpainter):
    first_plan = generate_plan(job, 'first', segmenter, inpainter)
    build_assets(job, 'first', first_plan, segmenter, inpainter)
    revised_plan = generate_plan(job, 'revised', segmenter, inpainter)
    build_assets(job, 'revised', revised_plan, segmenter, inpainter)
    if not revised_plan['ready_for_codegen']:
        save_record(OUT / 'samples' / job / 'skipped.json', {'reason': 'asset_plan_not_ready', 'issues': revised_plan['asset_issues']})
        return
    first_status = generate_code(job, 'first', revised_plan, read(OUT / 'samples' / job / 'assets/revised/manifest.json'))
    if first_status.get('render_success'):
        counterfactual(job, 'first')
    refined_status = generate_code(job, 'refined', revised_plan, read(OUT / 'samples' / job / 'assets/revised/manifest.json'))
    return {'first_plan': first_plan, 'revised_plan': revised_plan, 'first_status': first_status, 'refined_status': refined_status}


def counterfactual(job, selected):
    folder = OUT / 'samples' / job
    source = folder / 'code' / selected
    verification = folder / 'verification' / selected
    for name in ['replay', 'half_max', 'reversed']:
        target = verification / name
        if not (target / 'input').exists():
            copy_tree(source / 'input', target / 'input')
            brief = read(target / 'input/brief.json')
            if name == 'half_max':
                index = brief['values'].index(max(brief['values']))
                brief['values'][index] /= 2
            elif name == 'reversed':
                brief['values'] = list(reversed(brief['values']))
            save_record(target / 'input/brief.json', brief)
        status = run_program(target / 'input', target / 'output', SOURCE / '.venv', FONT,
                             ROOT / 'scripts/codegen-sandbox.sh', expected_size=Image.open(folder / 'A/render.png').size)
        save_record(target / 'status.json', status)
        if status.get('render_success'):
            save_record(target / 'audit.json', audit_render(folder / 'A/render.png', target / 'output/render.png',
                                                            target / 'input/assets/allowed_edit.png', target / 'output', read(target / 'input/brief.json')))
            preview(target / 'output/render.png', target / 'preview.png', 700)
    original_hash = sha256(source / 'output/render.png')
    result = {'replay_identical': read(verification / 'replay/status.json').get('image_sha256') == original_hash,
              'cases': {name: {'execution': read(verification / name / 'status.json'),
                               'audit': read(verification / name / 'audit.json') if (verification / name / 'audit.json').exists() else {}}
                        for name in ['half_max', 'reversed']}}
    result['engineering_pass'] = result['replay_identical'] and all(
        case['execution'].get('render_success') and case['audit'].get('structural_pass') for case in result['cases'].values())
    save_record(verification / 'result.json', result)


def report():
    summary = {'jobs': [], 'calls': []}
    for job in JOBS:
        folder = OUT / 'samples' / job
        statuses = {stage: read(folder / 'code' / stage / 'status.json') for stage in ['first', 'refined']
                    if (folder / 'code' / stage / 'status.json').exists()}
        stages = {}
        for stage, status in statuses.items():
            if status.get('render_success'):
                counterfactual(job, stage)
                stages[stage] = {'audit': read(folder / 'code' / stage / 'audit.json'),
                                 'verification': read(folder / 'verification' / stage / 'result.json')}
        qualified = [stage for stage in ['refined', 'first'] if stages.get(stage, {}).get('audit', {}).get('structural_pass')
                     and stages[stage]['verification']['engineering_pass']]
        candidate = next((stage for stage in ['refined', 'first'] if statuses.get(stage, {}).get('render_success')), None)
        sample = {'job': job, 'candidate': candidate, 'engineering_qualified': qualified,
                  'accepted': None, 'visual_review': 'pending', 'statuses': statuses, 'stages': stages}
        if (OUT / 'inspection.json').exists():
            inspections = read(OUT / 'inspection.json').get(job, {})
            sample['accepted'] = next((stage for stage in qualified if inspections.get(stage, {}).get('visual_pass')), None)
            sample['visual_review'] = inspections
        if candidate:
            shutil.copy2(folder / 'code' / candidate / 'output/render.png', folder / 'candidate.png')
        summary['jobs'].append(sample)
    for directory in [OUT / 'calls/plan', OUT / 'calls/code']:
        for path in sorted(directory.glob('*.json')):
            call = read(path)
            summary['calls'].append({'name': path.stem, 'state': call.get('state'), 'usage': call.get('usage'), 'latency_s': call.get('latency_s')})
    save_record(OUT / 'summary.json', summary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'run', 'report'])
    args = parser.parse_args()
    prepare()
    if args.action == 'run':
        segmenter = SamSegmenter(SOURCE / 'runtime/models/sam2/sam2.1-hiera-small')
        inpainter = LamaInpainter(SOURCE / 'runtime/models/lama/LaMa-ONNX/lama_fp32.onnx')
        for job in JOBS:
            try:
                run_one(job, segmenter, inpainter)
            except Exception as error:
                print('SAMPLE FAILED', job, type(error).__name__, str(error)[:500], flush=True)
                save_record(OUT / 'samples' / job / 'failure.json', {'type': type(error).__name__, 'error': str(error)[:500]})
        report()
    elif args.action == 'report':
        report()


if __name__ == '__main__':
    main()
