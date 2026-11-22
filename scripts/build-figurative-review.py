import argparse
import json
import random
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = {"b-maternal": "孕产妇死亡率（六国，2020）", "b-food": "六种食物的碳排放", "b-plastic": "全球塑料年产量（1950—2019）"}


def main():
    parser = argparse.ArgumentParser(description="Blind human review page for the third pilot.")
    parser.add_argument("--run", type=Path, default=ROOT / "runs/chart-figurative-v3")
    parser.add_argument("--doc", type=Path, default=ROOT / "docs/24-figurative-human-review.md")
    args = parser.parse_args()
    jobs = json.loads((args.run / "jobs.json").read_text())["jobs"]
    assets = args.doc.parent / "assets/figurative-review"
    if assets.exists():
        shutil.rmtree(assets)
    assets.mkdir(parents=True)
    key, lines = {}, [
        "# 第三轮实验：人工盲评",
        "",
        "共 30 张海报，每组数据 10 张，顺序已随机打乱，只显示字母编号，不显示生成方式和模型评分。请先完成评审，再看[结果报告](25-figurative-pilot-results.md)。",
        "",
        "在 VSCode 中按 `Ctrl+Shift+V` 预览图片；点击图片下方链接可看原图。每张只需填写：",
        "",
        "- **能否拿出去展示**：能 / 改改能 / 不能；",
        "- **美观、数据可读、含义**：各 1—5 分；",
        "- **一句话**：看懂了什么，或哪里有问题。",
        "",
        "评分时请留意数字是否印错、图形长度与数字是否矛盾。这一轮模型发现了几处此类错误。",
        "",
    ]
    for brief_id, title in BRIEFS.items():
        members = [job for job in jobs if job["brief_id"] == brief_id]
        random.Random(f"human-review-{brief_id}").shuffle(members)
        lines += [f"## {title}", ""]
        for index, job in enumerate(members):
            letter = f"{brief_id.split('-')[1][0].upper()}{index + 1:02d}"
            key[letter] = job["job_id"]
            image = Image.open(args.run / "images" / job["job_id"] / "raw.png").convert("RGB")
            image.thumbnail((900, 1350))
            name = f"{letter}.jpg"
            image.save(assets / name, quality=88)
            lines += [f"### {letter}", "", f"![{letter}](assets/figurative-review/{name})", "",
                      f"[打开 {letter} 原图](assets/figurative-review/{name})", "",
                      "- 能否展示：____　美观：__/5　可读：__/5　含义：__/5",
                      "- 一句话：____", ""]
        lines += ["本组最喜欢的编号：____　最不喜欢的编号：____", ""]
    args.doc.write_text("\n".join(lines), encoding="utf-8")
    (args.run / "human-review-key.json").write_text(json.dumps(key, indent=2))
    print(f"Wrote {len(key)} images to {args.doc}")


if __name__ == "__main__":
    main()
