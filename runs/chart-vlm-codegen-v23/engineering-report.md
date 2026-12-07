# v23 工程结果

成图质量需结合 inspection.json；工程通过不等于图片质量合格。

## b-landuse-directlib1-r1

展示候选：refined；工程通过：['first']；最终接受：None。

- first：执行completed，成图True。
  工程检查：True；错误：[]。
  助手缩略图观察（非盲评）：工程比例和文字检查通过，但成图丢失羊、牛、奶酪、巧克力等原图核心主体，不能接受。
- refined：执行completed，成图True。
  工程检查：False；错误：['raster_ratio_error_above_1pp']。
  助手缩略图观察（非盲评）：缩图中主体和原构图大体保留；细节未作独立验收。工程导出遮罩比例最大误差23.30个百分点，整体结果不合格；该误差不是从缩图测得。

## b-wind-directlib1-r1

展示候选：first；工程通过：[]；最终接受：None。

- first：执行completed，成图True。
  工程检查：False；错误：['raster:carrier_empty', 'text:text_labels_missing_or_duplicated']。
  助手缩略图观察（非盲评）：初稿几乎清空原有阶梯数据载体与数值，无法视为保留设计的有效编译结果。
- refined：执行failed，成图False。
  助手缩略图观察（非盲评）：修订程序因只读数组赋值错误未成图，不能接受。

远端调用：8次，客户端标记完成6次；已记录tokens下界：125109（schema失败请求未记录用量）；请求延迟合计：1183.218秒。

资产分割和LaMa修复为本地CPU执行；没有新增生图或付费独立评审。