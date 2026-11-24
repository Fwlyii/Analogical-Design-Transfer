# 导师阶段汇报

汇报内容截至 2026-11-23，共 22 页，包含系统流程、筛选实例、参考库、对照实验、成果展示和局限。

- [PowerPoint 文件](类比设计迁移-阶段汇报.pptx)：可编辑，逐页讲稿已写入备注。
- [PDF 预览](类比设计迁移-阶段汇报.pdf)：便于直接查看和分享。
- [讲稿](讲稿.md)：对应每页的口头讲解。
- [主流程图](assets/main-pipeline.png)：展示参考库、多稿生图、自动检验和淘汰闭环。

## 重新生成 PPT

在仓库根目录安装 `python-pptx` 和 `Pillow`，安装 Noto Sans CJK SC 字体后执行：

```bash
python scripts/build-ppt.py
```

脚本读取本目录的 `assets/`、`讲稿.md` 和 `docs/assets/explainer/`，覆盖本目录的 PPT 文件，不调用模型接口。PDF 是已检查过的导出版本，重新修改 PPT 后需要另行导出 PDF。

`scripts/build-ppt-figures.py` 保留图表和拼图的生成过程；重新生成所有拼图还需要本地的 v14、v15 实验原图及参考库图片，这些完整实验目录未随本次汇报提交。直接生成 PPT 使用的全部图表已经包含在 `assets/` 中。

## 数据口径

PPT 的 30 组合格率 72.5%、80.6%、69.4% 使用修正 OCR 误报后的数字核对结果；`docs/53-scale-v15-results.md` 保留当时的原始评审口径。修补轮及旧主方法重判结果见 [56-patch-v16-results.md](../56-patch-v16-results.md)。15 组的早期对照和 30 组的扩大实验应分别理解，不能当成相同数据集上的配对提升。
