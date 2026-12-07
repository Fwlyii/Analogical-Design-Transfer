from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.dynamic_codegen import GeneratedProgram, preview, run_program, sha256
from chartmeta.image_api import credential, save_record
from chartmeta.preservation import audit_preservation
from chartmeta.vision_api import VisionJSONClient

SOURCE = ROOT.parent / 'Analogy-Based'
BASELINE = ROOT / 'runs/chart-vlm-codegen-v21'
OUT = ROOT / 'runs/chart-vlm-codegen-v22'
JOBS = ['b-landuse-directlib1-r1', 'b-wind-directlib1-r1']
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')


class EditingProgram(GeneratedProgram):
    element_inventory: list[str]
    protected_elements: list[str]
    local_edit_plan: list[str]


EXAMPLE = json.dumps({'design_analysis': '原图设计与数据载体分析', 'rendering_strategy': '局部编辑操作',
    'asset_reuse': '实际保留和提取的物件以及方法', 'element_inventory': ['语义物件及其关系'],
    'protected_elements': ['保护对象及原图位置'], 'local_edit_plan': ['需要编辑的区域及原因'],
    'code': '完整可执行Python源代码', 'limitations': [], 'revision_notes': []}, ensure_ascii=False)


def read(path):
    return json.loads(path.read_text())


def prompt_for(folder):
    size = Image.open(folder / 'A/render.png').size
    return f'''你是对现有设计稿做精确局部编辑的视觉程序员。附件是生图模型已完成的作品，也是必须使用的像素素材。
任务是编辑这张作品的数据形状，使它遵守真实数据，同时尽可能保全作品；你没有重新设计整张海报的授权。
保持原尺寸{size[0]}x{size[1]}，保留主体构图、背景景深、光照、材质、标题、文字层级、语义物件及相互关系。
不要把“风格相似”当成“保留设计”。不能把原图改成只有相似颜色的普通条形图/面积图或扁平几何图。

先在回答中完成这三步，再写代码：
1. element_inventory：盘点图中实际看见的主体、装饰、数据载体、标签、背景和连接关系，区分数据几何与非数据物件。
2. protected_elements：指出应直接保留像素或提取后复用的语义物件和区域，不得只保留空白、天空和标题来充数。
3. local_edit_plan：只列为真实比例不得不编辑的载体边界、位置、占地和随之移动的关联部件。解释如何清理旧边界、避免重影、硬矩形接缝和物件变形。

编辑约束：
- 首选以原图副本为画布，编辑范围限定为你识别的数据载体及必要的关联区域。裁剪、遮罩、分段变换、纹理映射、局部背景补全由你根据这张图选择。
- 至少实际复用三处有语义的原图元素（按本图决定，不能只列标题/纯背景）。原图物件应保持可辨认的真实纹理和外观。
- 数据载体的长度/高度/面积必须由输入值计算，且真正改变输出像素；不可只替换数值标签，不可原图不动另加一幅小图代替修正。
- 让同组载体用同一种可比属性表达数据。保留原隐喻，避免用透视、最小尺寸截断或遮挡改变比例。非数据物件与标签不随载体压扁，可分层保留、平移。
- 新位置和旧位置只能有一套有效载体/标签；重建背景时不得用大色块遮盖主体，禁止大面积统一纯色覆盖原图再重画。
- 保留原文和给定数值的可读性，必要时局部移动标签，不能整页排版重做。旧标签若保留在被移动物件中，不得再复制一套。
- 如果当前工具无法干净分离或无法同时保持比例与设计，明确写入limitations，并尽量做最小编辑；不要假装完美或悄悄退回全页重绘。

执行环境：Python3.10，Pillow、numpy、math、random、json、pathlib、cairosvg、matplotlib可用。
无网络、没有其他模型、不可执行外部命令。/input/design.png 是完整原图；附件只缩小显示，所有坐标必须换算到原尺寸。
/input/brief.json 是数据权威来源，程序必须运行时读取 labels/values，不要把真实数据硬编码到程序。
字体 /fonts/NotoSansCJKsc-Regular.otf。仅写 /output 和 /tmp。固定随机种子，无交互。
输出 /output/render.png：与原图同尺寸的RGB完整海报。
输出 /output/geometry.json：{{"items":[{{"label":"原类别","value":真实值,"encoding":"统一编码","measure":实际绘制量,"description":"图上测量位置和边界"}}]}}。
measure来自实际绘制坐标/面积，不是直接抄数据；这个文件仅是工程自报，不能代替真实的视觉修正。
输出 /output/reuse.json：{{"assets":[{{"name":"物件名","role":"semantic_object或carrier_texture或background或typography","source_box":[左,上,右,下],"output_box":[左,上,右,下],"mask":null}}]}}。
这个清单至少包含三处可核验的语义元素；整数矩形右下端不含。原地保留时两框相同；缩放时使用Pillow LANCZOS便于核验。
如果物件有透明轮廓，可保存与output_box等大的8bit遮罩PNG，mask写相对/output文件名，白色为真实保留内部像素。不要用微小遮罩伪装整物件保留。
复杂变换另在asset_reuse说明；清单可以选择仍能做矩形像素比对的未变形子区域，不要虚报变换。
所有提取位置、分层和几何算法由你判断；没有人为提供的物件模板。
code是完整Python源码，无Markdown围栏、无解释性注释；推理放其他字段。

真实数据：\n{(folder / 'brief.json').read_text()}
原始设计要求（本轮已经有设计稿，不要再次自主设计；若存在冲突，说明最小局部解决办法）：\n{(folder / 'requirements.txt').read_text()}
'''


