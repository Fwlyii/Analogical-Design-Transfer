# v30：场景素材与视觉修改开发实验

仅两道已知失败开发题；下表为模型代理评价，不是人工盲评。A两素材；B完整素材计划；C复用B增加一次视觉修改。

|任务|方法|版本|数据通过|设计均分|联合通过|
|---|---|---|---|---|---|
|water|direct|original|False|4.425000000000001|False|
|water|a|original|False|3.5|False|
|water|b|original|False|4.125|False|
|water|c|original|True|4.0|True|
|water|b|half_max|False|3.75|False|
|water|b|rotate|False|3.75|False|
|water|c|half_max|True|4.0|True|
|water|c|rotate|True|4.2749999999999995|True|
|wind|direct|original|False|4.375|False|
|wind|a|original|True|4.5|True|
|wind|b|original|False|4.125|False|
|wind|c|original|True|4.75|True|
|wind|b|half_max|True|4.125|True|
|wind|b|rotate|False|4.375|False|
|wind|c|half_max|True|4.25|True|
|wind|c|rotate|True|4.525|True|

图片请求：8；模型请求：26。

复用了v29选中设计和A素材，历史成本未计入本轮新增调用。B/C共用素材；C增加一次视觉修改及必要工程修复。最终评价不触发修改。
