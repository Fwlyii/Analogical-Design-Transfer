from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.charts import font  # noqa: E402

RUN = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "runs/chart-formal-v9")
DOC = ROOT / "docs" / (sys.argv[2] if len(sys.argv) > 2 else "35-formal-human-review.md")
ASSETS = ROOT / "docs/assets" / ("formal-review" if RUN.name == "chart-formal-v9" else f"formal-review-{RUN.name.split('-')[-1]}")
NAMES = {"b-maternal": ("M", "孕产妇死亡率（六国，2020）"), "b-food": ("F", "每千克食物的温室气体排放"),
         "b-plastic": ("P", "全球塑料年产量（1950—2019）"), "b-solar": ("S", "全球太阳能发电量（2003—2024）"),
         "b-child": ("C", "全球五岁以下儿童死亡率（1950—2020）"),
         "b-co2pc": ("CP", "六国人均二氧化碳排放（2025）"), "b-lifeexp": ("LE", "六国出生时预期寿命（2023）"),
         "b-internet": ("IN", "六国互联网普及程度"), "b-renew": ("RE", "六国电力中的可再生能源份额"),
         "b-landuse": ("LU", "每千克食物所需土地"), "b-co2world": ("CW", "全球二氧化碳年排放（1950—2020）"),
         "b-lifeworld": ("LW", "全球预期寿命（1950—2020）"), "b-poverty": ("PV", "全球极端贫困占比（1990—2025）"),
         "b-literacy": ("LT", "全球成人识字率（1985—2020）"), "b-meat": ("MT", "全球肉类产量（1961—2023）")}
BRIEF_ONLY = len(sys.argv) > 3 and sys.argv[3] == "--brief"


def main():
    jobs = json.loads((RUN / "jobs.json").read_text())["jobs"]
    ASSETS.mkdir(parents=True, exist_ok=True)
    key, lines = {}, ["# 正式实验：人工盲评", "",
                      f"共 {len(jobs)} 张海报，每组数据约 16 张，组内顺序随机，只显示编号。做法对照表在 `{RUN.relative_to(ROOT)}/review/key.json`，评完之前请不要打开。",
                      "", "在 VSCode 中按 `Ctrl+Shift+V` 预览。建议先看每组的总览，写下最喜欢和最不能接受的编号；有时间再逐张填写。", "",
                      "逐张填写：能否展示（能 / 改改能 / 不能），以及一句话。", ""]
    face = font(30)
    for brief_id, (letter, title) in NAMES.items():
        if not any(job["brief_id"] == brief_id for job in jobs):
            continue
        members = sorted(job["job_id"] for job in jobs if job["brief_id"] == brief_id and (RUN / "images" / job["job_id"] / "raw.png").exists())
        random.Random(f"formal-review-{brief_id}").shuffle(members)
        width, height = 240, 360
        sheet = Image.new("RGB", (8 * (width + 8) + 8, 2 * (height + 44) + 8), "white")
        draw = ImageDraw.Draw(sheet)
        for index, job_id in enumerate(members):
            code = f"{letter}{index + 1:02d}"
            key[code] = job_id
            image = Image.open(RUN / "images" / job_id / "raw.png").convert("RGB")
            image.resize((512, 768)).save(ASSETS / f"{code}.jpg", quality=85)
            x, y = 8 + (index % 8) * (width + 8), 8 + (index // 8) * (height + 44)
            draw.text((x, y + 4), code, font=face, fill=(200, 30, 30))
            sheet.paste(image.resize((width, height)), (x, y + 40))
        sheet.save(ASSETS / f"overview-{letter}.jpg", quality=85)
        lines += [f"## {title}", "", f"![总览 {letter}](assets/{ASSETS.name}/overview-{letter}.jpg)", "",
                  "- 最喜欢的 3 张：____", "- 最不能接受的 1 张：____", ""]
        if BRIEF_ONLY:
            continue
        for code in [code for code in key if code.startswith(letter)]:
            lines += [f"### {code}", "", f"![{code}](assets/{ASSETS.name}/{code}.jpg)", "", "- 能否展示：____　一句话：____", ""]
    (RUN / "review").mkdir(exist_ok=True)
    (RUN / "review" / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1))
    DOC.write_text("\n".join(lines))
    print(len(key), "images")


if __name__ == "__main__":
    main()
