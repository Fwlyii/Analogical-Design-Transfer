from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chartmeta.charts import font
from chartmeta.data import compute_facts, load_brief
from chartmeta.image_api import ImageAPIError, credential, digest, generate_one, save_record
from chartmeta.mini import VisualReview, compare_values
from chartmeta.relations import AtlasAudit, CONDITIONS, DraftAudit, MechanismCard, PairwiseReview, PlanBatch, TEMPLATES, audit_masks, extract_actors, placeholder_actors, render, validate_reference_bindings
from chartmeta.vision_api import VisionJSONClient


def build_library(client, output):
    cards = []
    for name in ("cigarettes", "steelworker", "cosmetics"):
        image = ROOT / "runs/chart-transfer-mini/references" / (name + ".png")
        card = client.complete("mechanism-" + name,
            "观察参考图，提取实际可见的对象—动作/空间关系—作用对象，以及定量编码。"
            "明确区分布局关联和隐喻：主题物件替代柱形不自动构成强隐喻。没有可见机制时写无或不确定，不编造因果、象征和艺术家意图。"
            "semantic_mechanism 只能描述图像证据支持的含义；metaphor_confidence为1到5。"
            "supports_category_intensity 判断能否迁移到不同食品每千克排放强度的比较；不能把此指标当作整体组成。中文输出。", MechanismCard, [image])
        card.update(card_id="relation-" + name, reference_image=str(image.resolve()), reference_sha256=digest(image.read_bytes()),
                    source="Bateman et al. CHI 2010 Figure 2; Nigel Holmes artwork examples")
        folder = output / "library"
        folder.mkdir(exist_ok=True)
        save_record(folder / (card["card_id"] + ".json"), card)
        cards.append(card)
    return cards


def build_plans(client, cards, facts, output):
    supported = {
        "attached_receipt": "食物图标在上方，数据为从统一零点向下的纸条。关系版使用细绳与夹子把食物和纸条明确连接；纸条长度严格对应每千克排放。可借用账单/代价的类比，但不能将排放说成真实货币价格。",
        "cast_shadow": "食物图标在左侧，右侧是由同一食物轮廓投影得到的影子，影子长度严格对应每千克排放。关系版让影子与食物轮廓直接相接；只换素材版保留28像素间隙。可借用随身后果/足迹的类比，不宣称这些是食物的真实光学影长。"}
    prompt = ("为六类食品排放强度设计两个可实际实现的类比方案，每个受支持模板一个。"
              "从参考卡检索能支持的布局关系或隐喻机制，必须区分借鉴类型。不能从普通长度柱形中声称借到了完整的气候隐喻。"
              "若无合适参考，reference_card_id=null, reference_contribution=none，并明确自主构思来源。"
              "必须保留对象、关系、数据载体和可见线索，不只指定材质。所有必需线索必须由给定实现实际画出，"
              "不可承诺人物、温度变化、气体运动或未支持的功能。required_visible_cues.realized_by只能使用既有实现。"
              "不要复刻香烟、工人、化妆品、原始布局，不宣称世界首次。"
              "两组模板由研究者预先实现；你负责检索、映射、概念解释和素材艺术指导。\n"
              + json.dumps({"facts": facts, "cards": cards, "renderer_templates": supported,
                            "assets": {"food_atlas": "六个单独食物餐盘图标", "paper_asset": "不含文字的热敏纸材质", "mark_geometry": "真实数据长度轮廓", "relation_layout": "纸条连接夹或物件与影子的接触布局"}}, ensure_ascii=False))
    plans = client.complete("relationship-plans", prompt, PlanBatch)["plans"]
    validate_reference_bindings(plans, cards)
    save_record(output / "plans.json", {"plans": plans, "renderer_families_authored_by_researcher": True,
                                         "reference_search_expanded": False, "purpose": "Relation-preservation ablation, not a retrieval-benefit test"})
    return plans


