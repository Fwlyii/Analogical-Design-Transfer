"""汇报 PPT 用的图表与拼图。只读取已有结果和图片，不调用接口。"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/ppt/assets"
FONT = Path.home() / ".local/share/fonts/NotoSansCJKsc-Regular.otf"
font_manager.fontManager.addfont(str(FONT))
plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(FONT)).get_name()
plt.rcParams["axes.unicode_minus"] = False
INK, GREY, LIGHT, ACCENT, TEAL, SAND = "#1F2A36", "#8A94A0", "#E6E9ED", "#C8553D", "#2A7F8E", "#E9C46A"
V14, V15 = ROOT / "runs/chart-design-v14", ROOT / "runs/chart-design-v15"


def style(ax):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GREY)
    ax.tick_params(colors=INK, length=0)
    ax.yaxis.set_visible(False)


def save(fig, name):
    fig.savefig(OUT / name, dpi=220, bbox_inches="tight", transparent=False, facecolor="white")
    plt.close(fig)


def bars(name, labels, values, colors, notes=None, size=(7.2, 3.6), suffix="%", ylim=100):
    fig, ax = plt.subplots(figsize=size)
    rects = ax.bar(range(len(values)), values, color=colors, width=0.62)
    for rect, value in zip(rects, values):
        ax.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + ylim * 0.02, f"{value:g}{suffix}", ha="center", va="bottom",
                fontsize=17, color=INK, fontweight="bold")
    ax.set_xticks(range(len(labels)), labels, fontsize=12.5)
    if notes:
        for index, note in enumerate(notes):
            ax.text(index, -ylim * 0.2, note, ha="center", va="top", fontsize=10, color=GREY)
    ax.set_ylim(0, ylim * 1.15)
    style(ax)
    save(fig, name)


def charts():
    bars("ablation.png", ["原始直接生图", "规则化直接生图", "自由构思", "参考库构思"], [10, 77, 66, 81], [GREY, TEAL, SAND, ACCENT],
         ["只给数据", "+ 规则 + 筛选", "先写方案再画", "构思时给套路"])
    bars("scale-pass.png", ["直接生图", "直接生图\n+ 参考库 2.0", "参考库 2.0\n构思"], [72.5, 80.6, 69.4], [GREY, ACCENT, SAND], size=(6.2, 3.6))
    bars("scale-bar.png", ["直接生图", "直接生图\n+ 参考库 2.0", "参考库 2.0\n构思"], [33.3, 17.5, 14.7], [GREY, ACCENT, SAND], size=(6.2, 3.6), ylim=40)
    bars("scale-forms.png", ["直接生图", "直接生图\n+ 参考库 2.0", "参考库 2.0\n构思"], [2.37, 3.53, 3.13], [GREY, ACCENT, SAND], size=(6.2, 3.6), suffix=" 种", ylim=4)
    bars("patch-v16.png", ["直接生图", "主方法", "主方法 + 两条修补"], [72.5, 80.6, 77.2], [GREY, ACCENT, SAND], size=(6.2, 3.6))

    fig, ax = plt.subplots(figsize=(11, 4.2))
    stages = [("抽象结构迁移\nv1–v6", 0, GREY), ("先画后叠\n轮廓重绘", 0, GREY), ("生成–检验–筛选\n首轮 5 组", 67, TEAL),
              ("原始直接生图\n（对照）", 10, GREY), ("规则化\n直接生图", 77, TEAL), ("参考库构思\n15 组", 81, TEAL),
              ("直接生图 + 参考库 2.0\n30 组", 80.6, ACCENT)]
    xs = range(len(stages))
    ax.plot(list(xs), [value for _, value, _ in stages], color=LIGHT, lw=3, zorder=1)
    for x, (label, value, color) in zip(xs, stages):
        ax.scatter([x], [value], s=260, color=color, zorder=2)
        ax.text(x, value + 9, "≈0" if value == 0 else f"{value:g}%", ha="center", fontsize=15, fontweight="bold", color=INK)
        ax.text(x, -24, label, ha="center", va="top", fontsize=11, color=INK)
    ax.set_ylim(-5, 105)
    ax.set_xlim(-0.5, len(stages) - 0.5)
    style(ax)
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([])
    save(fig, "evolution.png")

    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    groups = ["设计感", "整体更适合发表"]
    duels = {"参考库构思 vs 直接生图": [(3, 25), (24, 4)], "直接生图 + 参考库 vs 直接生图": [(11, 18), (11, 18)]}
    for row, (name, pairs) in enumerate(duels.items()):
        for col, (win, loss) in enumerate(pairs):
            y = row * 2.4 + col
            total = win + loss
            ax.barh(y, win / total, color=ACCENT if row == 0 else TEAL, height=0.7)
            ax.barh(y, loss / total, left=win / total, color=LIGHT, height=0.7)
            ax.text(-0.02, y, groups[col], ha="right", va="center", fontsize=11, color=INK)
            ax.text(0.01, y, f"{win} 胜", va="center", fontsize=11, color="white", fontweight="bold")
            ax.text(0.99, y, f"{loss} 负", va="center", ha="right", fontsize=11, color=INK)
        ax.text(-0.02, row * 2.4 - 0.8, name, ha="right", fontsize=12, fontweight="bold", color=INK)
    ax.set_xlim(0, 1)
    ax.invert_yaxis()
    ax.axis("off")
    save(fig, "duels.png")


def pipeline():
    fig, ax = plt.subplots(figsize=(13, 3.2))
    steps = [("需求", "数据、单位\n核心信息、来源", GREY), ("检索参考套路", "25 种套路里\n挑 3 种不同形式", ACCENT), ("写提示词", "载体规则、比例参照\n禁止刻度和推算", TEAL),
             ("安全预审", "DeepSeek 判风险\n高风险改写", SAND), ("多稿生图", "gpt-image-2\n每种套路 2 稿", TEAL), ("自动检验", "OCR 核数字\n遮数估比例\n趋势、矛盾", ACCENT),
             ("交付", "合格图中\n挑最好的", GREY)]
    for index, (title, body, color) in enumerate(steps):
        x = index * 1.85
        ax.add_patch(FancyBboxPatch((x, 0), 1.55, 1.9, boxstyle="round,pad=0.02,rounding_size=0.12", fc="white", ec=color, lw=2.5))
        ax.add_patch(FancyBboxPatch((x, 1.45), 1.55, 0.45, boxstyle="round,pad=0.02,rounding_size=0.12", fc=color, ec=color, lw=2.5))
        ax.text(x + 0.775, 1.67, title, ha="center", va="center", fontsize=13, color="white", fontweight="bold")
        ax.text(x + 0.775, 0.72, body, ha="center", va="center", fontsize=10.5, color=INK, linespacing=1.5)
        if index < len(steps) - 1:
            ax.annotate("", xy=(x + 1.82, 0.95), xytext=(x + 1.6, 0.95), arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.6))
    ax.annotate("", xy=(4 * 1.85 + 0.775, -0.08), xytext=(5 * 1.85 + 0.775, -0.08),
                arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=1.6, connectionstyle="arc3,rad=0.35"))
    ax.text(4.5 * 1.85 + 0.775, -0.55, "不合格就丢掉，多画几稿总有合格的", ha="center", fontsize=10.5, color=ACCENT)
    ax.set_xlim(-0.1, 13)
    ax.set_ylim(-0.8, 2.0)
    ax.axis("off")
    save(fig, "pipeline.png")


def tile(path, width, height):
    image = Image.open(path).convert("RGB")
    image.thumbnail((width, height))
    return image


def strip(name, paths, captions=None, width=520, height=780, gap=18, marks=None):
    font = ImageFont.truetype(str(FONT), 30)
    bold = ImageFont.truetype(str(FONT), 34)
    tiles = [tile(path, width, height) for path in paths]
    top = 56 if captions else 0
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + gap * (len(tiles) - 1), max(t.height for t in tiles) + top), "white")
    x = 0
    draw = ImageDraw.Draw(sheet)
    for index, image in enumerate(tiles):
        sheet.paste(image, (x, top))
        if captions:
            draw.text((x + 4, 6), captions[index], fill=INK, font=font)
        if marks:
            ok, text = marks[index]
            color = (42, 127, 142) if ok else (200, 85, 61)
            draw.rectangle([x, top, x + image.width - 1, top + image.height - 1], outline=color, width=9)
            label = ("✓ " if ok else "✗ ") + text
            box = draw.textbbox((0, 0), label, font=bold)
            draw.rectangle([x, top + image.height - (box[3] + 26), x + image.width, top + image.height], fill=color)
            draw.text((x + 14, top + image.height - (box[3] + 18)), label, fill="white", font=bold)
        x += image.width + gap
    sheet.save(OUT / name, quality=88)


def images():
    image = lambda run, job: run / "images" / job / "raw.png"  # noqa: E731
    strip("gallery-a.jpg", [image(V15, "b-water-directlib3-r1"), image(V15, "b-population-directlib3-r1"), image(V15, "b-forest-directlib1-r1"),
                            image(V15, "b-pm25-directlib1-r1"), image(V15, "b-wind-directlib1-r1")])
    strip("gallery-b.jpg", [image(V14, "b-food-directlib1-r2"), image(V14, "b-plastic-directlib3-r2"), image(V15, "b-elecaccess-direct2-r2"),
                            image(V14, "b-renew-direct2-r2"), image(V15, "b-school-direct2-r1")])
    strip("screening.jpg", [image(V15, f"b-elecaccess-directlib{k}-r{r}") for k in (1, 2, 3) for r in (1, 2)], width=420, height=630,
          marks=[(False, "比例失真"), (False, "比例误差 12"), (False, "多一盏灯"), (True, "合格"), (True, "合格"), (True, "合格")])
    strip("retrieval.jpg", [image(V15, "b-water-directlib1-r2"), image(V15, "b-water-directlib2-r2"), image(V15, "b-water-directlib3-r1")],
          captions=["材料化比例物", "宽度流向图", "容器填充图"])
    strip("diversity.jpg", [image(V15, "b-population-directlib1-r2"), image(V15, "b-population-directlib2-r1"), image(V15, "b-population-directlib3-r1")],
          captions=["地形剖面", "宽度流向", "径向周期"])
    strip("refs.jpg", [ROOT / f"library/reference-v2/review-size/iib-{k}.jpg" for k in (5284, 4030, 3674)], width=520, height=520)
    strip("concept-vs-direct.jpg", [image(V15, "b-gdppc-conceptlib2-r2"), image(V15, "b-gdppc-directlib2-r2"),
                                    image(V15, "b-wind-conceptlib1-r3"), image(V15, "b-wind-directlib1-r1")],
          captions=["参考库构思", "直接生图 + 参考库", "参考库构思", "直接生图 + 参考库"], width=440, height=660)
    strip("raw-vs-rule.jpg", [ROOT / "docs/assets/explainer/fig07-raw-vs-direct.jpg"], width=1400, height=820)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    charts()
    pipeline()
    images()
    print("ok")