def prepare():
    if (OUT / 'manifest.json').exists():
        manifest = read(OUT / 'manifest.json')
        for relative, expected in manifest['inputs'].items():
            if sha256(OUT / relative) != expected:
                raise RuntimeError('frozen_input_changed: ' + relative)
        for relative, expected in manifest['implementation'].items():
            if sha256(ROOT / relative) != expected:
                raise RuntimeError('frozen_implementation_changed: ' + relative)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {'date': '2026-11-30', 'kind': 'same_case_development_multi_change_not_ablation',
                'maximum_generation_calls': 4, 'review_calls': 0, 'inputs': {}, 'implementation': {}}
    for job in JOBS:
        folder = OUT / 'samples' / job
        for relative in ['brief.json', 'requirements.txt', 'A/render.png', 'C/render.png']:
            destination = folder / relative.replace('C/', 'v21-C/')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(BASELINE / 'samples' / job / relative, destination)
        preview(folder / 'A/render.png', folder / 'A/vision.png')
        (folder / 'prompt.txt').write_text(prompt_for(folder))
        for path in folder.rglob('*'):
            if path.is_file():
                manifest['inputs'][str(path.relative_to(OUT))] = sha256(path)
    for relative in ['scripts/vlm-codegen-v22.py', 'scripts/codegen-sandbox.sh',
                     'src/chartmeta/dynamic_codegen.py', 'src/chartmeta/preservation.py',
                     'src/chartmeta/vision_api.py', 'src/chartmeta/image_api.py',
                     'docs/62-design-preserving-codegen.md', 'tests/test_dynamic_codegen.py',
                     'tests/test_preservation.py']:
        destination = OUT / 'implementation' / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, destination)
        manifest['implementation'][relative] = sha256(destination)
    save_record(OUT / 'manifest.json', manifest)


def execute(folder, target):
    size = Image.open(folder / 'A/render.png').size
    return run_program(target / 'input', target / 'output', SOURCE / '.venv', FONT,
                       ROOT / 'scripts/codegen-sandbox.sh', expected_size=size)


def generate(job, stage):
    folder = OUT / 'samples' / job
    target = folder / 'C' / stage
    if (target / 'status.json').exists():
        return read(target / 'status.json')
    target.mkdir(parents=True, exist_ok=True)
    prompt = (folder / 'prompt.txt').read_text()
    images = [folder / 'A/vision.png']
    if stage == 'refined':
        previous = folder / 'C/first'
        prompt += '\n这是唯一一次修订。第1张为必须保留的原稿，第2张（若有）为你的初稿。检查哪些原物件消失、变形、重影、接缝或数据载体仍不准，做最小修正。\n'
        prompt += '执行结果：' + (previous / 'status.json').read_text()
        if (previous / 'response.json').exists():
            prompt += '\n前稿完整回答：' + (previous / 'response.json').read_text()
        if (previous / 'preservation.json').exists():
            prompt += '\n像素诊断（不代表语义或比例正确）：' + (previous / 'preservation.json').read_text()
        if (previous / 'output/render.png').exists():
            images.append(preview(previous / 'output/render.png', previous / 'vision.png'))
    (target / 'prompt.txt').write_text(prompt)
    print('GENERATE', job, stage, 'images', len(images), flush=True)
    config = tomllib.loads((ROOT / 'config.thuvis.toml').read_text())
    settings = dict(config['vlm'], timeout_s=420)
    client = VisionJSONClient(settings, credential(config['image'], SOURCE), OUT / 'calls/generation')
    try:
        response = client.complete(f'{job}-{stage}', prompt, EditingProgram, images=images,
                                   max_tokens=18000, example=EXAMPLE)
        save_record(target / 'response.json', response)
        inputs = target / 'input'
        inputs.mkdir(exist_ok=True)
        (inputs / 'program.py').write_text(response['code'])
        shutil.copy2(folder / 'brief.json', inputs / 'brief.json')
        shutil.copy2(folder / 'A/render.png', inputs / 'design.png')
        status = execute(folder, target)
    except Exception as error:
        status = {'state': 'failed', 'error_type': type(error).__name__, 'error': str(error)[:500],
                  'render_success': False}
    save_record(target / 'status.json', status)
    if status.get('render_success'):
        audit = audit_preservation(folder / 'A/render.png', target / 'output/render.png', target / 'output/reuse.json')
        save_record(target / 'preservation.json', audit)
    print('RESULT', job, stage, status.get('state'), status.get('render_success'), flush=True)
    return status


