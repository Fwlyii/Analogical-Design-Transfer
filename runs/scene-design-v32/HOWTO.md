# 复现与编辑

本目录是独立的三题开发样例。用 `review.html` 并排切换设计稿、三维主体、背景、海报和换数据输出。GitHub 文件页不执行网页脚本，可下载本目录后本地打开。打开某题的 `scene.blend` 编辑场景，使用相机视图或渲染视图检查。三维工程渲染透明主体，背景与文字由外部排版脚本加入。

## 环境

建议在独立的 Python 3.11 虚拟环境中安装 `python -m pip install -r requirements.txt`。本目录依赖仓库中已有的两份字体文件，路径见 `poster.py`。重放不需要模型接口。归档记录保存在本目录，试改前请另复制一份工作副本并保持相对路径。

## 数据与场景

- `data.json` 包含三题各自的标签、数值、固定量程上限及来源。支持在零与上限之间改变数值。用水和路灯保持原六项及顺序，风电保持原八个等距年份。调整食物类别需要替换带食物的背景图。
- `scene.json` 描述相机俯角、画面中心高、横跨宽度、量程对应的几何高度、配色与部件关系。E 加载 revised 中的覆盖项。三维坐标 x 向右，y 朝远处，z 向上。正交画幅宽 10。程序直接实现三种关系，未实现通用自然语言约束求解器。
- `baseline.py` 为 B 的文字方案。`stage.py` 提供几何、材质、光照和渲染工具。`build.py` 建立三维物件，`detail.py` 给 E 添加细节。每一项具有 Mark00、Mark01 等名称前缀。数据载体上有 data_value 和 data_label 属性，作为追踪信息。修改 JSON 后重新生成模型才能更新几何和文字。
- `poster.py` 绘制 C，叠加独立的三维主体、背景与文字。E 的 lettering.svg 是可改字的矢量排版，字体替代或基线处理可能改变外观。lettering.png 保留实际合成的文字及阴影。背景与投影特效由合成脚本完成。修改 .blend 后可渲染覆盖工作副本里的 E-geometry.png，再运行 `python poster.py E`，仅适用于不影响标签位置的编辑。移动相机或物件需同步更新投影坐标。
- 每题的 A.png、plate.png 分别为生图模型原稿及基于该图生成的背景。提示分别在 prompts.json、plates.json。保留输入图便可离线渲染，重新调用同一提示不能保证相同输出。

## 工作副本运行顺序

```sh
python build.py --arms BD --size 1200 --samples 6
python poster.py B C D
python build.py --arms E --variants original replay --size 1200 --samples 8
python build.py --arms E --variants control half rotate tiny zero material object camera --size 600 --samples 2
python check.py
python gallery.py
```

只跑一个题目可用 `python build.py --arms E --topics water`，然后 `python poster.py E`。所有命令均从本目录执行。渲染为 CPU Cycles，材料和后台渲染受 Blender、CPU 及降噪库版本影响。

## 检查方法

`check.py` 从 Blender 记录的网格包围盒重新计算几何长度，独立构造各变体的期望数值。另以相机渲染的物体索引图（灰度值 1 到类别数，零为背景）测量数据载体在中心三列的可见纵向跨度，除以当张最大跨度，与每项数值除以当张最大值比较，报告平均绝对百分点误差。全零单独检查。玻璃低透明度部分按阈值跳过，灯座和杆体共用编号，台面及其侧面纸层共用编号。极小值和倾斜表面可能受像素量化、厚度与透视缩短影响。掩码用于工程诊断，不测量最终图上的对比度、透明折射或人类读图表现。

接触检查分别检查水柱下沿和容器底片上沿、杆顶和灯头连接座底面、台阶顶面和风机底面的高度差。文字检测核对实际绘制字符串和排版框。两者都只覆盖明确的局部条件。
