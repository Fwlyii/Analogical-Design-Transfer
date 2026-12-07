# v22：让动态代码保留生图设计

两例小规模验证已完成。强化提示后，两例都实际编辑并复用了原图像素，不再像 v21 一样完全重画成普通图表。但风电的分层、擦除与拼接仍明显失败，不能宣称同时解决了设计保留和成图准确性。

- [三列缩略图对照](review.html)：原图 A / v21 C / v22 C，懒加载，完整图片按需打开。
- [结果与限制](report.md)、[结构化结果](summary.json)、[人工开发观察](inspection.json)。
- [冻结协议](implementation/docs/62-design-preserving-codegen.md)、[输入与实现哈希](manifest.json)、[最终核验](validation.json)。
- [土地最终程序](samples/b-landuse-directlib1-r1/C/refined/input/program.py)、[土地最终图](samples/b-landuse-directlib1-r1/C/render.png)。
- [风电最终程序](samples/b-wind-directlib1-r1/C/refined/input/program.py)、[风电最终图](samples/b-wind-directlib1-r1/C/render.png)。

四次生成均串行，无重试、无新生图、无额外付费评审；每次最多两张1200像素长边附件。生成的程序没有人工改写，模型原回答、初稿、修订和运行失败信息（如有）均保留。本轮四次都执行成功，固定采用修订稿。

调用返回模型均为 `codex/gpt-6.1-sol`；记录总用量77981 tokens，累计请求延迟614.034秒，均非完整账单。此前 v21 的236份冻结文件未变。最后一份 `artifacts-sha256.json` 冻结本目录结果，后续实验另开目录。
