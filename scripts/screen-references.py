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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from chartmeta.image_api import ImageAPIError, credential  # noqa: E402
from chartmeta.vision_api import VisionJSONClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

PROMPT = """你在为“隐喻信息图类比设计”研究筛选参考作品。图中有若干编号缩略图，编号在每格左上角黑色方块内。
我们只要同时满足下列条件的作品：
1. 有一个和主题直接相关的具象主体，例如人物、身体、动物、植物、物件或场景插画，不能只是抽象图形、地图、网络图或网页界面；
2. 主体与真实数据结合，按紧密程度分为：
   0 = 没有具象主体，或主体与数据无关；
   1 = 并列：图标或插画只是放在图表旁边或装饰；
   2 = 叠加：插画或照片作背景或底图，数据图形叠在上面，主体说明主题；
   3 = 融合或替换：数据沿主体轮廓、结构排列，填充主体内部，或主体某个部件本身就是数据标记；
3. 画面像海报或静态信息图，有明显设计感。
请逐个编号判断。缩略图很小，只根据可见内容判断，不要猜测作品内容。主体和数据关系看不清时，宁可给低分。"""


class Entry(BaseModel):
    position: int
    subject: str = Field(description="具象主体，没有则写 无")
    integration_level: Literal[0, 1, 2, 3]
    static_poster_like: bool
    design_quality: Literal[1, 2, 3, 4, 5]
    reason: str = Field(description="不超过40字")


class Sheet(BaseModel):
    entries: list[Entry]


def main():
    parser = argparse.ArgumentParser(description="VLM coarse screening of reference contact sheets.")
    parser.add_argument("--folder", type=Path, default=ROOT / "library/reference-screening")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        parser.error("--execute is required for real API calls")
    config = tomllib.loads((ROOT / "config.image-inferera.toml").read_text())
    key = credential(config["vlm"], ROOT)
    client = VisionJSONClient(config["vlm"], key, args.folder / "screen-calls")
    sheets = json.loads((args.folder / "contact-sheets/index.json").read_text())

    def run(sheet):
        try:
            result = client.complete(sheet["sheet"].removesuffix(".jpg"), PROMPT, Sheet, [args.folder / "contact-sheets" / sheet["sheet"]])
        except ImageAPIError as error:
            return sheet, None, str(error)
        return sheet, result, None

    screened, failures = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for sheet, result, error in pool.map(run, sheets):
            if error:
                failures.append({"sheet": sheet["sheet"], "error": error})
                continue
            for entry in result["entries"]:
                if 1 <= entry["position"] <= len(sheet["items"]):
                    screened.append({"id": sheet["items"][entry["position"] - 1], "sheet": sheet["sheet"], **entry})
    (args.folder / "screening.json").write_text(json.dumps({"failures": failures, "items": screened}, ensure_ascii=False, indent=2))
    strong = [item for item in screened if item["integration_level"] >= 2 and item["design_quality"] >= 3]
    print(f"Screened {len(screened)} items; failures {len(failures)}; level>=2 and quality>=3: {len(strong)}")


if __name__ == "__main__":
    main()
