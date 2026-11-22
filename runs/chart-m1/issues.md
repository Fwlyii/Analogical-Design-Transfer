# M-1 issues

- 2026-11-18 14:34：transfer 请求 d00ca1fa…（b-plastic-fusion）的子任务把 output_path 文件名抄错（漏掉 “dcf3” 中的 “dcf”）。内容为该请求生成，已由主流程改名为正确路径，未修改内容。
- 2026-11-18 14:39：生图提示词模板的拼接有瑕疵（冻结后发现，未修改）：
  - 模型写的填充物本身已经是完整句子，模板又加了前缀，出现 “texture of Seamless close-up surface…”、“calm, nearly empty Upper half: …” 这类重复。
  - `style` 字段是中文，被直接拼进英文提示词。
  - 句号重复（“..”）。
  预计影响较小，生图模型一般能容忍；但正式版应要求 transfer 输出短名词短语，并单独给出英文 style。
