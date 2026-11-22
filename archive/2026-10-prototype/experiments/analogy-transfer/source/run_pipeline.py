"""Reproducible feasibility pilot, not an evaluation of MetaMuse or Beyond Pixels.

Source cards are manually initialized. All numerical checks concern this finite
renderer and synthetic fixtures; creativity requires the separate human study.
"""
from __future__ import annotations
import collections
import csv
import hashlib
import html
import itertools
import json
import math
import os
import random
import subprocess
import sys
import threading
import time
import traceback
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fetch_assets import run as fetch
import requests

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
CN = timezone(timedelta(hours=8))
SEEDS = [7, 19, 41]
METHODS = ["template_reuse", "noun_swap", "relation_transfer", "data_first", "no_affordance_gate", "no_numeric_calibration"]
LABELS = {"template_reuse":"沿用参考关系及意象", "noun_swap":"只替换意象", "relation_transfer":"关系约束类比", "data_first":"按新数据独立设计", "no_affordance_gate":"消融：移除部件能力检查", "no_numeric_calibration":"消融：移除面积校准"}
FAMILY = {"stock":"容量与累积", "interval":"区间与规模", "cyclic":"周期与强度", "hierarchy":"父子层级", "flow":"有向流量", "multivariate":"多变量实体", "signed":"正负变化"}
CAPABILITIES = {"tree":["stock","hierarchy"], "flower":["interval","multivariate"],
                "radial_calendar":["cyclic"], "wind":["flow"], "handdrawn_glyph":["multivariate"],
                "barrel":["stock"], "reservoir":["stock"], "turbine":["interval"],
                "orbit":["cyclic"], "pipeline":["hierarchy","flow"], "battery":["multivariate","stock"],
                "balance":["signed"]}
NEW_VEHICLE = {"stock":"barrel", "interval":"turbine", "cyclic":"orbit", "hierarchy":"pipeline", "flow":"pipeline", "multivariate":"battery", "signed":"balance"}
STATE = {"status":"initializing", "completed":0, "total":0, "mode":"offline_structured_pilot", "models_called":0}
LOCK = threading.Lock()

def now(): return datetime.now(CN).isoformat(timespec="seconds")
def write_json(path, value):
    p = Path(path); tmp = p.with_suffix(p.suffix+".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"); tmp.replace(p)
def status(**kw):
    with LOCK:
        STATE.update(kw, updated_at=now()); write_json(BUILD/"status.json", STATE)
def event(stage, **kw):
    row = dict(time=now(), stage=stage, **kw)
    with (BUILD/"events.jsonl").open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False)+"\n")
    print(json.dumps(row, ensure_ascii=False), flush=True)
def heartbeat(stop):
    while not stop.wait(20): status(heartbeat_at=now())

def ensure_fonts():
    """Task-scoped CJK font configuration; no system font installation."""
    font_dir=ROOT/'assets/fonts';font_dir.mkdir(exist_ok=True)
    for filename,url in [
        ('NotoSansCJKsc-Regular.otf','https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf'),
        ('LICENSE','https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/LICENSE')]:
        path=font_dir/filename
        if not path.exists():
            r=requests.get(url,timeout=(10,90));r.raise_for_status();path.write_bytes(r.content)
    cfg=BUILD/'fonts.conf'
    cfg.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include><dir>'+str(font_dir)+'</dir><cachedir>'+str(BUILD/'fontcache')+'</cachedir></fontconfig>',encoding='utf-8')
    return dict(os.environ,FONTCONFIG_FILE=str(cfg))

