# 类比迁移真实模型试验

|方法|请求/生成|输入规则有效|盲读输入|数值读对|数值关系还原|叙事关系还原|过程检查|渲染通过|本地全部通过|判定与词面分歧|推理请求|
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
|direct|4/4|4|image|4/4|0.50|0.33|4|3|1|4|16|
|transfer|4/4|4|image|4/4|0.50|—|4|4|2|4|18|
|reference|4/4|2|image|4/4|0.38|0.00|4|2|0|4|16|

- Small single-model pilot; the same requested model generates, decodes and judges in separate contexts.
- Character n-gram distance is a lexical proxy, not a semantic originality score.
- No online image collection, public novelty search or human study in this run; see decode_inputs for whether images were read.
- Relation recovery compares different self-declared mappings; primary-element decoding is more comparable across methods.
- Automatic decoder, judge and lexical guard can disagree; these scores require calibration against human labels.
- Accepted fractions include selection and method-specific structure constraints; they do not prove transfer causes improvement.
- Session inference is stage-batched; temperature, sampling seed, token usage and API billing are not exposed. model_calls counts consumed logical responses, not billed API calls.

所有候选（含失败项）见 [gallery.html](gallery.html)。指标原始数据见 metrics.json；人工校准表见 calibration.csv。
