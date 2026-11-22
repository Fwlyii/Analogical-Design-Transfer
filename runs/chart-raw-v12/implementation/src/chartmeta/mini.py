from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

import httpx
from PIL import Image
from pydantic import BaseModel, Field

from .compose import fusion, replacement
from .data import compute_facts, load_brief
from .image_api import ImageAPIError, credential, digest, generate_one, save_record
from .imagegen import image_prompt
from .pipeline import candidate_problems, display_version
from .schemas import ScreenOutput, TransferOutput, ValueItem
from .vision_api import VisionJSONClient


class PatternCard(BaseModel):
    observed_design: str
    source_chart: Literal["bar", "line", "pie", "other"]
    visual_channel: Literal["length", "area", "count", "color", "position", "other"]
    data_relations: list[Literal["comparison", "trend", "composition"]]
    abstract_logic: str
    transferable_rules: list[str]
    replaceable_slots: dict[str, str]
    source_surface_elements: list[str]
    rendering_routes: list[Literal["overlay", "replacement", "fusion"]]
    risks: list[str]


class Rating(BaseModel):
    score: int = Field(ge=1, le=5)
    reason: str


class VisualReview(BaseModel):
    items: list[ValueItem]
    unit: str
    order_largest_to_smallest: list[str]
    observed_message: str
    metaphor_explanation: str
    aesthetics: Rating
    readability: Rating
    integration: Rating
    metaphor_strength: Rating
    warnings: list[str]


def retrieve(cards: list[dict], route: str) -> list[dict]:
    ranked = []
    for card in cards:
        reasons, score = [], 0
        if card["source_chart"] == "pie" or card["data_relations"] == ["composition"]:
            ranked.append({"card_id": card["card_id"], "eligible": False, "score": 0,
                           "reasons": ["各类食品每千克的排放强度不是同一个总量的组成部分"]})
            continue
        for condition, points, reason in (("comparison" in card["data_relations"], 4, "支持类别间比较"),
                                          (card["visual_channel"] == "length", 3, "长度可以绑定数值"),
                                          (route in card["rendering_routes"], 4, "支持目标合成路线"),
                                          (card["source_chart"] == "bar", 2, "与类别柱状几何兼容")):
            if condition:
                score += points
                reasons.append(reason)
        ranked.append({"card_id": card["card_id"], "eligible": score >= 7, "score": score, "reasons": reasons})
    return sorted(ranked, key=lambda item: (-int(item["eligible"]), -item["score"], item["card_id"]))


def compare_values(items: list[dict], facts: dict) -> dict:
    normalize = lambda text: re.sub(r"[\s年]", "", str(text)).lower()
    read = {normalize(item["label"]): item["value"] for item in items}
    missing, errors = [], {}
    for label, value in zip(facts["labels"], facts["values"]):
        observed = read.get(normalize(label))
        if observed is None:
            missing.append(label)
        else:
            errors[label] = abs(observed - value) / abs(value) if value else abs(observed)
    return {"missing": missing, "relative_errors": errors,
            "labels_within_5_percent": sum(error <= 0.05 for error in errors.values()),
            "expected_labels": len(facts["labels"]), "all_labels_within_5_percent": not missing and all(error <= 0.05 for error in errors.values()),
            "limitation": "读取了印刷标签；不是对图形几何的独立测量"}


def extract_library(client: VisionJSONClient, root: Path) -> list[dict]:
    cards = []
    for name in ("cigarettes", "steelworker", "cosmetics"):
        path = root / "references" / f"{name}.png"
        result = client.complete("extract-" + name,
            "你是信息图设计研究员。仅根据这张参考图提取可迁移设计规则。先观察图中物件与数值的实际绑定，不猜测出处。"
            "区分表面题材、可替换槽位和必须保留的数据关系。不要只说配色或风格，也不要把图中所有内容都认作隐喻。"
            "source_chart 填底层统计图类型，data_relations 填它确实支持的数据关系。rendering_routes 指可以从设计逻辑导出的路线："
            "overlay 为背景与统计图叠加；replacement 为具体物件编码长度或数量；fusion 为数据轮廓与语义图形/材质融合。"
            "描述 source_surface_elements 时列出不应原样照搬的角色、物品和特殊构图。中文输出。", PatternCard, [path])
        card = {"card_id": "ref-" + name, **result, "reference_image": str(path.resolve()),
                "reference_sha256": digest(path.read_bytes()), "source": "Bateman et al. CHI 2010, Figure 2; artwork attributed to Nigel Holmes",
                "status": "VLM extraction; source crop manually verified; card not human validated"}
        destination = root / "library" / f"ref-{name}.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        save_record(destination, card)
        cards.append(card)
    return cards