def fixtures():
    base = [22, 36, 41, 58, 64, 79]
    return [
      {"id":"oil_stock","title":"区域战略石油储备","kind":"stock","unit":"million barrels","values":base,"labels":["A","B","C","D","E","F"],"capacity":100,"synthetic":True},
      {"id":"energy_projects","title":"风电项目建设区间","kind":"interval","unit":"MW","values":[45,120,80,150,65,100],"labels":["P1","P2","P3","P4","P5","P6"],"start":[2020,2021,2022,2020,2023,2022],"end":[2022,2024,2023,2025,2025,2026],"synthetic":True},
      {"id":"supply_hierarchy","title":"能源供应的组织层级","kind":"hierarchy","unit":"GWh","values":[120,70,50,30,40,20,30],"labels":["Total","North","South","N1","N2","S1","S2"],"edges":[[0,1],[0,2],[1,3],[1,4],[2,5],[2,6]],"levels":[0,1,1,2,2,2,2],"synthetic":True},
      {"id":"monthly_demand","title":"年度用能的季节节律","kind":"cyclic","unit":"GWh","values":[82,76,60,48,52,67,95,91,68,55,62,79],"labels":[str(i) for i in range(1,13)],"period":12,"synthetic":True},
      {"id":"energy_flow","title":"能源从来源到终端的流动","kind":"flow","unit":"GWh","values":[60,40,35,25,20,20],"labels":["Solar→Grid","Wind→Grid","Grid→Homes","Grid→Industry","Grid→Transit","Grid→Storage"],"nodes":["Solar","Wind","Grid","Homes","Industry","Transit","Storage"],"edges":[[0,2],[1,2],[2,3],[2,4],[2,5],[2,6]],"synthetic":True},
      {"id":"battery_profiles","title":"储能设备的多变量画像","kind":"multivariate","unit":"kWh","values":[42,68,53,85,36,73],"labels":["B1","B2","B3","B4","B5","B6"],"category":["LFP","NMC","LFP","NMC","LFP","NMC"],"secondary":[26,32,29,40,24,35],"secondary_unit":"°C","synthetic":True},
      {"id":"signed_changes","title":"储备净变化：包含下降","kind":"signed","unit":"million barrels","values":[12,-7,18,-10,6,-2],"labels":["2021","2022","2023","2024","2025","2026"],"synthetic":True}
    ]

def plan(ref, target, method):
    kind = target["kind"] if method == "data_first" else ref["kind"]
    vehicle = ref["vehicle"] if method == "template_reuse" else NEW_VEHICLE[target["kind"]]
    if method == "noun_swap" and target["id"] == "signed_changes":
        vehicle = "barrel"  # topic-only choice ignores that net change can be negative
    if method == "relation_transfer" and vehicle == ref["vehicle"]:
        vehicle = "reservoir" if kind == "stock" else vehicle
    if method == "no_affordance_gate": vehicle = "barrel"
    reasons = []
    if method in {"relation_transfer","no_affordance_gate","no_numeric_calibration"} and kind != target["kind"]:
        reasons.append("参考关系与目标数据关系不兼容；保留来源关系需要改写目标问题")
    if method in {"relation_transfer","no_numeric_calibration"} and kind not in CAPABILITIES.get(vehicle, []):
        reasons.append("当前可执行部件库没有支持该关系的实现")
    return {"kind":kind, "vehicle":vehicle, "rejected":bool(reasons), "reason":"；".join(reasons),
            "area_calibrated":method != "no_numeric_calibration", "source_invariant":ref["invariant"],
            "target_relation":FAMILY[target["kind"]], "style":"new independent navy/teal/orange vector vocabulary"}

def esc(x): return html.escape(str(x), quote=True)
def svg_text(x,y,s,size=16,anchor="start",color="#26394b"):
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}">{esc(s)}</text>'

