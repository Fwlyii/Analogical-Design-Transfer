# v28 扩展复现与直接生图对照

本轮沿用 Editable Visual Design 的构想→独立素材→模型生成原生HTML/CSS→渲染反馈机制；复用作者去底与编辑器。4个预先固定的新合成图标计数任务，4种风格。它是论文机制的适配复现与新对照实验，不是论文原有量化基准复现。

**本轮结论：素材生成＋模型代码拼装机制在4题原始输入上跑通，但没有观察到优于直接生图的静态正确率。** 两边首轮均4/4正确，全部直接候选12/12正确；拼装设计代理均分4.75，直接生图5.00。代码的可编辑交付有明确验证，但换数据布局只有3/4成功。

12张直接图的四项设计评分全部为5，评价存在明显天花板效应；分数差异不是人类审美结论。非盲目视发现阅读题丢失弯曲做旧字形，森林题简化了植物边饰与纸张质感，与这两题的代理降分方向一致。样本与任务难度不足以证明统计优越或审美非劣效。

## 主要结果（模型代理评价）

|条件|严格正确|设计≥4|正确且设计≥4|设计均分/5|评价缺失|
|---|---:|---:|---:|---:|---:|
|hybrid|4/4|4/4|4/4|4.750 (4张)|0|
|direct_first|4/4|4/4|4/4|5.000 (4张)|0|
|direct_all|12/12|12/12|12/12|5.000 (12张)|0|
|direct_best3_oracle|4/4|4/4|4/4|5.000 (4张)|0|

strict_correct要求可见图标数量、数字标签、必要文字全部正确且没有主体不完整/文字遮挡。缺失或不确定不计成功。设计分为构图、风格、融合、吸引力四项均分。D-best3是使用同一最终评价器的事后择优上界，不能当成无需评价成本的真实部署策略。

## 全部候选

|任务|条件|像素数/印刷数（类别顺序）|正确类别|严格正确|设计均分|联合成功|
|---|---|---|---:|---|---:|---|
|energy|direct0|Solar 9/9; Wind 5/5|2/2|True|5.0|True|
|energy|direct1|Solar 9/9; Wind 5/5|2/2|True|5.0|True|
|energy|direct2|Solar 9/9; Wind 5/5|2/2|True|5.0|True|
|energy|hybrid|Solar 9/9; Wind 5/5|2/2|True|5.0|True|
|commute|direct0|Bikes 7/7; Buses 3/3|2/2|True|5.0|True|
|commute|direct1|Bikes 7/7; Buses 3/3|2/2|True|5.0|True|
|commute|direct2|Bikes 7/7; Buses 3/3|2/2|True|5.0|True|
|commute|hybrid|Bikes 7/7; Buses 3/3|2/2|True|5.0|True|
|reading|direct0|Books 5/5; Cups 8/8|2/2|True|5.0|True|
|reading|direct1|Books 5/5; Cups 8/8|2/2|True|5.0|True|
|reading|direct2|Books 5/5; Cups 8/8|2/2|True|5.0|True|
|reading|hybrid|Books 5/5; Cups 8/8|2/2|True|4.5|True|
|forest|direct0|Foxes 4/4; Owls 9/9|2/2|True|5.0|True|
|forest|direct1|Foxes 4/4; Owls 9/9|2/2|True|5.0|True|
|forest|direct2|Foxes 4/4; Owls 9/9|2/2|True|5.0|True|
|forest|hybrid|Foxes 4/4; Owls 9/9|2/2|True|4.5|True|

## 工程与反事实

|任务|修订|最终DOM|换数据DOM|换数据目视通过|HTML/PNG重放|源素材像素保留|编辑器接入|
|---|---|---|---|---|---|---|---|
|energy|False|True|True|True|True/True|14/14|True|
|commute|True|True|True|True|True/False|10/10|True|
|reading|False|True|True|True|True/True|13/13|True|
|forest|False|True|True|False|True/True|4/13|True|

素材追溯比较的是内嵌PNG去透明边后的RGBA，不是浏览器缩放/滤镜后的最终像素。合计41/50个实例的源RGBA完全一致；森林9只猫头鹰复用的素材被模型程序额外去绿，改变了4个有可见alpha的边缘像素，因此这9个实例的严格相等检查为False。它们仍来自独立生成的同一猫头鹰素材，但没有完全遵守提示中的素材不改动要求。四份设计程序均与模型返回源码逐字一致，未人工修补。

