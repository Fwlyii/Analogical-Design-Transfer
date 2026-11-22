from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.charts import font
from chartmeta.image_api import ImageAPIError, credential, save_record
from chartmeta.mini import VisualReview, compare_values
from chartmeta.relations import FailureDiagnosis, MeaningComparison, audit_masks, render
from chartmeta.vision_api import VisionJSONClient


def main():
    if "--execute" not in sys.argv:
        raise SystemExit("--execute required for real VLM calls; no new image generation")
    run = ROOT / "runs/chart-relations-v2"
    result = json.loads((run / "results.json").read_text())
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    client = VisionJSONClient(config["vlm"], credential(config["image"], ROOT), run / "calls")
    original = next(item for item in result["items"] if item["template"] == "attached_receipt" and item["condition"] == "relation")
    diagnosis = client.complete("diagnose-receipt-carrier",
        "根据计划与已经完成的盲读回答诊断失败发生在哪里。不要改写盲读结果，不把高分当成预期隐喻恢复。"
        "可用修订仅receipt_print_cues：把均匀横线改成无文字的票据行列、页头和装饰性条码图案；不能修改数据长度、单位、主体、连接和标题。"
        "若盲读已正确识别预期载体，或问题不在载体识别，supported_repair须为none。\n"
        + json.dumps({"plan": original["plan"], "blind_read": original["review"]}, ensure_ascii=False), FailureDiagnosis)
    folder = run / "repairs/receipt-r2"
    folder.mkdir(parents=True, exist_ok=True)
    save_record(folder / "diagnosis.json", diagnosis)
    if diagnosis["supported_repair"] != "receipt_print_cues":
        print("No supported carrier repair selected; original result retained")
        return
    save_record(folder / "repair-protocol.json", {"post_hoc_exploratory": True, "repair_limit": 1,
                "change": "Paper interior graphic cues only", "new_image_generation_calls": 0,
                "same_data_masks_required": True, "not_a_new_preregistered_confirmatory_test": True})
    actors = [Image.open(run / "assets/actors" / f"food-{index}.png").convert("RGBA") for index in range(6)]
    with Image.open(run / "assets/receipt-paper/raw.png") as paper:
        paper = paper.copy()
    repaired = []
    for condition, identifier in (("surface", "H"), ("relation", "G")):
        target = folder / condition
        target.mkdir(exist_ok=True)
        image, geometry, masks = render("attached_receipt", condition, result["facts"], actors, paper, receipt_style="ticket")
        path = target / "chart.png"
        image.save(path)
        audit = audit_masks(geometry, masks)
        for index, mask in enumerate(masks):
            mask.save(target / f"data-mask-{index}.png")
            previous = run / "renders/attached_receipt" / condition / f"data-mask-{index}.png"
            with Image.open(previous) as old:
                if old.tobytes() != mask.tobytes():
                    raise ImageAPIError("repair changed quantitative masks")
        save_record(target / "geometry.json", geometry)
        save_record(target / "geometry-audit.json", audit)
        if not audit["all_within_two_pixels"] or not audit["no_actor_occlusion"]:
            raise ImageAPIError("repair numeric audit failed")
        prompt = ("只看这张具有正常指标标题和数据来源的图，不知道设计意图和实验分组。逐项读取类别、数值和单位。"
                  "解释可见物件之间的实际关系、想表达的信息与可能的隐喻；没有关系时明确说没有。不要仅因主题相关就认定隐喻成立。"
                  "评分1到5并给图中证据。隐喻评分锚点：1装饰或无明确联系；2有联想但需猜测；3关系可见且能联系指标；4关系和含义都较清楚；5非常直接且无明显误读。"
                  "审美、可读性、融合度独立评分，允许并列。读取印刷标签不能证明图形几何正确。中文JSON。")
        review = client.complete("repair-blind-review-" + identifier, prompt, VisualReview, [path])
        repaired.append({"template": "attached_receipt", "condition": condition, "image": str(path.resolve()),
                         "blind_id": identifier, "review": review, "geometry_audit": audit,
                         "label_reading": compare_values(review["items"], result["facts"]), "plan": original["plan"]})
        print("Carrier repair reviewed: " + identifier, flush=True)
    compared = [item for item in result["items"] if item["template"] == "attached_receipt" and item["condition"] != "plain"] + repaired
    random.Random(20261120).shuffle(compared)
    canvas = Image.new("RGB", (1660, 1760), "#f4f2eb")
    draw = ImageDraw.Draw(canvas)
    for index, item in enumerate(compared):
        left, top = (index % 2) * 830, (index // 2) * 880
        draw.text((left + 30, top + 15), item["blind_id"], font=font(34), fill="#24332d")
        with Image.open(item["image"]) as source:
            canvas.paste(source.resize((800, 800), Image.Resampling.LANCZOS), (left + 15, top + 65))
    comparison_path = folder / "blind-comparison.png"
    canvas.save(comparison_path)
    identifiers = [item["blind_id"] for item in compared]
    comparison = client.complete("carrier-repair-comparison",
        "只看四张图，ID为" + json.dumps(identifiers) + "，不知道分组、原图或设计意图。先分别描述各图可见载体及你理解的含义。"
        "再分别比较审美、食物与数据的对应清楚程度、视觉隐喻的含义清楚程度。后两者必须区分：普通柱形读数清楚不自动意味着隐喻强。"
        "看不出隐喻可以全并列；不要为了排名编造含义。每个维度的order包括四个ID各一次，ties专门记录该维度并列组。"
        "只依据可见证据，不猜测研究者预期，不假定连接一定更好。中文JSON。", MeaningComparison, [comparison_path])
    for name in ("aesthetics", "data_correspondence", "metaphor"):
        if len(comparison[name]["order"]) != 4 or set(comparison[name]["order"]) != set(identifiers):
            raise ImageAPIError("invalid comparison IDs")
    save_record(folder / "results.json", {"diagnosis": diagnosis, "items": repaired, "comparison": comparison,
                "presentation_order": identifiers, "new_image_requests": 0, "post_hoc_exploratory": True})
    print("Saved one bounded carrier repair: " + str(folder), flush=True)


if __name__ == "__main__":
    main()
