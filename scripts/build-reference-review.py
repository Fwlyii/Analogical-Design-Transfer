import argparse
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
INTEGRATION = {"none": "无结合", "juxtaposition": "并列", "overlay": "叠加", "fusion": "融合", "replacement": "替换"}
VERDICT = {"keep": "建议保留", "maybe": "待定"}
ORDER = {"replacement": 0, "fusion": 1, "overlay": 2, "juxtaposition": 3, "none": 4}


def overview_sheets(images, assets, per_sheet=30, columns=6, cell=300):
    font = ImageFont.truetype(FONT, 24)
    names = []
    for sheet_number, start in enumerate(range(0, len(images), per_sheet), 1):
        batch = images[start:start + per_sheet]
        rows = (len(batch) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * cell, rows * cell), "white")
        draw = ImageDraw.Draw(sheet)
        for position, (number, image) in enumerate(batch):
            tile = image.copy()
            tile.thumbnail((cell - 10, cell - 10))
            left, top = (position % columns) * cell, (position // columns) * cell
            sheet.paste(tile, (left + (cell - tile.width) // 2, top + (cell - tile.height) // 2))
            draw.rectangle([left, top, left + 62, top + 32], fill="black")
            draw.text((left + 6, top + 3), f"{number:03d}", font=font, fill="white")
        name = f"overview-{sheet_number}.jpg"
        sheet.save(assets / name, quality=85)
        names.append((name, batch[0][0], batch[-1][0]))
    return names


def main():
    parser = argparse.ArgumentParser(description="Build the human review Markdown for reference cards.")
    parser.add_argument("--folder", type=Path, default=ROOT / "library/reference-screening")
    parser.add_argument("--doc", type=Path, default=ROOT / "docs/22-reference-library-review.md")
    args = parser.parse_args()
    catalogue = {item["id"]: item for item in json.loads((args.folder / "catalog.json").read_text())["items"]}
    cards = json.loads((args.folder / "cards.json").read_text())["cards"]
    candidates = [card for card in cards if card["verdict"] in ("keep", "maybe")]
    candidates.sort(key=lambda card: (card["verdict"] != "keep", ORDER[card["integration_type"]],
                                      -(card["aesthetic"] + card["metaphor_strength"])))
    assets = args.doc.parent / "assets/reference-review"
    if assets.exists():
        shutil.rmtree(assets)
    assets.mkdir(parents=True)
    header = [
        "# 参考库候选：人工复查",
        "",
        "来源：Information is Beautiful Awards 2013—2024 年入围及以上作品，共 1017 件。流程为缩略图粗筛 136 件，再看大图逐张提炼设计思路；本页列出模型建议保留或待定的作品。",
        "",
        "## 如何复查",
        "",
        "在 VSCode 中按 `Ctrl+Shift+V` 预览；图片可点击“原作页面”查看完整作品。每条只需在“你的决定”处填写：",
        "",
        "- **保留**：设计好看、主体和数据结合紧密，思路值得借鉴；",
        "- **删除**：不好看、只是普通图表加图标，或思路不能迁移；",
        "- **待定**：拿不准，可以写一句原因。",
        "",
        "如认为模型提炼的“可迁移思路”不准确，直接在备注中改写，这会成为参考库的标注。",
        "",
        "结合层次从弱到强：并列（图标放旁边）→ 叠加（插画作背景）→ 融合（数据沿主体轮廓或内部排列）→ 替换（主体本身就是数据标记）。",
        "",
        "| 统计 | 数量 |",
        "| --- | --- |",
        f"| 模型建议保留 | {sum(card['verdict'] == 'keep' for card in cards)} |",
        f"| 模型待定 | {sum(card['verdict'] == 'maybe' for card in cards)} |",
        f"| 模型删除（未列出） | {sum(card['verdict'] == 'reject' for card in cards)} |",
        f"| 沿轮廓排列数据 | {sum(card['contour_layout'] for card in candidates)} |",
        "",
    ]
    lines, thumbnails = [], []
    for number, card in enumerate(candidates, 1):
        item = catalogue[card["id"]]
        image = Image.open(args.folder / "review-size" / f"{card['id']}.jpg")
        image.thumbnail((1000, 1000))
        thumbnails.append((number, image))
        name = f"{number:03d}-{card['id']}.jpg"
        image.save(assets / name, quality=85)
        badges = "、".join(badge for badge in item["badges"] if badge not in ("long-list", "short-list")) or "入围"
        lines += [
            f"## {number:03d}. {item['title']}",
            "",
            f"![{item['title']}](assets/reference-review/{name})",
            "",
            f"{item['year']} 年 · 奖项标记：{badges} · [原作页面]({item['page_url']}) · 编号 `{card['id']}`",
            "",
            f"- **模型建议**：{VERDICT[card['verdict']]}；结合层次：{INTEGRATION[card['integration_type']]}；沿轮廓：{'是' if card['contour_layout'] else '否'}；置信度：{card['confidence']}",
            f"- **主体**：{card['subject']}（看的是：{card['focus_region']}）",
            f"- **数据怎么编码**：{card['data_binding']}",
            f"- **隐喻**：{card['metaphor']}",
            f"- **可迁移思路**：{card['transferable_rule']}",
            f"- **可替换部分**：{'、'.join(card['replaceable_slots'])}",
            f"- **构图与风格**：{card['composition_and_style']}",
            f"- **模型评分**：美观 {card['aesthetic']} / 可读 {card['readability']} / 隐喻 {card['metaphor_strength']}",
        ]
        if card["reject_reason"]:
            lines.append(f"- **待定原因**：{card['reject_reason']}")
        lines += ["- **你的决定**（保留 / 删除 / 待定）：____", "- **备注或改写思路**：____", ""]
    overview = ["## 快速总览", "", "先扫一遍总览，明显不想要的编号可以直接写在这里，后面对应条目不用再细看。", "",
                "直接删除的编号：____", "", "特别喜欢的编号：____", ""]
    for name, first, last in overview_sheets(thumbnails, assets):
        overview += [f"**{first:03d}—{last:03d}**", "", f"![候选总览 {first}—{last}](assets/reference-review/{name})", ""]
    overview += ["## 逐条复查", ""]
    footer = ["## 复现与数据位置", "",
              "1. `scripts/harvest-iib-catalog.py`：抓取各年入围及以上作品目录，得到 `catalog.json`。",
              "2. `scripts/download-iib-images.py`：下载缩略图；`--size large --ids ...` 下载通过粗筛的大图。",
              "3. `scripts/build-contact-sheets.py` 与 `scripts/screen-references.py --execute`：每 20 张拼图，VLM 判断结合层次与设计质量；保留层次≥叠加且质量≥3 的作品。",
              "4. `scripts/extract-reference-cards.py --execute`：VLM 逐张查看大图，生成设计思路卡 `cards.json`。",
              "5. `scripts/build-reference-review.py`：生成本复查文档。",
              "",
              "中间数据均在 `library/reference-screening/`。模型调用记录可复用，重复运行不会重新请求接口。参考作品版权归原作者，仅用于本地研究分析，不应公开再分发。", ""]
    args.doc.write_text("\n".join(header + overview + lines + footer), encoding="utf-8")
    print(f"Wrote {len(candidates)} candidates to {args.doc}")


if __name__ == "__main__":
    main()
