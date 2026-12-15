# 长三角 41 市数字经济收敛俱乐部研究 · 公开复现材料

**Does index weighting change convergence club membership? Evidence from the digital economy of 41 cities in the Yangtze River Delta**

[下载公开 ZIP](paper_replication.zip) · [校验值](paper_replication.zip.sha256) · [数据来源与未公开清单](DATA_SOURCES.md) · [实证结果表](tables/public_tables.xlsx) · [附录 A1–A7](tables/appendix.xlsx)

公开包支持核对论文结果、从成员名单重算城市对关系、重绘图 2 和图 3。原始数据、逐条中间值和两份城市年度指数面板未公开。重新估计模型或重绘图 1 需要另备本地授权输入。ZIP 解压后进入 paper_replication 目录。以下命令在该目录执行。

## 先验证公开结果

使用 Python 3.12。先在原始解压副本中运行下列命令，仅用标准库。

~~~bash
python verify_public.py
~~~

脚本核对 SHA-256、859 项成对设定的逐年秩相关汇总和同组关系，并复核基准路径。SHA256SUMS.txt 覆盖包内除清单自身以外的文件。ZIP 的独立校验值在仓库同目录的 paper_replication.zip.sha256。重新制图可能改变 PDF 元数据，建议在另一份解压副本中运行。

| 核对项 | 原有 Python 结果 |
|---|---|
| 2011—2023 年，41 市 | 合并 Pearson 0.9773，年均 Spearman 0.9963 |
| 全样本 log-t 检验 | EW 为 −6.0553，EN 为 −7.8612，基准截尾比例 0.30，回归 9 期，初始 CR 为 0 |
| 两端最终成员 | 均为相同的 6 市组和 35 市组，610 对同组，210 对异组 |
| 主路径 | 101 个网格点中 23 个偏离等权基准，单点最多改变 78 对 |
| 820 对城市 | 567 对始终同组，136 对始终异组，117 对随权重变化 |

论文图见 figures/python，提供 PDF 和 PNG，图 2 另附横排版。重绘公开部分可在虚拟环境中执行以下命令。Windows 下也可用 PLOT_ONLY.cmd。

~~~bash
python -m pip install -r requirements.txt
python 05_figures.py
~~~

## 文件对应关系

- DATA_SOURCES.md 列出九项指标及未公开材料。prepared/ 中的 design.csv 和 design.dta 为同一份设定表，panel_config.csv 记录 38 种指数面板的构建选项，另附权重、缺失计数、相关矩阵和遮蔽检验汇总。
- results/python/ 中的 summary.csv、membership.csv、annual.csv 依次为逐设定结果、逐城成员、年度秩相关。按 run_id 连接 design.csv。base 是主端点比较，path 中的 step 除以 100 得到 λ。ew 与 en 分别标识左、右方案，路径中右侧为对应的混合指数。
- baseline_pairs.csv、transition.csv、club_tests.csv、leave_one.csv 分别保存城市对、组均轨迹、组内检验和固定原组逐城剔除检验。未分类标为 −1，不构成同组关系。changed 为同组集合的对称差大小。common_ 开头的统计量仅使用双方均分类的城市。
- results/python/trace.json 记录主路径各点的算法决策，decision_checks.csv 记录转折附近的子组检验。SUCCESS.txt 与 checks/audit.json 是原 Python 运行的完成标记与核验记录。data/archive/ 仅保留历史比较所需的四份非底层输出。
- tables/public_tables.xlsx 含表 2–5 和稳健性等结果。tables/appendix.xlsx 含 A1 城市对、A2 参照城市、A3 参数、A4 记录及路径、A5 逐城剔除、A6 缺失及遮蔽汇总、A7 决策检验。完整逐城结果见 membership.csv。

## 具备授权输入后的本地运行顺序

请在独立工作副本运行，同名输出会被覆盖。参考环境为 Python 3.12.14，依赖版本见 requirements.txt。按 INPUT_SHA256.txt 的路径补齐七个非公开输入，须与原文件哈希完全相符。运行前关闭 Excel 工作簿，不要用 Python 优化模式。

1. 安装依赖后运行 `python run_all.py`，Windows 下也可用 RUN_PYTHON.cmd。依次执行 01_preprocess.py 与 indicators.py 处理数据并构建指数，02_empirical.py 与 ps_core.py 估计和分组，03_audit.py 调用 verify.py 及 checks/independent_ps.py 独立核对，04_tables.py 制表，05_figures.py 绘图。只生成 Stata 输入时运行 `python run_all.py --prepare-only`。请以本次终端完成状态为准。重新生成的完整工作簿含非公开数据，请勿上传。
2. 在新 Stata 16 或更新版本会话中，先用 `search psecta, all` 安装 Du (2017) 的完整 Stata Journal 配套程序及 Mata 库。先保存手中数据。将下例路径换成本地目录，先运行基准，再执行全部设定。

~~~stata
cd "D:/paper_replication"
which logtreg
which psecta
which imergeclub
which scheckmerge
do 02_empirical.do "." baseline
do 02_empirical.do
~~~

3. 基准输出见 results/stata_baseline/。完整运行后检查 results/stata/run.log、_SUCCESS.txt 和 metrics.csv。在完整 Python 和 Stata 运行成功后执行 `python compare_stata.py` 核对八份输出，再用 `python 05_figures.py --source stata` 制图。

本版的实证结果来自已完成的 Python 运行。历史 Stata 核对只涉及旧样本。本版未在原生 Stata 中执行，未附本版 Stata 运行日志。公开核验脚本不执行模型估计。
