# v5 guide：固定概念的渲染配对实验

目标是检验 v4 的意象识别失败是否与图形表达有关。本轮不重新生成概念，固定 v4 全部十二个候选，每个候选比较两种渲染，共二十四个记录。

## 两组

- template：逐字节复用 v4 的 SVG 与原生48px图片，只在评测图集外增加一致的灰色帧框。
- composition：指定模型为同一概念设计完整固定背景、一个数值单元和五个放置盒。系统按原数值表依次显示单元，位置不重排，图像仍为原生48px。

两组均用新一轮独立上下文看图和判断，完全相同的提示词、像素阈值、物件门控、数值契约和帧框。不能沿用 v4 的分数。构图组增加一次模型调用及更自由的位置与外形设计，因此不是推理预算相等的单因素消融。保留 direct/reference/transfer 的来源标签，仅作追溯，不据此宣称生成方法优劣。

## 修复与评估

1. 每帧外加相同边框，空白零态也清楚显示，不写数字答案，图标本体像素不变。
2. 静态数值关系匿名化为 value-索引，并使用规范数值含义；成长门槛、触发条件与真实不可逆性标为未验证。原角色保存在 role_provenance，不暴露给静态判断器。
3. 构图程序的放置盒必须在画布内、数量与契约一致。使用同一个单元，不得把整组画进一个单元；连通分量及相邻差异检查会暴露部分错误。
4. 具体物件仍须被盲读者自行命名。计数正确不替代物件识别；保持 object_required=true 和原像素阈值。
5. 固定背景中的额外数值单元、场景是否符合原意象以及自然语言一致性仍需逐图审查，自动像素检查不声称覆盖全部语义。

## 执行

```bash
cd /home/wenli/science/Analogy-Based
.venv/bin/python -m pytest -q
.venv/bin/python scripts/audit-experiment.py --freeze --config config.sol-v5.toml --out runs/pilot-sol-v5
.venv/bin/python scripts/paired-render-experiment.py
```

按 `runs/sol-v5-bridge/pending.json` 给独立 `codex/gpt-6.1-sol` 工作上下文分派请求，循环最后一条命令直到24个记录完成、pending为空。compose请求只能看指定请求，不得看旧分数、其他方案和评测图；每个decode_visual请求都要新上下文并实际打开图像，不能读候选说明。recovery也要另开上下文。

输出使用 `runs/pilot-sol-v5` 和 `runs/sol-v5-bridge`；冻结后不修改实现、不补写成功答案。已有 v4 产物只读，签名保存来源文件哈希。

完成后执行：

```bash
.venv/bin/python scripts/audit-experiment.py --paired --config config.sol-v5.toml --out runs/pilot-sol-v5
```

该检查核对源码冻结、v4来源哈希、24条结果、响应schema、空pending、原生48px尺寸、帧框内像素以及模板组与v4逐字节一致性。输出配对画廊、指标JSON、全部小图联系表、留空人工校准表。逐个审查两组图像并记录错误，不修改自动评分。

报告应优先给出物件识别与计数的配对变化（改善、退化、两组均成功、两组均失败），并分别列出渲染和本地门控。小样本、同模型、开放命名及没有真人校准都是限制；公开查新仍未执行，不能声称原创或证明迁移优于其他方法。