def transfer(client: VisionJSONClient, root: Path, cards: list[dict], route: str, revision: int = 2,
             candidate_source: Path | None = None) -> dict:
    brief = load_brief("b-food")
    facts = compute_facts(brief)
    ranking = retrieve(cards, route)
    eligible = [item for item in ranking if item["eligible"]]
    if not eligible:
        raise ImageAPIError("no compatible pattern found; no forced retrieval")
    chosen = next(card for card in cards if card["card_id"] == eligible[0]["card_id"])
    spec_id = f"b-food-{route}-r{revision}"
    folder = root / "units" / spec_id
    folder.mkdir(parents=True, exist_ok=True)
    save_record(folder / "retrieval.json", {"ranking": ranking, "selected": chosen["card_id"], "method": "explicit data-relation and rendering compatibility rules"})
    rule = ("fillers 恰好为 object；encoding 选 repeat 或 crop。repeat 只能选择可自然堆叠且小尺寸可识别的同一种物件；"
            "crop 只能用高度至少宽度四倍、截短后仍能自然识别且不依赖顶端特征的物件。物件只是概念符号，不要暗示它有真实排放换算系数。") if route == "replacement" else (
            "fillers 恰好为 material 和 background_color。background_color 为 #RRGGBB。encoding=none。"
            "程序把同一张均匀材质限制在每根真实柱状图内部，材质必须在小面积内可辨，不可依赖完整单体或背景环境。")
    previous_path = root / "units" / f"b-food-{route}" / "candidates.json"
    previous_feedback = json.loads(previous_path.read_text()) if previous_path.exists() else None
    prompt = ("给这个新需求构思三个实质不同的候选方案，抽象迁移参考卡的设计逻辑，禁止复刻参考画面或源题材。"
              "候选仅通过文字交给生图模型，图中不生成文字、数字或图表，实际统计几何和标签由程序绘制。"
              "强调隐喻的关系：数据大意味着什么，为什么借用这个物件的长度/数量/材质来表达，而不是仅仅贴题。"
              "禁止直接使用源图的香烟、烟盒、工人、血液、面部、嘴唇、化妆品、钻石等表面元素；"
              "也不要复用旧试验的收据/小票、塑料原料袋、包装薄膜和温室玻璃。"
              "不得宣称全球从未出现过，也不得将数值单位偷换为物件的物理重量。中文解释，具体视觉描述可用英文。"
              "实际渲染固定为1024x1024画布中的六根竖直柱，各柱可用高度约645像素；最高值占约580像素，最低值约18像素。"
              "只能改变素材，不会添加人物、场景、箭头或额外解释，也不会实现砖墙错缝或根据类别改变素材。不要承诺不存在的功能。"
              "若有上一轮反馈，仅借鉴具体问题；上一轮评审候选编号错误，其通过结论无效。物件裁切识别与材质语义薄弱须实质改进，不能只改措辞。\n"
              + json.dumps({"brief": brief, "facts": facts, "reference_card": chosen, "route": route,
                            "renderer_constraints": rule, "previous_round_feedback": previous_feedback}, ensure_ascii=False))
    if candidate_source is None:
        candidates = client.complete(f"transfer-{route}-r{revision}", prompt, TransferOutput)["candidates"]
    else:
        candidates = TransferOutput.model_validate(json.loads(candidate_source.read_text())).model_dump()["candidates"]
    problems = [candidate_problems(route, candidate) for candidate in candidates]
    screened = client.complete(f"screen-{route}-r{revision}",
        "逐个审查以下三个候选。检查能否在给定渲染器中准确执行、是否适合低值仅为最高值约3%的数据、"
        "物件能否让人理解排放负担，而非只看出普通柱状图。没有实际图片，不能评价实际图像美观或声称已经读图通过。"
        "对没有映射关系、需要改变图表几何才能成立、截断后看不出物件、直接复制源题材的方案标记不通过。"
        "candidate_index 必须逐字使用输入提供的0、1、2，三个各出现一次，绝不能改为1、2、3。"
        "实际是六根竖直柱，最高约580像素最低约18像素；只有同素材平铺/裁切，不会自动追加候选中承诺的人物、附加标记或解释。"
        "区分可执行的概念与最终视觉效果：可以标记可执行但有中等语义风险，实际是否被理解需后续图片盲读，不能当作已经验证。\n"
        + json.dumps({"brief": brief, "reference_card": chosen, "route": route, "renderer_constraints": rule,
                      "candidates": [{"candidate_index": index, "candidate": candidate} for index, candidate in enumerate(candidates)],
                      "code_problems": problems}, ensure_ascii=False), ScreenOutput)
    scores = {item["candidate_index"]: item for item in screened["screens"]}
    viable = [index for index in range(3) if not problems[index] and index in scores and scores[index]["constraints_ok"]
              and not scores[index]["cliche"] and scores[index]["misread_risk"] != "high"]
    save_record(folder / "candidates.json", {"candidates": candidates, "screen": screened, "code_problems": problems,
                                            "candidate_source": str(candidate_source) if candidate_source else "new_model_call"})
    if not viable:
        raise ImageAPIError(f"all_candidates_rejected: {route}; not forcing a failed concept")
    index = max(viable, key=lambda item: (scores[item]["score"], -item))
    candidate = candidates[index]
    spec = {"spec_id": spec_id, "protocol_version": revision, "provenance": "VLM reference extraction plus rule retrieval and VLM transfer",
            "reference_card": chosen["card_id"], "route": route, "chart_type": "bar", "forced_selection": False,
            "chosen_index": index, **candidate, "message": "每千克食物的温室气体排放：牛肉约为豆腐的31倍",
            "prompt": image_prompt(route, candidate["fillers"], candidate["style"], candidate["encoding"])}
    save_record(folder / "spec.json", spec)
    return spec