def drafts(client, plans, facts, output):
    actors = placeholder_actors()
    for plan in plans:
        folder = output / "drafts" / plan["template"] / "r2"
        folder.mkdir(parents=True, exist_ok=True)
        image, geometry, masks = render(plan["template"], "relation", facts, actors, draft=True)
        path = folder / "draft.png"
        image.save(path)
        audit = audit_masks(geometry, masks)
        save_record(folder / "geometry-audit.json", audit)
        if not audit["all_within_two_pixels"] or not audit["no_actor_occlusion"]:
            raise ImageAPIError("draft numerical or occlusion check failed")
        review = client.complete("draft-" + plan["template"] + "-r2",
            "这是一张明确标注的程序结构草图，灰色编号餐盘只是占位符，尚不是正式素材。"
            "只检查可见关系、数据零点和端点、最小数值区域、文字遮挡，不评价最终审美，也不能声称隐喻已经被读者理解。"
            "blocking_reasons只列结构问题；尚未生成正式食物图标、纸张质感或最终隐喻理解，须放deferred_asset_checks，不得据此否决结构。"
            "检查图中是否真实实现计划的关系，不要把说明中的承诺视为已经可见。\n" + json.dumps(plan, ensure_ascii=False), DraftAudit, [path])
        save_record(folder / "review.json", review)
        if (not review["pass_structure"] or not review["relationship_visible"] or not review["quantitative_start_and_end_clear"]
                or not review["value_labels_unobscured"] or not review["small_marks_visible"] or review["blocking_reasons"]):
            raise ImageAPIError("draft relation check failed; inspect before generating paid assets")
        print("Draft passed: " + plan["template"], flush=True)


def generate_assets(api, key, client, plans, output):
    shared_context = json.dumps({"relationship_plans": plans, "renderer_composes_relations": True}, ensure_ascii=False)
    prompts = {
        "food-atlas": ("Create a polished editorial illustration asset sheet, a strict invisible 3-column by 2-row grid, exactly six complete circular ceramic plates, one plate centered in each cell, equal scale, generous margins. "
                       "Top row left to right: a recognizable seared beef steak, two small lamb chops with visible bones, a wedge of yellow cheese. "
                       "Bottom row left to right: roasted chicken pieces, a neat mound of cooked white rice, several ivory tofu cubes. "
                       "All are single portions on matching cream plates with a fine charcoal rim, top-down orthographic view, restrained botanical-editorial realism, tactile detail, subtle muted colors. "
                       "Pure white background, no cast shadows, no cell dividers, no labels, no letters, no numbers, no watermark. Keep each plate fully inside its cell. "
                       "Asset role: these plates are the subjects that receipts attach to and that shadows originate from; the program supplies exact links, shadows and numeric marks. Do not draw those extra elements on this sheet. " + shared_context),
        "receipt-paper": ("An evenly lit seamless macro surface of warm ivory thermal receipt paper, delicate paper fibers, soft neutral highlights, quiet nearly blank surface, no crumpled folds, no single objects, no scenery. "
                          "No ink, no letters, no printed numbers, no logos, no charts, no dark bands or border. Restrained premium editorial print aesthetic. "
                          "Asset role: this paper will be clipped to exact data-derived receipt lengths, then attached to food plates with program-rendered clips; it expresses an environmental tab, not actual monetary prices. " + shared_context)}
    paths = {}
    for name, prompt in prompts.items():
        folder = output / "assets" / name
        job = {"job_id": name, "prompt": prompt}
        with httpx.Client(timeout=api["timeout_s"], follow_redirects=False) as transport, httpx.Client(timeout=60) as downloader:
            record = generate_one(api, job, folder, key, transport, downloader)
        if not record["dimensions_match_request"]:
            raise ImageAPIError("asset dimensions do not match")
        paths[name] = folder / "raw.png"
        print("Asset generated or verified: " + name, flush=True)
    audit = client.complete("atlas-compliance", "按从左到右、从上到下描述六个格子的食物。预期为牛排、羊排、奶酪、鸡肉、米饭、豆腐。检查餐盘是否完整、次序是否合理、有无可读文字。承认无法区分的食物，不要照抄预期。", AtlasAudit, [paths["food-atlas"]])
    save_record(output / "assets/atlas-audit.json", audit)
    if not audit["six_cells_complete"] or not audit["category_order_plausible"] or audit["has_readable_text"]:
        raise ImageAPIError("atlas compliance failed; no silent correction or regeneration")
    with Image.open(paths["food-atlas"]) as atlas:
        actors = extract_actors(atlas, output / "assets/actors")
    with Image.open(paths["receipt-paper"]) as paper:
        return actors, paper.copy()


def render_all(plans, facts, actors, paper, output):
    items = []
    for plan in plans:
        for condition in CONDITIONS:
            folder = output / "renders" / plan["template"] / condition
            folder.mkdir(parents=True, exist_ok=True)
            image, geometry, masks = render(plan["template"], condition, facts, actors, paper)
            image.save(folder / "chart.png")
            for index, mask in enumerate(masks):
                mask.save(folder / f"data-mask-{index}.png")
            audit = audit_masks(geometry, masks)
            save_record(folder / "geometry.json", geometry)
            save_record(folder / "geometry-audit.json", audit)
            if not audit["all_within_two_pixels"] or not audit["no_actor_occlusion"]:
                raise ImageAPIError("render geometry failed")
            items.append({"template": plan["template"], "condition": condition, "image": str((folder / "chart.png").resolve()),
                          "plan": plan, "geometry_audit": audit})
    return items


