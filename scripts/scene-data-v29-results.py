from __future__ import annotations

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/scene-data-v29'


def read(path):
    return json.loads(path.read_text())


def summarize(scores):
    return {'evaluated': len(scores),
        'data_pass': sum(result['data_pass'] for result in scores),
        'joint_pass': sum(result['joint_pass'] for result in scores),
        'design_mean': sum(result['design_mean'] for result in scores)/len(scores) if scores else None}


def encoding_only_rejection(result):
    return result is not None and result['errors'] == ['wrong_encoding']


def write_gallery(manifest, names):
    entries = []
    for task in manifest['tasks']:
        folder = OUT / task['id']
        for arm in names:
            selection = folder / ('direct-selection.json' if arm == 'direct' else f'{arm}/selection.json')
            if not selection.exists():
                continue
            selected = read(selection)['selected']
            versions = [('原数据', f'direct/{selected}' if arm == 'direct' else f'{arm}/{selected}/output',
                'direct-final-score.json' if arm == 'direct' else f'{arm}/final-score.json')]
            if arm != 'direct':
                versions += [('最大值减半（合成数据）', f'{arm}/half_max/output', f'{arm}/half_max/score.json'),
                    ('数值移位（合成数据）', f'{arm}/rotate/output', f'{arm}/rotate/score.json')]
            for label, relative, score_path in versions:
                image = folder / relative / 'preview.jpg'
                if not image.exists():
                    continue
                result_path = folder / score_path
                result = read(result_path) if result_path.exists() else None
                status = '未完成最终评价'
                if result is not None:
                    status = f"数据{'通过' if result['data_pass'] else '未通过'} · 设计均分 {result['design_mean']:.2f}/5 · 联合{'通过' if result['joint_pass'] else '未通过'}"
                entries.append({'label': f"{task['title']} / {names[arm]} / {label}",
                    'image': str(image.relative_to(OUT)), 'status': status})
    options = ''.join(f'<option value="{index}">{escape(entry["label"])}</option>' for index, entry in enumerate(entries))
    payload = json.dumps(entries, ensure_ascii=False).replace('</', '<\\/')
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>v29 实验逐张比较</title><style>
body{font-family:system-ui,sans-serif;background:#f5f1e8;color:#242424;margin:24px auto;padding:0 16px;max-width:960px}
h1{font-size:24px}p{line-height:1.6}select{width:100%;padding:10px}button{padding:8px 16px;margin:12px 12px 0 0}
img{display:block;max-width:100%;height:auto;max-height:85vh;object-fit:contain;background:#fff}#status{font-weight:600}
</style><h1>v29 实验逐张比较</h1><p>每次只加载一张压缩图。评分来自自动检查；请同时观察场景、材质和文字，不能仅凭分数判断设计保留情况。</p>
<select id="pick" aria-label="选择任务、方法和数据版本">OPTIONS</select><button id="previous">上一张</button><button id="next">下一张</button>
<p id="status" aria-live="polite"></p><img id="image" alt="实验成图"><p><a href="results.md">完整结果</a> · <a href="visual-review.md">成图核对记录</a> · <a href="review.html">全部候选与过程图</a></p>
<script>const entries=PAYLOAD;const pick=document.getElementById('pick'),image=document.getElementById('image'),status=document.getElementById('status');
function show(){const entry=entries[Number(pick.value)];if(!entry)return;image.src=entry.image;image.alt=entry.label;status.textContent=entry.status;}
pick.addEventListener('change',show);document.getElementById('previous').onclick=()=>{pick.selectedIndex=Math.max(0,pick.selectedIndex-1);show();};
document.getElementById('next').onclick=()=>{pick.selectedIndex=Math.min(entries.length-1,pick.selectedIndex+1);show();};show();</script></html>'''
    (OUT / 'final-review.html').write_text(page.replace('OPTIONS', options).replace('PAYLOAD', payload))


def main():
    manifest = read(OUT / 'manifest.json')
    rows = []
    for task in manifest['tasks']:
        folder = OUT / task['id']
        row = {'task': task['id'], 'title': task['title'], 'family': task['family'], 'arms': {}}
        failures = folder / 'failures.json'
        row['execution_failures'] = read(failures) if failures.exists() else []
        direct_selection = folder / 'direct-selection.json'
        row['direct_candidates_scored'] = len(read(direct_selection)['scores']) if direct_selection.exists() else 0
        row['replays'] = {}
        for arm in ['free', 'contract']:
            replay_path = folder / arm / 'replay-check.json'
            row['replays'][arm] = read(replay_path) if replay_path.exists() else None
        for arm in ['direct', 'free', 'contract']:
            path = folder / ('direct-final-score.json' if arm == 'direct' else f'{arm}/final-score.json')
            row['arms'][arm] = read(path) if path.exists() else None
        rows.append(row)
    statistics = {}
    for arm in ['direct', 'free', 'contract']:
        scored = [row['arms'][arm] for row in rows if row['arms'][arm] is not None]
        statistics[arm] = {'planned_tasks': len(rows), 'evaluated': len(scored), 'unknown_or_missing': len(rows)-len(scored),
            'data_pass': sum(result['data_pass'] for result in scored), 'joint_pass': sum(result['joint_pass'] for result in scored),
            'design_mean_evaluated_only': sum(result['design_mean'] for result in scored)/len(scored) if scored else None}
    encoding_rejections = [{'task': row['task'], 'arm': arm,
        'mae_pp': result['mae_pp'], 'max_error_pp': result['max_error_pp']}
        for row in rows for arm, result in row['arms'].items() if encoding_only_rejection(result)]
    paired = []
    for row in rows:
        free, contract = row['arms']['free'], row['arms']['contract']
        if free is not None and contract is not None:
            paired.append({'task': row['task'], 'joint_difference': int(contract['joint_pass'])-int(free['joint_pass']),
                'design_difference': contract['design_mean']-free['design_mean'],
                'data_difference': int(contract['data_pass'])-int(free['data_pass'])})
    direct_comparisons = {}
    for arm in ['free', 'contract']:
        matched = [row for row in rows if row['arms']['direct'] is not None and row['arms'][arm] is not None]
        direct_comparisons[arm] = {'tasks': [row['task'] for row in matched],
            'direct': summarize([row['arms']['direct'] for row in matched]),
            'code': summarize([row['arms'][arm] for row in matched])}
    complete_rows = [row for row in rows if all(result is not None for result in row['arms'].values())]
    common_comparison = {'tasks': [row['task'] for row in complete_rows],
        'statistics': {arm: summarize([row['arms'][arm] for row in complete_rows]) for arm in ['direct', 'free', 'contract']}}
    uncertain = []
    failed = []
    reservations = read(OUT / 'reservations.json') if (OUT / 'reservations.json').exists() else []
    for reservation in reservations:
        path = OUT / reservation['path']
        record = read(path) if path.exists() else {}
        if record.get('state') == 'attempt_started':
            uncertain.append(reservation['path'])
        elif record.get('state') not in ['completed', 'generated']:
            failed.append({'path': reservation['path'], 'state': record.get('state'),
                'offline_recovered': (path.parent.parent / 'offline-recovery' / path.name).exists()})
    variants = []
    for task in manifest['tasks']:
        for arm in ['free', 'contract']:
            for variant in ['half_max', 'rotate']:
                path = OUT / task['id'] / arm / variant / 'score.json'
                variants.append({'task': task['id'], 'arm': arm, 'variant': variant, 'score': read(path) if path.exists() else None})
    variant_statistics = {}
    replay_statistics = {}
    for arm in ['free', 'contract']:
        scored = [row['score'] for row in variants if row['arm'] == arm and row['score'] is not None]
        variant_statistics[arm] = {**summarize(scored), 'planned': len(manifest['tasks'])*2,
            'unknown_or_missing': len(manifest['tasks'])*2-len(scored)}
        checked = [row['replays'][arm] for row in rows if row['replays'][arm] is not None]
        replay_statistics[arm] = {'checked': len(checked), 'same_png': sum(result['same_png'] for result in checked),
            'program_unchanged': sum(result['program_unchanged'] for result in checked)}
    report = {'date': '2026-12-04', 'scope': 'development_with_recorded_interruptions_and_parser_amendments', 'rows': rows,
        'statistics': statistics, 'paired_free_contract': paired, 'paired_direct_code': direct_comparisons,
        'common_all_arms': common_comparison,
        'encoding_only_rejections': encoding_rejections,
        'variants': variants, 'variant_statistics': variant_statistics, 'replay_statistics': replay_statistics,
        'uncertain_requests': uncertain, 'failed_records': failed,
        'finished_tasks': [task['id'] for task in manifest['tasks'] if (OUT / task['id'] / 'finished.json').exists()],
        'human_blind_review': 'not_run', 'model_evaluation': 'same_model_alias; labels visible; endpoint estimates not independent pixel truth'}
    (OUT / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    lines = ['# v29：场景素材与代码三组开发结果', '', '日期：2026-12-04。原始方案六例；所有成绩均为模型代理评价。中断/缺失单列，不能称其为模型错误。', '',
        '|方法|有最终评价|数据通过|数据与设计联合通过|缺评或中断|', '|---|---:|---:|---:|---:|']
    names = {'direct': '直接生图', 'free': '自由代码拼装', 'contract': '部件约束代码拼装'}
    write_gallery(manifest, names)
    for arm, stats in statistics.items():
        lines.append(f"|{names[arm]}|{stats['evaluated']}/6|{stats['data_pass']}|{stats['joint_pass']}|{stats['unknown_or_missing']}|")
    lines += ['', '分母为全部六个开发任务；有评价样例中的通过数与未知数分别报告。三组样例完成度不同，不用不配对的平均分比较方法。', '', '|任务|直接生图|自由拼装|约束拼装|', '|---|---|---|---|']
    for row in rows:
        cells = []
        for arm in names:
            result = row['arms'][arm]
            if result is None:
                cells.append('未知/缺评')
            else:
                cells.append(f"数据{'通过' if result['data_pass'] else '未通过'}；设计{result['design_mean']:.2f}；联合{'通过' if result['joint_pass'] else '未通过'}")
        lines.append('|'+row['title']+'|'+'|'.join(cells)+'|')
    lines += ['', '## 三组均完成的同一批任务', '', '任务：'+('、'.join(common_comparison['tasks']) or '暂无')+'。只按三组评价是否齐全筛选，不按成功或失败筛选。', '',
        '|方法|完成评价|数据通过|联合通过|设计均分|', '|---|---:|---:|---:|---:|']
    for arm, stats in common_comparison['statistics'].items():
        design = f"{stats['design_mean']:.2f}" if stats['design_mean'] is not None else '—'
        lines.append(f"|{names[arm]}|{stats['evaluated']}|{stats['data_pass']}|{stats['joint_pass']}|{design}|")
    lines += ['', '## 同一批任务：代码与直接生图', '', '|代码方法|双方均有评价|直接图数据通过|代码数据通过|直接图联合通过|代码联合通过|直接图设计均分|代码设计均分|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for arm, comparison in direct_comparisons.items():
        direct, code = comparison['direct'], comparison['code']
        direct_design = f"{direct['design_mean']:.2f}" if direct['design_mean'] is not None else '—'
        code_design = f"{code['design_mean']:.2f}" if code['design_mean'] is not None else '—'
        lines.append(f"|{names[arm]}|{code['evaluated']}|{direct['data_pass']}|{code['data_pass']}|{direct['joint_pass']}|{code['joint_pass']}|{direct_design}|{code_design}|")
    lines += ['', '## 未通过原因的核对', '', '以下图的数字、可测性和端点比例达到冻结阈值，但被模型的整体“编码正确”判断否决。保留未通过分数；列出原因是为区分测量超标与模型语义判断，不能把它们事后算成通过。', '',
        '|任务|方法|平均比例误差/百分点|最大比例误差/百分点|', '|---|---|---:|---:|']
    for rejection in encoding_rejections:
        lines.append(f"|{rejection['task']}|{names[rejection['arm']]}|{rejection['mae_pp']:.2f}|{rejection['max_error_pp']:.2f}|")
    lines += ['', '## 相同样例中的自由拼装与约束拼装', '', f'两组均有最终评价的任务数：{len(paired)}。正值表示约束组较高。', '', '|任务|数据通过差|联合通过差|设计均分差|', '|---|---:|---:|---:|']
    for row in paired:
        lines.append(f"|{row['task']}|{row['data_difference']}|{row['joint_difference']}|{row['design_difference']:.2f}|")
    lines += ['', '## 换数据', '', '|任务|方法|最大值减半|数值循环移位|', '|---|---|---|---|']
    for task in manifest['tasks']:
        for arm in ['free', 'contract']:
            cells = []
            for variant in ['half_max', 'rotate']:
                row = next(row for row in variants if row['task']==task['id'] and row['arm']==arm and row['variant']==variant)
                result = row['score']
                cells.append('未知/缺评' if result is None else ('联合通过' if result['joint_pass'] else '联合未通过'))
            lines.append(f"|{task['title']}|{names[arm]}|{'|'.join(cells)}|")
    lines += ['', '换数据汇总只统计实际完成评价的图，两个变体不能算作两个独立任务：', '']
    for arm, stats in variant_statistics.items():
        lines.append(f"- {names[arm]}：已评价{stats['evaluated']}/{stats['planned']}张，数据通过{stats['data_pass']}张，联合通过{stats['joint_pass']}张，缺评{stats['unknown_or_missing']}张。")
    lines += ['', '原数据重放：', '']
    for arm, stats in replay_statistics.items():
        lines.append(f"- {names[arm]}：检查{stats['checked']}个程序，其中{stats['same_png']}个重放PNG字节一致，{stats['program_unchanged']}个源码哈希一致。")
    lines += ['', '## 中断和判断范围', '', f'保存了{len(uncertain)}个没有返回结果的请求；不重复调用，使用量未知。', '']
    lines += ['- '+path for path in uncertain]
    reduced_candidates = [row['task'] for row in rows if row['direct_candidates_scored'] == 1]
    if reduced_candidates:
        lines += ['', '直接生图原计划每题两稿筛选；以下任务实际只有一稿完成内部评价：'+'、'.join(reduced_candidates)+'。其余候选的缺失不能视为直接生图质量失败。']
    lines += ['', '评审中原有小数分数通过新解析器离线恢复，数字没有四舍五入或改写；原始失败记录保留。代码长度要求在观察到截断后调整，两组后续都使用相同要求，属于开发修订，不能作冻结后的确认性实验。', '',
        'F/C共享素材与设计构想，只检验把显式部件约定交给代码模型的增量；共同的素材规划本身也包含结构信息。六例主题/编码家族为开发期固定，不能证明完全自由任务的泛化。', '',
        '最终比例来自模型观察未遮数字的成图端点，存在估测误差和数字暗示。代码导出的scene.json只用于工程诊断。设计评分不代替人工盲评，未证明审美不劣。', '',
        '工程检查器不能解析带千位逗号的文字数值（如5,605.2），可能额外触发一次代码修订；本轮保留原选择过程，不事后重跑。可视核对另存visual-review.md，不更改模型分数。', '',
        '另有完整程序JSON前附加说明文字而被严格解析器拒绝的情况（风电自由组、塑料约束组），已分别离线核对并保留格式审计记录；不能将这些回答一概记成代码截断或运行失败。', '',
        '预览入口：[最终结果逐张比较](final-review.html)，[全部过程图](review.html)。完整观测见各任务final-*.json；机器可读结果见results.json；调用与哈希见integrity-audit.json；测量端点叠图见measurement-overlays.json。']
    (OUT / 'results.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(statistics, ensure_ascii=False))


if __name__ == '__main__':
    main()
