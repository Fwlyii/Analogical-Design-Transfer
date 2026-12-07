# Editable Visual Design单例机制复现

本轮按用户要求：纯文字生成独立素材，再由模型生成代码负责拼装，不调用图片编辑接口。

研究来源见sources/research.md；调用前协议见../../docs/68-editable-visual-design-small-reproduction.md；冻结清单manifest.json。

阶段：generate（构想、规划、素材）、code（模型编写生成器）、review（实际截图自检及必要修订、重放、换数据）。作者去底脚本的--input参数适配失败已保留在generate.log，由scripts/editable-design-v27-assets-recover.py复用已有请求后完成剩余素材槽位；不重新付费生成成功素材。

最终交付见report.md、review.html和选中版本output/editor.html。只看preview.jpg等有界预览；原始PNG用于本地测量，不直接载入会话。
