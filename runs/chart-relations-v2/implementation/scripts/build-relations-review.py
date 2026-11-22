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


def main():
    run = ROOT / "runs/chart-relations-v2"
    result = json.loads((run / "results.json").read_text())
    repair_path = run / "repairs/receipt-r2/results.json"
    repairs = json.loads(repair_path.read_text()) if repair_path.exists() else None
    shown_items = result["items"] + (repairs["items"] if repairs else [])
    review = run / "review"
    assets = review / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    method_names = {"plain": "普通标记", "surface": "只换素材", "relation": "保留关系"}
    family_names = {"attached_receipt": "食物与纸条", "cast_shadow": "食物与影子"}
    cards, exports = [], []
    for item in sorted(shown_items, key=lambda entry: entry["blind_id"]):
        identifier = item["blind_id"]
        filename = identifier + ".png"
        shutil.copy2(item["image"], assets / filename)
        rating = item["review"]
        scores = "".join(f'<p>{label} {rating[key]["score"]}/5：{html.escape(rating[key]["reason"])}</p>'
                         for key, label in (("aesthetics", "审美"), ("readability", "可读性"), ("integration", "融合"), ("metaphor_strength", "含义清晰度")))
        fields = "".join('<label>' + label + '<select data-field="' + key + '"><option value="">未评分</option>' +
                         ''.join(f'<option value="{number}">{number}</option>' for number in range(1, 6)) + '</select></label>'
                         for key, label in (("beauty", "美观程度"), ("reading", "数值是否好读"), ("meaning", "画面含义是否清楚")))
        cards.append(f'''<article data-id="{identifier}"><header><h2>样本 {identifier}</h2><button data-image="assets/{filename}">放大查看 ↗</button></header>
<img src="assets/{filename}" alt="样本{identifier}"><div class="form"><div class="scores">{fields}</div>
<label>你觉得物件和图形之间是什么关系？<textarea data-field="interpretation" rows="3" placeholder="先写自己的理解，再展开说明"></textarea></label></div>
<details><summary>评分后展开实验条件与设计说明</summary><div><p>{family_names[item['template']]} · {method_names[item['condition']]}</p><p>{html.escape(item['plan']['source_domain_mechanism'])}</p><p>{html.escape(item['plan']['target_interpretation'])}</p></div></details>
<details><summary>展开模型意见</summary><div>{scores}<p>{html.escape(rating['metaphor_explanation'])}</p></div></details></article>''')
        exports.append({"id": identifier, "template": item["template"], "condition": item["condition"],
                        "exploratory_carrier_repair": identifier in ("G", "H")})
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>第二轮类比图表评审</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f3f2ea;color:#26372e;font:16px/1.6 system-ui,"Noto Sans CJK SC",sans-serif}main{max-width:1500px;margin:auto;padding:40px 24px}h1{font-size:40px;line-height:1.2}main>p{max-width:900px;color:#647164}.toolbar{display:flex;align-items:center;gap:18px;margin:25px 0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:25px}article{background:white;border:1px solid #dfe2d6;border-radius:14px;overflow:hidden}header{display:flex;justify-content:space-between;align-items:center;padding:16px 22px}h2{font-size:20px;margin:0}button{cursor:pointer;border:1px solid #d6ddce;border-radius:7px;background:#fff;padding:10px 14px;color:inherit;font:inherit}#export{background:#3d5d47;color:white}article>img{display:block;width:100%}.form{padding:20px}label{display:block;font-size:14px}.scores{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:18px}select,textarea{display:block;width:100%;margin-top:7px;padding:10px;border:1px solid #dfe2d6;border-radius:6px;font:inherit;background:#fafbf7}textarea{resize:vertical}details{border-top:1px solid #e4e6de}summary{cursor:pointer;padding:15px 20px;font-size:14px;color:#47634b}details>div{padding:0 20px 20px;font-size:14px}dialog{border:0;border-radius:12px;width:min(96vw,1300px);max-height:96vh;padding:10px}dialog::backdrop{background:#15251ccc}dialog img{display:block;width:100%}dialog button{float:right;position:sticky;top:0}.status{font-size:13px;color:#647164}@media(max-width:800px){.grid{grid-template-columns:1fr}h1{font-size:30px}.scores{gap:6px}main{padding:22px 12px}}</style>
<main><h1>关系画出来以后，效果有变化吗？</h1><p>本页图片使用相同的食品排放数据。A–F为首轮六张对照，G、H若出现则为一次追加的票据识别线索修订。请先按自己的判断评分，并描述你看到了什么关系；实验条件和模型意见都已折叠。1 分低、5 分高，接近时可以给相同分数。</p>
<div class="toolbar"><button id="export">导出我的评价</button><span class="status" id="status">评价保存在当前浏览器</span></div><section class="grid">__CARDS__</section>
<p>同一概念的图片共用素材，数据长度相同。此次是探索性对照，没有证明审美或理解提升；模型评分也不是标准答案。</p></main>
<dialog id="viewer"><button id="close">关闭 / Esc</button><img id="full" alt="大图"></dialog>
<script>const items=__ITEMS__;const key=['analogy','relations','v2','review'].join('-');let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch(error){}
document.querySelectorAll('article').forEach(card=>card.querySelectorAll('[data-field]').forEach(input=>{const identifier=card.dataset.id;input.value=saved[identifier]?.[input.dataset.field]||'';input.addEventListener('input',()=>{saved[identifier]??={};saved[identifier][input.dataset.field]=input.value;try{localStorage.setItem(key,JSON.stringify(saved));document.getElementById('status').textContent='已保存'}catch(error){document.getElementById('status').textContent='请导出评价以保留记录'}})}));
document.getElementById('export').addEventListener('click',()=>{const content={created_at:new Date().toISOString(),items:items.map(item=>({...item,review:saved[item.id]||{}}))};const address=URL.createObjectURL(new Blob([JSON.stringify(content,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=address;link.download='my-relation-review.json';link.click();setTimeout(()=>URL.revokeObjectURL(address),1000)});
const viewer=document.getElementById('viewer');document.querySelectorAll('[data-image]').forEach(button=>button.addEventListener('click',()=>{document.getElementById('full').src=button.dataset.image;viewer.showModal()}));document.getElementById('close').addEventListener('click',()=>viewer.close());</script></html>'''
    (review / "index.html").write_text(page.replace("__CARDS__", '\n'.join(cards)).replace("__ITEMS__", json.dumps(exports, ensure_ascii=False)), encoding="utf-8")
    sheet = Image.new("RGB", (1840, 1430), "#f3f2ea")
    draw = ImageDraw.Draw(sheet)
    draw.text((45, 25), "第二轮 · 关系保留对照", font=font(38), fill="#26372e")
    draw.text((45, 84), "同一数据、同一素材；比较普通标记、只换素材和显式关系", font=font(23), fill="#647164")
    for row, template in enumerate(("attached_receipt", "cast_shadow")):
        for column, condition in enumerate(("plain", "surface", "relation")):
            item = next(entry for entry in result["items"] if entry["template"] == template and entry["condition"] == condition)
            left, top = 45 + column * 600, 145 + row * 635
            draw.text((left, top), f"{item['blind_id']} · {method_names[condition]}", font=font(27), fill="#26372e")
            with Image.open(item["image"]) as image:
                sheet.paste(image.resize((550, 550), Image.Resampling.LANCZOS), (left, top + 45))
    sheet.save(review / "overview.png")
    if repairs:
        sheet = Image.new("RGB", (1480, 1600), "#f3f2ea")
        draw = ImageDraw.Draw(sheet)
        draw.text((45, 25), "纸条识别线索 · 追加探索性修订", font=font(34), fill="#26372e")
        draw.text((45, 80), "长度、食物、连接不变；只修改纸条内部线索", font=font(22), fill="#647164")
        compared = [entry for entry in result["items"] if entry["template"] == "attached_receipt" and entry["condition"] != "plain"] + repairs["items"]
        for index, item in enumerate(compared):
            left, top = 45 + index % 2 * 720, 130 + index // 2 * 720
            stage = "原线索" if index < 2 else "票据线索"
            draw.text((left, top), f"{item['blind_id']} · {stage} · {method_names[item['condition']]}", font=font(24), fill="#26372e")
            with Image.open(item["image"]) as image:
                sheet.paste(image.resize((650, 650), Image.Resampling.LANCZOS), (left, top + 42))
        sheet.save(review / "receipt-repair.png")
    print("Review: " + str(review / "index.html"))
    print("Overview: " + str(review / "overview.png"))


if __name__ == "__main__":
    main()
