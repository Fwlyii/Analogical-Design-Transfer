from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.charts import font


def records() -> list[dict]:
    output = []
    for route, label in (("overlay", "背景叠加"), ("replacement", "物件替换"), ("fusion", "材质融合")):
        folder = ROOT / "runs/chart-inferera-verified" / f"b-plastic-{route}-s1"
        spec_path = ROOT / "runs/chart-m1-runtime-fix/units" / f"b-plastic-{route}" / "spec.json"
        if (folder / "chart.png").exists():
            output.append({"id": f"b-plastic-{route}", "topic": "塑料产量", "method": label,
                           "stage": "既有构思试跑", "folder": folder, "spec": json.loads(spec_path.read_text())})
    for route, label in (("replacement", "物件替换"), ("fusion", "材质融合")):
        folders = [folder for folder in (ROOT / "runs/chart-transfer-mini/units").glob(f"b-food-{route}-r*")
                   if (folder / "chart.png").exists()]
        if not folders:
            continue
        folder = max(folders, key=lambda path: int(path.name.rsplit("r", 1)[1]))
        if (folder / "chart.png").exists():
            output.append({"id": f"b-food-{route}", "topic": "食品排放", "method": label,
                           "stage": "参考图提取后迁移", "folder": folder, "spec": json.loads((folder / "spec.json").read_text())})
    return output


