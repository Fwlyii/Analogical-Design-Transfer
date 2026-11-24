"""生成给导师汇报用的 PPT：docs/ppt/类比设计迁移-阶段汇报.pptx。"""
from __future__ import annotations

from pathlib import Path
import re

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Pt

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "docs/ppt/assets"
X = ROOT / "docs/assets/explainer"
OUT = ROOT / "docs/ppt/类比设计迁移-阶段汇报.pptx"
INK, GREY, LIGHT, ACCENT, TEAL, PAPER = (RGBColor(0x1F, 0x2A, 0x36), RGBColor(0x6B, 0x75, 0x80), RGBColor(0xE6, 0xE9, 0xED),
                                         RGBColor(0xC8, 0x55, 0x3D), RGBColor(0x2A, 0x7F, 0x8E), RGBColor(0xF7, 0xF5, 0xF0))
FONT = "Noto Sans CJK SC"
W, H = 13.333, 7.5
EMU = 914400

prs = Presentation()
prs.slide_width, prs.slide_height = Emu(int(W * EMU)), Emu(int(H * EMU))
BLANK = prs.slide_layouts[6]
page = [0]


def inch(value):
    return Emu(int(value * EMU))


def text(slide, x, y, w, h, content, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.25):
    box = slide.shapes.add_textbox(inch(x), inch(y), inch(w), inch(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    lines = content if isinstance(content, list) else [content]
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = spacing
        runs = line if isinstance(line, list) else [(line, {})]
        for chunk in runs:
            if isinstance(chunk, str):
                chunk = (chunk, {})
            run = paragraph.add_run()
            run.text = chunk[0]
            run.font.name = FONT
            run.font.size = Pt(chunk[1].get("size", size))
            run.font.bold = chunk[1].get("bold", bold)
            run.font.color.rgb = chunk[1].get("color", color)
        if index:
            paragraph.space_before = Pt(size * 0.45)
    return box


def bullets(slide, x, y, w, h, items, size=16):
    lines = []
    for item in items:
        if isinstance(item, tuple):
            head, body = item
            lines.append([(head, {"bold": True, "color": ACCENT}), (body, {})])
        else:
            lines.append(item)
    return text(slide, x, y, w, h, lines, size=size)


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    item = slide.shapes.add_shape(shape, inch(x), inch(y), inch(w), inch(h))
    item.fill.solid()
    item.fill.fore_color.rgb = fill
    if line is None:
        item.line.fill.background()
    else:
        item.line.color.rgb = line
    item.shadow.inherit = False
    return item


def picture(slide, path, x, y, w=None, h=None):
    width, height = Image.open(path).size
    if w and h:
        scale = min(w / width, h / height)
        pw, ph = width * scale, height * scale
        x, y = x + (w - pw) / 2, y + (h - ph) / 2
        return slide.shapes.add_picture(str(path), inch(x), inch(y), inch(pw), inch(ph))
    if w:
        return slide.shapes.add_picture(str(path), inch(x), inch(y), width=inch(w))
    return slide.shapes.add_picture(str(path), inch(x), inch(y), height=inch(h))


def right_poster(slide, path):
    """整页高的海报贴在右侧，按实际宽高比靠右放，不被页面裁掉。"""
    width, height = Image.open(path).size
    pw = H * width / height
    slide.shapes.add_picture(str(path), inch(W - pw), 0, inch(pw), inch(H))
    return W - pw


def slide(title, kicker=None, notes=None):
    page[0] += 1
    current = prs.slides.add_slide(BLANK)
    current.background.fill.solid()
    current.background.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    rect(current, 0, 0, 0.18, H, ACCENT)
    if kicker:
        text(current, 0.6, 0.38, 9, 0.35, kicker, size=12, color=ACCENT, bold=True)
    text(current, 0.6, 0.66, 12.2, 0.8, title, size=27, bold=True)
    text(current, 12.2, 7.02, 0.9, 0.3, str(page[0]), size=10, color=GREY, align=PP_ALIGN.RIGHT)
    if notes:
        current.notes_slide.notes_text_frame.text = notes
    return current


def stat(slide, x, y, w, number, label, color=ACCENT):
    text(slide, x, y, w, 0.8, number, size=34, bold=True, color=color)
    text(slide, x, y + 0.78, w, 0.6, label, size=12.5, color=GREY)


def caption(slide, x, y, w, content, size=11.5):
    text(slide, x, y, w, 0.4, content, size=size, color=GREY)


# 1 封面
s = prs.slides.add_slide(BLANK)
page[0] += 1
s.background.fill.solid()
s.background.fill.fore_color.rgb = PAPER
px = right_poster(s, A / "cover-water.png")
rect(s, 0.6, 2.05, 0.9, 0.08, ACCENT)
text(s, 0.6, 2.3, 7.6, 1.6, ["让 AI 学会“场景即数据”", "自动生成隐喻数据海报"], size=36, bold=True, spacing=1.15)
text(s, 0.6, 4.05, 7.4, 1.0, "从优秀信息设计中提炼设计套路，迁移到新数据上，并保证画出来的数据是对的", size=17, color=GREY)
text(s, 0.6, 5.9, 7, 0.5, "阶段汇报 · 2026 年 11 月", size=14, color=INK)
caption(s, 0.6, 6.75, px - 1.0, "右图为本系统自动生成并通过检验的海报：一千克食物需要多少淡水", size=10.5)

# 2 要解决的问题
s = slide("同样一组数据，三种画法", "我们要解决的问题")
picture(s, X / "fig01-problem.jpg", 0.6, 1.55, w=8.0, h=4.6)
bullets(s, 8.95, 1.7, 3.95, 4.6, [
    ("普通图表：", "数据准，但读者不会多看一眼。"),
    ("只让 AI 画：", "画面有故事感，石台长短却和数值对不上，等于在传播错的信息。"),
    ("我们想要的：", "场景本身就是数据。门槛高度就是孕产妇死亡率，好看，也读得出数。"),
    [("难点在于两件事要同时做到：", {"bold": True})],
    "设计感靠的是想象力，数据准确靠的是约束，两者天然打架。",
], size=15)

# 3 研究目标与框架
s = slide("研究思路：从优秀作品里学“怎么用意象表达数据”", "研究框架")
steps = [("① 建思路库", "从 Information is Beautiful\n获奖作品里提炼设计套路", TEAL),
         ("② 检索借鉴", "新数据来了，挑出最适合的\n几种套路作为“手法提示”", ACCENT),
         ("③ 生成 + 把关", "生图模型画多稿，程序和 AI\n自动检查数据，只留合格的", INK)]
for index, (head, body, color) in enumerate(steps):
    x = 0.6 + index * 4.2
    rect(s, x, 1.8, 3.85, 2.2, PAPER)
    rect(s, x, 1.8, 3.85, 0.09, color)
    text(s, x + 0.3, 2.05, 3.4, 0.5, head, size=20, bold=True, color=color)
    text(s, x + 0.3, 2.7, 3.4, 1.2, body, size=14.5, color=INK)
bullets(s, 0.6, 4.4, 12.1, 2.4, [
    ("定位：", "隐喻信息图已有人研究（如 CHI 2026 的视觉隐喻设计空间），我们不争“隐喻思路首创”，"
     "重点是一条端到端、全自动、可验证的流程，并用对照实验说清楚每一步到底有没有用。"),
    ("评价标准两条腿走路：", "数据准不准（程序 + 两位 AI 评审核对），好不好看（两位 AI 评审两两比较，研究者抽查后认为与本人判断基本一致）。"),
], size=15)

# 4 演变总览
s = slide("一路试错：合格率从接近 0 到稳定 80%", "探索过程")
picture(s, A / "evolution.png", 0.5, 1.5, w=12.3, h=4.4)
text(s, 0.6, 6.15, 12.2, 0.8, "合格 = 数字全印对、没有多加数字、遮住数字后只看形状也能读出大小和趋势、没有形状矛盾。四项全过才算。",
     size=13.5, color=GREY)

# 5 前期失败
s = slide("前两个阶段几乎全军覆没，但找到了方向", "探索过程 · 阶段 1–3")
picture(s, X / "fig02-levels.jpg", 0.6, 1.6, w=7.6, h=3.4)
bullets(s, 8.5, 1.6, 4.4, 5.2, [
    ("抽象结构迁移（v1–v6）：", "把“蒲公英飘散”抽象成“单元不可逆离开”，再换意象，由程序画小图标。读者认不出物件，完整合格始终为 0。"),
    ("程序拼素材、先画后叠、轮廓重绘：", "要么数据准但像“柱状图贴图标”，要么好看但比例被模型改掉。"),
    ("关键发现：", "主题和数据的结合分四层：并列 → 叠加 → 融合 → 替换。好看又有隐喻的图，都是“替换”这一层，场景本身就是数据。"),
], size=14)
caption(s, 0.6, 5.15, 7.6, "左到右：并列、叠加、融合、替换。只有最右这种让人愿意看，也最难画对。")

# 6 核心方法
s = slide("转折点：不再逼模型一次画对，而是多画几稿、自动筛", "核心方法 · 生成 → 检验 → 筛选")
picture(s, A / "pipeline.png", 0.45, 1.55, w=12.4, h=3.1)
bullets(s, 0.6, 4.85, 12.2, 2.2, [
    ("为什么这样做：", "生图模型画比例的能力是“大概率对”，不是“每次都对”。与其靠提示词逼它一次画对，不如让它自由发挥，再由程序把画错的挑出来。"),
    ("代价可控：", "每种套路画 2 稿、每组 6 稿。30 组数据里，每一组都至少有 1 张合格图，平均每组 4.8 张。"),
], size=15)

# 7 规则
s = slide("第一块：规则，让模型更可能画对", "方法细节 · 提示词规则")
picture(s, X / "fig04-carriers.png", 0.6, 1.6, w=7.4, h=2.5)
picture(s, X / "fig05a-bands-vs-stairs.jpg", 0.6, 4.25, w=3.7, h=2.7)
picture(s, X / "fig05b-bands-vs-stairs-chart.png", 4.4, 4.5, w=3.6, h=2.2)
bullets(s, 8.35, 1.6, 4.6, 5.4, [
    ("按数据类型选载体：", "类别比较用一组同类元素（门槛、小票、容器），时间趋势用自带趋势的形状（台阶、坡道）。"),
    ("比例参照：", "程序自动写好“1990 年只有最大值的约四分之一”这类提示，只给模型看，不印到图上。"),
    ("三条禁令：", "不准自己算倍数、不准画坐标刻度、不准出现给定以外的数字。"),
    ("实例：", "塑料产量“越涨越快”，用平行条带怎么都画不出来；换成越来越陡的台阶，一次就画出来了。"),
], size=14)

# 8 检验
s = slide("第二块：自动检验，好看但画错的图一张都不放过", "方法细节 · 检验")
picture(s, X / "fig09a-masking.jpg", 0.6, 1.55, w=5.3, h=4.5)
bullets(s, 6.25, 1.6, 6.7, 5.3, [
    ("① OCR 核数字：", "给定的数值必须全部印对，不能多出任何数字（自加的刻度、倍数都算）。"),
    ("② 遮数估比例：", "把数字涂掉，交给两位 AI 评审，只能看形状估计大小，和真实比例对比，平均误差不超过 10 个百分点。"),
    ("③ 趋势检查：", "时间序列的“加速”“放缓”必须在形状上看得出来。"),
    ("④ 形状矛盾：", "数据元素个数对不上、背景里有像数据的装饰，都算不合格。"),
    ("两位评审：", "GPT-6.1-sol 和 DeepSeek-V4-Pro，独立打分，任何一位发现问题都算不合格，宁严勿松。"),
], size=14.5)
caption(s, 0.6, 6.15, 5.3, "左：原图；右：遮住数字后，评审只能看墙的高度")

# 9 筛选实例
s = slide("一组真实数据，6 稿里自动拦下 3 张", "检验的实际效果 · 各国用电普及率")
picture(s, A / "screening.jpg", 0.6, 1.55, w=12.1, h=4.3)
bullets(s, 0.6, 6.0, 12.2, 1.2, [
    [("拦下的三张都很好看，人扫一眼很难发现问题：", {"bold": True}),
     ("第 1 张南苏丹只有 5.4，灯却有中国那盏的三分之一大；第 3 张右上角多挂了一盏没标注的灯，读者会以为它也是数据。", {})],
], size=14)

# 10 安全
s = slide("工程上踩过的坑：安全审核", "让流程能长期稳定跑")
bullets(s, 0.6, 1.65, 6.4, 5.2, [
    ("事故：", "一张“儿童死亡率”海报的构思里画了儿童，请求被生图服务的安全系统拦截，API 密钥随即被停用，实验中断。"),
    ("对策一 · 规则前置：", "构思和生图提示词里写明，死亡、疾病类主题不画儿童，成人只用远景剪影。"),
    ("对策二 · 预审：", "生图前用 DeepSeek 判断每条提示词的拦截风险，高风险的自动改写，并由程序核对数据没被改丢。"),
    ("对策三 · 熔断：", "只要被拦截一次，立即停止全部生图。"),
], size=15)
rect(s, 7.5, 1.7, 5.25, 4.9, PAPER)
stat(s, 7.9, 2.0, 4.6, "1,000+", "此后生成的海报张数")
stat(s, 7.9, 3.55, 4.6, "0", "再次被安全系统拦截的次数", color=TEAL)
stat(s, 7.9, 5.1, 4.6, "100%", "每次请求都有记录和缓存，重跑不重复收费", color=INK)

# 11 消融
s = slide("对照实验一：到底是哪一步在起作用？", "贡献拆分 · 15 组数据 · 300 张")
picture(s, A / "ablation.png", 0.5, 1.5, w=7.2, h=4.2)
bullets(s, 7.95, 1.6, 5.0, 5.3, [
    ("规则 + 自动筛选贡献最大：", "10% → 77%。只给数据的话，模型几乎每张都自己画坐标刻度、算“约 247 倍”，时间序列 32 张一张都不合格。"),
    ("先写方案再画，没有帮助：", "自由构思 66%，反而不如直接画。"),
    ("参考库套路有帮助：", "同是构思路线，给了套路 66% → 81%，比例误差也最小。"),
    ("美观没有被牺牲：", "四种做法的质量分都在 4.3–4.4（满分 5）。"),
], size=14.5)
caption(s, 0.6, 5.85, 7, "合格率 = 四项检验全过的图占比")

# 12 原始 vs 规则
s = slide("没有规则时，模型最爱犯的错", "贡献拆分 · 典型例子")
picture(s, X / "fig07-raw-vs-direct.jpg", 0.6, 1.5, w=8.4, h=5.1)
bullets(s, 9.3, 1.7, 3.7, 5, [
    ("自画刻度：", "0、50、100……400，看起来很专业，但和画面里的“烟雾”根本对不上。"),
    ("自算倍数：", "“相差约 247 倍”，算得对，但没人让它算，一旦算错就是事故。"),
    ("加了规则以后：", "同一组碳排放数据，干干净净只有给定的 8 个数字。"),
], size=14.5)

# 13 参考库 2.0
s = slide("用户反馈“参考库构思的图太单调”，于是重建参考库", "参考库 2.0")
picture(s, A / "refs.jpg", 0.6, 1.5, w=7.6, h=2.6)
caption(s, 0.6, 4.15, 7.6, "“容器填充”套路的部分来源作品（Information is Beautiful Awards，版权归原作者，仅作研究参考）")
funnel = [("5460", "件入围与长名单作品"), ("2437", "件通过设计感粗筛"), ("260", "件精读，写成思路卡"), ("204", "件美观 ≥4、可读性 ≥3"), ("25", "种设计套路，覆盖 15 种视觉形式")]
for index, (number, label) in enumerate(funnel):
    y = 1.55 + index * 1.02
    rect(s, 8.6, y, 4.3 - index * 0.45, 0.82, TEAL if index < 4 else ACCENT)
    text(s, 8.8, y + 0.12, 1.4, 0.6, number, size=21, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    text(s, 8.6, y + 0.85 - 0.02, 4.4, 0.3, "", size=1)
    text(s, 10.05 - index * 0.0, y + 0.2, 3.0, 0.5, label, size=12, color=RGBColor(0xFF, 0xFF, 0xFF) if index < 2 else INK)
bullets(s, 0.6, 4.6, 7.6, 2.4, [
    ("每个套路包含：", "规则、编码方式、为什么好看、容易踩的坑、来源作品。"),
    ("检索时的多样性约束：", "每组挑 3 种视觉形式互不相同的套路，条形类最多 1 种。"),
    ("用法：", "套路直接写进生图提示词，作为“手法提示”，主体和风格由模型针对新主题重新设计。"),
], size=14)

# 14 检索示例
s = slide("同一组数据，三种套路，三种完全不同的画面", "参考库 2.0 · 检索效果")
picture(s, A / "diversity.jpg", 0.6, 1.5, w=6.0, h=5.0)
picture(s, A / "retrieval.jpg", 6.85, 1.5, w=6.0, h=5.0)
caption(s, 0.6, 6.6, 6.0, "全球人口 1950–2020：地形剖面 / 宽度流向 / 径向周期")
caption(s, 6.85, 6.6, 6.0, "一千克食物的淡水用量：材料化比例物 / 宽度流向 / 容器填充")

# 15 扩大规模
s = slide("对照实验二：扩大到 30 组数据、480 张图", "扩大规模 · 三种做法")
picture(s, A / "scale-pass.png", 0.5, 1.75, w=4.2, h=2.8)
picture(s, A / "scale-bar.png", 4.6, 1.75, w=4.2, h=2.8)
picture(s, A / "scale-forms.png", 8.7, 1.75, w=4.2, h=2.8)
text(s, 0.6, 1.4, 4.2, 0.4, "合格率", size=15, bold=True)
text(s, 4.7, 1.4, 4.2, 0.4, "条形类占比（越低越多样）", size=15, bold=True)
text(s, 8.8, 1.4, 4.2, 0.4, "每组用到的视觉形式种数", size=15, bold=True)
bullets(s, 0.6, 4.85, 12.2, 2.2, [
    ("数据：", "30 组 Our World in Data 真实数据，类别比较、时间序列各 15 组；新增 15 组都是第一次用，没有针对它们调过规则。"),
    ("主方法“直接生图 + 参考库 2.0”综合最好：", "合格率 80.6%，比直接生图高 8 个百分点（逐组配对 Wilcoxon p = 0.044，按修正后的数字核对重判）；"
     "条形类占比从 33% 降到 17.5%，形式种数是直接生图的 1.5 倍。"),
], size=14.5)

# 16 设计感
s = slide("设计感：两位评审意见一致的地方", "扩大规模 · 两两比较")
picture(s, A / "duels.png", 0.5, 1.6, w=6.6, h=3.4)
picture(s, A / "concept-vs-direct.jpg", 7.35, 1.5, w=5.6, h=4.3)
bullets(s, 0.6, 5.15, 6.6, 2.0, [
    ("参考库构思：", "设计感 3 胜 25 负，最单调；评审却在“整体”上偏好它，理由是“像规整的图表，更可信”。"),
    ("加参考库后：", "设计感和直接生图打平（差异不显著），但视觉形式多了一半，没有为了多样牺牲好看。"),
], size=13.5)
caption(s, 7.35, 5.85, 5.6, "人均 GDP、风电：左为参考库构思，右为主方法")

# 17 作品墙
s = slide("系统自动生成、自动筛选出的作品", "成果展示 · 全部是合格图，没有人工修图")
picture(s, A / "gallery-a.jpg", 0.45, 1.45, w=12.45, h=2.85)
picture(s, A / "gallery-b.jpg", 0.45, 4.35, w=12.45, h=2.85)

# 18 修补
s = slide("还做了一轮修补：规则不是越多越好", "对照实验三 · 修补轮")
picture(s, A / "patch-v16.png", 0.5, 1.6, w=5.6, h=3.4)
bullets(s, 6.4, 1.6, 6.5, 5.3, [
    ("做法：", "针对主方法剩下的两类失败，又加了两条规则：禁止画像数据的装饰；时间序列逐段写清落差。同样 30 组、180 张，与旧图逐张配对。"),
    ("结果：", "针对的问题确实少了（形状矛盾 12.2% → 11.1%，趋势没画出 5.0% → 3.3%），但比例误差变大，合格率 80.6% → 77.2%；DeepSeek Pro 判设计感显著变差（8 胜 21 负）。"),
    ("结论：", "提示词塞得越满，模型越拘谨。主方法保持原样。这一轮的价值是确认了“规则 + 筛选”已接近这代生图模型的上限。"),
], size=14.5)

# 19 价值总结
s = slide("流程的价值：四个数说清楚", "总结")
cards = [("10% → 80.6%", "合格率", "只给数据几乎不可用；加上规则、参考库和自动筛选后，十张里八张能直接用"),
         ("30 / 30", "组数据都有成品", "每组画 6 稿，每一组都至少有 1 张合格图，平均 4.8 张"),
         ("33% → 17.5%", "条形类占比", "参考库让画面不再千篇一律，形式种数多 50%，设计感不降"),
         ("0", "次安全拦截", "1,000 多张图，规则前置 + 预审 + 熔断，流程可以长期稳定运行")]
for index, (number, head, body) in enumerate(cards):
    x = 0.6 + (index % 2) * 6.2
    y = 1.6 + (index // 2) * 2.65
    rect(s, x, y, 5.9, 2.35, PAPER)
    text(s, x + 0.35, y + 0.25, 5.3, 0.8, number, size=32, bold=True, color=ACCENT if index != 3 else TEAL)
    text(s, x + 0.35, y + 1.05, 5.3, 0.4, head, size=15, bold=True)
    text(s, x + 0.35, y + 1.5, 5.3, 0.8, body, size=13, color=GREY)

# 20 贡献与局限
s = slide("能说清楚的贡献，和还没解决的问题", "贡献与局限")
text(s, 0.6, 1.5, 6, 0.4, "贡献", size=18, bold=True, color=TEAL)
bullets(s, 0.6, 2.0, 5.9, 5, [
    ("一条全自动、可复现的流程：", "检索 → 预审 → 多稿生成 → 自动检验 → 评审；每次调用有记录，代码运行前冻结。"),
    ("一套检验方法：", "OCR 核数、遮数估比例、趋势检查，能发现“好看但画错”的图。"),
    ("一个从 5460 件作品整理出的套路库：", "实验证明它带来多样性，而且不损失准确和美观。"),
    ("三组对照实验：", "说清楚了规则、构思、参考库各自的贡献，包括没用的那部分。"),
], size=14)
text(s, 6.95, 1.5, 6, 0.4, "局限", size=18, bold=True, color=ACCENT)
bullets(s, 6.95, 2.0, 5.95, 5, [
    ("参考库没有让图“更好看”：", "它的作用是“不单调”，设计感上限主要由生图模型决定。"),
    ("类比还停留在“手法”层面：", "参考作品只以文字套路提供，模型没有真正“看”过原作。"),
    ("评审主要靠 AI：", "两位模型独立评审、研究者抽查一致，但还没有正式的多人盲评。"),
    ("数据形态有限：", "目前只覆盖单一指标的类别比较和时间序列，6–8 个数据点。"),
], size=14)

# 21 下一步
s = slide("下一步计划", "计划")
plans = [("1", "图片级类比", "把检索到的参考作品图片直接交给生图模型做视觉参考，验证“看着优秀作品学”能否突破设计感上限；同时加防抄袭相似度检查。"),
         ("2", "扩展数据形态", "加入占比（部分与整体）、双指标对比、多系列趋势，检验载体规则能否推广。"),
         ("3", "人工评价", "组织多人盲评，验证 AI 评审与人的一致性，补上论文中最关键的证据。"),
         ("4", "整理论文", "突出自动化流程、检验方法和对照实验，明确与 ChartSpark、隐喻设计空间等工作的区别。")]
for index, (number, head, body) in enumerate(plans):
    y = 1.55 + index * 1.33
    rect(s, 0.6, y, 0.75, 0.75, ACCENT if index == 0 else TEAL, shape=MSO_SHAPE.OVAL)
    text(s, 0.6, y + 0.08, 0.75, 0.6, number, size=22, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), align=PP_ALIGN.CENTER)
    text(s, 1.65, y - 0.02, 3.2, 0.5, head, size=18, bold=True)
    text(s, 4.6, y + 0.02, 8.3, 1.1, body, size=14.5, color=INK)

# 22 结束
s = prs.slides.add_slide(BLANK)
page[0] += 1
s.background.fill.solid()
s.background.fill.fore_color.rgb = PAPER
px = right_poster(s, A / "cover-population.png")
text(s, 0.6, 2.6, 7.5, 1.0, "谢谢老师", size=38, bold=True)
text(s, 0.6, 3.7, 6.8, 1.5, ["代码、全部实验记录与文档：", "github.com/Fwlyii/Analogical-Design-Transfer"], size=16, color=GREY)
caption(s, 0.6, 6.75, px - 1.0, "右图为本系统自动生成并通过检验的海报：七十年间全球人口", size=10.5)

# 讲稿写进备注
NOTES = {}
for block in re.split(r"\n## ", (ROOT / "docs/ppt/讲稿.md").read_text(encoding="utf-8"))[1:]:
    head, _, body = block.partition("\n")
    NOTES[int(head.split()[0])] = body.strip()
for number, current in enumerate(prs.slides, 1):
    if number in NOTES:
        current.notes_slide.notes_text_frame.text = NOTES[number]

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(OUT, page[0])
