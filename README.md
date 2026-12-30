# TableLens

用一条命令检查 CSV，把缺失值、重复记录、列数不齐和类型异常定位到源文件行号。终端可直接查看摘要，也能生成交互式 HTML 报告或把 JSON 交给其他程序。运行时只用 Python 3.10+ 标准库，读写均在本地完成。

**[查看交互式示例报告](https://justziyu.github.io/table-lens/)** · [下载源码和样例](https://github.com/JustZiyu/table-lens/archive/refs/heads/main.zip) · [查看测试](https://github.com/JustZiyu/table-lens/actions/workflows/test.yml)

![TableLens 对 120 行单车数据的检查结果，右侧为租出量分布](docs/preview.png)

## 试跑示例

在仓库根目录执行以下命令。

~~~sh
python -m tablelens examples/rides.csv --html report.html --json report.json
~~~

双击生成的 `report.html` 即可离线查看。也可在下载的仓库中直接打开 [docs/index.html](docs/index.html)，查看已生成的示例报告。

[示例文件](examples/rides.csv) 包含 120 条合成的单车租还记录。试试以下操作。

1. 选择“租出量”，点击直方图中的柱子查看区间和记录数。
2. 点击“查看问题”，再把类别切换为“类型异常”，可看到第 46 行的“待核实”混进了数值列。
3. 清除筛选，选择“列数不齐”。第 58 行缺了最后一列，同时也会记为“天气”缺失。因此示例中共有 **17 行需检查，18 项问题**。

## 安装命令行工具（可选）

在仓库根目录可以直接使用 `python -m tablelens`。想从其他目录调用时，在已激活的 Python 虚拟环境中执行以下命令。

~~~sh
python -m pip install .
tablelens --help
~~~

安装后可将以下示例中的 `python -m tablelens` 换成 `tablelens`。文件路径相对于当前工作目录解析。

## 常用命令

~~~sh
# 只显示摘要
python -m tablelens examples/rides.csv

# 手动指定编码与分隔符
python -m tablelens stations.tsv --encoding gb18030 --delimiter tab

# 用于自动化检查，有问题时依然写出报告
python -m tablelens examples/rides.csv --fail-on-issues --json - > issues.json
~~~

| 参数 | 用途 |
| --- | --- |
| `--encoding` | 自动识别带 BOM 的 UTF-8、UTF-16、UTF-32。无 BOM 时先尝试 UTF-8，解码失败再尝试 GB18030。可指定 Python 支持的文本编码。 |
| `--delimiter` | 默认在逗号、制表符、分号和竖线中选择。可用 `tab` 或指定一个字符。 |
| `--html PATH` | 导出单文件 HTML，内嵌图表、数据和筛选逻辑。使用启用了 JavaScript 的浏览器打开。 |
| `--json PATH` | 写出 UTF-8 JSON。指定 `-` 时 JSON 进入标准输出，摘要改走标准错误。 |
| `--fail-on-issues` | 检查完成且有问题时返回 `1`。正常完成返回 `0`，输入或参数错误返回 `2`。 |
| `--force` | 允许覆盖已有报告文件。输入文件、HTML 和 JSON 必须使用不同路径。 |

在 Python 中也可以直接调用。

~~~python
from tablelens import analyze

report = analyze("examples/rides.csv")
for issue in report["issues"]:
    if issue["kind"] == "duplicate":
        print(f"第 {issue['line']} 行与第 {issue['first']} 行相同")
~~~

## 统计规则

- 首条非空记录是表头，去掉首尾空白后列名须非空且唯一。跳过完全空行。行号从 1 开始，含引号的多行记录指向其物理起始行。
- 字段统计先清理首尾空白。空字符串、`NA`、`N/A`、`NULL`、`NaN` 均视为缺失，忽略大小写。短行按表头补缺，超长行的多余值不参与字段统计。完整率为非缺失记录占比。
- 重复检查逐字段比较 CSV 解析后的原值，保留首尾空白，也计入多余字段。仅第二次及以后出现的记录被标为重复。列统计包含这些重复记录。
- 数值、有效 `YYYY-MM-DD` 日期、布尔值（`true`、`false`、是、否）中的某一类型占非缺失值至少 80% 时，标记偏离该类型的值。否则按文本处理。`001` 等带前导零的编号按文本识别。
- 数值列仅用有效数值计算均值、中位数及最多 9 个等宽区间的分布，区间左闭右开，最后一个包含右端点。使用浮点近似值。不同值数按去除首尾空白后的原文统计。
- `affected` 是有问题的行数，`issues` 逐项记录位置与原因。同一行可以有多个问题。“无问题”只表示通过以上检查，业务含义仍需人工核实。

## 使用边界

自动判断分隔符只参考前 25 条非空记录。对单列、特殊格式或编码不明的文件，建议核对终端摘要，必要时显式指定格式。工具按内存处理整份数据，适用于中小型表格，单字段大小受 Python `csv` 模块默认限制。

HTML 和 JSON 包含文件名、字段名、常见取值和异常值片段（最多 100 个字符）。分享前请检查报告内容。打印按钮输出当前视图，导出完整问题明细请使用 JSON。

## 测试

~~~sh
python -m unittest discover -s tests -v
~~~

测试包括中文编码、分隔符组合、引号内换行、数值极端情况、类型推断、报告转义、命令行退出码和输出路径保护。

修改报告模板或示例数据后，用下方命令重新生成示例。持续集成会在仓库外运行安装后的命令，并逐字节比对输出与仓库中的报告。

~~~sh
python -m tablelens examples/rides.csv --html docs/index.html --force
~~~
