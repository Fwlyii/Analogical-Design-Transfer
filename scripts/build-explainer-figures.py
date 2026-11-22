from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chartmeta.charts import font, font_path  # noqa: E402

OUT = ROOT / "docs/assets/explainer"
OUT.mkdir(parents=True, exist_ok=True)
font_manager.fontManager.addfont(font_path())
plt.rcParams["font.family"] = font_manager.FontProperties(fname=font_path()).get_name()
plt.rcParams["axes.unicode_minus"] = False
RUNS = ROOT / "runs"
INK, MUTED = (30, 30, 30), (110, 110, 110)


def image(path):
    return Image.open(path).convert("RGB")


def panel(items, out, width=420, caption_size=26, note_size=20, columns=None):
    columns = columns or len(items)
    rows = (len(items) + columns - 1) // columns
    height = int(width * 1.5)
    title_h = 96
    sheet = Image.new("RGB", (columns * (width + 24) + 24, rows * (height + title_h + 24) + 24), "white")
    draw = ImageDraw.Draw(sheet)
    for index, (title, note, path) in enumerate(items):
        x = 24 + (index % columns) * (width + 24)
        y = 24 + (index // columns) * (height + title_h + 24)
        draw.text((x, y), title, font=font(caption_size), fill=INK)
        draw.text((x, y + caption_size + 14), note, font=font(note_size), fill=MUTED)
        sheet.paste(image(path).resize((width, height)), (x, y + title_h))
    sheet.save(OUT / out, quality=86)


def fig_problem():
    panel([("① 普通图表", "数据准确，但没有设计感", RUNS / "chart-contour-v4/images/b-maternal-library-skeleton-r2/raw.png"),
           ("② 只顾好看", "有故事感，但石台长短和数值对不上", RUNS / "chart-contour-v4/images/b-maternal-direct-r1/raw.png"),
           ("③ 我们想要的", "门槛高度就是死亡率：好看且读得出数据", ROOT / "docs/assets/screen-v5/scene1-r1.jpg")],
          "fig01-problem.jpg")


def fig_levels():
    panel([("并列", "食物图标放在条形旁边", ROOT / "docs/assets/relation-review/A.png"),
           ("叠加", "插画作背景，程序把数据线叠上去", ROOT / "docs/assets/overlay-probe/v2-A.jpg"),
           ("融合", "数据线从人物轮廓伸出", RUNS / "chart-contour-v4/images/b-maternal-library-contour-r1/raw.png"),
           ("替换", "门槛本身就是数据", ROOT / "docs/assets/screen-v5/scene1-r1.jpg")],
          "fig02-levels.jpg", width=360)


def box(ax, x, y, w, h, text, color, size=13, weight="normal"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=color, ec="#555555", lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, weight=weight, wrap=True)


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", lw=1.6, color="#444444"))


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(12, 13))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 13)
    ax.axis("off")
    bands = [(9.2, 3.6, "#eaf2fb", "A. 让它更可能画对"), (5.6, 3.3, "#fff4e0", "B. 稳定、安全地生成"), (0.3, 5.0, "#eaf7ea", "C. 把画错的自动筛掉")]
    for y, h, color, label in bands:
        ax.add_patch(FancyBboxPatch((0.1, y), 11.8, h, boxstyle="round,pad=0.02,rounding_size=0.2", fc=color, ec="none"))
        ax.text(0.35, y + h - 0.35, label, fontsize=15, weight="bold", va="top")
    steps = [
        (12.1, "准备：需求文件（数据、单位、核心信息、来源）+ 参考库（110 件获奖作品 → 12 种设计套路）"),
        (11.2, "① 判断数据类型 → 自动生成“载体要求”（类别用并排元素，趋势用台阶、坡道）"),
        (10.3, "② 构思：AI 写 6 个“场景即数据”的方案（参考库组能看到套路，自由组看不到）"),
        (9.4, "③ 匿名混排统一排名，各取前 2 名 → ④ 展开成详细的生图提示词（加比例参照和各项规则）"),
        (8.0, "⑤ 安全预审：DeepSeek 判断被拦截风险，高风险的改写，程序核对数据没丢"),
        (6.0, "⑥ 多稿生图：gpt-image-2，每个方案画 3 稿；被拦截或密钥失效立即熔断"),
        (4.4, "⑦-1 数字核对：OCR 读图，数值要全部印对，不能多出数字"),
        (3.5, "⑦-2 遮住数字：两位 AI 只看形状估大小，比例要准"),
        (2.6, "⑦-3 趋势检查（时间序列）：加速或放缓有没有画出来"),
        (1.7, "⑦-4 完整评审：美观、隐喻打分，检查形状矛盾  →  四项全过才算合格"),
        (0.6, "⑧ 每种做法挑最好的合格图两两比较  →  ⑨ 汇总，对照事先写好的标准"),
    ]
    for index, (y, text) in enumerate(steps):
        box(ax, 0.6, y - 0.35, 10.8, 0.7, text, "white", size=12.5)
        if index + 1 < len(steps):
            next_y = steps[index + 1][0]
            arrow(ax, 6, y - 0.36, 6, next_y + 0.36)
    fig.savefig(OUT / "fig03-pipeline.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def fig_trends():
    import numpy as np
    shapes = [("类别比较", [100, 82, 58, 48, 38, 16], "并排的同类元素\n（门槛、小票、影子）", "bar"),
              ("越涨越快", [2, 5, 12, 25, 45, 70, 100], "越来越陡的坡道\n落差越来越大的台阶", "step"),
              ("增长放缓", [40, 62, 76, 86, 92, 97, 100], "先陡后缓的坡道\n落差越来越小的上行台阶", "step"),
              ("下降放缓", [100, 70, 50, 37, 30, 26, 24], "落差越来越小的台阶\n越来越平缓的下坡", "step"),
              ("越降越快", [100, 97, 92, 84, 70, 48, 20], "先缓后陡的下坡\n落差越来越大的台阶", "step")]
    fig, axes = plt.subplots(1, 5, figsize=(17, 4.2))
    for ax, (title, values, carrier, kind) in zip(axes, shapes):
        x = np.arange(len(values))
        if kind == "bar":
            ax.bar(x, values, color="#8aa9c9", width=0.6)
        else:
            ax.bar(x, values, color="#c9a27a", width=1.0, edgecolor="white", align="edge")
        ax.set_title(title, fontsize=15, weight="bold")
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.set_xlabel(carrier, fontsize=11.5)
    fig.suptitle("① 按数据类型选择载体：载体的形状本身要能表达数据规律", fontsize=15, y=1.03)
    fig.savefig(OUT / "fig04-carriers.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def readings(folder, reviewer, job_id):
    data = json.loads((folder / f"calls-{reviewer}" / f"masked-{job_id}.json").read_text())["response_json"]["readings"]
    return [entry["visual_percent"] for entry in data]


def fig_bands_vs_stairs():
    old = RUNS / "chart-screen-v6/b-plastic"
    new = RUNS / "chart-screen-v7/b-plastic-accel"
    panel([("平行塑料带（旧载体）", "比例误差 17.0 个百分点，加速丢失", old / "images/b-plastic-scene1-r1/raw.png"),
           ("越升越陡的台阶（新载体）", "比例误差 6.0 个百分点，加速画出", new / "images/b-plastic-scene2-r3/raw.png")],
          "fig05a-bands-vs-stairs.jpg", width=400)
    years = ["1950", "1960", "1970", "1980", "1990", "2000", "2010", "2019"]
    truth = [v / 460 * 100 for v in (2, 8, 35, 70, 120, 213, 313, 460)]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(years, truth, "k-o", lw=2.5, label="真实数据")
    ax.plot(years, readings(old, "opus", "b-plastic-scene1-r1"), "--s", color="#d9534f", label="平行塑料带：评审看形状读出的大小")
    ax.plot(years, readings(new, "opus", "b-plastic-scene2-r3"), "--^", color="#2e8b57", label="台阶：评审看形状读出的大小")
    ax.set_ylabel("相对大小（最大 = 100）")
    ax.set_title("同一组塑料产量数据：载体不同，读出来的趋势不同")
    ax.legend(fontsize=10)
    ax.grid(alpha=0.3)
    fig.savefig(OUT / "fig05b-bands-vs-stairs-chart.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def fig_arms():
    rows = ["原始直接生图", "规则化直接生图", "自由构思", "参考库构思"]
    columns = ["安全规则", "比例要求\n和参照", "禁止自加\n数字", "载体要求", "可读性\n要求", "先构思\n再挑方案", "参考库\n套路"]
    marks = [[1, 0, 0, 0, 0, 0, 0], [1, 1, 1, 1, 1, 0, 0], [1, 1, 1, 1, 1, 1, 0], [1, 1, 1, 1, 1, 1, 1]]
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.set_xlim(0, len(columns))
    ax.set_ylim(0, len(rows))
    ax.invert_yaxis()
    for r, row in enumerate(marks):
        for c, value in enumerate(row):
            ax.add_patch(plt.Rectangle((c, r), 1, 1, fc="#bfe3c6" if value else "#f3f3f3", ec="white", lw=3))
            ax.text(c + 0.5, r + 0.5, "✓" if value else "—", ha="center", va="center", fontsize=18, color="#1d6b2f" if value else "#aaaaaa")
    ax.set_xticks([c + 0.5 for c in range(len(columns))])
    ax.set_xticklabels(columns, fontsize=11)
    ax.set_yticks([r + 0.5 for r in range(len(rows))])
    ax.set_yticklabels(rows, fontsize=12)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.savefig(OUT / "fig06-four-arms.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def fig_raw_vs_direct():
    panel([("原始直接生图", "自己画了 0、50、100…400 的刻度", RUNS / "chart-raw-v12/images/b-co2world-raw-r1/raw.png"),
           ("原始直接生图", "自己算了“247 倍”", RUNS / "chart-raw-v12/images/b-maternal-raw-r1/raw.png"),
           ("规则化直接生图", "同一组碳排放数据，没有自加数字", RUNS / "chart-formal-v11/images/b-co2world-direct-r1/raw.png")],
          "fig07-raw-vs-direct.jpg", width=380)


def fig_drafts():
    base = RUNS / "chart-formal-v11/images"
    panel([("第 1 稿：合格", "", base / "b-poverty-library1-r1/raw.png"),
           ("第 2 稿：合格", "", base / "b-poverty-library1-r2/raw.png"),
           ("第 3 稿：不合格", "OCR 把两个数连读，判为多出数字", base / "b-poverty-library1-r3/raw.png")],
          "fig08-drafts.jpg", width=380)


def fig_masking():
    folder = RUNS / "chart-formal-v11"
    job = "b-poverty-library1-r1"
    panel([("原图", "", folder / "images" / job / "raw.png"), ("遮住数字后交给评审", "只能看墙的高度来估计大小", folder / "images" / job / "masked.png")],
          "fig09a-masking.jpg", width=400)
    years = ["1990", "1995", "2000", "2005", "2010", "2015", "2020", "2025"]
    values = [43.4, 39.4, 36.2, 28.3, 21.0, 13.4, 11.4, 9.9]
    truth = [v / 43.4 * 100 for v in values]
    import numpy as np
    x = np.arange(len(years))
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.bar(x - 0.27, truth, 0.27, color="#555555", label="真实比例")
    ax.bar(x, readings(folder, "sol", job), 0.27, color="#6fa8dc", label="评审 1（sol）看形状估计")
    ax.bar(x + 0.27, readings(folder, "dspro", job), 0.27, color="#f6b26b", label="评审 2（DeepSeek Pro）看形状估计")
    ax.set_xticks(x)
    ax.set_xticklabels(years)
    ax.set_ylabel("相对大小（最大 = 100）")
    ax.set_title("遮数估读：排序全对，平均误差 sol 4.4、Pro 8.3 个百分点（均值 6.4 ≤ 10），形状合格", fontsize=11)
    ax.legend(fontsize=9)
    fig.savefig(OUT / "fig09b-masking-chart.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def fig_trend_check():
    years = ["1950", "1960", "1970", "1980", "1990", "2000", "2010", "2019"]
    truth = [v / 460 * 100 for v in (2, 8, 35, 70, 120, 213, 313, 460)]
    flat = [2, 8, 22, 40, 55, 70, 87, 100]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    for ax, series, title in ((axes[0], truth, "真实数据"), (axes[1], flat, "画成了匀速增长的图")):
        ax.plot(years, series, "-o", color="#333333", lw=2)
        ax.axvline(3, color="#999999", ls=":")
        ax.fill_between(years[3:], series[3], series[3:], color="#f4cccc", alpha=0.6)
        late = (series[-1] - series[3]) / (series[-1] - series[0])
        ax.set_title(f"{title}：后半段变化占 {late:.0%}", fontsize=13)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("相对大小（最大 = 100）")
    fig.suptitle("趋势检查：比较“后半段变化占总变化的比例”，偏向平缓超过 15 个百分点就不合格", fontsize=13, y=1.03)
    fig.savefig(OUT / "fig10-trend-check.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def fig_contradiction():
    panel([("形状矛盾的例子", "死亡率越高门开得越小：按形状读，大小方向正好相反", RUNS / "chart-formal-v10/images/b-maternal-free1-r1/raw.png")],
          "fig11-contradiction.jpg", width=420)


def fig_results():
    data = json.loads((RUNS / "chart-raw-v12/ablation.json").read_text())["summary"]
    arms = ["raw", "direct", "free", "library"]
    names = ["原始直接生图", "规则化直接生图", "自由构思", "参考库构思"]
    import numpy as np
    x = np.arange(len(arms))
    total = [data["arms"][arm]["rate"] * 100 for arm in arms]
    category = [data["by_kind"][f"category/{arm}"]["rate"] * 100 for arm in arms]
    time = [data["by_kind"][f"time/{arm}"]["rate"] * 100 for arm in arms]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for offset, series, label, color in ((-0.27, total, "全部 15 组", "#444444"), (0, category, "类别比较 7 组", "#6fa8dc"),
                                          (0.27, time, "时间序列 8 组", "#e69138")):
        bars = ax.bar(x + offset, series, 0.27, label=label, color=color)
        for bar, value in zip(bars, series):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 1.5, f"{value:.0f}%", ha="center", fontsize=9.5)
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=12)
    ax.set_ylabel("自动筛选合格率")
    ax.set_ylim(0, 105)
    ax.legend()
    ax.set_title("四种做法的合格率（15 组数据，约 300 张图）")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.savefig(OUT / "fig12-results.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


def fig_best():
    summary = json.loads((RUNS / "chart-raw-v12/ablation.json").read_text())
    best, rows = summary["summary"]["comparison"]["best"], summary["rows"]
    names = {"raw": "原始直接生图", "direct": "规则化直接生图", "free": "自由构思", "library": "参考库构思"}
    items = []
    for brief, label in (("b-renew", "可再生电力"), ("b-poverty", "极端贫困")):
        for arm in ("raw", "direct", "free", "library"):
            job = best.get(f"{brief}/{arm}")
            if job is None:
                job = f"{brief}-raw-r1"
                note = "（无合格图，展示第 1 稿）"
            else:
                note = f"质量分 {rows[job]['quality']}"
            items.append((f"{label}·{names[arm]}", note, Path(rows[job]["image"])))
    panel(items, "fig13-best.jpg", width=300, caption_size=22, note_size=18, columns=4)


if __name__ == "__main__":
    for function in (fig_problem, fig_levels, fig_pipeline, fig_trends, fig_bands_vs_stairs, fig_arms, fig_raw_vs_direct,
                     fig_drafts, fig_masking, fig_trend_check, fig_contradiction, fig_results, fig_best):
        function()
        print("ok", function.__name__)
