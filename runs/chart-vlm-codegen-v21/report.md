# v21：VLM 动态编程小规模验证

日期：2026-11-30。两例存档设计，新流程试验，不代表泛化结论。

先读[结果解读](interpretation.md)；[图片对照](review.html)；[模型生成代码入口](README.md)。

A=原始生图；B=数据与要求→VLM代码；C=相同输入加A参考图→VLM代码。B/C均各一次初稿和一次看图修订。没有人工修改模型输出的绘图代码。

## 最终图片遮数估读

| 样例 | 组别 | 最终版本 | MAE（百分点，越低越好） |
|---|---|---|---|
| b-landuse-directlib1-r1 | A | 存档原图 | 缺失/不可用 |
| b-landuse-directlib1-r1 | B | refined | 2.34 |
| b-landuse-directlib1-r1 | C | refined | 缺失/不可用 |
| b-wind-directlib1-r1 | A | 存档原图 | 6.06 |
| b-wind-directlib1-r1 | B | refined | 缺失/不可用 |
| b-wind-directlib1-r1 | C | refined | 0.64 |

MAE来自单次独立模型估读，缺失/泄漏不算通过；程序自报几何不作最终准确性证据。

## 外观配对预评

以下保留模型原始判断，不等于最终结论。风电BC评审把“二十年”误读为“三十年”；其偏好理由不可靠，详见[evaluation-audit.json](evaluation-audit.json)。

- b-landuse-directlib1-r1 AC: completed; 偏好 C。
  图2更适合传达该数据：条形长度与数值标签清晰，能直接突出羊肉和牛肉远超其他食物；图1虽有强隐喻与美观性，但图形面积比较不如条形图可靠。
- b-landuse-directlib1-r1 BC: completed; 偏好 C。
  综合来看，图1的副标题明确点出牛肉/羊肉的土地占用远超其他食物，数值、单位和来源清晰，更适合传达该数据任务。图2隐喻感更强，但同色柱体未突出关键对比，且豆腐柱过短影响几何可读性。
- b-wind-directlib1-r1 AC: completed; 偏好 C。
  两图标注数值均与真实数据一致。图1更适合核心数据传达，画面干扰较少；图2隐喻更强但装饰元素与数据区域竞争注意力，因此整体偏好图1。
- b-wind-directlib1-r1 BC: completed; 偏好 B。
  两图数值标签均与真实数据一致；图2的“三十年”文案和面积图可比性问题是主要缺陷，因此更适合传达该数据的是图1。

## 调用与限制

```json
{
  "generation": {
    "total": 8,
    "completed": 8,
    "states": [
      "completed",
      "completed",
      "completed",
      "completed",
      "completed",
      "completed",
      "completed",
      "completed"
    ],
    "offline_recovered": 1,
    "calls_with_usage": 7,
    "latency_s": 893.9,
    "reported_total_tokens": 90721
  },
  "review": {
    "total": 10,
    "completed": 8,
    "states": [
      "outcome_uncertain",
      "completed",
      "completed",
      "completed",
      "rejected",
      "completed",
      "completed",
      "completed",
      "completed",
      "completed"
    ],
    "offline_recovered": 0,
    "calls_with_usage": 8,
    "latency_s": 1615.66,
    "reported_total_tokens": 56257
  }
}
```

首次与修订稿、全部代码、提示词、模型说明、执行日志和评审失败均保留。查看各样例B/C的selection.json确认是否回退。
两例为有目的选择的既有设计；未收集人工盲评。本次两例C均自行选择完整重绘、未复用原图像素，素材提取和组合的效果尚未检验；历史A与B/C总成本不等。
风电原图1199×1312，B/C统一1024×1536，A/C外观差异还受画幅影响。
8份程序中1份由已保存的HTTP200回答离线恢复结构；没有修改代码或重发请求。生成token用量只覆盖7/8次，评审用量只覆盖收到正常回答的8/10次，不是完整账单。
剩余评审的输出额度在出现明确推理token耗尽错误后提高至12000。见[恢复说明](recovery/README.md)，原始失败记录和初始实现均保留。
