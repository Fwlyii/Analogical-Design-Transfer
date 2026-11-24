# Analogical Design Transfer：自动生成“场景即数据”的隐喻海报

从优秀的信息设计作品中学习“用意象表达数据”的设计思路，让 AI **自动**为新数据设计并生成**既好看、又能准确读出数据**的隐喻海报。从构思、生图到检查、筛选，全程自动完成。

![我们想要的效果](docs/assets/explainer/fig01-problem.jpg)

同样是“六国孕产妇死亡率”：① 普通图表没有设计感；② 直接让 AI 画，画面好看，但数据画错了；③ 我们的目标是“门槛高度就是死亡率”，好看且读得出数据。

## 从这里开始

| 我想…… | 打开 |
| --- | --- |
| **下载导师汇报 PPT（22 页，含逐页讲稿备注）** | [PPT](docs/ppt/类比设计迁移-阶段汇报.pptx) · [PDF 预览](docs/ppt/类比设计迁移-阶段汇报.pdf) · [讲稿与生成说明](docs/ppt/README.md) |
| **快速学懂整个实验**（网页，带互动小测） | [`pre/index.html`](pre/index.html)（下载后用浏览器打开） |
| 看详细的流程讲解（配图） | [`docs/46-实验流程详解.md`](docs/46-实验流程详解.md) |
| 看汇报稿：思路、结果、下一步 | [`docs/45-工作汇报.md`](docs/45-工作汇报.md) |
| 看最终的对比实验结果 | [`docs/44-ablation-results.md`](docs/44-ablation-results.md) |
| 按阶段浏览全部文档 | [`docs/README.md`](docs/README.md) |

## 一张图看懂流程

![流程图](docs/assets/explainer/fig03-pipeline.png)

- **A. 让它更可能画对**：按数据类型选载体（类别比较用并排元素，时间趋势用台阶、坡道）；AI 构思“场景即数据”的方案；给出比例参照；禁止自加数字；可读性要求。
- **B. 稳定、安全地生成**：生图前做安全预审；每个方案画多稿；一旦被安全系统拦截就熔断。
- **C. 把画错的自动筛掉**：OCR 核对数字 → 遮住数字后由两位 AI 只看形状估大小 → 检查趋势 → 检查形状矛盾。四项全过才算合格。

## 主要结果

15 组真实数据（Our World in Data），约 300 张图，四种做法对比：

![结果](docs/assets/explainer/fig12-results.png)

| 做法 | 说明 | 合格率 |
| --- | --- | --- |
| 原始直接生图 | 只给数据，让 AI “设计成有隐喻的海报” | 10% |
| 规则化直接生图 | 加上我们总结的规则 | 77% |
| 自由构思 | 先由 AI 写方案、挑方案，再生图 | 66% |
| 参考库构思 | 构思时提供从获奖作品总结的 12 种设计套路 | **81%** |

- **规则 + 多稿生成 + 自动筛选贡献最大**：合格率从 10% 提到 77%，质量分没有下降。原始直接生图主要败在自己加坐标刻度和推算数字。
- **参考库有帮助**：在构思路线中，合格率从 66% 提到 81%，比例误差最小。
- **局限**：构思路线还没有胜过规则化直接生图；每组样本较少；评审主要依靠 AI（研究者抽查认为基本一致）。

## 探索过程

整个过程不是一开始就设计好的，而是一路试错、修正得到的。每个阶段的文档都保留在 [`docs/`](docs/README.md) 中。

| 阶段 | 做了什么 | 结果与教训 |
| --- | --- | --- |
| **1. 抽象结构迁移**（11-16） | 把“蒲公英 → 时间”抽象成“单元不可逆地离开”，换成别的意象，由程序画成小图标。迭代 v1—v6 | 流程能跑通，但读者几乎认不出物件，完整合格数始终为 0。**太抽象、画面太小，表达不了隐喻** |
| **2. 隐喻海报**（11-17） | 明确三步：建思路库 → 检索借鉴 → 生成新设计 | 确定产出带真实数据、审美要求高的海报 |
| **3. 摸索画法**（11-18—19） | 程序拼素材、骨架引导重绘、沿轮廓排布、先画后叠；重建参考库：1017 件获奖作品 → 110 件 → 12 种套路 | 总结出主题与数据结合的**四个层次：并列 → 叠加 → 融合 → 替换**。好看的图都是**场景本身在承载数据** |
| **4. 生成 → 检验 → 筛选**（11-20） | 让生图模型直接画“场景即数据”，多稿生成后自动筛选；逐步加入禁止倍数、比例参照、按数据类型选载体等规则 | “门槛”方案 4/4 通过；平行条带画不出“越涨越快”，换成台阶后画出来了 |
| **5. 正式实验与安全**（11-20—21） | 一次请求因“儿童 + 死亡率”画面被安全系统拦截，密钥被停用；之后加入安全规则、预审和熔断。第二评审从 DeepSeek Flash 换成 Pro | 此后 300 多张图没有再被拦截；Pro 的判断与研究者基本一致 |
| **6. 扩大规模与贡献拆分**（11-21—22） | 扩到 15 组数据；补充“原始直接生图”，拆分规则、构思、参考库三部分的贡献 | 见上方“主要结果” |