反事实助手目视成功3/4。森林题变为Foxes 9 / Owls 4后，新增狐狸第二排覆盖Owls标题和猫头鹰；虽然DOM计数通过，实际布局失败。这是DOM可见性抽样漏检，不得将其记作成功。没有在看到反事实结果后追加模型修补或修改设计源码。

通勤题原输入HTML字节重放一致，PNG有585个像素的微小差异，最大单通道差2/255；该项严格字节重放仍记False。其他三题HTML和PNG均字节一致。

通勤的预定一次修订源于4个装饰层越界，首稿数据主体和文字本来正确；不要把它描述成修好了计数错误。

编辑器初次接入在通勤题失败：作者脚本使用只匹配双引号属性的正则，模型合法HTML使用单引号。另建editor-adapter副本，仅规范3种属性引号；原源码/成品保留。适配图与原有replay图PNG字节一致，DOM诊断完全一致，无额外API调用。与首张PNG严格相等的初次适配检查曾失败，这个诊断过程记录在editor-recovery.json。

编辑器交互测试见editor-smoke.json：双击改字、拖动、导出检查。初版测试错误地按Escape取消编辑，导致改字/导出误报；按作者Enter提交语义修正，初次结果保留在editor-smoke-first-attempt.json。测试操作只发生在临时浏览器上下文，未改写最终成品。

原输入重放/数值互换是代码工程验证，不计作新独立样本；编辑器交互成功也不能代替换数据布局验证。

## 调用、完整性与失败

实际请求：20次生图、29次VLM，共49次；预算上限20/32/52，符合预算：True。已记录total_tokens合计233808，缺失usage记录0条；账单价格未知，不推算美元费用。

生图均无参考图输入。原图实际尺寸见summary.json；45张预览全部满足尺寸与字节上限：True。冻结66份文件，哈希差异：[]；v27历史冻结文件差异：[]。

远程调用前7项评价器测试通过（隐藏、透明、遮挡、缺失图片、错误数量、正常图片、像素观察不确定性）；森林反事实同时暴露出已有测试未涵盖的部分遮挡情形。
- energy：{"failures": []}
- commute：{"failures": [{"stage": "hybrid", "error": "Command '['/tmp/eleme-tools/node-v22.16.0-linux-x64/bin/node', '/home/wenli/science/Analogical-Design-Transfer/runs/editable-design-v27/upstream/skills/editable-design/scripts/wire-editor.mjs', '/home/wenli/science/Analogical-Design-Transfer/runs/editable-design-v28/commute/revised/output/index.html']' returned non-zero exit status 1."}]}
- reading：{"failures": []}
- forest：{"failures": []}

## 结论边界

只有4个任务、两类别的整数图标计数，不能推广到连续几何图表、复杂多类别版式或长篇中文设计。生成器与评价器使用同一VLM服务别名，未做独立人类盲评；设计评分和联合成功只能作为模型代理信号，不证明审美非劣效。

主要H-vs-D1比较中，D1同时是H的构想，存在共享输入。H与D-best3均计3次生图，但H另有规划、生成代码、反馈和可能修补的VLM预算，故不等总计算/费用。全部直接图12张也不是12个独立任务，统计单位是4个任务。

论文案例支持的是高质量栅格素材与可编辑代码的结合，未提供可直接照搬的统计胜率。本报告应根据实际正确率与设计变化判断是否出现权衡，不能为了预期贡献把直接生图的正确案例排除。

## 复查入口

- review.html：一次显示一张有限尺寸预览，可切换全部候选与反事实。
- summary.json：逐图评分、调用账本、冻结哈希、工程诊断。
- manifest.json：调用前协议及任务快照。
- 各任务calls/：完整原始响应；evaluation-*.json：冻结评分规则的结果。
- assistant-visual-audit.json：如存在，为助手非盲视觉复核，不覆盖模型原始结果。
- 各任务选中输出目录的editor.html：作者编辑器；index.html：静态独立成品。