def render_transfer(api: dict, key: str, root: Path, spec: dict) -> Path:
    job = {"job_id": spec["spec_id"] + "-s1", "prompt": spec["prompt"], "route": spec["route"]}
    folder = root / "units" / spec["spec_id"]
    with httpx.Client(timeout=api["timeout_s"], follow_redirects=False) as client, httpx.Client(timeout=60) as downloader:
        record = generate_one(api, job, folder, key, client, downloader)
    if not record["dimensions_match_request"]:
        raise ImageAPIError("unexpected_image_dimensions")
    brief = load_brief("b-food")
    facts = compute_facts(brief)
    with Image.open(folder / "raw.png") as image:
        if spec["route"] == "replacement":
            result, geometry, report = replacement(image, facts, spec["encoding"])
        else:
            result, geometry, report = fusion(image, facts, "bar", spec["fillers"]["background_color"])
    result.save(folder / "chart.png")
    display_version(result, spec["message"]).save(folder / "display.png")
    save_record(folder / "composition.json", {"brief": brief, "facts": facts, "report": report})
    save_record(folder / "geometry.json", geometry)
    return folder / "chart.png"


def evaluate(client: VisionJSONClient, name: str, image: Path, brief_id: str, root: Path) -> dict:
    prompt = ("你作为独立读图者，只看这张没有结论标题的图，不能访问参考图、设计说明或真实数据。"
              "逐个抄读图上的类别/年份与数值，读不清填 null；给出从大到小排序、单位、图像想表达的信息和物件与数据的关系。"
              "分别对审美、可读性、图形图像融合度、隐喻关系清晰度评分1到5并给出图中证据。"
              "主题相关的背景或材质不自动构成隐喻；如果只是装饰或把柱子换皮，metaphor_strength 不应高于2。"
              "不要推断原创性，不要因为有数字标签就声称图形比例已验证。中文回答。")
    response = client.complete("review-" + name, prompt, VisualReview, [image])
    facts = compute_facts(load_brief(brief_id))
    labels = [str(item).replace("年", "").strip() for item in response["order_largest_to_smallest"]]
    expected = [str(item).replace("年", "").strip() for item in facts["rank_desc"]]
    result = {"image": str(image.resolve()), "brief_id": brief_id, "review": response,
              "label_reading": compare_values(response["items"], facts), "rank_matches": labels == expected,
              "judge_model": client.config["model"], "limitations": "一次同供应商模型评审，非独立专家或审美客观真值"}
    folder = root / "evaluations"
    folder.mkdir(parents=True, exist_ok=True)
    save_record(folder / f"{name}.json", result)
    return result
