from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/ppt/assets/main-pipeline.png"
FONT_PATH = Path.home() / ".local/share/fonts/NotoSansCJKsc-Regular.otf"
WIDTH, HEIGHT = 1920, 1080
BACKGROUND = (247, 245, 240)
INK = (31, 42, 54)
MUTED = (107, 117, 128)
ACCENT = (200, 85, 61)
TEAL = (42, 127, 142)
SAND = (233, 196, 106)
LIGHT = (230, 233, 237)
WHITE = (255, 255, 255)


def font(size: int, bold: bool = False):
    path = FONT_PATH
    if bold:
        bold_path = Path.home() / ".local/share/fonts/NotoSansCJKsc-Bold.otf"
        if bold_path.exists():
            path = bold_path
    return ImageFont.truetype(str(path), size)


def rounded_box(draw, box, fill, outline=None, radius=24, width=3):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def centered(draw, box, text, text_font, fill=INK, spacing=8):
    left, top, right, bottom = box
    lines = text.split("\n")
    heights = [draw.textbbox((0, 0), line, font=text_font)[3] for line in lines]
    total_height = sum(heights) + spacing * (len(lines) - 1)
    y = (top + bottom - total_height) / 2
    for line, line_height in zip(lines, heights):
        width = draw.textbbox((0, 0), line, font=text_font)[2]
        draw.text(((left + right - width) / 2, y), line, font=text_font, fill=fill)
        y += line_height + spacing


def arrow(draw, start, end, color=MUTED, width=6):
    draw.line([start, end], fill=color, width=width)
    x1, y1 = start
    x2, y2 = end
    direction = 1 if x2 >= x1 else -1
    head = [(x2, y2), (x2 - direction * 22, y2 - 14), (x2 - direction * 22, y2 + 14)]
    draw.polygon(head, fill=color)


def label(draw, x, y, text, color=ACCENT):
    draw.text((x, y), text, font=font(24, True), fill=color)


image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
draw = ImageDraw.Draw(image)

draw.text((90, 58), "主流程：让 AI 先发散，再自动把错误筛掉", font=font(48, True), fill=INK)
draw.text((92, 130), "参考库提供视觉方向，生图模型生成候选，程序和 AI 共同把关数据", font=font(25), fill=MUTED)
draw.rectangle((90, 190, 1830, 194), fill=ACCENT)

boxes = [
    (90, 300, 330, 690, ACCENT, "1  数据需求", "数据、单位、\n数据点、来源\n\n先明确要表达什么"),
    (395, 300, 635, 690, ACCENT, "2  检索参考套路", "25 种设计套路\n挑 3 种不同形式\n\n当前提供的是\n文字化视觉手法"),
    (700, 300, 940, 690, TEAL, "3  组装提示词", "按数据类型选载体\n写比例参照\n禁止刻度、倍数\n和多余数字"),
    (1005, 300, 1245, 690, SAND, "4  预审 + 多稿生图", "先做安全预审\n每种套路生成 2 张\n每组约 6 张候选\n\n模型负责探索画面"),
    (1310, 300, 1550, 690, ACCENT, "5  自动检验", "OCR 核数字\n遮数估比例\n检查趋势和形状\n两位 AI 独立评审"),
    (1615, 300, 1830, 690, TEAL, "6  交付", "合格候选中\n挑选最好的一张\n\n不是人工修图"),
]

for left, top, right, bottom, color, title, body in boxes:
    rounded_box(draw, (left, top, right, bottom), WHITE, outline=color, radius=26, width=5)
    draw.rounded_rectangle((left, top, right, top + 82), radius=26, fill=color)
    draw.rectangle((left, top + 58, right, top + 82), fill=color)
    centered(draw, (left + 12, top + 10, right - 12, top + 70), title, font(23, True), WHITE, spacing=0)
    centered(draw, (left + 18, top + 125, right - 18, bottom - 22), body, font(23), INK, spacing=16)

for index in range(len(boxes) - 1):
    arrow(draw, (boxes[index][2] + 12, 495), (boxes[index + 1][0] - 12, 495))

centered(draw, (1560, 390, 1608, 455), "通过", font(19, True), TEAL, spacing=0)

# Rejection loop: failed candidates return to generation rather than being manually repaired.
draw.line([(1430, 690), (1430, 735), (1125, 735)], fill=ACCENT, width=7)
draw.polygon([(1125, 735), (1152, 720), (1152, 750)], fill=ACCENT)
centered(draw, (1210, 700, 1400, 770), "不合格淘汰\n回到多稿候选", font(22, True), ACCENT, spacing=8)

# Main takeaway band.
rounded_box(draw, (90, 800, 1830, 970), (235, 240, 240), outline=TEAL, radius=28, width=3)
label(draw, 130, 835, "核心价值")
draw.text((130, 885), "把不可控的 AI 生图，变成“有规则地发散 + 自动验证 + 稳定交付”的闭环。", font=font(32, True), fill=INK)
draw.text((130, 930), "参考库扩大视觉搜索空间；多稿生成保留好方案；自动筛选负责不让错误数据通过。", font=font(24), fill=MUTED)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
image.save(OUTPUT)
print(OUTPUT)
