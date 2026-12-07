from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/scene-design-v31'
SELECTED = {'water': 'r03', 'wind': 'r05'}
NAMES = {'water': '食物用水', 'wind': '风电'}


def read(path):
    return json.loads(path.read_text())


def main():
    first = read(OUT / 'evaluation/results.json')
    repaired = read(OUT / 'evaluation-repair/results.json')
    if len(first) != 10 or len(repaired) != 3:
        raise ValueError('All evaluation records required')
    audit = read(OUT / 'integrity-audit.json')
    baseline = {(record['task'], record['method']): record for record in first if record['variant'] == 'original'}
    baseline[('wind', 'v31')] = repaired[0]
    selected_evaluations = [record for record in first if record['task'] == 'water' and record['method'] == 'v31'] + repaired
    table = ['|题目|直接生图|v30代码|本轮代码|与直接图的差距|', '|---|---:|---:|---:|---:|']
    for task in SELECTED:
        direct, previous, current = [baseline[(task, method)]['score']['design_mean'] for method in ['direct', 'v30_c', 'v31']]
        table.append(f'|{NAMES[task]}|{direct:.3f}|{previous:.3f}|{current:.3f}|{current - direct:+.3f}|')
    originals = [record for record in selected_evaluations if record['variant'] == 'original']
    variants = [record for record in selected_evaluations if record['variant'] != 'original']
    aesthetics_close = all(baseline[(task, 'v31')]['score']['design_mean'] >= 4 and baseline[(task, 'direct')]['score']['design_mean'] - baseline[(task, 'v31')]['score']['design_mean'] <= .5 for task in SELECTED)
    failures = [{'task': record['task'], 'variant': record['variant'], 'errors': record['score']['errors']} for record in selected_evaluations if not record['score']['joint_pass']]
    water_pixels = next(record for record in audit['pixel_diagnostics'] if record['task'] == 'water' and record['variant'] == 'original')
    water_heights = '、'.join(str(item['measured_height_px']) for item in water_pixels['items'])
    largest_preview = max(record['bytes'] for record in audit['preview_limits']) / 1024
    report = f'''# v31：两题的代码图已做成接近直接生图的成品

日期：2026-12-04。最终用水为r03，风电为r05。只处理原来的两题，复用原来的八张生成素材，没有增加生图调用，也没有使用图像编辑接口。全部候选、失败记录和修改前的结果均保留。

## 最终成图

下面直接展示两张最终代码图，使用长边不超过900px、每张不超过200KiB的压缩预览。

### 食物用水：生成素材 + 代码合成（r03）

![食物用水最终代码图：玻璃罐中的水位表示各类食物的用水量](water/r03/original/output/preview.jpg)

### 风电：生成素材 + 代码合成（r05）

![风电最终代码图：纸雕台阶的高度表示各年的发电量](wind/r05/original/output/preview.jpg)

与直接生图、上轮代码及换数据版本的对照，请打开[单图切换查看页](review.html)。

## 看图结论

这轮最有用的变化是：代码开始处理材质和空间关系，而不只是把图片放到正确坐标。用水增加了圆柱透光、向下展开的椭圆水面、稀疏气泡、玻璃高光、食品接触阴影、随水位绑定的数字以及完整的衬线排版。风电把斜坡改成真正的水平台阶，增加纸层接缝阴影、风机落脚、标签避让、前景水面和倒影。标题也与纸纹统一。

我的逐张判断是，两题已经达到“可以稍逊于直接图，但不是明显差一档”的开发要求。直接图仍在自然折射、局部植物和自由构图上更丰富；本轮代码图在统一容器、台阶、文字与换数据方面更可控。

## 同一套提示的单张评价

每张单独传图，不告知制作方法，没有让评价器挑选哪一方应该赢。以下四项设计均分均为5分制，是同一服务模型单次评价，不是人工盲评。风电r05是单位牌避让修复后的补充评价；r04的原始分数4.475和全部观测也保留。

{chr(10).join(table)}

两题均满足本轮辅助目标（设计均分≥4、每题落后直接图≤0.5）：{aesthetics_close}。用水直接图这次通过自动检查，与v30旧评价不同；直接生图并非一概失败。风电旧代码的设计分也很高，但结构检查仍明确指出它没有真正的台阶。自动美观分不能代替看图，也不能代替编码检查。

## 正确性与换数据

- 最终原图自动联合通过：{sum(record['score']['joint_pass'] for record in originals)}/2。
- 最大值减半与数值轮换自动联合通过：{sum(record['score']['joint_pass'] for record in variants)}/4。它们是同两份程序的变体，不是四个新题。
- 两份最终程序原数据重放PNG完全相同；原图、重放、最大值减半、轮换、全零共10次渲染成功。全零检查在本地进行，没有花费视觉API请求。
- 最终水图青蓝像素连续可见高度为{water_heights}像素，最小值没有被玻璃底沿吞掉，也没有被人为加高。
- 台阶在每个年份附近具有水平踏面；数值高度与真实年份间距通过计算核对。位置辅助的台面亮边像素核验也通过。
- 本地完整性核对{len(audit['checks'])}项，全部通过：{audit['all_checks_pass']}；像素诊断全部通过：{audit['all_pixel_diagnostics_pass']}。像素诊断是特定颜色与位置辅助的开发工具，风电阈值曾因暖色天空混淆而调整，不是独立的通用评价器。
- 最终评价未通过项：{json.dumps(failures, ensure_ascii=False)}。

## 本轮实际出现的问题

第一版水图已画出，但NumPy布尔类型导致scene.json写入失败；运行器还误用success字段。两项本地工程问题修正后，以r01-fix继续，失败目录保留。

风电r04在轮换数据后，最大值来到第一列，风机碰到单位牌。发现时尚未收到任何v31最终分数。已经启动的十张评价按原计划完成，随后只把单位牌移到不会碰到最高风机的标题区，形成r05，并追加三次同提示评价。初始12次视觉请求额度因此明确增为15次，见repair-stage.json。

开发批评和r04轮换评价都曾把1268看成1269；源数据、字串与本地放大字形均为1268。保留了错误转录和number-crop.jpg，不把旧失败删掉或改成通过。r05的补评结果直接照录，不按想要的结论挑选。

## 调用、文件与方法边界

本轮新增生图0次，视觉请求{len(audit['calls'])}次（2次开发批评、10次第一阶段评价、3次修复补评），记录total_tokens合计{audit['recorded_total_tokens']}，不是货币费用。原有八张素材与之前的设计筛选仍有既有成本。所有请求串行、一次一张附件；本轮{len(audit['preview_limits'])}张预览全部长边≤900px，最大{largest_preview:.1f}KiB。查看页只加载当前选中的一张压缩图，不同时预载整组。

这次由Codex直接编写与打磨代码，并新增中文衬线字体；不是无人工/代理干预的全自动复现，也没有沿用v30的8000字符软限制。这里支持的具体结论是：在这两题和现有生成素材上，代码合成可以把设计差距缩小，同时保留可计算的数值边界。不能从两题推出代码在所有设计上都胜过直接生图。

前面的参考库、多稿生成、筛选流程无需重做。本轮给后端留下三种可复用操作：统一数据边界上的材质裁剪；物件、标签与边界的绑定和避让；看图后只修改排版/材质并重放数值变体。今后的自动化应学习这些操作，而不是把这两份手工打磨的模板当作全自动方法已经成功。

## 查看与重放

- 单图切换页：review.html。
- 用水最终预览：water/r03/original/output/preview.jpg；完整源码：water/r03/original/input/program.py。
- 风电最终预览：wind/r05/original/output/preview.jpg；完整源码：wind/r05/original/input/program.py。
- 最终固定输入：selected-freeze.json；第一阶段固定输入：final-freeze.json。
- 原始分数：evaluation/results.json；修复分数：evaluation-repair/results.json；核验：integrity-audit.json。

在仓库根目录用已有虚拟环境运行`scripts/scene-design-v31.py validate --task water --candidate r03`或`--task wind --candidate r05`，会使用选定候选的冻结源码进行变体/重放。已有执行目录会读取原结果；需要新运行时应指定新输出目录，不能覆盖旧实验。
'''
    (OUT / 'conclusions.md').write_text(report)
    summary = {'selected': SELECTED, 'aesthetic_target_met': aesthetics_close, 'original_joint_pass': sum(record['score']['joint_pass'] for record in originals), 'variant_joint_pass': sum(record['score']['joint_pass'] for record in variants), 'selected_evaluations': selected_evaluations, 'baseline_originals': list(baseline.values()), 'all_prior_evaluations_retained': True}
    (OUT / 'results.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    entries = []
    for task, candidate in SELECTED.items():
        entries.append({'label': NAMES[task] + ' · 本轮最终代码', 'src': f'{task}/{candidate}/original/output/preview.jpg', 'note': '生成素材 + 代码材质与排版打磨。' })
        entries.append({'label': NAMES[task] + ' · 直接生图参考', 'src': f'../scene-design-v30/{task}/concept/preview.jpg', 'note': '沿用同一张直接生图，未重新挑选。'})
        entries.append({'label': NAMES[task] + ' · 上轮代码', 'src': f'../scene-design-v30/{task}/c/first/output/preview.jpg', 'note': 'v30-C，原图原样保留。'})
        for variant, title in [('half_max', '最大值减半'), ('rotate', '数值轮换'), ('zero', '全零压力检查')]:
            entries.append({'label': NAMES[task] + ' · ' + title, 'src': f'{task}/{candidate}/{variant}/output/preview.jpg', 'note': '合成数据测试；素材、源码和量程不变。'})
    template = '''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>两题设计打磨 · v31</title>
<style>
body{margin:0;background:#f3efe6;color:#244239;font:16px/1.6 system-ui,sans-serif}main{max-width:960px;margin:30px auto;padding:0 20px}h1{font-size:27px;margin-bottom:4px}p{margin:6px 0 18px;color:#56675e}.controls{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}select,button{padding:10px 14px;border:1px solid #b6c3b5;border-radius:7px;background:#fffdf7;color:#244239;font:inherit}select{flex:1;min-width:240px}figure{margin:0;background:#ede7db;min-height:300px;border-radius:10px;overflow:hidden}img{display:block;width:100%;height:auto;max-width:900px;margin:auto}figcaption{padding:12px 18px;font-size:14px}a{color:#286f62}footer{padding:18px 0;font-size:14px}
</style><main><h1>代码合成，能做得多好看？</h1><p>同样两题、同样生成素材。切换本轮成品、直接图与上轮代码；一次只加载一张压缩图。</p>
<div class="controls"><button id="previous">上一张</button><select id="choice" aria-label="选择图片"></select><button id="next">下一张</button></div>
<figure><img id="picture" alt=""><figcaption id="caption"></figcaption></figure>
<footer>图像长边不超过900像素，每张不超过200KiB。<a href="conclusions.md">实验记录与分数</a> · <a href="results.json">结构化结果</a></footer></main>
<script>
const entries=__ENTRIES__;
const choice=document.getElementById('choice');
for(const [index,entry] of entries.entries()){const option=document.createElement('option');option.value=index;option.textContent=entry.label;choice.append(option);}
function display(index){choice.value=String((index+entries.length)%entries.length);const entry=entries[Number(choice.value)];const picture=document.getElementById('picture');picture.alt=entry.label;picture.src=entry.src;document.getElementById('caption').textContent=entry.label+'。'+entry.note;}
choice.addEventListener('change',()=>display(Number(choice.value)));
document.getElementById('previous').addEventListener('click',()=>display(Number(choice.value)-1));
document.getElementById('next').addEventListener('click',()=>display(Number(choice.value)+1));
display(0);
</script></html>'''
    (OUT / 'review.html').write_text(template.replace('__ENTRIES__', json.dumps(entries, ensure_ascii=False)))
    print('\n'.join(table))
    print('selected failures', failures)


if __name__ == '__main__':
    main()
