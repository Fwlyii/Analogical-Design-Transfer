# v33 · 从设计思路卡到可换数据的三维海报

2026-12-12　｜　单题历史回放和新建模　｜　各国电力中的可再生能源份额

![设计稿、代码重建、换数](comparison.jpg)

[历史原稿](../chart-formal-v11/images/b-renew-library1-r1/raw.preview.jpg) · [重建大图](base-poster.png) · [模拟换数](swap-poster.png) · [Blender 工程](cables.blend) · [文字图层](base-type.svg) · [完整证据链](trace.json) · [检查结果](checks.json)

## v32 用到了哪些创意环节

[早期流程](../../docs/46-实验流程详解.md)中，参考库组接收全部 12 种手法，再构思和匿名排序。这里没有单独的向量检索步骤。[v29 脚本](../../scripts/scene-data-v29.py)使用另一套 [25 种手法的快照](../scene-data-v29/electricity/source/patterns.json)，在 SPECS 里预先指定场景与手法。[v32 提示](../scene-design-v32/prompts.json)又把物件、隐喻和映射直接告诉了生图模型。模型仍规划了构图、材质和光影。三题各生成一稿，未重跑多方案构思和匿名评选。

| v32 主题 | v29 已指定的核心决定 | v29 代表作品 ID 能在早期 136 张卡中找到的数量 |
|---|---|---:|
| 用水 | filled-container，水位承载取水量 | 2 / 4 |
| 用电 | object-bars，灯杆承载普及率 | 0 / 4 |
| 风电 | terrain-profile，地形高度承载发电量 | 1 / 4 |

[核查程序](trace.py)逐题比对了标签、数值和手法 ID。两个库的 ID 交集不足以证明它们的生成谱系，尤其不能把早期 12 种手法直接称为 v32 的上游。

## 这次如何接通

1. **原作到关系。** 仓库[目录](../../library/reference-screening/catalog.json)收录 1,017 件作品，[思路卡](../../library/reference-screening/cards.json)有 136 张。[历史归纳请求](../chart-figurative-v3/calls/patterns.json)实际送入 110 张卡，输出 [12 种手法](../chart-figurative-v3/patterns.json)。核对了全部 110 张卡的可迁移规则。从 [Data Cuisine 的提取记录](../../library/reference-screening/card-calls/iib-1681.json)能看到同规格杯子里不同液位的规则。它与沙漏、日食、人物、矿车共五张卡一起出现在 semantic-fill-level 的代表作品中。
2. **关系到新场景。** [参考库构思](../chart-formal-v11/calls/b-renew-library.json)和[自由构思](../chart-formal-v11/calls/b-renew-free.json)各六个。按 v11 种子重建打乱顺序，核对[匿名排名请求](../chart-formal-v11/calls/b-renew-rank.json)中的全部 12 个方案及选中记录。为了检验参考来源，本次取参考库组第一名 P3，位列总榜第二。纵向观察窗代替了容器，青蓝色高度代替了液位。窗高统一代表 100%，电缆粗细不随数据改变。
3. **构想到生图设计。** 对照[任务记录](../chart-formal-v11/jobs.json)核实 P3 的场景和六项输入。三稿均通过[历史检查](../chart-formal-v11/results.json)，历史质量分依次为 3.75、3.5、3.5。本次按通过后质量最高的规则选择 r1。原稿只供看图设计和拼接对照，场景渲染与排版都不读取它。
4. **设计到代码。** Codex 读图后编写[布局参数](layout.json)和[本题专用三维程序](build.py)。保留正视图、并列电缆、金属接头、铭牌和双色窗。改为方图，增加图例及年份，省略原稿地面反射。255 个网格，六个原值绑定。正交投影下，填充高度等于观察窗高乘以该国占比。用端点检查电缆与上下横架接触、填充底部对齐、上沿不越界。没有进行任意视角或全部网格的碰撞验证。
5. **结果回到参数。** [试渲染](pilot.png)中前四块铭牌中心采样区域全白。针对这次发现编写了[反馈规则](feedback.py)，任一铭牌中心超过 20% 的像素三个通道都大于 249，就把三盏灯的功率调至初始的 42%，然后重新渲染。修订后六块采样区这一比例都为零。试稿和终稿采样数与分辨率也有变化。规则仅处理本题过曝，最终检查若失败就停止。
6. **编辑后重测。** [排版和验证程序](poster.py)在最终 PNG 内按已知观察窗位置读取中央 30 列，按青蓝色阈值逐行计数。原值平均绝对误差 0.044 个百分点，模拟换数 0.022 个百分点。换数中 0% 和 100% 分别无填充和完全填充。几何最大误差小于 0.001 个百分点。这项检查依赖已知颜色与位置，不能替代遮数盲读或独立用户评审。

## 研究边界与下一轮

历史数据取自 [v11 输入快照](../chart-formal-v11/implementation/data/b-renew.csv)，沙特为 2024 年，其他为 2025 年，未核查最新统计。建库、构思、排名与生图沿用当时的记录，本轮没有调用生成模型重新采样。前端设计稿到三维实现的转译由 Codex 针对 P3 完成。脚本能回放这一题，新题还需要新的场景程序。

[总榜第一的 P11](../chart-formal-v11/concepts/b-renew.json)来自自由构思，同样使用电缆，采用俯视护套长度。v11 的 10 个任务中，4 个总榜第一来自参考库组，6 个来自自由组。这是构思排名，不能解释成最终海报的胜率。下一轮应固定数据、候选预算、执行预算与评审方法，让两组各自优胜的构想都进入三维执行。评审需分别检验创新性、参考关系保留、设计稿还原度、空间合理性、遮数读数与换数成功率。用同一设计稿分别做二维和三维执行，才能区分参考库和三维建模的作用。

## 复现与修改

在完整仓库的本目录使用 Python 3.11 和 [v32 的依赖](../scene-design-v32/requirements.txt)。本例复用 [stage.py](../scene-design-v32/stage.py) 及仓库字体。请在工作副本运行，脚本会覆盖本目录的重建产物。

```sh
python -m pip install -r ../scene-design-v32/requirements.txt
python replay.py
```

先回放历史记录，再做试渲染、曝光反馈、正式渲染、模拟换数、文字排版与检查。直接用 Blender 打开 cables.blend 可以编辑三维主体与背景。文字保存在独立 SVG，导出 PNG 使用相同文字参数。要改数值，修改 input.json 内六个 value，保持 0 至 100，运行 `python replay.py --keep-input`。默认运行会从历史 CSV 恢复原始输入。切换主题或设计稿时须重写场景适配程序。Blender 报过扩展缓存目录写入失败，工程保存与重新打开均成功。