def main():
    root = ROOT / "runs/chart-transfer-mini/review"
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    entries = records()
    cards = []
    export_items = []
    for index, item in enumerate(entries, 1):
        identifier = item["id"]
        image_name = identifier + ".png"
        shutil.copy2(item["folder"] / "chart.png", assets / image_name)
        evaluation_id = item["spec"].get("spec_id", identifier) if item["topic"] == "食品排放" else identifier
        evaluation_path = ROOT / "runs/chart-transfer-mini/evaluations" / (evaluation_id + ".json")
        evaluation = json.loads(evaluation_path.read_text()) if evaluation_path.exists() else None
        description = html.escape(item["spec"]["key_action"])
        binding = html.escape(item["spec"].get("binding_explanation", "数值几何由数据计算，图片承担背景、物件或材质。"))
        fields = "".join('<label>' + label + '<select data-field="' + name + '"><option value="">未评分</option>' +
                         "".join(f'<option value="{value}">{value}</option>' for value in range(1, 6)) + '</select></label>'
                         for name, label in (("aesthetics", "美观程度"), ("readability", "数据好不好读"), ("metaphor", "设计含义是否清楚")))
        judge = "模型评价尚未完成"
        if evaluation:
            review = evaluation["review"]
            judge = "".join(f'<p><strong>{label} {review[name]["score"]}/5</strong> · {html.escape(review[name]["reason"])}</p>'
                            for name, label in (("aesthetics", "审美"), ("readability", "可读性"), ("integration", "融合"), ("metaphor_strength", "隐喻")))
            judge += '<p>这只是模型单次意见，请以自己的判断为主。</p>'
        cards.append(f'''<article class="card" data-id="{identifier}">
<div class="card-top"><span class="number">{index:02d}</span><div><h2>{item['topic']}</h2><p>{item['stage']}</p></div><button class="zoom" data-image="assets/{image_name}">查看大图 ↗</button></div>
<img class="chart" src="assets/{image_name}" alt="样本{index}：{item['topic']}" loading="lazy">
<div class="response"><div class="score-grid">{fields}</div><label class="notes">你的第一印象或建议<textarea data-field="notes" rows="2" placeholder="例如：很好看，但没看懂物件与数据的关系……"></textarea></label></div>
<details><summary>展开设计说明</summary><div class="detail"><p><strong>{item['method']}</strong></p><p>{description}</p><p>{binding}</p><p>参考卡：{html.escape(item['spec'].get('reference_card', '手写模式；不是从真实参考图提取'))}</p></div></details>
<details><summary>评分后再看模型意见</summary><div class="detail">{judge}</div></details></article>''')
        export_items.append({"id": identifier, "topic": item["topic"], "method": item["method"], "stage": item["stage"]})
    reference_cards = []
    for path in sorted((ROOT / "runs/chart-transfer-mini/library").glob('*.json')):
        card = json.loads(path.read_text())
        filename = card["card_id"] + ".png"
        shutil.copy2(Path(card["reference_image"]), assets / filename)
        reference_cards.append(f'<div class="reference"><img src="assets/{filename}" alt="参考图"><p>{html.escape(card["abstract_logic"])}</p></div>')
    template = '''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>类比图表 · 第一轮看图</title>
<style>
:root{color-scheme:light;--ink:#223029;--muted:#6c756c;--line:#e1e4d9;--green:#385b48}*{box-sizing:border-box}body{margin:0;background:#f3f4ec;color:var(--ink);font:16px/1.65 system-ui,"Noto Sans CJK SC",sans-serif}main{max-width:1520px;margin:auto;padding:40px 28px 80px}.eyebrow{font-size:13px;letter-spacing:.12em;color:var(--green)}h1{font-size:clamp(30px,4vw,48px);line-height:1.25;font-weight:650;margin:12px 0 18px}.intro{max-width:850px;color:var(--muted)}.toolbar{display:flex;gap:16px;align-items:center;margin:26px 0 34px;flex-wrap:wrap}button{cursor:pointer;border:1px solid var(--line);border-radius:8px;padding:10px 15px;background:white;color:var(--ink);font:inherit}button.primary{background:var(--green);color:white;border-color:var(--green)}.status{font-size:13px;color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:26px}.card{min-width:0;background:white;border:1px solid var(--line);border-radius:16px;overflow:hidden}.card-top{padding:20px 22px;display:flex;align-items:center;gap:16px}.number{font-size:24px;color:#859184}.card h2{font-size:19px;line-height:1.2;margin:0}.card-top p{font-size:12px;color:var(--muted);margin:7px 0 0}.zoom{margin-left:auto;font-size:12px;white-space:nowrap}.chart{display:block;width:100%;height:auto}.response{padding:22px}.score-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}label{display:block;font-size:13px}select,textarea{display:block;width:100%;margin-top:7px;border:1px solid var(--line);border-radius:6px;padding:9px;background:#fafbf7;color:var(--ink);font:inherit}.notes{margin-top:16px}textarea{resize:vertical}details{border-top:1px solid var(--line)}summary{padding:15px 22px;cursor:pointer;font-size:13px;color:var(--green)}.detail{padding:0 22px 18px;font-size:14px;color:#566056}.detail p{margin:10px 0}.reference-section{margin-top:44px;background:#fff;border:1px solid var(--line);border-radius:12px}.references{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;padding:20px}.reference img{width:100%;height:200px;object-fit:contain}.reference p{font-size:13px}.footnote{font-size:13px;color:var(--muted);margin-top:32px}dialog{width:min(96vw,1250px);max-height:96vh;border:0;padding:12px;border-radius:12px;background:white}dialog::backdrop{background:#182119cc}dialog img{width:100%;display:block}dialog button{position:sticky;top:0;float:right}.empty{color:#a35128}@media(max-width:800px){main{padding:24px 14px}.grid{grid-template-columns:1fr}.references{grid-template-columns:1fr}.score-grid{gap:7px}.card-top{padding:16px}.response{padding:16px}}
</style><main><div class="eyebrow">ANALOGY DESIGN LAB / PILOT 01</div><h1>这些设计，能让数据更有意味吗？</h1>
<p class="intro">本轮包含塑料产量与食品排放两个主题。先看图片，按自己的直觉给 1–5 分，再展开设计说明和模型意见。前三张检验已有构思，后两张检验从参考图提取设计规则后能否迁移到新数据。</p>
<div class="toolbar"><button class="primary" id="export">导出我的评价</button><span class="status" id="status">评价会保存在当前浏览器中</span></div>
<div class="grid">__CARDS__</div>
<details class="reference-section"><summary>本轮参考图与提取的设计规则</summary><div class="references">__REFERENCES__</div><div class="detail">参考为 Bateman 等人 CHI 2010 论文 Figure 2 中的 Nigel Holmes 作品示例，仅在本地用于研究分析。三张样本来自同一来源，不代表广泛设计语料。食品数据是不同食物的排放强度，饼图的整体分解规则不适用，因此被检索排除。</div></details>
<p class="footnote">数据：Our World in Data；塑料年产量为选取年份的百万吨数值，食品为每千克食物的温室气体排放。此页展示的是一次小样本试验，未进行正式对照实验。评分不是客观审美结论。</p></main>
<dialog id="viewer"><button id="close">关闭 / Esc</button><img id="full" alt="图表大图"></dialog>
<script>
const items=__ITEMS__;const storageKey='analogy-mini-review-2026-11-19';let saved={};try{saved=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch(error){document.getElementById('status').textContent='浏览器未允许本地保存，请使用导出按钮'}
document.querySelectorAll('article[data-id]').forEach(card=>{const identifier=card.dataset.id;card.querySelectorAll('[data-field]').forEach(input=>{input.value=saved[identifier]?.[input.dataset.field]||'';input.addEventListener('input',()=>{saved[identifier]??={};saved[identifier][input.dataset.field]=input.value;try{localStorage.setItem(storageKey,JSON.stringify(saved));document.getElementById('status').textContent='已保存到当前浏览器'}catch(error){document.getElementById('status').textContent='请导出评价以保留记录'}})})});
document.getElementById('export').addEventListener('click',()=>{const report={created_at:new Date().toISOString(),scale:'1–5, higher is better',items:items.map(item=>({...item,evaluation:saved[item.id]||{}}))};const address=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=address;link.download='my-chart-review.json';link.click();setTimeout(()=>URL.revokeObjectURL(address),1000)});
const viewer=document.getElementById('viewer');document.querySelectorAll('[data-image]').forEach(button=>button.addEventListener('click',()=>{document.getElementById('full').src=button.dataset.image;viewer.showModal()}));document.getElementById('close').addEventListener('click',()=>viewer.close());viewer.addEventListener('click',event=>{if(event.target===viewer)viewer.close()});
</script></html>'''
    page = template.replace('__CARDS__', '\n'.join(cards)).replace('__REFERENCES__', '\n'.join(reference_cards)).replace('__ITEMS__', json.dumps(export_items, ensure_ascii=False))
    (root / 'index.html').write_text(page, encoding='utf-8')
    sheet = Image.new('RGB', (1920, 1530), '#f3f4ec')
    drawing = ImageDraw.Draw(sheet)
    drawing.text((60, 30), '类比设计小实验 · 成图对比', font=font(40), fill='#223029')
    drawing.text((60, 88), '上排：塑料产量三种路线  ｜  下排：从参考图提取规则后，迁移到食品排放', font=font(24), fill='#6c756c')
    for index, item in enumerate(entries):
        left = 45 + index * 635 if index < 3 else 365 + (index - 3) * 635
        top = 155 if index < 3 else 810
        drawing.text((left, top), f'{index+1:02d}  {item["topic"]} · {item["method"]}', font=font(26), fill='#223029')
        with Image.open(item['folder'] / 'chart.png') as image:
            preview = image.convert('RGB').resize((560, 560), Image.Resampling.LANCZOS)
            sheet.paste(preview, (left, top + 48))
    sheet.save(root / 'overview.png')
    print('Review page: ' + str(root / 'index.html'))
    print('Overview: ' + str(root / 'overview.png'))


if __name__ == '__main__':
    main()
