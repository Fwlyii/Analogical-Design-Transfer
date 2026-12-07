from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import math
import re
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
ASSETS = DOCS / 'code-gallery'
FONT = Path('/home/wenli/.local/share/fonts/NotoSansCJKsc-Regular.otf')
TITLES = {
    'water': '食物背后的水', 'wind': '风电的二十年',
    'electricity': '电力抵达的高度', 'wealth': '财富的高度',
    'renewables': '电力中的可再生份额', 'plastic': '塑料产量的轨迹',
    'energy': 'CLEAN ENERGY', 'commute': 'CITY COMMUTE',
    'reading': 'READ & REFUEL', 'forest': 'FOREST WATCH',
    'coffee': '咖啡图形', 'coins': '金币图形',
    'b-landuse-directlib1-r1': '食物土地占用',
    'b-wind-directlib1-r1': '全球风电',
    'b-elecaccess-directlib2-r2': '电力覆盖',
    'b-gdppc-directlib1-r1': '人均 GDP',
    'b-water-directlib3-r2': '食物用水',
    'b-ev-directlib1-r2': '电动车',
    'b-forest-directlib1-r1': '森林',
    'b-lifeexp-directlib1-r2': '预期寿命',
}
METHODS = [
    dict(id='M01', versions='v18', title='设计稿代码修正',
         summary='生图模型先给出完整设计稿，代码解析数据载体、测量现有比例，再用抠图、伸缩、遮罩和背景修补修正几何。',
         input='完整生图海报、真实数据、视觉解析框和文字框。',
         code='代码负责测量高度/长度/填充/面积，按真实值求目标比例，局部改载体并移动标签；SAM2/LaMa 或传统修补参与分割和补背景。',
         boundary='主要保留原图外观；复杂透视、有机形态和连接关系容易失败。'),
    dict(id='M02', versions='v19', title='分割素材与代码组装',
         summary='从已有设计稿中拆出背景、数据载体、身份部件和文字，再由代码按数据重新合成。',
         input='v18 已有设计稿和三个开发样例：金币柱、水位容器、灯杆挂牌。',
         code='代码负责部件分层、目标几何、部件跟随和文字位置；图像模型编辑条件作为对照，但本轮编辑接口没有返回图像。',
         boundary='素材保留较多，但旧边界、玻璃折射和连接关系可能留下痕迹。'),
    dict(id='M03', versions='v20', title='分层边界与连接关系修复',
         summary='在素材组装基础上，针对液体边界、灯杆连接、弯臂、灯头和挂牌归属做显式代码修复。',
         input='v19 的水位和灯杆开发输出及其分层素材。',
         code='代码清除旧载体、保留固定前景、重建杆件和连线，按真实数据重新放置部件；不新增生图。',
         boundary='这是针对两个样例的工程修复规则，不代表任意场景都能自动处理。'),
    dict(id='M04', versions='v21', title='VLM 仅凭数据生成绘图代码',
         summary='代码模型不看直接生图，只接收数据和设计要求，独立生成完整绘图程序。',
         input='数据、类别、编码要求、版式要求和字体等运行约束。',
         code='VLM 直接生成 Python 绘图程序，隔离执行后输出最终图；允许一次基于渲染图的代码修订。',
         boundary='设计自由度高，但容易失去原始隐喻场景或简化成普通图表。'),
    dict(id='M05', versions='v21', title='VLM 参考直接生图后生成代码',
         summary='代码模型同时看数据要求和直接生图设计稿，把原图当作视觉方向，再生成数据驱动程序。',
         input='数据、设计要求和直接生图预览。',
         code='VLM 生成 Python 绘图程序；代码重建数据载体和文字，并可根据实际截图修订一次。',
         boundary='能借鉴构图与风格，但不保证保留原图中的全部主体和细节。'),
    dict(id='M06', versions='v22', title='保留原图元素的动态代码编辑',
         summary='代码模型盘点原图语义资产、保护区和可修改数据载体，只在必要区域修改比例。',
         input='原始设计稿、原始数据、设计要求和上一轮代码结果。',
         code='程序复用有意义的原图像素，按真实数据调整载体，保持原构图、材质、标题和场景物件，并执行反事实重绘。',
         boundary='强调保真；局部几何修正可能无法同时保住复杂材质和准确编码。'),
    dict(id='M07', versions='v23', title='素材验收与数据约束编译',
         summary='先用分割和修补工具准备透明资产、清洁纹理、背景与编辑许可区，再让代码模型编译最终场景。',
         input='原图、资产计划、SAM/LaMa 准备的素材、真实数据和两个反事实。',
         code='代码输出全画幅载体遮罩、文字布局和场景数据，外部程序检查保护区、比例、类别、文字和越界。',
         boundary='工程检查通过不等于最终图像设计通过；本轮保留了未验收候选。'),
    dict(id='M08', versions='v26', title='参考布局加程序化数据图表',
         summary='提取参考作品的布局、配色、标题和装饰方向，再由程序绘制可控的数据载体。',
         input='ChartGalaxy 风格参考、布局提示、主题装饰素材和新合成数据。',
         code='Python/SVG 渲染器按数值确定柱体或杯形载体的外轮廓高度，统一杯内填充比例；标题、标签和数值由代码排版，装饰素材表达主题。',
         boundary='这是参考布局机制复现，不是原论文完整实现；数据精度和装饰融合由本地检查与观察共同判断。'),
    dict(id='M09', versions='v27', title='独立素材加可编辑 HTML/CSS',
         summary='文字生成独立物件素材，去除绿幕后交给代码模型，在原生 HTML/CSS 中按数据拼装可编辑图层。',
         input='视觉构想、太阳能板和风机两份独立素材、原始和反事实数据。',
         code='代码负责 DOM 图层、数量、文字、布局、浏览器渲染和编辑器导出；素材像素实际承担数据编码。',
         boundary='独立素材和可编辑层清晰，但这是单例机制复现，不能推广为审美普遍优势。'),
    dict(id='M10', versions='v28', title='生成素材加模型代码拼装的扩展对照',
         summary='将 v27 的独立素材和代码拼装扩展到四个任务，并与同提示的多张直接生图并列比较。',
         input='四个合成任务、两类独立素材、共享风格说明、直接图和反事实数据。',
         code='VLM 生成 Python/原生 HTML/CSS，隔离执行、检查 DOM 和最终截图，必要时只修订一次。',
         boundary='直接图多候选的事后评价存在选择偏差；代码图的正确性和设计分开报告。'),
    dict(id='M11', versions='v29', title='自由代码场景拼装',
         summary='沿用直接图视觉构想和独立素材计划，由代码模型自由决定场景、容器、位置、材质和数据几何。',
         input='六个任务的直接图构想、两份文字生成素材、数据和通用绘图环境。',
         code='程序读取运行时数据，使用素材构造真实数据载体，输出场景 JSON、文字布局、原图重放和两个换数据变体。',
         boundary='代码自由度较高；样例间完成度不齐，未评价项保持未知。'),
    dict(id='M12', versions='v29', title='部件约束代码场景拼装',
         summary='与自由代码使用相同构想和素材，额外提供部件变形、连接、文字绑定和保护关系规则。',
         input='同一批六个任务、同一素材、显式部件约束、数据和换数据要求。',
         code='程序按约束绑定数据载体与主体部件，检查类别、端点、比例、文字和遮挡，再渲染变体。',
         boundary='约束能改善部分结构一致性，但显式规则不能替代最终图像检查。'),
    dict(id='M13', versions='v30', title='两份旧素材直接重新组装',
         summary='复用 v29 的两份旧素材，只让代码重新安排容器、数据载体和文字，不增加新生图。',
         input='用水和风电两题的旧素材、v29 数据和直接图参考。',
         code='代码负责合成与必要工程修复，并重放原数据以检查输出是否一致；A 组没有换数据成图。',
         boundary='素材数量最少，适合作为代码控制能力的基础对照。'),
    dict(id='M14', versions='v30', title='完整场景素材计划后代码合成',
         summary='先规划完整场景素材，再生成多份材质和主体资产，最后由代码模型把资产组合成数据驱动海报。',
         input='用水和风电两题的视觉构想、3—5 份独立素材、数据和版式要求。',
         code='代码让素材承担数据载体材质，控制水位、地形轮廓、风机、阴影、标签和换数据布局。',
         boundary='比两素材方案更丰富，但素材规划和数量同时变化，不能只归因于单一因素。'),
    dict(id='M15', versions='v30', title='复用成图的专门视觉修改',
         summary='在完整素材方案成图后，让模型根据实际截图提出设计问题并修改代码一次。',
         input='v30-B 的素材、初稿截图、结构化诊断和视觉反馈。',
         code='代码修改合成顺序、材质层次、标签避让、主体关系和局部可见性，不重新生成素材。',
         boundary='用水的遮挡得到修复，但风电仍把数据点连成斜坡，没有落实水平台阶；自动分数不能代替结构检查。'),
    dict(id='M16', versions='v31', title='Codex 参与的代码视觉打磨',
         summary='Codex 直接编写和修改两个最终渲染器，把代码处理材质、空间关系和文字层级。',
         input='v30 生成素材、原数据、直接图参照、中文衬线字体和本地像素诊断。',
         code='用水使用透明玻璃、真实水位、气泡和食品阴影；风电使用水平纸雕台阶、落脚风机、标签避让和倒影；随后执行重放、减半、轮换和全零检查。',
         boundary='包含 Codex 直接编写、审看与修改程序，属于代理参与的设计开发，不能称完全自动复现。'),
]
METHOD_DETAILS = {
    'M01': ('完整设计稿 → 解析与分割 → 测量 → 目标比例 → 局部修图 → 自检', '../runs/chart-code-value-v18/report.md'),
    'M02': ('已有设计稿 → 拆分背景/载体/身份部件/文字 → 数据控制几何 → 按层合成', '59-asset-assembly-pilot.md'),
    'M03': ('已有分层结果 → 清除旧边界 → 保留刚性部件 → 重建连接 → 数据重定位', '60-asset-repair-development.md'),
    'M04': ('数据与文字要求 → VLM 编写程序 → 隔离执行 → 看渲染图 → 最多一次代码修订', '61-vlm-codegen-pilot.md'),
    'M05': ('数据与设计图 → VLM 参考视觉构图 → 编写程序 → 渲染 → 最多一次代码修订', '61-vlm-codegen-pilot.md'),
    'M06': ('原图资产与保护区盘点 → 复用原图像素 → 局部数据修改 → 初稿 → 一次视觉修订', '62-design-preserving-codegen.md'),
    'M07': ('资产计划及修订 → SAM/LaMa 准备素材 → VLM 写合成程序 → 导出遮罩/文字 → 工程与视觉验收', '64-design-compile-pilot.md'),
    'M08': ('参考布局 → 提取版式与配色 → 文字生成主题装饰 → 固定 Python/SVG 渲染器 → 数据成图', '67-chartgalaxy-small-reproduction.md'),
    'M09': ('文字生成构想 → 规划两份素材 → 独立文生图 → 绿幕去底 → VLM 生成 HTML/CSS → 浏览器渲染', '68-editable-visual-design-small-reproduction.md'),
    'M10': ('固定首张直接图作构想 → 两份独立素材 → VLM 写 HTML/CSS → DOM 与截图检查 → 最多一次修订', '69-editable-design-expanded-comparison.md'),
    'M11': ('直接图候选及筛选 → 共享素材计划 → 两份文字生素材 → 自由代码合成 → 内部检查及至多一次修订', '70-scene-data-code-development.md'),
    'M12': ('同构想/同素材 → 增加显式部件规则 → 约束代码合成 → 检查与修订 → 锁定程序 → 换数据', '70-scene-data-code-development.md'),
    'M13': ('复用两份旧素材 → 同一模型重新写合成代码 → 必要工程修复 → 原数据重放', '72-scene-design-v30-protocol.md'),
    'M14': ('构想 → 3—5 份完整素材计划 → 独立文生图 → 模型代码合成 → 必要工程修复', '72-scene-design-v30-protocol.md'),
    'M15': ('复用 B 的素材与程序 → 模型看成图指出最多五项问题 → 一次代码视觉修改 → 必要工程修复', '72-scene-design-v30-protocol.md'),
    'M16': ('复用 v30 素材 → Codex 写与改代码 → 本地看图迭代 → 冻结候选 → 重放/换数据/零值检查', '73-scene-design-v31-development.md'),
}


