"""生成当前实验状态、匿名人工预览和旧 60 张实验的独立复核摘要。"""
from __future__ import annotations

import collections
import hashlib
import html
import json
import random
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/chart-code-value-v18'


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = read(OUT / 'manifest.json')
    rng = random.Random(manifest['seed'] + 1)
    (OUT / 'preview').mkdir(exist_ok=True)
    rows, cards, blind_key = [], [], {}
    counts = collections.Counter()
    for index, sample in enumerate(manifest['samples'], 1):
        folder = OUT / 'samples' / sample['job_id']
        brief = read(folder / 'brief.json')
        status = read(folder / 'C/status.json') if (folder / 'C/status.json').exists() else {'status': 'pending'}
        counts[status['status']] += 1
        record = {'job_id': sample['job_id'], 'brief_id': sample['brief_id'], 'code_status': status['status'], 'arms': {}}
        available = []
        for arm in ('A', 'B', 'C'):
            image = folder / arm / 'raw.png'
            if not image.exists():
                record['arms'][arm] = {'available': False, 'reviewed': False, 'data_pass': None, 'joint_pass': None}
                continue
            available.append(arm)
            target = OUT / 'evaluation' / (digest(image) + '-' + sample['brief_sha256']) / 'result.json'
            result = read(target) if target.exists() else None
            supplementary_pass = None
            if result:
                geometry, visual, metrics = result['geometry'], result['visual'], result['metrics']
                complete = (metrics['n'] == len(brief['labels'])
                            and sorted(item['label'] for item in geometry['readings']) == sorted(brief['labels']))
                supplementary_pass = (complete and not geometry['number_mask_leak']
                                      and visual['labels_values_correct'] and not visual['shape_contradiction']
                                      and metrics['mae'] is not None and metrics['mae'] <= 5)
            record['arms'][arm] = {'available': True, 'reviewed': result is not None,
                                    'data_pass': result['data_pass'] if result else None,
                                    'joint_pass': result['joint_pass'] if result else None,
                                    'mae': result['metrics']['mae'] if result else None,
                                    'complete_readings': complete if result else False,
                                    'supplementary_data_pass_without_ambiguous_readable': supplementary_pass,
                                    'supplementary_joint_pass': (supplementary_pass and not result['visual']['obvious_design_damage']) if result else None,
                                    'obvious_design_damage': result['visual']['obvious_design_damage'] if result else None}
        rows.append(record)
        rng.shuffle(available)
        panels = []
        for position, arm in enumerate(available, 1):
            identifier = f'S{index:02d}-{position}'
            image_path = folder / arm / 'raw.png'
            preview = OUT / 'preview' / f'{identifier}.jpg'
            if not preview.exists():
                with Image.open(image_path) as image:
                    image.convert('RGB').save(preview, quality=90)
            blind_key[identifier] = {'job_id': sample['job_id'], 'arm': arm, 'sha256': digest(image_path)}
            panels.append(f'''<div class="panel"><h3>{identifier}</h3>
<a href="preview/{identifier}.jpg" target="_blank"><img loading="lazy" src="preview/{identifier}.jpg"></a>
<label>美观程度 <select data-id="{identifier}" data-field="aesthetic"><option value="">未评</option>
<option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>
<label>明显变形或拼接 <select data-id="{identifier}" data-field="artifact"><option value="">未评</option>
<option value="no">无</option><option value="yes">有</option><option value="uncertain">无法判断</option></select></label>
<label>数据表达正确 <select data-id="{identifier}" data-field="accuracy"><option value="">未评</option>
<option value="yes">正确</option><option value="no">错误</option><option value="uncertain">无法判断</option></select></label>
<label>相对原稿明显损伤 <select data-id="{identifier}" data-field="damage"><option value="">未评</option>
<option value="no">无</option><option value="yes">有</option><option value="uncertain">无法判断</option></select></label>
<input placeholder="备注" data-id="{identifier}" data-field="notes"></div>''')
        truth = '；'.join(f'{html.escape(label)}：{value:g}' for label, value in zip(brief['labels'], brief['values']))
        cards.append(f'''<section><h2>样例 {index:02d} · {html.escape(brief.get('metric', sample['brief_id']))}</h2>
<p>真实数据（{html.escape(brief['unit'])}）：{truth}</p><div class="grid">{''.join(panels)}</div>
<details><summary>完成独立美观评分后，展开原稿判断设计保留</summary>
<img class="reference" loading="lazy" src="samples/{sample['job_id']}/A/raw.png"></details></section>''')
    summary = {}
    for arm in ('A', 'B', 'C'):
        members = [row['arms'][arm] for row in rows]
        errors = [item['mae'] for item in members if item.get('mae') is not None and item.get('complete_readings')]
        summary[arm] = {'total': len(rows), 'available': sum(item['available'] for item in members),
                        'reviewed': sum(item['reviewed'] for item in members),
                        'data_pass': sum(item['data_pass'] is True for item in members),
                        'joint_pass': sum(item['joint_pass'] is True for item in members),
                        'supplementary_data_pass': sum(item.get('supplementary_data_pass_without_ambiguous_readable') is True for item in members),
                        'supplementary_joint_pass': sum(item.get('supplementary_joint_pass') is True for item in members),
                        'complete_readings_count': len(errors),
                        'mean_mae_complete_readings': round(sum(errors) / len(errors), 2) if errors else None}
    all_ready = all(item['reviewed'] == len(rows) for item in summary.values())
    write(OUT / 'summary.json', {'status': 'model_preliminary' if all_ready else 'incomplete_B_edit_endpoint_404',
                               'human_review': 'pending', 'code_status': dict(counts), 'summary': summary, 'rows': rows})
    write(OUT / 'blind-key.json', blind_key)
    document = '''<!doctype html><html lang="zh"><meta charset="utf-8"><title>v18 匿名人工评审</title>
<style>body{font-family:system-ui,sans-serif;margin:24px auto;max-width:1450px;padding:0 20px;background:#f4f5f7;color:#20252a}
header{background:white;padding:20px;position:sticky;top:0;z-index:2;border-bottom:1px solid #ccd}
section{background:white;padding:20px;margin:24px 0;border-radius:10px}.grid{display:flex;gap:20px;flex-wrap:wrap}
.panel{flex:1;min-width:280px}.panel img{width:100%;height:auto}label{display:block;margin:10px 0}select,input{font-size:16px;padding:5px}
.reference{max-width:600px;width:100%}button{padding:10px 20px;font-size:16px}details{margin-top:20px}h2{font-size:21px}</style>
<header><strong>v18 匿名人工评审 · 24 张原稿对应的可用输出</strong>
<p>图片顺序已随机化。先评美观、图像瑕疵和数据表达，再展开原稿判断保真；不要打开 blind-key.json。
当前 B 组图片编辑接口不可用，本页不表示三组实验已完成。点击图片可放大；无法判断时请选“无法判断”。</p>
<button onclick="downloadRatings()">导出人工评分 JSON</button><span id="progress"></span></header>
''' + ''.join(cards) + '''<script>
const storageKey='chart-code-value-v18-human';let ratings={};
try{ratings=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch(error){}
function progress(){document.getElementById('progress').textContent=' 已记录 '+Object.keys(ratings).length+' 张图的评分';}
document.querySelectorAll('[data-id]').forEach(input=>{input.value=ratings[input.dataset.id]?.[input.dataset.field]||'';
input.addEventListener('change',()=>{const id=input.dataset.id;ratings[id]??={};ratings[id][input.dataset.field]=input.value;
try{localStorage.setItem(storageKey,JSON.stringify(ratings))}catch(error){}progress();});});
function downloadRatings(){const blob=new Blob([JSON.stringify({experiment:'v18',kind:'human',ratings},null,2)],{type:'application/json'});
const anchor=document.createElement('a');anchor.href=URL.createObjectURL(blob);anchor.download='v18-human-ratings.json';anchor.click();URL.revokeObjectURL(anchor.href);}
progress();</script></html>'''
    (OUT / 'review.html').write_text(document)
    lines = ['# v18 执行状态与旧实验复核', '', '实验开始：2026-11-29。报告更新：2026-11-30。人评尚未进行；模型评分仅为预评。', '',
             '## 本轮 24 张：原图与代码处理已执行，图片编辑对照受阻', '',
             '- 从 v15 的 25 个任务随机抽 12 个任务，每个 2 张；共有解析 24/24 完成。',
             '- A 24 张原图已复用。C 24 张输出已落盘，失败/不支持均回退原图，不删除样本。',
             f'- C 状态：{dict(counts)}。成功修改是内部状态，不等于独立评审合格。',
             '- B 首次 `/images/edits` 请求返回 HTTP 404，未收到图片，随后停止该接口批量请求。',
             '- 因 B 缺失，本轮三组实验未完成；不能把 B 记作 0% 准确率，也不能用重新生成替代原图编辑。',
             '- 解析期间有两张因并发导入错误未发出请求；修复运行器后补齐，并保留工程失败记录。', '',
             '| 组别 | 有输出 | 完成模型复评 | 数据通过 | 数据通过且无明显设计损伤 |',
             '|---|---:|---:|---:|---:|']
    for arm, value in summary.items():
        data_pass = value['data_pass'] if value['reviewed'] else '—'
        joint_pass = value['joint_pass'] if value['reviewed'] else '—'
        lines.append(f'| {arm} | {value["available"]}/24 | {value["reviewed"]}/24 | {data_pass} | {joint_pass} |')
    lines += ['', '上表为原始模型初判，含有歧义字段影响，不能据此声称代码救回图片。未完成复评的图片状态为未知，不当作准确性失败。A、C像素相同时复用本轮同一评审，避免评分噪声造成虚假差异。',
              '', '### 补充重计：排除 readable 字段的歧义（事后诊断）', '',
              '部分评审给出全部类别的形状比例，却因为“数字被遮住”把 readable 填为 false。这不能直接说明数据图形错误。原始请求、响应和判定全部保留；另按找全类别、数值标签正确、无明确形状矛盾、无数字泄露、MAE≤5的条件统一重计，去掉含义不清的 readable 布尔门槛。',
              '这张表属于事后诊断，不替代原始结果，也不消除模型估读不确定性。', '',
              '| 组别 | 完成模型复评 | 补充数据通过 | 补充数据通过且无明显设计损伤 |', '|---|---:|---:|---:|']
    for arm, value in summary.items():
        data_pass = value['supplementary_data_pass'] if value['reviewed'] else '—'
        joint_pass = value['supplementary_joint_pass'] if value['reviewed'] else '—'
        lines.append(f'| {arm} | {value["reviewed"]}/24 | {data_pass} | {joint_pass} |')
    lines += ['', '四次模型仅返回JSON格式定义，按相同评价问题、图片与模型各补试一次，改用输出实例约束格式；另一次未收到响应的超时请求原样补试一次并放宽等待时间。失败和重试均单独留档，不重复请求已有效评分的图。',
              '', '匿名人工评审：[review.html](review.html)。分组映射在 blind-key.json，应在人评完成后查看。', '',
              '## 在相邻项目发现的旧 60 张实验（独立复核，不合并样本）', '',
              '来源：`../Analogy-Based/runs/chart-correct-v17/cmp/`。该批结果在本轮发现前已经生成，本轮只读取、复制和重新汇总。',
              '代码版本较本仓库更新，增加了解析一致性检查和部分透视处理；不能视为与本轮 C 完全相同的方法。',
              '它的第二组是“按更严格比例要求重新生图”，不是“把原图交给生图模型编辑”。', '',
              '| 旧实验组别 | 严格标准合格 | 常规标准合格 | 模型估读平均比例误差 |', '|---|---:|---:|---:|']
    prior = read(OUT / 'prior-60-audit/analysis.json')
    for arm, label in [('G1', '原图'), ('G2', '严格提示词重新生图'), ('C', '原图＋旧代码修正')]:
        value = prior['summary'][arm]
        lines.append(f'| {label} | {value["strict"]}/60 | {value["standard"]}/60 | {value["mae_mean"]} 个百分点 |')
    lines += ['', '- 旧代码组仅 11/60 张最终修改。严格标准下救回 0 张、损坏 1 张；其余原图回退保留。',
              '- 在这 11 对修改前后图中，sol 的美观比较为代码胜 0、负 9、平 2；DeepSeek Pro 为胜 2、负 6、平 3。均为模型评审。',
              '- 代码精确绘制的校准图也存在评审噪声：城镇化样例的平均估读误差为 17.48 个百分点。因此旧表格不能当作无噪声的几何测量。',
              '- 原分析按图片计算部分显著性，忽略同任务内相关性；本报告只使用描述性结果，不援引其 p 值证明优劣。',
              '- 旧实验没有支持现有局部修正方法优于直接生图；这不能推导为更完整的“设计稿＋代码重建”路线无效。', '',
              '## 尚缺的条件', '',
              '完成约定的 B 组需要可用的图片编辑接口，必须支持输入原图。现有 thuvis 编辑端点返回404，旧记录中的备用 Inferera 密钥被停用。',
              '接口恢复后沿用冻结样本和相同提示词补跑 B；不能在看过结果后更换任务或算法，算法改进应另开新实验。', '']
    (OUT / 'report.md').write_text('\n'.join(lines))
    print(json.dumps({'code': dict(counts), 'summary': summary}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
