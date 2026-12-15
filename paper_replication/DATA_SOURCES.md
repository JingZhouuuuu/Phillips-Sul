# 数据来源与未公开文件

作者整理的城市数据来自各地统计年鉴、CNRDS、EPS 和北京大学数字普惠金融指数。来源按作者提供的资料列示。具体字段的数据库归属、授权和再分发条件须以原始下载记录及许可为准。公开包不授予第三方数据使用权。

原工作簿 Sheet1 以 city_id、city_name、province、year 标识城市和年份，覆盖 2011—2024 年。2024 年三项数字金融数据在 41 市均缺失，研究使用 2011—2023 年的 533 个城市年度观测。城市编码沿用原表。原字段与分析变量的映射见 indicators.py 的 RAW_COL。原始单位按作者工作簿读取，下表给出论文指标口径。统一的正比例单位换算不影响极差标准化。

| 维度 | 分析变量 | 指标 |
|---|---|---|
| 通信接入与服务 | internet | 人均互联网用户数 |
| 通信接入与服务 | mobile | 人均移动电话用户数 |
| 通信接入与服务 | telecom | 人均电信业务收入 |
| 数字金融与物流 | finance | 北京大学数字普惠金融的覆盖广度、使用深度及数字化程度三项的算术均值 |
| 数字金融与物流 | parcel | 人均快递业务量 |
| 创新投入与产出 | rd | 人均全社会研发经费内部支出 |
| 创新投入与产出 | science | 科学技术支出占公共财政支出的比重 |
| 创新投入与产出 | students | 每万人普通高校在校学生数 |
| 创新投入与产出 | inventions | 每万人关键数字技术发明申请数 |

各窗口在计算比值前处理缺失。基准中序列内部使用线性插值，端点按相邻有效记录年化增长因子的中位数外推。安徽 2011—2012 年快递量单独回推，包括一条口径待确认的记录。遮蔽检验比较三种回推办法，以绝对对数误差中位数选择近三段增长因子法。汇总结果见 prepared/backtest.csv。九项指标有 118 个原始缺口，基准共处理 119 格。窗口内统一极差标准化，维度各占三分之一。EW 在维度内平分，EN 按维度内信息效用值的占比分配。

## 未公开清单

下列路径相对复现目录。原始资料混合了多个来源，未逐项确认再分发许可。请只在具备授权的本地副本中使用这些文件。

| 分类 | 文件或目录 |
|---|---|
| 本次及历史原表 | data/shuju.xlsx、data/archive/data/previous.xlsx |
| 历史逐条记录 | data/archive/prepared/ 下的 source_selected.csv、five_cells.csv、imputations.csv |
| 历史核对输入 | checks/archived_stata.dta、checks/archived_fit.xlsx |
| 作者暂缓公开的指数面板 | prepared/panels.dta、prepared/base_index.csv |
| 逐城原值、比值及标准化数据 | prepared/ 下的 source_selected.csv、raw_ratios.csv、scores.csv、dimensions.csv |
| 逐条修订、插补和遮蔽结果 | prepared/ 下的 changes.csv、four_cells.csv、anhui_parcel.csv、imputations.csv、target_comparison.csv、backtest_detail.csv |
| 混有底层记录的完整工作簿 | tables/empirical_results.xlsx、tables/parcel_imputation.xlsx |
| 含面板的旧包 | YRD_Code.zip、YRD_Stata.zip、YRD_Figures.zip 及历次含底层资料的归档 |

INPUT_SHA256.txt 为完整流程校验的 11 项输入清单。其中历史设定设计、权重、成员和汇总四个 CSV 随包提供，另七项为本表前三行所列的本地输入。两份指数面板由预处理生成。历史结果仅供版本核对。本包不含可由上述路径自动下载授权资料的凭据。

公开副本以 keep_obs 和 retain_obs 标识保留原记录的设定，制表时从本地授权输入读取对应值。原表版本由 SHA-256 校验。情景编号、顺序和数值参数保持不变。工作簿只导出审核过的工作表及其值，删除直接带原值的标签。无原始数据时绘图程序保留图 1。
