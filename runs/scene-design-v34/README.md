# v34 · 六个新场景，六种数据读法

2026-12-12　｜　参考库 → 生图设计 → 三维代码 → 换数和回读

![六张原值结果](six.jpg)

[六张换数结果](edits.jpg) · [前三题对照](compare1.jpg) · [后三题对照](compare2.jpg) · [离线对照页](index.html) · [参考库关联](lineage.json) · [原值、来源与提示词](tasks.json) · [验证记录](checks.json)

## 实验设计

选择六种此前在仓库实验题目、任务目录和已检查的历史输入中未找到的主题与编码组合。查重范围是已归档的任务记录，不能排除个别旧图中存在相似装饰，也不主张这些意象在设计史上首次出现。

1. **从库里选关系。** 沿用 v3 的 [12 种设计手法](../chart-figurative-v3/patterns.json) 及[思路卡](../../library/reference-screening/cards.json)。Codex 阅读规则后，为每题选一个手法和两张代表卡，记录放弃的方案与迁移取舍。[prepare.py](prepare.py) 回查每个 ID 的归属、保留状态、原始归纳请求及手法输出，用 SHA-256 记录来源。手法选择由本次会话完成，没有重跑建库和匿名评选。
2. **用图像模型做设计。** 用内置 imagegen 按 [tasks.json](tasks.json) 中的六条提示各生成一张全新设计稿。题材、主要编码和部分风格在提示中预先给定，生图模型具体安排画面、材质、光影、标牌与装饰。未把参考原作当作图片输入。设计稿仅用于视觉策划，原稿中的图形比例或数字可能有误。
3. **用代码重建。** Codex 看图后逐题写场景程序，使用 Blender 4.3 Cycles、正交相机、程序化纹理和独立文字层。试稿用于检查布局、对比度和投影，再重渲染。场景与文字程序不读取设计稿位图。重新打开六个工程均未发现外部图片贴图。字体由仓库提供。原值图 1440 × 1440、10 采样，模拟图 840 × 840、4 采样。
4. **反馈与编辑。** 海洋图拉回错误的深度差，雨花留出标题间距并收窄花瓣，钟表缩短指针以让出数字刻度。对六题分别更换数值后重新执行，不再次生图。用 [check.py](check.py) 重开原值工程，核对局部空间关系、绑定及数值。原值和模拟图均按同一相机额外渲染物体编号通道，检查数据载体投影和排版框。

| 主题 | 设计迁移与重建 | 代码、原图和工程 |
|---|---|---|
| 木星的四位旅伴 | iib-197、915。统一尺度 → 金属天文台上的四个悬球。吊线终点跟随球面，木星与轨道仅为示意。 | [程序](moons_scene.py) · [成图](moons/base-poster.jpg) · [工程](moons/scene.blend) |
| 潜入五洋深处 | iib-3734、4001。立体剖面 → 五条同海面起算的垂线，读到黄色探测器中心。背景海床仅作装饰。 | [程序](deep_scene.py) · [成图](deep/base-poster.jpg) · [工程](deep/scene.blend) |
| 音阶的长度 | iib-4192、301。延展主体 → 管口齐平，管底按理论长度移动，保留红底、流苏、嵌金花纹。 | [程序](flute_scene.py) · [成图](flute/base-poster.jpg) · [工程](flute/scene.blend) |
| 东京的雨季 | iib-550、5733。多部件编码 → 十二枚立体折纸花瓣，从花心金边量至瓣尖。细引线只连接文字。 | [程序](rain_scene.py) · [成图](rain/base-poster.jpg) · [工程](rain/scene.blend) |
| 六十六座大满贯 | iib-7088、3793。具象单位阵列 → 1 球 1 冠。球缝、球网和场线分开建模，空位留空心环。 | [程序](tennis_scene.py) · [成图](tennis/base-poster.jpg) · [工程](tennis/scene.blend) |
| 同一刻，四座城 | iib-2123、39。原生环形坐标 → 车站的四座机械钟，时针包含分钟引起的偏转，24 小时数字补足昼夜。 | [程序](clocks_scene.py) · [成图](clocks/base-poster.jpg) · [工程](clocks/scene.blend) |

## 成图与换数对照

左侧是新生成的设计稿，中间是程序按原值重建的结果，右侧是同一程序的模拟数据实验。

![天文、海洋、排箫](compare1.jpg)
![降水、网球、时区](compare2.jpg)