更早的一次原型（2026-10，参考驱动的类比设计）原样保存在 [`archive/2026-10-prototype/`](archive/2026-10-prototype/)。

## 仓库结构

```text
├── pre/                  学习用网页（index.html，带互动小测）
├── docs/                 全部过程文档，按时间编号；docs/README.md 是索引
│   └── assets/           文档中的图片（explainer/ 为流程示意图）
├── src/
│   ├── chartmeta/        当前方法的核心代码
│   │   ├── screen.py         检验：OCR 数字核对、遮数、趋势检查、比例参照、载体规则
│   │   ├── safety.py         安全规则与生图前预审
│   │   ├── image_api.py      生图接口（带记录与缓存，不重复收费）
│   │   ├── vision_api.py     视觉和语言模型接口
│   │   ├── data.py           读取需求文件
│   │   └── contour.py 等     阶段 3 各种画法的实现
│   └── analogy/          阶段 1 的代码（抽象结构迁移）
├── scripts/              实验脚本
│   ├── formal-pilot.py       正式实验：构思 → 预审 → 生图 → 筛选 → 比较
│   ├── raw-direct.py         原始直接生图对照组
│   ├── ablation-analysis.py  四种做法汇总与两两比较
│   ├── screen-pilot.py       阶段 4 的小规模实验
│   └── build-explainer-figures.py  生成流程示意图
├── tests/                单元测试（pytest）
├── data/
│   ├── chart-briefs/     15 组数据的需求文件（数据、单位、核心信息、来源）
│   └── chart-sources/    Our World in Data 原始数据
├── library/
│   ├── reference-screening/  参考库：思路卡（cards.json）与审阅尺寸参考图
│   └── chart-patterns/       早期手写的设计模式
├── runs/                 每一轮实验的记录：提示词、模型回复、评审、结果、图片预览
│   ├── chart-formal-v11/     扩大规模实验（10 组新数据）
│   ├── chart-raw-v12/        原始直接生图 + 四种做法汇总（ablation.json）
│   ├── chart-formal-v10/     第二次正式实验（原 5 组）
│   └── ……                    更早各轮
├── reports/ reviews/ guide/  阶段 1 的报告、人工复核材料、实现指南
├── config.thuvis.toml    当前使用的接口配置（不含密钥）
└── archive/              早期原型
```

## 如何运行

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[test,chart]"
.venv/bin/python -m pytest -q        # 单元测试，不调用模型
```

调用模型需要接口密钥：放在环境变量 `THUVIS_API_KEY` 中，或写入本地文件 `.secrets/thuvis-api-key`（已加入 `.gitignore`，不会被提交）。

```bash
# 正式实验（示例：两组数据；第二评审为 DeepSeek Pro）
.venv/bin/python scripts/formal-pilot.py --config config.thuvis.toml --execute \
  --out runs/my-run --briefs b-food,b-poverty \
  --reviewers sol=codex/gpt-6.1-sol,dspro=deepseek/deepseek-v4-pro --review-tokens 32000 --review-timeout 600

# 只跑到安全预审，先检查提示词，不生图
.venv/bin/python scripts/formal-pilot.py --config config.thuvis.toml --execute --out runs/my-run --stop-after safety

# 四种做法汇总与示意图（读取已有结果，不调用模型）
.venv/bin/python scripts/ablation-analysis.py
.venv/bin/python scripts/build-explainer-figures.py
```

注意：
- 生图会产生费用。所有请求都有记录，重跑时直接读取缓存，不会重复收费。
- 严格的安全审核可能导致密钥被停用，请保留安全规则、预审和熔断。

## 数据、图片与版权说明

- **数据**：来自 Our World in Data（CC BY 4.0），各需求文件中写明了原始来源和处理方式。
- **生成的海报**：由 `gpt-image-2` 生成。为控制仓库体积，大图已转成预览 JPG（`*.preview.jpg`），原始返回文件（`original.bin`）没有提交。
- **参考作品**：参考库中的作品来自 Information is Beautiful Awards，版权归原作者所有。仓库只保留审阅尺寸的图片和带原作链接的思路卡，仅供研究参考，请勿再分发。
- **没有提交的内容**：本地虚拟环境、密钥、本地模型目录 `runtime/`，以及参考作品的大图和缩略图。

## 参考文献

见 [`docs/references.md`](docs/references.md)。主要包括：Gentner (1983) 结构映射理论；*Unpacking Visual Metaphors in Infographics: A Design Space*（CHI 2026）；Cleveland & McGill (1984) 图形感知；Bateman et al. (2010) *Useful Junk?*；Zheng et al. (2023) *Judging LLM-as-a-Judge*。
