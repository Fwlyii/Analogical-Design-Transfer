# v29 场景数据三组开发实验

六例固定历史任务；数据和设计均为模型代理检查，尚无人类盲评。缺评保持未知，不冒充已评失败或成功。

|任务|方法|数据通过|设计均分|联合通过|比例MAE|
|---|---|---|---|---|---|
|electricity|direct|False|4.4|False|2.483333333333336|
|electricity|free|False|—|False|—|
|electricity|contract|True|4.199999999999999|True|0.11161137440758317|
|wealth|direct|False|4.25|False|3.128487661653814|
|wealth|free|False|—|False|—|
|wealth|contract|False|—|False|—|
|water|direct|False|4.5|False|3.7083155534389554|
|water|free|True|4.0|True|0.048098043980258735|
|water|contract|True|4.0|True|0.2578806531106655|
|renewables|direct|True|4.5|True|1.0852110852110837|
|renewables|free|True|4.25|True|0.1253831850846743|
|renewables|contract|True|4.25|True|0.46657046657046375|
|wind|direct|False|4.525|False|0.5664104810074113|
|wind|free|True|3.875|False|0.1314867648051854|
|wind|contract|True|3.625|False|0.1123093831570277|
|plastic|direct|False|4.125|False|5.238898619410674|
|plastic|free|False|3.875|False|0.06641960098561346|
|plastic|contract|True|4.0|False|0.06628515212592258|

## 换数据

|任务|方法|变化|联合通过|
|---|---|---|---|
|electricity|free|half_max|未知|
|electricity|free|rotate|未知|
|electricity|contract|half_max|False|
|electricity|contract|rotate|False|
|wealth|free|half_max|未知|
|wealth|free|rotate|未知|
|wealth|contract|half_max|未知|
|wealth|contract|rotate|未知|
|water|free|half_max|True|
|water|free|rotate|True|
|water|contract|half_max|False|
|water|contract|rotate|True|
|renewables|free|half_max|True|
|renewables|free|rotate|True|
|renewables|contract|half_max|False|
|renewables|contract|rotate|True|
|wind|free|half_max|False|
|wind|free|rotate|False|
|wind|contract|half_max|False|
|wind|contract|rotate|True|
|plastic|free|half_max|False|
|plastic|free|rotate|False|
|plastic|contract|half_max|False|
|plastic|contract|rotate|True|

记录请求100；图片24，VLM76。

原始观测/候选/失败均保留；最终评价不能触发修订。F/C共享规划产生的资产，比较只识别显式部件规则交给代码模型的增量。D含两张候选的自动选择；所有组成本分别报告。

程序导出的scene.json仅是自报；本报告端点为模型从未遮数字的最终预览估测，存在印刷数字暗示与量测误差。结论必须结合逐图检查。