最值得放大看的是五洋图。印度洋与南大洋相差 245 米，按海报量程，1440 像素图上两个探测器的中心应该只差约 18 像素。设计稿把二者拉开得过远。程序按深度重算后，两者几乎齐平。代价是手工重建的海底层次和光线弱于原稿。世界钟也简化了原稿车站中的人群、列车与建筑细节。

| 投影测量 | 原值最大绝对误差 | 换数最大绝对误差 | 换数方法 |
|---|---:|---:|---|
| 球体水平直径 | 7 千米 | 21 千米 | 数值逆序 |
| 海面至探测器中心 | 3.32 米 | 6.69 米 | 数值逆序 |
| 管口至管底 | 0.014 厘米 | 0.027 厘米 | 数值逆序 |
| 金边至花瓣尖 | 0.602 毫米以内 | 0.411 毫米以内 | 月份数值左移两位 |
| 球位占用数量 | 0 个 | 0 个 | 0、13、24 |
| 指针角度 | 0.238° | 0.059° | 统一增加 157 分钟 |

数字来自物体编号通道，包含像素取整影响。时钟按两个指针较大的角度误差统计。文字检查读取绘制参数和包围盒。没有做最终 JPEG 的独立 OCR、人工遮数盲读、完整物理碰撞检测或美观度盲评。本轮验证六种可编辑场景的可行性，不能单独证明参考库提升美感或三维优于二维。六个场景的转译和视觉反馈依赖 Codex 逐题编写与审看，新题仍需适配。

## 数据与计算依据

- [NASA/JPL 卫星物理参数](https://ssd.jpl.nasa.gov/sats/phys_par/) 中木卫一至四的平均半径乘二，四舍五入到整数千米。
- [英国地质调查局 Five Deeps 2021](https://www.bgs.ac.uk/news/deepest-points-of-the-indian-ocean-and-southern-ocean-revealed/) 公布的多波束测深结果。按此次研究口径展示。
- [OpenStax 单端封闭管](https://charma.uprm.edu/~mendez/Lectures/OpenStax_v1/v1_ed0_openstax_17.pdf#page=28) 与[十二平均律](https://phys.unsw.edu.au/music/people/publications/Fletcher1993a.pdf#page=7)。设 A4 为 440 Hz，C4 到 C5 的大调音级半音数为 0、2、4、5、7、9、11、12。用 343 / (4f) 米计算理论有效长度，取一位小数厘米。没有进行真实乐器测量。
- [日本气象厅东京站](https://www.data.jma.go.jp/stats/en/normal/normal.html) 1991–2020 各月降水量常年值。
- [ATP Tour 历史统计](https://www.atptour.com/en/news/grand-slams-tournaments-records-stats) 从 2003 年温网到 2023 年美网的三人男单冠军数。
- [同日时区对照](https://www.timeanddate.com/worldclock/converted.html?iso=20250126T020000&p1=179&p2=248&p3=136&p4=137&p5=240&p6=102)。用 Python zoneinfo 将 2025-01-26 07:18 UTC 转为纽约、伦敦、东京、悉尼时间。输入为当地午夜后经过的分钟数。

## 编辑和复现

在本目录工作副本中使用 Python 3.11。打开各题 scene.blend 查看几何和材质，排版另存为 base-type.svg。相机画面不含文字，SVG 需要相应 Noto CJK 字体。修改数据请编辑各题 input.json 的 values 并按需调整标题、单位和来源。修改场景请编辑对应的 *_scene.py。重建会覆盖同名产物及 Blender 工程，手动调整的工程请另存。

```sh
python -m pip install -r requirements.txt
python render.py rain --modes base
python poster.py rain
```

上例只重建降水图。完整基线可按以下顺序执行。prepare.py 会从冻结任务重新写入所有 input.json，保留自定义输入时请跳过。脚本依赖仓库已有的 stage.py、字体和参考记录。已保留设计原图，无需生成接口。

```sh
python prepare.py
python render.py
python check.py
python gallery.py
```

沿用原类别数量与顺序。卫星直径支持 241–5615 千米，深度 2232–11445 米，管长 16–33 厘米，降水量 2–249 毫米，网球每组 0–24 个整数，钟表 0–1439 整分钟。边界为画幅和布局所限，未遍历全部取值。极端组合和更长的文字可能需要重新排版。Blender 运行时报告过用户扩展缓存写入权限警告，渲染及工程重开均完成。