def verify(job, selected):
    folder = OUT / 'samples' / job
    original = folder / 'C' / selected
    verification = folder / 'verification'
    for name in ['replay', 'counterfactual']:
        target = verification / name
        if not (target / 'input').exists():
            shutil.copytree(original / 'input', target / 'input')
            if name == 'counterfactual':
                brief = read(target / 'input/brief.json')
                index = brief['values'].index(max(brief['values']))
                brief['values'][index] /= 2
                save_record(target / 'input/brief.json', brief)
        status = execute(folder, target)
        save_record(target / 'status.json', status)
    replay = read(verification / 'replay/status.json')
    changed = read(verification / 'counterfactual/status.json')
    save_record(verification / 'result.json', {
        'replay_identical': replay.get('image_sha256') == sha256(original / 'output/render.png'),
        'counterfactual_render_success': changed.get('render_success'),
        'counterfactual_pixels_changed': changed.get('image_sha256') is not None and changed.get('image_sha256') != sha256(original / 'output/render.png'),
        'counterfactual_geometry': changed.get('geometry'),
        'evidence': 'input_sensitivity_not_visual_accuracy_proof'})
    if changed.get('render_success'):
        preview(verification / 'counterfactual/output/render.png', verification / 'counterfactual/preview.png', 700)


def report():
    summary = {'samples': [], 'calls': []}
    page = ['<!doctype html><meta charset="utf-8"><title>v22 原图保留验证</title>',
            '<style>body{font:16px sans-serif;background:#eee;margin:24px}.row{display:flex;gap:16px}figure{margin:0;flex:1;min-width:0}img{width:100%;max-width:420px}pre{white-space:pre-wrap}</style>',
            '<h1>v22 原图保留验证</h1><p>两例开发验证；原图 / v21 C / v22 C。点击缩略图打开完整图片。像素保留与几何自报都不是最终准确性证明。</p>']
    for job in JOBS:
        folder = OUT / 'samples' / job
        stages = {stage: read(folder / 'C' / stage / 'status.json') for stage in ['first', 'refined']
                  if (folder / 'C' / stage / 'status.json').exists()}
        selected = next((stage for stage in ['refined', 'first'] if stages.get(stage, {}).get('render_success')), None)
        selection = {'selected': selected, 'fallback_to_first': selected == 'first', 'stages': stages}
        save_record(folder / 'C/selection.json', selection)
        sample = {'job': job, **selection}
        if selected:
            shutil.copy2(folder / 'C' / selected / 'output/render.png', folder / 'C/render.png')
            sample['preservation'] = read(folder / 'C' / selected / 'preservation.json')
            verify(job, selected)
            sample['verification'] = read(folder / 'verification/result.json')
        summary['samples'].append(sample)
        page.append('<h2>' + html.escape(job) + '</h2><div class="row">')
        previews = []
        for arm in ['A', 'v21-C', 'C']:
            source = folder / arm / 'render.png'
            if not source.exists():
                continue
            thumb = preview(source, folder / arm / 'thumbnail.png', 525)
            page.append(f'<figure><figcaption>{arm}</figcaption><a href="{source.relative_to(OUT)}"><img loading="lazy" src="{thumb.relative_to(OUT)}"></a></figure>')
            with Image.open(thumb) as image:
                previews.append((arm, image.copy()))
        page.append('</div>')
        sheet = Image.new('RGB', (sum(image.width for _, image in previews), 555), 'white')
        draw = ImageDraw.Draw(sheet)
        offset = 0
        for arm, image in previews:
            draw.text((offset + 5, 5), arm, fill='black')
            sheet.paste(image, (offset, 30))
            offset += image.width
        sheet.save(folder / 'comparison.png')
    for path in sorted((OUT / 'calls/generation').glob('*.json')):
        call = read(path)
        summary['calls'].append({'name': path.stem, **{key: call.get(key) for key in ['state', 'returned_model', 'usage', 'latency_s']}})
    save_record(OUT / 'summary.json', summary)
    (OUT / 'review.html').write_text('\n'.join(page))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'run', 'report'])
    args = parser.parse_args()
    prepare()
    if args.action == 'run':
        for job in JOBS:
            for stage in ['first', 'refined']:
                generate(job, stage)
    if args.action in ['run', 'report']:
        report()


if __name__ == '__main__':
    main()
