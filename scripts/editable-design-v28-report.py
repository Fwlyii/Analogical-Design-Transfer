import base64
from html import escape
from html.parser import HTMLParser
import importlib.util
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('v28', ROOT / 'scripts/editable-design-v28.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
OUT = MODULE.OUT
read, sha = MODULE.read, MODULE.sha


class Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            self.items.append(dict(attrs))


def lineage(task, folder, final):
    parser = Images()
    parser.feed((final / 'index.html').read_text())
    result = []
    for item in parser.items:
        label = item.get('data-category')
        same = False
        try:
            index = task['labels'].index(label)
            encoded = item['src'].split(',', 1)[1]
            with Image.open(io.BytesIO(base64.b64decode(encoded))) as opened:
                image = opened.convert('RGBA')
                image = image.crop(image.getbbox())
            with Image.open(folder / f'assets/{index}/cropped.png') as opened:
                source = opened.convert('RGBA')
                same = source.size == image.size and source.tobytes() == image.tobytes()
        except (ValueError, KeyError, OSError, IndexError):
            pass
        result.append({'layer': item.get('data-layer-id'), 'category': label, 'source_pixels_preserved': same})
    return result


def optional(path):
    return read(path) if path.exists() else None


def main():
    manifest = read(OUT / 'manifest.json')
    mismatches = [relative for relative, expected in manifest['frozen_files'].items() if sha(ROOT / relative) != expected]
    rows, tasks, gallery = [], [], []
    visual_audit = optional(OUT / 'assistant-visual-audit.json') or {'images': []}
    absent = {'strict_correct': False, 'joint_success': False, 'design_pass': False, 'design_mean': None, 'correct_categories': 0}
    for task in MODULE.TASKS:
        folder = OUT / task['id']
        selection = optional(folder / 'selection.json')
        selected = selection['selected'] if selection else 'first'
        final = folder / selected / 'output'
        editor_path = final / 'editor.html'
        if not editor_path.exists():
            editor_path = folder / 'editor-adapter/editor.html'
        task_rows = []
        for name in ['direct0', 'direct1', 'direct2', 'hybrid']:
            evaluated = optional(folder / f'evaluation-{name}.json')
            row = {'task': task['id'], 'condition': name, 'evaluation_missing': evaluated is None, **(evaluated['score'] if evaluated else absent)}
            row['observation'] = evaluated['observation'] if evaluated else None
            task_rows.append(row)
            rows.append(row)
            image = folder / f'direct/{name[-1]}/preview.jpg' if name.startswith('direct') else final / 'preview.jpg'
            if image.exists():
                gallery.append({'label': task['title'] + ' · ' + name, 'image': str(image.relative_to(OUT)), 'detail': row, 'editor': str(editor_path.relative_to(OUT)) if name == 'hybrid' and editor_path.exists() else None})
        direct_best = max(task_rows[:3], key=lambda item: (item['strict_correct'], item['correct_categories'], item['design_mean'] or 0, -int(item['condition'][-1])))
        record = {'task': task['id'], 'brief': task, 'selection': selection, 'direct_best3': direct_best['condition'], 'failures': optional(folder / 'failures.json')}
        if (final / 'index.html').exists():
            program = optional(folder / ('revised-program.json' if selected == 'revised' else 'program.json'))
            record.update(program_exactly_from_model=(folder / selected / 'input/program.py').read_text() == program['python_source'], browser=optional(final / 'browser-audit.json'), first_browser=optional(folder / 'first/output/browser-audit.json'), internal_review=optional(folder / 'internal-review.json'), counterfactual=optional(folder / 'counterfactual/output/browser-audit.json'), asset_lineage=lineage(task, folder, final), editor_wired=(final / 'editor.html').exists())
            record['editor_wired'] = editor_path.exists()
            record['editor_path'] = str(editor_path.relative_to(OUT)) if editor_path.exists() else None
            for kind, filename in [('html', 'index.html'), ('png', 'render.png')]:
                replay = folder / 'replay/output' / filename
                record['replay_' + kind + '_identical'] = replay.exists() and sha(replay) == sha(final / filename)
            with Image.open(final / 'render.png') as first, Image.open(folder / 'replay/output/render.png') as replay:
                difference = np.abs(np.asarray(first.convert('RGB')).astype(int) - np.asarray(replay.convert('RGB')).astype(int))
            record['replay_pixel_difference'] = {'changed_pixels': int(np.count_nonzero(difference.max(2))), 'max_channel_difference': int(difference.max()), 'mean_absolute_channel_difference': float(difference.mean())}
            manual_cf = next((item for item in visual_audit['images'] if item['task'] == task['id'] and item['condition'] == 'counterfactual'), None)
            record['counterfactual_visual_pass'] = bool(manual_cf and manual_cf.get('required_text_readable') and manual_cf.get('visual_pass', True) and manual_cf['visible_counts'] == dict(zip(task['labels'], reversed(task['values'])))) if manual_cf else None
            cf = folder / 'counterfactual/output/preview.jpg'
            if cf.exists():
                gallery.append({'label': task['title'] + ' · counterfactual ' + str(list(reversed(task['values']))), 'image': str(cf.relative_to(OUT)), 'detail': record['counterfactual'], 'editor': None})
        tasks.append(record)
    requests = []
    paths = list(OUT.glob('*/direct/*/request.json')) + list(OUT.glob('*/assets/*/request.json')) + list(OUT.glob('*/calls/*.json'))
    for path in sorted(paths):
        record = read(path)
        requests.append({'path': str(path.relative_to(OUT)), 'kind': 'image' if path.name == 'request.json' else 'vlm', 'state': record.get('state'), 'http_status': record.get('http_status'), 'endpoint': record.get('endpoint', record.get('request', {}).get('endpoint')), 'model': record.get('requested_model', record.get('request', {}).get('model')), 'usage': record.get('usage'), 'latency_s': record.get('latency_s'), 'request_sha256': record.get('request_sha256')})
    previews = []
    for path in sorted(OUT.rglob('*.jpg')):
        with Image.open(path) as image:
            previews.append({'path': str(path.relative_to(OUT)), 'size': list(image.size), 'bytes': path.stat().st_size})
    native_sizes = {}
    for path in sorted(OUT.glob('*/direct/*/raw.png')) + sorted(OUT.glob('*/assets/*/raw.png')):
        with Image.open(path) as image:
            native_sizes[str(path.relative_to(OUT))] = list(image.size)
    aggregate = {}
    groups = {
        'hybrid': [row for row in rows if row['condition'] == 'hybrid'],
        'direct_first': [row for row in rows if row['condition'] == 'direct0'],
        'direct_all': [row for row in rows if row['condition'].startswith('direct')],
        'direct_best3_oracle': [next(row for row in rows if row['task'] == task['task'] and row['condition'] == task['direct_best3']) for task in tasks],
    }
    for name, group in groups.items():
        designs = [row['design_mean'] for row in group if row['design_mean'] is not None]
        aggregate[name] = {'denominator': len(group), 'strict_correct': sum(row['strict_correct'] for row in group), 'joint_success': sum(row['joint_success'] for row in group), 'design_pass': sum(row['design_pass'] for row in group), 'design_mean': sum(designs) / len(designs) if designs else None, 'design_observed_denominator': len(designs), 'missing_evaluations': sum(row['evaluation_missing'] for row in group), 'correct_categories': sum(row['correct_categories'] for row in group), 'category_denominator': 2 * len(group)}
    image_calls = sum(record['kind'] == 'image' for record in requests)
    vlm_calls = len(requests) - image_calls
    result = {'kind': manifest['kind'], 'aggregate': aggregate, 'rows': rows, 'tasks': tasks, 'requests': requests, 'image_calls': image_calls, 'vlm_calls': vlm_calls, 'total_calls': len(requests), 'budget_valid': image_calls <= 20 and vlm_calls <= 32 and len(requests) <= 52, 'reported_total_tokens': sum((record['usage'] or {}).get('total_tokens', 0) for record in requests), 'missing_usage': [record['path'] for record in requests if not record['usage'] or 'total_tokens' not in record['usage']], 'cost': None, 'previews': previews, 'preview_valid': all(max(item['size']) <= 900 and item['bytes'] <= 204800 for item in previews), 'native_sizes': native_sizes, 'frozen_files_checked': len(manifest['frozen_files']), 'frozen_files_mismatched': mismatches, 'assistant_visual_audit': optional(OUT / 'assistant-visual-audit.json'), 'independent_human_blind_review': 'not_run', 'image_reference_inputs': 0}
    result['run_complete'] = all(task['failures'] is not None for task in tasks)
    result['editor_smoke'] = optional(OUT / 'editor-smoke.json')
    result['editor_recovery'] = optional(OUT / 'editor-recovery.json')
    result['counterfactual_visual_successes'] = sum(task.get('counterfactual_visual_pass') is True for task in tasks)
    result['counterfactual_visual_denominator'] = len(tasks)
    previous_manifest = read(ROOT / 'runs/editable-design-v27/manifest.json')
    result['v27_frozen_mismatches'] = [relative for relative, expected in previous_manifest['frozen_files'].items() if sha(ROOT / relative) != expected]
    MODULE.save_record(OUT / 'summary.json', result)
    lines = ['# v28 扩展复现与直接生图对照', '', '本轮沿用 Editable Visual Design 的构想→独立素材→模型生成原生HTML/CSS→渲染反馈机制；复用作者去底与编辑器。4个预先固定的新合成图标计数任务，4种风格。它是论文机制的适配复现与新对照实验，不是论文原有量化基准复现。', '', '## 主要结果（模型代理评价）', '', '|条件|严格正确|设计≥4|正确且设计≥4|设计均分/5|评价缺失|', '|---|---:|---:|---:|---:|---:|']
    for name, group in aggregate.items():
        design = f"{group['design_mean']:.3f}" if group['design_mean'] is not None else 'NA'
        lines.append(f"|{name}|{group['strict_correct']}/{group['denominator']}|{group['design_pass']}/{group['denominator']}|{group['joint_success']}/{group['denominator']}|{design} ({group['design_observed_denominator']}张)|{group['missing_evaluations']}|")
    lines.extend(['', 'strict_correct要求可见图标数量、数字标签、必要文字全部正确且没有主体不完整/文字遮挡。缺失或不确定不计成功。设计分为构图、风格、融合、吸引力四项均分。D-best3是使用同一最终评价器的事后择优上界，不能当成无需评价成本的真实部署策略。', '', '## 全部候选', '', '|任务|条件|像素数/印刷数（类别顺序）|正确类别|严格正确|设计均分|联合成功|', '|---|---|---|---:|---|---:|---|'])
    for row in rows:
        observed = row['observation']
        counts = '; '.join(f"{item['label']} {item['visible_icon_count']}/{item['printed_value']}" for item in observed['rows']) if observed else '缺失'
        lines.append(f"|{row['task']}|{row['condition']}|{counts}|{row['correct_categories']}/2|{row['strict_correct']}|{row['design_mean']}|{row['joint_success']}|")
    lines.extend(['', '## 工程与反事实', '', '|任务|修订|最终DOM|换数据DOM|换数据目视通过|HTML/PNG重放|源素材像素保留|编辑器接入|', '|---|---|---|---|---|---|---|---|'])
    for task in tasks:
        lineage_rows = task.get('asset_lineage', [])
        lines.append(f"|{task['task']}|{(task['selection'] or {}).get('revision_triggered')}|{(task.get('browser') or {}).get('pass')}|{(task.get('counterfactual') or {}).get('pass')}|{task.get('counterfactual_visual_pass')}|{task.get('replay_html_identical')}/{task.get('replay_png_identical')}|{sum(item['source_pixels_preserved'] for item in lineage_rows)}/{len(lineage_rows)}|{task.get('editor_wired')}|")
    lines.extend(['', '素材追溯比较的是内嵌PNG去透明边后的RGBA，不是浏览器缩放/滤镜后的最终像素。合计41/50个实例的源RGBA完全一致；森林9只猫头鹰复用的素材被模型程序额外去绿，改变了4个有可见alpha的边缘像素，因此这9个实例的严格相等检查为False。它们仍来自独立生成的同一猫头鹰素材，但没有完全遵守提示中的素材不改动要求。四份设计程序均与模型返回源码逐字一致，未人工修补。'])
    lines.extend(['', f"反事实助手目视成功{result['counterfactual_visual_successes']}/4。森林题变为Foxes 9 / Owls 4后，新增狐狸第二排覆盖Owls标题和猫头鹰；虽然DOM计数通过，实际布局失败。这是DOM可见性抽样漏检，不得将其记作成功。没有在看到反事实结果后追加模型修补或修改设计源码。", '', '通勤题原输入HTML字节重放一致，PNG有585个像素的微小差异，最大单通道差2/255；该项严格字节重放仍记False。其他三题HTML和PNG均字节一致。', '', '通勤的预定一次修订源于4个装饰层越界，首稿数据主体和文字本来正确；不要把它描述成修好了计数错误。', '', '编辑器初次接入在通勤题失败：作者脚本使用只匹配双引号属性的正则，模型合法HTML使用单引号。另建editor-adapter副本，仅规范3种属性引号；原源码/成品保留。适配图与原有replay图PNG字节一致，DOM诊断完全一致，无额外API调用。与首张PNG严格相等的初次适配检查曾失败，这个诊断过程记录在editor-recovery.json。', '', '编辑器交互测试见editor-smoke.json：双击改字、拖动、导出检查。初版测试错误地按Escape取消编辑，导致改字/导出误报；按作者Enter提交语义修正，初次结果保留在editor-smoke-first-attempt.json。测试操作只发生在临时浏览器上下文，未改写最终成品。', '', '原输入重放/数值互换是代码工程验证，不计作新独立样本；编辑器交互成功也不能代替换数据布局验证。', '', '## 调用、完整性与失败', '', f"实际请求：{image_calls}次生图、{vlm_calls}次VLM，共{len(requests)}次；预算上限20/32/52，符合预算：{result['budget_valid']}。已记录total_tokens合计{result['reported_total_tokens']}，缺失usage记录{len(result['missing_usage'])}条；账单价格未知，不推算美元费用。", '', f"生图均无参考图输入。原图实际尺寸见summary.json；{len(previews)}张预览全部满足尺寸与字节上限：{result['preview_valid']}。冻结{result['frozen_files_checked']}份文件，哈希差异：{mismatches}；v27历史冻结文件差异：{result['v27_frozen_mismatches']}。", '', '远程调用前7项评价器测试通过（隐藏、透明、遮挡、缺失图片、错误数量、正常图片、像素观察不确定性）；森林反事实同时暴露出已有测试未涵盖的部分遮挡情形。'])
    for task in tasks:
        lines.append(f"- {task['task']}：{json.dumps(task['failures'], ensure_ascii=False)}")
    lines.extend(['', '## 结论边界', '', '只有4个任务、两类别的整数图标计数，不能推广到连续几何图表、复杂多类别版式或长篇中文设计。生成器与评价器使用同一VLM服务别名，未做独立人类盲评；设计评分和联合成功只能作为模型代理信号，不证明审美非劣效。', '', '主要H-vs-D1比较中，D1同时是H的构想，存在共享输入。H与D-best3均计3次生图，但H另有规划、生成代码、反馈和可能修补的VLM预算，故不等总计算/费用。全部直接图12张也不是12个独立任务，统计单位是4个任务。', '', '论文案例支持的是高质量栅格素材与可编辑代码的结合，未提供可直接照搬的统计胜率。本报告应根据实际正确率与设计变化判断是否出现权衡，不能为了预期贡献把直接生图的正确案例排除。', '', '## 复查入口', '', '- review.html：一次显示一张有限尺寸预览，可切换全部候选与反事实。', '- summary.json：逐图评分、调用账本、冻结哈希、工程诊断。', '- manifest.json：调用前协议及任务快照。', '- 各任务calls/：完整原始响应；evaluation-*.json：冻结评分规则的结果。', '- assistant-visual-audit.json：如存在，为助手非盲视觉复核，不覆盖模型原始结果。', '- 各任务选中输出目录的editor.html：作者编辑器；index.html：静态独立成品。', ''])
    if not result['run_complete']:
        lines.insert(2, '**运行中：缺失项尚未完成；当前表格不能作为最终结论。**\n')
    else:
        lines[4:4] = ['**本轮结论：素材生成＋模型代码拼装机制在4题原始输入上跑通，但没有观察到优于直接生图的静态正确率。** 两边首轮均4/4正确，全部直接候选12/12正确；拼装设计代理均分4.75，直接生图5.00。代码的可编辑交付有明确验证，但换数据布局只有3/4成功。', '', '12张直接图的四项设计评分全部为5，评价存在明显天花板效应；分数差异不是人类审美结论。非盲目视发现阅读题丢失弯曲做旧字形，森林题简化了植物边饰与纸张质感，与这两题的代理降分方向一致。样本与任务难度不足以证明统计优越或审美非劣效。', '']
    (OUT / 'report.md').write_text('\n'.join(lines))
    data = json.dumps(gallery, ensure_ascii=False).replace('</', '<\\/')
    page = '''<!doctype html><html lang="zh"><meta charset="utf-8"><title>v28 全候选复核</title><style>body{font:16px sans-serif;background:#f5f1e8;color:#24313c;max-width:980px;margin:24px auto}img{max-width:900px;width:100%;height:auto}pre{white-space:pre-wrap}select{max-width:100%;padding:10px}</style><h1>直接生图与素材＋代码拼装</h1><p>4题；一次只载入一张预览，≤900px/200KiB。设计评分为模型代理评价。</p><p><a href="report.md">报告</a> · <a href="summary.json">全部记录</a> · <a id="editor" hidden>编辑器</a></p><select id="choice"></select><p id="label"></p><img id="preview"><details><summary>当前记录</summary><pre id="detail"></pre></details><script>const items=DATA;const choice=document.getElementById('choice');items.forEach((item,index)=>{const option=document.createElement('option');option.value=index;option.textContent=item.label;choice.appendChild(option)});function show(){const item=items[Number(choice.value)];if(!item)return;document.getElementById('preview').src=item.image;document.getElementById('label').textContent=item.label;document.getElementById('detail').textContent=JSON.stringify(item.detail,null,2);const editor=document.getElementById('editor');editor.hidden=!item.editor;editor.href=item.editor||'#'}choice.addEventListener('change',show);show();</script></html>'''.replace('DATA', data)
    (OUT / 'review.html').write_text(page)
    print(json.dumps({'aggregate': aggregate, 'calls': len(requests), 'budget_valid': result['budget_valid'], 'preview_valid': result['preview_valid'], 'frozen_mismatches': mismatches}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