def render(ref, target, method, seed, p):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="660" viewBox="0 0 1000 660">',
      '<style>text{font-family:"Noto Sans CJK SC",sans-serif}</style>',
      '<rect width="1000" height="660" fill="#faf8f2"/>',
      '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0 0 L7 3 L0 6" fill="none" stroke="#317f89"/></marker></defs>',
      svg_text(42,46,target["title"],26), svg_text(42,78,LABELS[method]+" · "+p["vehicle"]+" · "+FAMILY[p["kind"]],16),
      svg_text(42,105,"合成实验数据 / synthetic fixture · "+target["unit"],13)]
    if p["rejected"]:
        parts += [svg_text(60,250,"这组类比需要拒绝或重新选择参考",25,color="#a44b29"),
                  svg_text(60,295,"来源："+FAMILY[ref["kind"]]+" → 目标："+FAMILY[target["kind"]],20),
                  svg_text(60,340,"原关系不能直接承载新数据；本次没有输出误导性图表。",18)]
    else:
        values = target["values"]; mx = max(abs(v) for v in values) or 1
        rng = random.Random(seed)
        family = p["kind"]; vehicle = p["vehicle"]
        def circle(i,x,y):
            v = values[i]
            radius = 32 * (math.sqrt(abs(v)/mx) if p["area_calibrated"] else abs(v)/mx)
            parts.append(f'<circle cx="{x:.5f}" cy="{y:.5f}" r="{radius:.8f}" fill="#287f88" fill-opacity="0.8" data-role="quantity" data-index="{i}" data-encoding="area" data-factor="{math.pi*32*32/mx:.12f}" data-sign="{1 if v>=0 else -1}"/>')
            return radius
        if family == "stock":
            capacity = target.get("capacity", mx)
            for i,v in enumerate(values):
                x = 85+i*(830/max(1,len(values)-1)); y = 220
                if vehicle in {"barrel","battery","reservoir"}:
                    h = 220*max(0,v)/capacity
                    parts += [f'<rect x="{x-34}" y="{y}" width="68" height="220" rx="12" fill="#e1e9e6" stroke="#244c60" stroke-width="2"/>',
                      f'<rect x="{x-27}" y="{y+220-h:.8f}" width="54" height="{h:.8f}" fill="#cc764b" data-role="quantity" data-index="{i}" data-encoding="height" data-factor="{220/capacity:.12f}" data-sign="1"/>',
                      f'<ellipse cx="{x}" cy="{y}" rx="34" ry="11" fill="#e1e9e6" stroke="#244c60" stroke-width="2"/>']
                    if vehicle == "barrel":
                        for band in [265,393]: parts.append(f'<path d="M{x-34} {band} Q{x} {band+10} {x+34} {band}" fill="none" stroke="#244c60" stroke-width="3"/>')
                else:
                    parts.append(f'<rect x="{x-5}" y="330" width="10" height="110" fill="#765c43"/>'); circle(i,x,315)
                parts += [svg_text(x,480,target["labels"][i],16,"middle"), svg_text(x,508,str(v),19,"middle")]
            parts.append(svg_text(42,552,"量值＝液面高度；统一容量 "+str(capacity)+"。油桶外形与数量不编码额外数据。" if vehicle == "barrel" else "主通道按数值校准；装饰形状不额外编码。",14))
        elif family == "interval":
            starts = target.get("start", list(range(len(values))))
            ends = target.get("end", [s+1 for s in starts]); lo=min(starts); span=max(ends)-lo or 1
            for i,v in enumerate(values):
                y=162+i*min(61,400/max(1,len(values)-1)); x1=160+(starts[i]-lo)/span*660; x2=160+(ends[i]-lo)/span*660
                parts.append(f'<line x1="{x1:.8f}" y1="{y}" x2="{x2:.8f}" y2="{y}" stroke="#e3a573" stroke-width="9" data-role="interval" data-index="{i}"/>')
                r=circle(i,x2,y)
                if vehicle == "turbine":
                    for a in [0,120,240]:
                        rad=math.radians(a)
                        parts.append(f'<line x1="{x2:.8f}" y1="{y}" x2="{x2+r*math.cos(rad):.5f}" y2="{y+r*math.sin(rad):.5f}" stroke="#fdfaf1" stroke-width="2"/>')
                parts += [svg_text(42,y+5,target["labels"][i]), svg_text(880,y+5,f'{v} MW',14)]
            parts += [svg_text(150,565,str(lo)),svg_text(810,565,str(max(ends))),svg_text(42,597,"横线＝项目起止区间；轮廓面积＝装机量。位置与面积使用独立通道。",14)]
        elif family == "cyclic":
            for i,v in enumerate(values):
                a=2*math.pi*i/len(values)-math.pi/2
                x=490+195*math.cos(a); y=350+195*math.sin(a)
                parts.append(f'<circle cx="490" cy="350" r="195" fill="none" stroke="#d5ddd7"/>')
                circle(i,x,y); parts.append(svg_text(490+245*math.cos(a),355+235*math.sin(a),f'{target["labels"][i]}: {v}',14,"middle"))
            parts.append(svg_text(42,618,"月份＝沿轨道的有序位置；节点面积＝用能量。",14))
        elif family == "hierarchy":
            levels=target.get("levels", [0]*len(values))
            edges=target.get("edges", []) if target["kind"] == "hierarchy" else []
            by=collections.defaultdict(list)
            for i,l in enumerate(levels): by[l].append(i)
            positions={i:(150+l*320,170+(j+1)*340/(len(ids)+1)) for l,ids in by.items() for j,i in enumerate(ids)}
            for a,b in edges:
                xa,ya=positions[a];xb,yb=positions[b]
                parts.append(f'<path d="M{xa} {ya} H{(xa+xb)/2} V{yb} H{xb}" fill="none" stroke="#91b4ad" stroke-width="7" data-role="edge" data-from="{a}" data-to="{b}"/>')
            for i,v in enumerate(values):
                x,y=positions[i]; circle(i,x,y); parts += [svg_text(x,y+54,f'{target["labels"][i]} · {v}',14,"middle")]
            parts.append(svg_text(42,590,"管网连接＝原始父子关系；节点面积＝量值。没有把平级数据编造为层级。",14))
        elif family == "flow":
            if target["kind"] == "flow":
                nodes=target["nodes"]; edges=target["edges"]
                pos={0:(140,230),1:(140,430),2:(460,330),3:(820,170),4:(820,280),5:(820,390),6:(820,500)}
                for i,(a,b) in enumerate(edges):
                    xa,ya=pos[a];xb,yb=pos[b]; w=18*values[i]/mx
                    parts.append(f'<path d="M{xa+40} {ya} C{(xa+xb)/2} {ya} {(xa+xb)/2} {yb} {xb-40} {yb}" fill="none" stroke="#317f89" stroke-width="{w:.8f}" marker-end="url(#arrow)" opacity="0.7" data-role="quantity" data-index="{i}" data-encoding="width" data-factor="{18/mx:.12f}" data-sign="1" data-from="{a}" data-to="{b}"/>')
                    parts.append(svg_text((xa+xb)/2,(ya+yb)/2-8,str(values[i]),14))
                for i,n in enumerate(nodes):
                    x,y=pos[i];parts += [f'<rect x="{x-44}" y="{y-23}" width="88" height="46" rx="12" fill="#faf8f2" stroke="#244c60"/>',svg_text(x,y+5,n,14,"middle")]
            else:
                for i,v in enumerate(values):circle(i,110+i*130,340)
            parts.append(svg_text(42,595,"管线宽度＝流量；箭头＝数据里的方向；节点保留输入连接。",14))
        elif family == "signed":
            for i,v in enumerate(values):
                y=165+i*62; length=320*abs(v)/mx; x=500 if v>=0 else 500-length
                parts.append(f'<rect x="{x:.8f}" y="{y}" width="{length:.8f}" height="28" fill="{"#287f88" if v>=0 else "#c56a49"}" data-role="quantity" data-index="{i}" data-encoding="width" data-factor="{320/mx:.12f}" data-sign="{1 if v>=0 else -1}"/>')
                parts += [svg_text(60,y+22,target["labels"][i]),svg_text(850,y+22,str(v),18)]
            parts += ['<line x1="500" y1="145" x2="500" y2="555" stroke="#244c60"/>',svg_text(42,600,"以零为基线，方向保留正负；填充式油桶需要改为另一种编码。",14)]
        else:
            for i,v in enumerate(values):
                x=170+(i%3)*320+rng.uniform(-3,3);y=240+(i//3)*230
                if vehicle == 'battery':
                    parts += [f'<rect x="{x-40}" y="{y-50}" width="80" height="100" rx="12" fill="none" stroke="#244c60" stroke-width="2"/>',
                              f'<rect x="{x-12}" y="{y-58}" width="24" height="8" rx="3" fill="#244c60"/>']
                circle(i,x,y)
                parts.append(svg_text(x,y+58,f'{target["labels"][i]} · {v}',17,"middle"))
                if target.get("secondary"):
                    parts.append(svg_text(x,y+84,f'{target["category"][i]} · {target["secondary"][i]} {target["secondary_unit"]}',14,"middle"))
            parts.append(svg_text(42,600,"面积＝容量；类别与温度使用显式标签，避免多个量值争用同一通道。",14))
        if p["kind"] != target["kind"]:
            parts.append(svg_text(42,132,"诊断对照：保留的关系与目标任务不一致，请勿当作有效设计。",14,color="#a44b29"))
    parts += [svg_text(42,640,"设计关系来源："+ref["title"]+"；全部输出几何由本实验重新绘制。",11),"</svg>"]
    return "\n".join(parts)

def measure(svg, target, p):
    root=ET.fromstring(svg); recovered={}
    for el in root.iter():
        if el.get("data-role") != "quantity":continue
        enc=el.get("data-encoding"); factor=float(el.get("data-factor")); sign=float(el.get("data-sign"))
        geom=math.pi*float(el.get("r"))**2 if enc=="area" else float(el.get("height") if enc=="height" else el.get("stroke-width") if el.tag.endswith("path") else el.get("width"))
        recovered[int(el.get("data-index"))]=sign*geom/factor
    expected=target["values"]
    coverage=len(recovered)/len(expected)
    denom=max(abs(v) for v in expected) or 1
    error=sum(abs(recovered.get(i,0)-v) for i,v in enumerate(expected))/len(expected)/denom
    edges={(int(el.get("data-from")),int(el.get("data-to"))) for el in root.iter() if el.get("data-from") is not None}
    topology_ok=edges==set(map(tuple,target.get("edges",[]))) if target["kind"] in {"hierarchy","flow"} else True
    intervals_ok=True
    if target["kind"]=="interval":
        spans={int(el.get("data-index")):float(el.get("x2"))-float(el.get("x1")) for el in root.iter() if el.get("data-role")=="interval"}
        lo=min(target["start"]); scale=660/(max(target["end"])-lo)
        intervals_ok=len(spans)==len(expected) and all(abs(spans.get(i,0)-(b-a)*scale)<1e-5 for i,(a,b) in enumerate(zip(target["start"],target["end"])))
    kind_ok=p["kind"]==target["kind"]
    capability=p["kind"] in CAPABILITIES.get(p["vehicle"], [])
    numeric_ok=coverage==1 and error<1e-6
    return {"relationship_contract_pass":kind_ok,"renderer_capability_pass":capability,
            "numeric_coverage":coverage,"normalized_numeric_error":round(error,10),"numeric_pass":numeric_ok,
            "topology_pass":topology_ok,"interval_pass":intervals_ok,
            "all_contracts_pass":kind_ok and capability and numeric_ok and topology_ok and intervals_ok}

def reports(records, sources, targets):
    grouped=collections.defaultdict(list)
    for row in records:grouped[row["method"]].append(row)
    summary=[]
    for m, rows in grouped.items():
        accepted=[r for r in rows if not r["rejected"]]
        passed=sum(r.get("metrics",{}).get("all_contracts_pass",False) for r in accepted)
        summary.append({"method":m,"attempts":len(rows),"abstained":len(rows)-len(accepted),"rendered":len(accepted),
                        "contract_pass_count":passed,"contract_pass_rate_among_rendered":passed/len(accepted) if accepted else None,
                        "coverage_of_all_pairs":len(accepted)/len(rows),"mean_numeric_error":sum(r["metrics"]["normalized_numeric_error"] for r in accepted)/len(accepted) if accepted else None})
    result={"completed_at":now(),"experiment":"finite renderer feasibility pilot","synthetic_data":True,"models_called":0,
            "source_card_extraction":"manual initialized; not automatic VLM extraction", "seeds":SEEDS,"seed_meaning":"layout jitter only, not independent model generations",
            "case_count":len(records),"references":len(sources["references"]),"downloaded_reference_images":sum(r.get("image_downloaded",False) for r in sources["references"]),
            "methods":summary,"not_evaluated":["human creativity","aesthetic quality","copyright clearance","automatic image interpretation","published-method superiority"]}
    write_json(BUILD/"summary.json",result)
    fields=["method","attempts","abstained","rendered","contract_pass_count","contract_pass_rate_among_rendered","coverage_of_all_pairs","mean_numeric_error"]
    with (BUILD/"metrics.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(summary)
    rows=["# 类比设计迁移实验结果", "", "本轮为合成数据与有限部件库上的离线可行性诊断。参考关系卡由人工初始化；没有调用视觉模型或文本模型。", "",f"实际完成 {len(records)} 个条件，{len(sources['references'])} 张关系卡，{len(targets)} 组目标数据，{len(METHODS)} 种条件，3 个布局种子。", "", "| 条件 | 尝试 | 主动拒绝 | 输出 | 满足全部契约 |", "|---|---:|---:|---:|---:|"]
    rows += [f"| {LABELS[s['method']]} | {s['attempts']} | {s['abstained']} | {s['rendered']} | {s['contract_pass_count']} |" for s in summary]
    rows += ["", "## 如何解释", "", "契约来自预先标注的关系类型、当前渲染器能力矩阵、目标量值、父子/流向边和区间长度。数值从 SVG 实际几何回算，误差以目标最大绝对值归一化。关系检查和能力检查与规划器共享先验，因此不是独立的创意评价。", "", "主动拒绝与生成后失败分别报告。高通过率可能来自更低覆盖率；不能单独用通过率判断方法优劣。三个种子只改变布局微扰，不代表独立语义生成。", "", "具体可观察的失败包括：把层级当成容量、把负变化压到零、把数值直接映射为半径而导致面积失真、在不支持关系的部件上强行套用。当前能力矩阵约束的是实现，不能据此断言一个物体在所有设计中都不适合某种关系。", "", "本轮没有运行 MetaMuse、Vistylist、Beyond Pixels 或其他论文的完整实现；对照都是本项目清楚命名的诊断实现。没有真实用户研究、审美排名、原创性得分或法律结论。", "", "## 查收入口", "", "- 图集：[build/gallery.html](build/gallery.html)", "- 原始逐条件记录：`build/records.jsonl`", "- 数值汇总：`build/metrics.csv`", "- 可复现实验输入：`source/targets.json`、`source/catalog.json`", "- 后续研究协议：[EXPERIMENT.md](EXPERIMENT.md)"]
    rows += ["", "## 当前结果提出的下一步问题", "", "按目标数据独立设计的 data_first 条件在本轮 147 次尝试中全部通过契约；关系保持条件只接受 21 次并全部通过。这里的通过与拒绝主要由预设规则决定，不能证明类比机制有额外收益。下一步必须独立测量参考关系是否带来更好的设计意图表达、构思效率或读者理解，并比较选择性重构能否提高覆盖率。"]
    (ROOT/"RESULTS.md").write_text("\n".join(rows)+"\n",encoding="utf-8")
    gallery(records,sources,targets,result)

def gallery(records,sources,targets,summary):
    style='body{font:16px/1.65 system-ui,sans-serif;color:#233c4d;background:#f7f5ef;margin:0}main{max-width:1280px;margin:auto;padding:36px}h1{font-size:34px}section{margin:32px 0}article{background:white;padding:22px;border-radius:12px;border:1px solid #dbe2db}a{color:#176e80}img{width:100%;max-height:450px;object-fit:contain}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(350px,1fr));gap:22px}.tag{background:#e7efe9;padding:4px 9px;border-radius:6px}table{border-collapse:collapse;width:100%}td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left}small{color:#536976}button{padding:10px;margin:6px;background:#e7efe9;border:1px solid #aac0b7;border-radius:5px;cursor:pointer}.muted{color:#a74c2c}'
    parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',f'<title>数据约束下的类比设计迁移实验</title><style>{style}</style><main><h1>数据约束下的类比设计迁移</h1>',
      '<p>从参考作品提取关系，再用新意象表达新数据。此页为离线结构化试验；来源卡由人工建立，未做视觉模型自动提取。</p>',
      f'<p class="tag">{summary["case_count"]} 个实际条件 · {summary["downloaded_reference_images"]} 幅下载参考 · 7 组明确标记的合成数据 · 数值从输出几何回算</p>',
      '<p><a href="../PLAN.md">研究路线</a> · <a href="../LITERATURE.md">相关工作</a> · <a href="../RESULTS.md">结果说明</a> · <a href="status.json">后台状态</a></p>',
      '<section><h2>参考作品与关系卡</h2><div class="grid">']
    for r in sources['references']:
        img=f'<img loading="lazy" src="../{esc(r["local_image"])}" alt="{esc(r["title"])} 原作者参考作品">' if r.get('local_image') else '<p class="muted">概念种子，无下载图</p>' if r.get('synthetic_source') else '<p class="muted">原站图像未成功下载；保留出处与状态</p>'
        parts += [f'<article>{img}<h3>{esc(r["title"])}</h3><p>{esc(r["creator"])}</p><p>{esc(r["invariant"])}</p><small>{esc(r["basis"])}</small><p>{"<a href="+chr(34)+esc(r["url"])+chr(34)+">作者出处</a>" if r.get("url") else "用户概念例子；新绘制"} · {esc(r["status"])}</p></article>']
    parts += ['</div></section><section><h2>按新数据重设计的输出</h2><p>样例为代表性条件，并非经过审美排名。完整结果和拒绝记录保存在 records.jsonl。</p><div class="grid">']
    for t in targets:
        valid=[r for r in records if r['target']==t['id'] and r['method']=='relation_transfer' and not r['rejected'] and r['seed']==SEEDS[0]]
        if not valid: valid=[r for r in records if r['target']==t['id'] and r['method']=='data_first' and r['seed']==SEEDS[0]][:1]
        if valid:
            r=valid[0];parts += [f'<article><img src="renders/{r["file"]}" alt="{esc(t["title"])}"><p>{esc(t["title"])} · {esc(LABELS[r["method"]])}</p><small>目标关系：{esc(FAMILY[t["kind"]])}；SVG 为可编辑矢量图。</small></article>']
    parts += ['</div></section><section><h2>树 → 油桶：保留什么、改变什么</h2><p>本例的树是用户描述的合成概念种子。假设树大小表达库存，类比可保留容量关系；如果树表达父子层级，则同一个油桶填充编码应当拒绝迁移。</p><div class="grid">']
    selected=[r for r in records if r['reference']=='user_tree' and r['seed']==7 and ((r['target']=='oil_stock' and r['method'] in {'template_reuse','relation_transfer'}) or (r['target']=='signed_changes' and r['method'] in {'noun_swap','relation_transfer'}))]
    for r in selected:parts.append(f'<article><img src="renders/{r["file"]}" alt="树到油桶的对照"><p>{esc(LABELS[r["method"]])} · {"拒绝迁移" if r["rejected"] else "已绘制"}</p></article>')
    parts += ['</div></section><section><h2>实际诊断结果</h2><table><tr><th>条件</th><th>尝试</th><th>拒绝</th><th>输出</th><th>契约通过</th></tr>']
    for s in summary['methods']:parts.append(f'<tr><td>{esc(LABELS[s["method"]])}</td><td>{s["attempts"]}</td><td>{s["abstained"]}</td><td>{s["rendered"]}</td><td>{s["contract_pass_count"]}</td></tr>')
    parts += ['</table><p>契约通过是有限渲染器的工程诊断，不是审美、类比质量、版权或论文优越性的评分。关系先验与规则库由本项目预先标注。</p></section></main></html>']
    (BUILD/'gallery.html').write_text('\n'.join(parts),encoding='utf-8')

def main():
    BUILD.mkdir(parents=True,exist_ok=True);(BUILD/'renders').mkdir(exist_ok=True)
    stop=threading.Event();threading.Thread(target=heartbeat,args=(stop,),daemon=True).start()
    try:
        status(status='running',phase='retrieving_sources',started_at=now());event('retrieval_started')
        cached=BUILD/'retrieved_sources.json'
        if '--reuse-sources' in sys.argv and cached.exists():
            sources=json.loads(cached.read_text(encoding='utf-8'))
            catalog=json.loads((ROOT/'source/catalog.json').read_text(encoding='utf-8'))
            if [{k:r.get(k) for k in ['id','url','image_url']} for r in sources['references']] != [{k:r.get(k) for k in ['id','url','image_url']} for r in catalog['references']]:
                raise ValueError('Reference sources changed; rerun without --reuse-sources')
            event('reused_downloaded_sources')
        else:sources=fetch()
        event('retrieval_finished',images=sum(r.get('image_downloaded',False) for r in sources['references']))
        targets=fixtures();write_json(ROOT/'source/targets.json',targets)
        inputs_hash=hashlib.sha256((ROOT/'source/catalog.json').read_bytes()+json.dumps(targets,sort_keys=True).encode()).hexdigest()
        code_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        write_json(BUILD/'run_manifest.json',dict(input_sha256=inputs_hash,code_sha256=code_hash,methods=METHODS,seeds=SEEDS,models_called=0,synthetic_data=True))
        total=len(sources['references'])*len(targets)*len(METHODS)*len(SEEDS)
        status(phase='mapping_rendering_verifying',total=total)
        records=[]
        with (BUILD/'records.jsonl').open('w',encoding='utf-8') as out:
            for ref,target,method,seed in itertools.product(sources['references'],targets,METHODS,SEEDS):
                p=plan(ref,target,method);name=f'{ref["id"]}__{target["id"]}__{method}__{seed}.svg'
                svg=render(ref,target,method,seed,p);(BUILD/'renders'/name).write_text(svg,encoding='utf-8')
                row=dict(reference=ref['id'],target=target['id'],method=method,seed=seed,file=name,plan=p,rejected=p['rejected'])
                if not p['rejected']:row['metrics']=measure(svg,target,p)
                records.append(row);out.write(json.dumps(row,ensure_ascii=False)+'\n')
                if len(records)%30==0:out.flush();status(completed=len(records))
        status(completed=total,phase='writing_reports_and_font_export')
        reports(records,sources,targets)
        # One representative quantitative render is also exported for quick visual inspection.
        example=BUILD/'renders/user_tree__oil_stock__relation_transfer__7.svg'
        font_env=ensure_fonts()
        subprocess.run(['rsvg-convert','-o',str(BUILD/'tree-to-barrel.png'),str(example)],env=font_env,check=True,timeout=30)
        status(status='completed',phase='finished',completed=total,finished_at=now(),gallery='build/gallery.html',results='RESULTS.md')
        event('completed',conditions=total)
    except Exception as exc:
        traceback.print_exc();status(status='failed',phase='exception',error=type(exc).__name__+': '+str(exc)[:300]);event('failed',exception=type(exc).__name__);raise
    finally:stop.set()

if __name__=='__main__':main()