def assign_methods(records):
    def choose(record):
        version = record['version']
        stage = record['stage']
        if version == 'v18': return 'M01'
        if version == 'v19': return 'M02'
        if version == 'v20': return 'M03'
        if version == 'v21': return 'M04' if '仅数据' in stage else 'M05'
        if version == 'v22': return 'M06'
        if version == 'v23': return 'M07'
        if version == 'v26': return 'M08'
        if version == 'v27': return 'M09'
        if version == 'v28': return 'M10'
        if version == 'v29': return 'M11' if '自由' in stage else 'M12'
        if version == 'v30':
            if stage.startswith('A'): return 'M13'
            if stage.startswith('B'): return 'M14'
            return 'M15'
        if version == 'v31': return 'M16'
        raise ValueError(record)
    lookup = {method['id']: method for method in METHODS}
    for record in records:
        method = lookup[choose(record)]
        record['method_id'] = method['id']
        record['method_title'] = method['title']
    return records


def read_json(path):
    return json.loads((ROOT / path).read_text())


def collect():
    records = []
    missing = []

    def add(source, version, task, stage, section, status='历史输出'):
        path = ROOT / source
        if not path.is_file():
            missing.append(source)
            return
        records.append(dict(source=source, version=version, task=task,
                            title=TITLES.get(task, task), stage=stage,
                            section=section, status=status))

    for task, final in [('water', 'r03'), ('wind', 'r05')]:
        add(f'runs/scene-design-v31/{task}/{final}/original/output/preview.jpg',
            'v31', task, f'{final} 最终选用', 'recent', '最终选用')
    for task, revisions in [('water', ['r01-fix', 'r02']),
                             ('wind', ['r01', 'r02', 'r03', 'r04'])]:
        for revision in revisions:
            add(f'runs/scene-design-v31/{task}/{revision}/original/output/preview.jpg',
                'v31', task, f'{revision} 迭代稿', 'recent', '中间候选')
    for task in ['water', 'wind']:
        for arm, label in [('a', 'A 两素材'), ('b', 'B 完整素材'), ('c', 'C 视觉修改')]:
            selection = read_json(f'runs/scene-design-v30/{task}/{arm}/selection.json')['selected']
            add(f'runs/scene-design-v30/{task}/{arm}/{selection}/output/preview.jpg',
                'v30', task, label, 'recent')
    for task in ['electricity', 'water', 'renewables', 'wind', 'plastic']:
        for arm, label in [('free', '自由代码'), ('contract', '部件约束代码')]:
            selection = ROOT / f'runs/scene-data-v29/{task}/{arm}/selection.json'
            if not selection.exists():
                continue
            chosen = json.loads(selection.read_text())['selected']
            add(f'runs/scene-data-v29/{task}/{arm}/{chosen}/output/preview.jpg',
                'v29', task, label, 'recent')
    for task in ['energy', 'commute', 'reading', 'forest']:
        chosen = read_json(f'runs/editable-design-v28/{task}/selection.json')['selected']
        add(f'runs/editable-design-v28/{task}/{chosen}/output/preview.jpg',
            'v28', task, '代码拼装 · 选用稿', 'editable', '选用稿')
    add('runs/editable-design-v28/commute/first/output/preview.jpg',
        'v28', 'commute', '代码拼装 · 初稿', 'editable', '中间候选')
    add('runs/editable-design-v27/first/output/preview.jpg',
        'v27', 'SUN & WIND', '可编辑 HTML', 'editable')
    for task in ['coffee', 'coins']:
        add(f'runs/chartgalaxy-v26/samples/{task}/C/preview.jpg',
            'v26', task, '素材 + 代码', 'editable')
    for version in ['v23', 'v22', 'v21']:
        root = ROOT / f'runs/chart-vlm-codegen-{version}/samples'
        for sample in sorted(root.iterdir()):
            arms = ['code'] if version == 'v23' else ['C'] if version == 'v22' else ['B', 'C']
            for arm in arms:
                for revision in ['first', 'refined']:
                    source = sample / arm / revision / 'output/render.png'
                    if source.exists():
                        label = '仅数据代码' if arm == 'B' else '参考设计代码'
                        add(source.relative_to(ROOT).as_posix(), version, sample.name,
                            f'{label} · {"初稿" if revision == "first" else "修订"}',
                            'history', '未验收候选' if version == 'v23' else '历史输出')
    for source in sorted(ROOT.glob('runs/chart-asset-repair-v20/r1/samples/*/C/raw.png')):
        add(source.relative_to(ROOT).as_posix(), 'v20', source.parents[1].name,
            '素材关系修复', 'history')
    for source in sorted(ROOT.glob('runs/chart-asset-assembly-v19/samples/*/C/preview.jpg')):
        add(source.relative_to(ROOT).as_posix(), 'v19', source.parents[1].name,
            '分割素材代码合成', 'history')
    for source in sorted(ROOT.glob('runs/chart-code-value-v18/code/*/corrected.png')):
        status = json.loads((source.parent / 'result.json').read_text())['status']
        add(source.relative_to(ROOT).as_posix(), 'v18', source.parent.name,
            '代码修图' if status == 'edited' else '代码修图 · 放弃候选',
            'history', '历史输出' if status == 'edited' else '未采用候选')
    for task, revision in [('water', 'r03'), ('wind', 'r05')]:
        for variant, label in [('half_max', '最大值减半'), ('rotate', '数值轮换'), ('zero', '全零输入')]:
            add(f'runs/scene-design-v31/{task}/{revision}/{variant}/output/preview.jpg',
                'v31', task, f'{revision} · {label}', 'variants', '换数据')
    for task in ['water', 'wind']:
        for arm in ['b', 'c']:
            for variant, label in [('half_max', '最大值减半'), ('rotate', '数值轮换')]:
                add(f'runs/scene-design-v30/{task}/{arm}/{variant}/output/preview.jpg',
                    'v30', task, f'{arm.upper()} · {label}', 'variants', '换数据')
    for task in ['electricity', 'water', 'renewables', 'wind', 'plastic']:
        for arm, arm_label in [('free', '自由'), ('contract', '约束')]:
            if not (ROOT / f'runs/scene-data-v29/{task}/{arm}/selection.json').exists():
                continue
            for variant, label in [('half_max', '最大值减半'), ('rotate', '数值轮换')]:
                add(f'runs/scene-data-v29/{task}/{arm}/{variant}/output/preview.jpg',
                    'v29', task, f'{arm_label} · {label}', 'variants', '换数据')
    for task in ['energy', 'commute', 'reading', 'forest']:
        add(f'runs/editable-design-v28/{task}/counterfactual/output/preview.jpg',
            'v28', task, '交换两类数量', 'variants', '换数据')
    add('runs/editable-design-v27/counterfactual/output/preview.jpg',
        'v27', 'SUN & WIND', 'Solar 3 / Wind 7', 'variants', '换数据')
    for task in ['coffee', 'coins']:
        add(f'runs/chartgalaxy-v26/samples/{task}/verification/reversed/preview.jpg',
            'v26', task, '数值逆序', 'variants', '换数据')
    if missing:
        raise RuntimeError(f'Missing requested images: {missing}')
    unique = []
    seen = {}
    duplicates = []
    for record in records:
        source = ROOT / record['source']
        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original).convert('RGB')
            digest = hashlib.sha256(str(image.size).encode() + image.tobytes()).hexdigest()
        if digest in seen:
            duplicates.append(dict(source=record['source'], same_as=seen[digest]))
            continue
        seen[digest] = record['source']
        record['id'] = f'G{len(unique) + 1:03d}'
        record['source_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
        unique.append(record)
    return assign_methods(unique), duplicates


def font(size):
    return ImageFont.truetype(str(FONT), size=size)


def fit_text(draw, text, position, size, max_width, fill):
    face = font(size)
    while draw.textlength(text, font=face) > max_width and len(text) > 2:
        text = text[:-2] + '…'
    draw.text(position, text, font=face, fill=fill)


def make_sheet(records, destination, title, subtitle, columns=4):
    cell_width, image_height, label_height, gap, margin, header = 420, 392, 90, 18, 28, 112
    rows = math.ceil(len(records) / columns)
    width = margin * 2 + cell_width * columns + gap * (columns - 1)
    height = header + margin + rows * (image_height + label_height + gap)
    canvas = Image.new('RGB', (width, height), '#edf0f3')
    draw = ImageDraw.Draw(canvas)
    fit_text(draw, title, (margin, 17), 35, width - margin * 2, '#132334')
    fit_text(draw, subtitle, (margin, 69), 20, width - margin * 2, '#536373')
    for index, record in enumerate(records):
        left = margin + (index % columns) * (cell_width + gap)
        top = header + (index // columns) * (image_height + label_height + gap)
        draw.rounded_rectangle((left, top, left + cell_width, top + image_height + label_height),
                               radius=8, fill='white')
        with Image.open(ROOT / record['source']) as original:
            image = ImageOps.exif_transpose(original).convert('RGB')
            image = ImageOps.contain(image, (cell_width - 12, image_height - 12), Image.Resampling.LANCZOS)
            canvas.paste(image, (left + (cell_width - image.width) // 2,
                                 top + (image_height - image.height) // 2))
        fit_text(draw, f'{record["id"]}  {record["version"]}  {record["title"]}',
                 (left + 13, top + image_height + 4), 23, cell_width - 26, '#132334')
        fit_text(draw, record['stage'], (left + 13, top + image_height + 42),
                 20, cell_width - 26, '#526273')
    canvas.save(destination, quality=89, optimize=True, subsampling=0)


def method_records(records, method):
    selected = [record for record in records if record['method_id'] == method['id']]
    return sorted(selected, key=lambda record: record['section'] == 'variants')


def make_markdown(records, sheets, duplicates):
    versions = Counter(record['version'] for record in records)
    lines = [
        '# 代码路线生图方法与对应效果', '',
        f'本次汇总包含 **{len(records)} 张不同输出、{len(versions)} 个版本、{len(METHODS)} 种方法或实验条件**。每一节先说明具体方法，下面直接展示该方法的全部对应图片，连续向下滚动即可查看。', '',
        '方法按历史演进排列：先是修改完整设计稿，再是拆分素材重组，随后转向生成独立素材与数据驱动代码合成。不同条件不一定代表独立的新算法。', '',
        '[离线图片版 HTML](代码路线成图总览.html) 同步采用这一结构；若 Markdown 查看器不加载本地图片，可打开该文件。', '',
        '多数路线的共同分工是：生图模型提供构想、主体或材质，代码模型编写渲染程序，本地程序读取数值并计算形状、数量、位置和文字。', '',
    ]
    for method in METHODS:
        flow, source = METHOD_DETAILS[method['id']]
        selected = method_records(records, method)
        variants = sum(record['section'] == 'variants' for record in selected)
        lines.extend([f'## {method["id"]} · {method["title"]}（{method["versions"]}）', '',
                      method['summary'], '',
                      f'**输入：**{method["input"]}', '',
                      f'**流程：**{flow}。', '',
                      f'**生图与代码的分工：**{method["code"]}', '',
                      f'**实际范围与局限：**{method["boundary"]}', '',
                      f'**对应生成图（直接展示）：**共 {len(selected)} 张，其中原数据成图及历史迭代 {len(selected) - variants} 张、换数据 {variants} 张。', ''])
        for sheet in (sheet for sheet in sheets if sheet['method_id'] == method['id']):
            lines.extend([f'![{sheet["title"]}](code-gallery/{sheet["file"]})', ''])
        lines.extend([f'原始方法记录：[方法说明]({source})。', ''])
    lines.extend(['## 不同题目的整体设计总览', '',
                  '![16 张不同题目与代码方案总览](code-gallery/overview.jpg)', '',
                  '## 历史范围与选图说明', '',
                  '按本地运行目录、各轮 selection.json 和历史报告检索。v31 采用用水 r03、风电 r05，并保留更早的迭代供比较；v29、v30 读取各组实际选择记录。', '',
                  'v23 的图是未验收候选；v18 含已放弃的修图候选，均在图内注明。v24 是历史审计副本、v25 没有成图，未用它们增加图片数量。v17 没有可单独追溯的渲染成品，也未混入评审拼图。', '',
                  f'去除 {len(duplicates)} 份像素完全相同的重复图。模型评分不影响本图库纳入，图库用于看整体设计效果，不代表成功率。', '',
                  '[图片来源清单](code-gallery/manifest.json) · [重新生成脚本](../scripts/build-code-gallery.py)', '',
                  '## 图片来源索引', '',
                  '上面所有图片已直接展示。下表仅用于按图号追溯原文件。', '',
                  '| 图号 | 方法 | 版本与题目 | 阶段与状态 | 原文件 |',
                  '| --- | --- | --- | --- | --- |'])
    for method in METHODS:
        for record in method_records(records, method):
            lines.append(f'| {record["id"]} | {record["method_id"]} | {record["version"]} {record["title"]} | '
                         f'{record["stage"]}；{record["status"]} | [原文件](../{record["source"]}) |')
    lines.append('')
    text = '\n'.join(lines)
    (DOCS / '代码生成图版本预览.md').write_text(text)
    def root_link(match):
        target = match.group(1)
        if target.startswith('#'):
            return match.group(0)
        return '](' + (DOCS / target).resolve().relative_to(ROOT).as_posix() + ')'
    (ROOT / '代码路线成图总览.md').write_text(re.sub(r'\]\(([^)]+)\)', root_link, text))


def make_html(records):
    cards = {}
    for record in records:
        with Image.open(ROOT / record['source']) as original:
            image = ImageOps.exif_transpose(original).convert('RGB')
            image.thumbnail((900, 900), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            image.save(buffer, 'JPEG', quality=85, optimize=True)
        encoded = base64.b64encode(buffer.getvalue()).decode()
        caption = html.escape(f'{record["id"]} · {record["version"]} · {record["title"]} · {record["stage"]}')
        cards[record['id']] = (f'<figure><img decoding="async" src="data:image/jpeg;base64,{encoded}" alt="{caption}">'
                               f'<figcaption>{caption}</figcaption></figure>')
    content = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>代码路线成图图库</title>
<style>body{margin:24px;background:#edf0f3;color:#132334;font-family:system-ui,sans-serif}
h1{font-size:28px}p{color:#536373;line-height:1.8}a{color:#165c9e}
.method{max-width:1000px;margin:28px 0 42px}h2{margin-top:48px}h3{scroll-margin-top:20px}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:42px}
figure{margin:0;padding:8px;background:white;border-radius:8px}img{width:100%;aspect-ratio:1;object-fit:contain;cursor:zoom-in}
figcaption{padding:10px 4px;font-size:14px}dialog{border:0;padding:12px;max-width:94vw;background:white}
dialog img{max-height:87vh;width:auto;max-width:90vw;aspect-ratio:auto;cursor:zoom-out}dialog::backdrop{background:#000b}
@media(max-width:1000px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:600px){body{margin:12px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}</style>
'''
    content += f'<h1>代码路线生图方法与对应效果</h1><p>{len(records)} 张输出、{len(METHODS)} 种方法或条件。每节先讲方法，下面直接展示对应的全部生成图，连续向下滚动即可查看。图片已内嵌，点击仅用于放大。</p>'
    for method in METHODS:
        flow, source = METHOD_DETAILS[method['id']]
        selected = method_records(records, method)
        content += f'<section class="method-group"><div class="method"><h2>{method["id"]} · {html.escape(method["title"])}（{method["versions"]}）</h2>'
        for label, text in [('', method['summary']), ('输入：', method['input']),
                            ('流程：', flow), ('生图与代码的分工：', method['code']),
                            ('实际范围与局限：', method['boundary'])]:
            content += f'<p><b>{label}</b>{html.escape(text)}</p>'
        content += f'<p><b>对应生成图：</b>{len(selected)} 张；先原数据成图与迭代，再换数据。</p></div><div class="grid">'
        content += ''.join(cards[record['id']] for record in selected) + '</div>'
        content += f'<p><a href="{source}">原始方法记录</a></p></section>'
    content += '<dialog id="zoom"><img alt="放大预览"></dialog>'
    content += '''<script>const zoom=document.getElementById('zoom');
document.querySelectorAll('figure img').forEach(image=>image.addEventListener('click',()=>{
zoom.querySelector('img').src=image.src;zoom.querySelector('img').alt=image.alt;zoom.showModal()}));
zoom.addEventListener('click',()=>zoom.close());</script></html>'''
    (DOCS / '代码路线成图总览.html').write_text(content)


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    records, duplicates = collect()
    sheets = []
    for method in METHODS:
        selected = method_records(records, method)
        for offset in range(0, len(selected), 12):
            subset = selected[offset:offset + 12]
            sheet_title = f'{method["id"]} · {method["title"]} · {method["versions"]} · 第 {offset // 12 + 1} 页'
            filename = f'sheet-{method["id"].lower()}-{offset // 12 + 1:02d}.jpg'
            make_sheet(subset, ASSETS / filename, sheet_title,
                       '对应前文同编号方法；原数据和迭代在前、换数据在后；历史候选保留状态。',
                       columns=min(4, len(subset)))
            sheets.append(dict(file=filename, title=sheet_title, method_id=method['id'], records=subset))
    overview_sources = [
        ('v31', 'water'), ('v31', 'wind'), ('v29', 'electricity'), ('v29', 'renewables'),
        ('v28', 'energy'), ('v28', 'commute'), ('v28', 'reading'), ('v28', 'forest'),
        ('v27', 'SUN & WIND'), ('v26', 'coffee'), ('v26', 'coins'), ('v29', 'plastic'),
        ('v21', 'b-landuse-directlib1-r1'), ('v21', 'b-wind-directlib1-r1'),
        ('v19', 'b-gdppc-directlib1-r1'), ('v18', 'b-ev-directlib1-r2'),
    ]
    overview = [next(record for record in records if record['version'] == version and record['task'] == task)
                for version, task in overview_sources]
    make_sheet(overview, ASSETS / 'overview.jpg', '代码路线 · 16 张设计总览',
               f'完整图库 {len(records)} 张 · {len(set(record["version"] for record in records))} 个版本 · 图内编号对应下方来源')
    make_markdown(records, sheets, duplicates)
    make_html(records)
    manifest = dict(records=records, duplicates=duplicates, methods=METHODS,
                    sheets=[dict(file=sheet['file'], title=sheet['title'], method_id=sheet['method_id'],
                                 ids=[record['id'] for record in sheet['records']]) for sheet in sheets],
                    counts=dict(Counter(record['version'] for record in records)))
    (ASSETS / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    active_sheets = {sheet['file'] for sheet in sheets}
    for previous in ASSETS.glob('sheet-*.jpg'):
        if previous.name not in active_sheets:
            previous.unlink()
    print(json.dumps(dict(images=len(records), sheets=len(sheets), duplicates=len(duplicates),
                          methods=len(METHODS), counts=manifest['counts']), ensure_ascii=False))


if __name__ == '__main__':
    main()
