# 类比迁移真实模型试验

|方法|请求/生成|输入规则有效|主元素命中（词面检查/模型判定）|关系还原均值|数值渲染通过|本地全部通过|记录的推理请求|
|---|---:|---:|---:|---:|---:|---:|---:|
|direct|4/4|4|1/4；4/4|0.79|4|0|16|
|transfer|4/4|4|3/4；4/4|0.50|4|0|16|
|reference|4/4|4|3/4；4/4|0.58|2|0|16|

- Small single-model pilot; the same requested model generates, decodes and judges in separate contexts.
- Character n-gram distance is a lexical proxy, not a semantic originality score.
- No online image collection, public novelty search, human study, or visual metaphor decoding in this run.
- Relation recovery compares different self-declared mappings; primary-element decoding is more comparable across methods.
- Automatic decoder, judge and lexical guard can disagree; these scores require calibration against human labels.
- Accepted fractions include selection and method-specific structure constraints; they do not prove transfer causes improvement.
- Session inference is stage-batched; temperature, sampling seed, token usage and API billing are not exposed. model_calls counts consumed logical responses, not billed API calls.

所有候选（含失败项）见 [gallery.html](gallery.html)。指标原始数据见 metrics.json。
