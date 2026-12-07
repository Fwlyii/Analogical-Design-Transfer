# 素材生成与代码拼装：核对记录

2026-12-03。本轮实际读取论文HTML正文、作者GitHub仓库及脚本。网页搜索工具未返回可引用结果；通过arXiv和GitHub API取得的一手资料另存本目录及../upstream，不把搜索摘要当作证据。

| 工作 | 原文对应机制 | 本轮取舍 |
| --- | --- | --- |
| Editable Visual Design，arXiv:2609.04034v2 | §2.1–2.4：生成想象中的整图→VLM读取视觉方向→按需单独生成素材→原生HTML/CSS拼装→浏览器检查和看图修订。§2.3明确独立生成素材，不裁切构想图像素；支持透明输出或绿幕去底。 | 最贴近当前目标，先复现它。完整方法不要求生图API必须接收参考图片；共享文字风格的变体需披露可能不一致。 |
| DesignAsCode: Bridging Structural Editability and Visual Fidelity in Graphic Design Generation，arXiv:2602.17690v2 | §3.2–3.4：经过训练的语义规划器→按层提示检索/生成素材→多模态模型生成HTML/CSS→图像编辑目标引导代码修订。 | 证实组合思路已有研究；完整方法涉及规划器训练和图像编辑，不作为本轮能直接原样跑通的基线。 |
| ChartGalaxy，本项目v26固定公开实现 | 公开生成脚本可生成标题和主题装饰，最终图表变体/布局合成仍为Coming Soon。 | 已做机制重建；不继续把装饰素材+手写通用柱图当作多素材自主拼装的充分复现。 |

## 一手资料

- Editable Visual Design正文：`https://arxiv.org/html/2609.04034v2`，缓存editable-paper.html与editable-paper.txt。
- 作者仓库：`https://github.com/yejy53/Editable-Design`，commit `fadd9d99e4bc93be5a73d36db9f1cd0a312b1815`，commit.json记录该提交。
- 实际复用：skills/editable-design/scripts/remove-chroma-key.py、wire-editor.mjs及编辑器运行时；作者许可证随源文件保存。
- DesignAsCode正文：`https://arxiv.org/html/2602.17690v2`，缓存designascode-paper.html与designascode-paper.txt。
- DesignAsCode论文给出的项目页：`https://liuziyuan1109.github.io/design-as-code/`；本轮不据此宣称其完整权重/代码均可用。

## 证据强度

Editable Visual Design §5明确以案例而非审美分数呈现效果，视觉检查使用VLM判断，且指出模型能力与素材分离质量的限制。因此它是可复现的工程路线来源，不是“代码比纯生图更美观”的统计证据。DesignAsCode有自身实验设置，但没有在本项目重跑，不迁移其指标到本轮。

用户的“先让模型生成素材，再让代码拼装”已有直接相关研究。后续贡献不能仅停留在这种组合，应另验证数据驱动的可编辑素材、变换约束、反事实重绘，以及最终图中的正确性与设计质量。

## 本轮复现边界

只固定一个合成数量编码图。两类素材分别文字生成；构想图仅给规划VLM，不输入生图API，不提取其像素作为素材。代码由VLM生成Python生成器，生成器输出原生HTML/CSS；这层数据驱动生成器是为反事实检查增加的适配。模型名称及宿主工具与作者原设置不同，采用项目现有模型接口。

保留作者去底与编辑器组件，浏览器检查使用本地Playwright以限制网络和脚本。没有训练、没有全基准、没有人类盲评，也不把构想图作为预算匹配的纯生图基线。实际结果和所有失败见../report.md。