def reviews(client, items, facts, output):
    seed = random.Random(20261119)
    order = list(range(len(items)))
    seed.shuffle(order)
    for rank, index in enumerate(order):
        item = items[index]
        item["blind_id"] = chr(65 + rank)
        prompt = ("只看这张具有正常指标标题和数据来源的图，不知道设计意图和实验分组。逐项读取类别、数值和单位。"
                  "解释可见物件之间的实际关系、想表达的信息与可能的隐喻；没有关系时明确说没有。不要仅因主题相关就认定隐喻成立。"
                  "评分1到5并给图中证据。隐喻评分锚点：1装饰或无明确联系；2有联想但需猜测；3关系可见且能联系指标；4关系和含义都较清楚；5非常直接且无明显误读。"
                  "审美、可读性、融合度独立评分，允许并列。读取印刷标签不能证明图形几何正确。中文JSON。")
        review = client.complete("blind-review-" + item["blind_id"], prompt, VisualReview, [Path(item["image"])])
        item["review"] = review
        item["label_reading"] = compare_values(review["items"], facts)
        print("Blind review completed: " + item["blind_id"], flush=True)
    comparisons = []
    for template in TEMPLATES:
        selected = [item for item in items if item["template"] == template]
        seed.shuffle(selected)
        canvas = Image.new("RGB", (2400, 880), "#f4f2eb")
        draw = ImageDraw.Draw(canvas)
        for index, item in enumerate(selected):
            draw.text((index * 800 + 30, 20), item["blind_id"], font=font(35), fill="#24332d")
            with Image.open(item["image"]) as image:
                canvas.paste(image.resize((780, 780), Image.Resampling.LANCZOS), (index * 800 + 10, 80))
        path = output / (template + "-blind-comparison.png")
        canvas.save(path)
        ids = [item["blind_id"] for item in selected]
        pair = client.complete("paired-" + template,
            "比较图中标识为" + json.dumps(ids) + "的三张图，你不知道分组、意图或参考。分别按审美、可读性、物件与排放指标之间的含义清晰度从好到差排列ID。"
            "相近则在ties中明确并列，不要强造差异。解释实际可见证据；不要推断设计来源，不能将读数相同当作美观相同。中文JSON。", PairwiseReview, [path])
        for field in ("aesthetics_order", "readability_order", "meaning_order"):
            if len(pair[field]) != 3 or set(pair[field]) != set(ids):
                raise ImageAPIError("paired review contains unknown or duplicate IDs")
        comparisons.append({"template": template, "presentation_order": ids, "review": pair})
    save_record(output / "results.json", {"facts": facts, "items": items, "paired_reviews": comparisons,
        "new_image_requests": 2, "generated_asset_sets": 1, "stochastic_replicates": 0,
        "independent_human_reviews": 0, "retrieval_benefit_established": False,
        "scope": "Two authored relational renderer families, one dataset, paired shared-asset exploratory ablation; same model supplier for planning and review"})


def main():
    parser = argparse.ArgumentParser(description="Relation-preserving chart pilot with drafts and shared-asset controls.")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/chart-relations-v2")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    args.out.mkdir(parents=True, exist_ok=True)
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    key = credential(config["image"], ROOT)
    facts = compute_facts(load_brief("b-food"))
    save_record(args.out / "protocol.json", {"conditions": list(CONDITIONS), "templates": list(TEMPLATES), "facts": facts,
                "normal_metric_title_present_in_all_groups": True, "assets_shared_within_concept": True,
                "primary_manipulation": "Preserve vs disconnect visible plate-to-receipt or plate-to-shadow relationship",
                "predeclared_mask_tolerance_pixels": 2, "require_zero_actor_occlusion": True,
                "image_requests_max": 2, "no_automatic_paid_retries": True,
                "source_corpus": "Reuse three reference images from previous experiment", "retrieval_effect_control": False})
    client = VisionJSONClient(config["vlm"], key, args.out / "calls")
    cards = build_library(client, args.out)
    plans = build_plans(client, cards, facts, args.out)
    print("Relational plans validated", flush=True)
    drafts(client, plans, facts, args.out)
    actors, paper = generate_assets(config["image"], key, client, plans, args.out)
    items = render_all(plans, facts, actors, paper, args.out)
    print("Rendered shared-asset controls: " + str(len(items)), flush=True)
    reviews(client, items, facts, args.out)
    print("Saved relational experiment: " + str(args.out), flush=True)


if __name__ == "__main__":
    main()
