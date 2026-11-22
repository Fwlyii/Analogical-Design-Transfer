# 第一轮类比图表小实验

先查看 `review/overview.png`，再在浏览器打开 `review/index.html` 放大、打分和导出意见。

主结果为五张图：三张塑料产量图，另两张为根据真实参考图提取规则后迁移的食品排放图。流程已运行，当前隐喻关系较弱，不能把好看的图表视为类比迁移已经成功。

详细报告：`../../docs/18-mini-experiment-results.md`。

有效食品结果：`units/b-food-replacement-r3/` 与 `units/b-food-fusion-r2/`。没有修订号的替换分支存在候选编号错位，保留其砖块图用于追溯，未纳入评审页。

`library/` 保存三张规则卡；`references/manifest.json` 保存来源；`calls/` 保存模型调用记录；`evaluations/` 保存不含设计意图输入的读图与评分；`results.json` 汇总有效结果；`implementation-manifest.json` 固定实现、环境和输入哈希。

主页面暂未收集人工评价，模型评分不是审美客观结论。第三方参考图仅保存在本地研究工作区。
