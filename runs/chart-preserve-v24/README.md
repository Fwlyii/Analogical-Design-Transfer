# 历史候选审计，非新修补实验

读取v18固定24张原图及5个历史修补候选，不改变原样本与原自检。新独立评审尚未运行，接受数为0；`samples/*/C/raw.png`与原图字节一致，候选位于`candidate/raw.png`。

执行入口：`scripts/preservation-v24-audit.py`。规则合并器：`src/chartmeta/preservation_gate.py`，只合并可信的检查结果，不能独立测量图片或评审美观。

`unverified-candidates.jpg`是900像素以内的历史候选总览；文件名不代表合格。`superseded/`保存被撤回的错误阈值筛选草稿，不可纳入任何准确率或救回率统计。

推荐研究路线与正式实验建议见`docs/65-preservation-first-repair-protocol.md`：生成可修补的部件，以代码控制最终可见几何，再用独立成图检查验证。生成前规划器、独立图像测量器和新实验尚未实施。
