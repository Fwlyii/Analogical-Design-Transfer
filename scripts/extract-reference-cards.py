import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.image_api import ImageAPIError, credential  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

PROMPT = """你在为“隐喻信息图类比设计”研究建立参考库。请仔细查看这张获奖信息设计作品，判断它能否作为“主题主体与数据融合”的设计参考，并提炼可迁移的设计思路。

作品元数据（只作背景，以画面实际可见内容为准）：
标题：{title}
简介：{summary}

判断规则：
- 只关注作品中最能体现“具象主体与真实数据结合”的那一部分；如果整幅是多模块长图，选最好的一个模块描述。
- 结合层次：none=没有具象主体或与数据无关；juxtaposition=图标或插画放在图表旁边或作装饰；overlay=插画或照片作背景、底图，数据图形叠在上面；fusion=数据沿主体轮廓、结构或内部排列，主体形状组织数据；replacement=主体本身或其部件直接充当数据标记，大小、长度、数量等编码数值。
- contour_layout：数据是否沿主体外轮廓、剪影边缘或主体内部结构排布。
- 隐喻：主体除了表明主题外，是否还表达了态度或含义，例如拳头表示抗争、沙漏表示紧迫。没有就如实写“无，仅表明主题”。
- transferable_rule 必须写成去掉原作具体物件后的抽象规则，例如“用与主题相关的人物剪影作主画面，让各类数据沿剪影轮廓向外放射排列”。
- verdict：keep=主体与数据至少达到 overlay 且设计出色、规则可迁移；maybe=有可取之处但不够典型；reject=不符合。
- 只依据可见内容，看不清就降低置信度，不要编造。"""


class Card(BaseModel):
    verdict: Literal["keep", "maybe", "reject"]
    reject_reason: str = Field(description="reject 或 maybe 时说明原因；keep 时写空字符串")
    focus_region: str = Field(description="描述的是画面哪一部分")
    subject: str
    integration_type: Literal["none", "juxtaposition", "overlay", "fusion", "replacement"]
    contour_layout: bool
    data_binding: str = Field(description="哪个视觉属性编码了什么数据")
    metaphor: str
    transferable_rule: str
    replaceable_slots: list[str]
    composition_and_style: str = Field(description="构图、配色、风格，不超过60字")
    aesthetic: Literal[1, 2, 3, 4, 5]
    readability: Literal[1, 2, 3, 4, 5]
    metaphor_strength: Literal[1, 2, 3, 4, 5]
    confidence: Literal["high", "medium", "low"]


def main():
    parser = argparse.ArgumentParser(description="Extract design-rule cards from shortlisted references.")
    parser.add_argument("--folder", type=Path, default=ROOT / "library/reference-screening")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    client = VisionJSONClient(config["vlm"], credential(config["vlm"], ROOT), args.folder / "card-calls")
    catalogue = {item["id"]: item for item in json.loads((args.folder / "catalog.json").read_text())["items"]}
    ids = json.loads((args.folder / "coarse-pass-ids.json").read_text())

    def run(item_id):
        item = catalogue[item_id]
        prompt = PROMPT.format(title=item["title"], summary=item["summary"])
        try:
            return item_id, client.complete(item_id, prompt, Card, [args.folder / "review-size" / f"{item_id}.jpg"]), None
        except ImageAPIError as error:
            return item_id, None, str(error)

    cards, failures = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for item_id, card, error in pool.map(run, ids):
            if error:
                failures.append({"id": item_id, "error": error})
            else:
                cards.append({"id": item_id, **card})
    (args.folder / "cards.json").write_text(json.dumps({"failures": failures, "cards": cards}, ensure_ascii=False, indent=2))
    verdicts = {name: sum(card["verdict"] == name for card in cards) for name in ("keep", "maybe", "reject")}
    print(f"Cards {len(cards)}; failures {len(failures)}; {verdicts}")


if __name__ == "__main__":
    main()
