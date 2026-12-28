# scoop.office.xlsx

原生 Scoop 读写 SpreadsheetML 工作簿，使用 [scoop.office.opc](../scoop.office.opc/README.md) 处理部件和关系。工作簿模型还供 [BIFF8](../scoop.office.xls/README.md) 与 [OpenDocument 表格](../scoop.office.ods/README.md) 使用。文件读写不依赖 Excel 或外部转换程序。

```scoop
import scoop.office.xlsx.*

fun budget(): Array<Byte> {
    val sheet = XlsxSheet("费用", [
        XlsxCell(0L, 0L, "合计", style = 1L),
        XlsxCell(1L, 0L, "15", "number"),
        XlsxCell(2L, 0L, "27", "number"),
        XlsxCell(3L, 0L, "42", "number", "SUM(A2:A3)")
    ], frozenRows = 1L)
    return writeXlsx(XlsxWorkbook([sheet], [XlsxStyle(), XlsxStyle(bold = true)]))
}

fun open(data: Array<Byte>): XlsxWorkbook = readXlsx(data)
```

## 模型约定

- 工作表、行列、样式和活动表均从零开始计数。单元格稀疏存储，`xlsxCells(sheet)` 按行列返回副本，重复坐标会报错。`xlsxAddress` 和 `parseXlsxAddress` 支持 A1 与绝对引用，范围为 A1 至 XFD1048576。`XlsxMerge` 与 `XlsxColumn` 均含起止位置。行高及图形尺寸使用磅，列宽采用标准字符数。
- `XlsxCell.kind` 取 `text`、`number`、`boolean`、`error`、`date`、`time` 或 `blank`。数值按原始十进制字符串传递，布尔为 `1` 或 `0`。Excel 日期序号通常仍为 `number`，需结合样式的 `numberFormat` 和工作簿的 `date1904` 解释。显式日期可用 ISO 文本，ODF 时长写入 XLSX 时降为文本。
- `formula` 是不带起始等号的 A1 公式，`value` 保存缓存结果。文本以等号开头也保持为文本。读取共享公式时按相对坐标展开，保留带 `$` 的轴、字符串、引号中的表名。默认读写只交换公式。重算由调用方显式触发。
- `XlsxStyle` 记录字体、字号、粗斜体、下划线、删除线、对齐、换行、数字格式、四边线型和颜色、缩进、缩小适应及旋转角度。工作表还保留冻结行列数、筛选区域、列宽、行高、隐藏状态、合并与单元格链接。外链只作为元数据读取。
- `XlsxSheet.notes` 保留传统批注作者、正文、文字样式和 VML 框的锚点、位置与可见状态。编辑正文时保留未改动部分的字符样式。线程式批注暂不支持。
- `editXlsxValidation` 在指定矩形替换或清除验证并保留其余区域。`XlsxValidator` 检查整数、小数、日期、时间、文本长度和列表的停止型规则，提示和错误各自保留标题与正文。使用 [validateWorkbookBatch](../scoop.office.editing/src/workbook_validation.scoop) 可在提交整批输入前检查回算后的结果。自定义表达式、扩展规则和跨表列表不参与输入检查。
- `xlsxTextBounds` 使用宿主测得的文字宽高返回旋转投影及换行宽度，`xlsxLayoutText` 处理竖排字素。`XlsxRow.automatic` 标识文件中的缓存高度，`xlsxMeasuredRows` 合并测量结果和手动行高，`xlsxAutomaticRows` 解除指定行的手动高度。
- `XlsxSheet.drawings` 按单元格定位。图像、图表、控件和嵌入对象经 [OfficeObject](../scoop.office.objects/README.md) 交给应用。可通过 `ObjectPresenter.register` 绑定自定义表示，读取时不加载外部内容、不运行控件或宏。支持的内嵌图像可重新打包，常用图表按 DrawingML 写出，控件等其他对象输出静态命名占位符。
- `readXlsx(bytes, limits, workbookLimits)` 的 `OpcLimits` 管理压缩包资源，`XlsxLimits` 限制工作表、实际单元格、字符串、样式和图形数量。

## 计算与图表

- 调用 `calculateXlsx(book)` 计算新快照，或传入 `XlsxGrid` 到 `recalculateXlsx`，直接更新编辑器稀疏索引中的公式缓存。涵盖跨表 A1、混合引用、整行整列、运算符、常用聚合、条件统计、查找、文本、日期、数学和逻辑。IF 只求值被选分支。未知函数、外部引用和超过计算预算的表达式保留已有缓存，缓存可能过时。可向计算入口传递本地墙钟的毫秒数 `localMillis`，用于 TODAY、NOW 及可复现的随机系列。未传时保留这些函数的缓存。
- 动态数组支持 A1#、数组常量、逐元素运算、LET、LAMBDA、MAP、BYROW、BYCOL、REDUCE、SCAN、MAKEARRAY、SEQUENCE、UNIQUE、SORT、SORTBY、FILTER、TRANSPOSE、TAKE、DROP、CHOOSECOLS、CHOOSEROWS、VSTACK、HSTACK、TOCOL、TOROW、EXPAND、WRAPROWS、WRAPCOLS、TEXTSPLIT 和 MMULT 等。锚点的 `arrayRef` 描述整个输出范围，子格的 `spill` 标记其归属，覆盖其他数据会返回 #SPILL!。使用编辑器端口时应传入 spill 写回调和合并区域。计算限制为一百万个溢出位置。LAMBDA 可直接调用，也能绑定到 LET 变量。尚未覆盖工作簿级命名函数、迭代求解、外部数据和 Excel 的全部函数。
- 统计与财务计算包括常用的正态、二项、泊松分布、折旧、分期偿还、IRR、XIRR、MIRR 和 XNPV。另有数据库条件统计、二进制至十六进制转换、工作日与假日表。统计尾部、非唯一收益率、自定义区域设置及异常输入可能与 Excel 有差异。
- `editXlsxSheet(book, operation, area, title)` 变换当前工作表。操作包括 rename、duplicate、moveLeft、moveRight、remove、insertRows、deleteRows、insertColumns、deleteColumns。行列操作使用从零开始且包含两端的区域，跟随移动普通 A1 引用、合并区域、图表、透视表源和条件规则。返回新快照，调用方在事务结束后重算一次。删除仍被透视表依赖的字段会报错。三维引用、结构化引用和外部工作簿链接不在变换范围。
- `xlsxHighlights(sheet)` 根据规则返回稀疏的条件样式和数据条比例，不改写基础样式。支持数字比较、区间、重复或唯一值、平均值、前后 N 项、文本、错误、双色刻度与数据条。表达式规则根据选区左上角做相对平移，在当前表的已计算非空单元格上求值。图标集可用数值、百分比和百分位阈值，可反转或只显示图标。自定义图片、公式阈值和主题色存在简化。
- `editXlsxFilter(sheet, area, column, kind, value, styles, date1904)` 按绝对列号更新条件。同一数据区各列之间取交集，支持单值、多值、比较、日期分组、填充色、字色、条件格式图标及移除单列条件。`filterXlsxRows` 保留原有替换式调用，`clearXlsxFilter` 清除全部条件，`refreshXlsxFilters` 重新计算可见行。重算公式可更新 SUBTOTAL。Excel 的手动隐藏和筛选隐藏共用隐藏标志，导入时按条件推断，同时符合两种情况的行可能在清除后显示。
- `xlsxPivotSheet(source, spec, title)` 生成透视表，`refreshXlsxPivot(source, sheet, spec)` 在原位置刷新并保护其它数据。行列字段 `rowFields`、`columnFields` 和值字段 `values` 使用选区内从零开始的序号，支持 sum、count、countNums、average、min、max、product。多级、多值及总计按筛选后的源记录分别聚合。`XlsxSlicer` 空选表示全部。写出普通区域透视缓存和 [切片器缓存定义](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-xlsx/7776e422-46dc-410c-957f-04f26482ff45)。不支持外部连接和 OLAP。
- `xlsxDisplay`、`xlsxFormatNumber` 与 `xlsxFormatColor` 共用自定义格式的条件、颜色和四段解析。`xlsxAdjustDecimals` 保留条件及货币文字。支持小数、百分比、千分位、货币、科学和工程记数、分数、编号掩码、累计时间和带区域标记的日期。`xlsxDateSerial` 和 `xlsxTimeSerial` 将常规日期或时间转为序号。原始格式码随工作簿保留。
- `xlsxChartDrawing(sheet.name, XlsxMerge(0L,0L,4L,2L), "column", "月度预算")` 绑定区域，默认使用首行标题和首列分类。系列分别保留名称、分类、数值的引用与缓存，预览用 `resolveXlsxChart`，写出时从当前单元格刷新缓存。支持 column、bar、line、area、pie、doughnut、scatter、radar、combo（最后一个系列为折线）、堆叠、数据标签、图例位置和坐标轴标题。精确双锚点尺寸、外部数据、复杂轴、趋势线和高级主题效果不保证还原。

参考 Microsoft 的 [图表结构](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/how-to-insert-a-chart-into-a-spreadsheet)、[日期系统](https://support.microsoft.com/en-us/excel/date-systems-in-excel)和[运算优先级](https://support.microsoft.com/en-us/excel/the-order-in-which-excel-performs-operations-in-formulas)。

## 函数与兼容性

同一计算入口用于原生和 Wasm。可运行 [按函数族分组的测试](tests/function-families.scoop) 和 [工作簿测试](tests/advanced.scoop)。覆盖范围参考 [Microsoft 的函数索引](https://support.microsoft.com/en-us/excel/excel-functions-alphabetical)。兼容旧名和新名的函数共用计算逻辑。

- 汇总和数组支持 AGGREGATE、SUBTOTAL、FREQUENCY、MODE.MULT、TRIMRANGE、GROUPBY 和 PIVOTBY。可按行列字段筛选分组并对各个值列单独聚合，支持常见汇总函数和单参数 LAMBDA。总计对原始值重算。多层小计、按度量排序及部分布局选项暂未实现。GETPIVOTDATA 支持本库生成的透视表。以 XlsxGrid 接入的宿主应传递 hidden、filtered 和 pivots。hidden 表示所有不可见行，filtered 只标记筛选隐藏的行。
- XLOOKUP、XMATCH 支持正反向、升降序二分查找、转义通配符及正则表达式。二分查找需要已排序的数据。REGEXTEST、[REGEXEXTRACT](https://support.microsoft.com/en-us/excel/functions/regexextract-function) 和 REGEXREPLACE 通过 scoop.regex 执行，限制匹配工作量与返回长度。
- 统计支持常见的分布、密度、分位数、假设检验、置信区间、样本矩、线性和指数回归。回归对相关预测变量做正交化。MDETERM 与 MINVERSE 采用带主元的消元法，限制在 256 阶以内。贝塞尔函数参考 [NIST DLMF](https://dlmf.nist.gov/10)。极端尾部概率、超大自由度及病态矩阵的精度可能与 Excel 不同。
- 工程计算支持复数、常用单位和公制或二进制前缀。财务函数含现金流、不同折旧法、定期和不规则首尾付息、期限和价格收益率。EUROCONVERT 仅支持[固定换算率](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:01998R2866-20260101)，不访问实时汇率。
- FILTERXML 只处理传入的 XML 文本，支持简单的子节点、后代、属性及序号路径。HYPERLINK 计算显示值。DBCS 兼容函数采用中日文双字节规则，未加载系统代码页。CELL 支持行列、地址、类型和内容。
- 外部连接和数据类型、CUBE、实时数据、语言服务、图像抓取、FORECAST.ETS 系列以及系统或插件专属函数仍有缺口。对这些公式请使用原应用复核。保留已有缓存不代表重算成功。

## 交换范围

读取 Strict 与 Transitional 主命名空间、共享字符串、内联字符串、常见样式和公式缓存。写出新的 Transitional 包。单元格富文本片段会合为纯文本，精确主题色调、复杂条件格式、OLAP 透视表、独立图表页、任意定义名称、宏、签名和私有部件不保证保留。复杂表格请另存并保留原件。

运行 `scoop test src/scoop.office.xlsx --release`。另用 [Apache POI](https://github.com/apache/poi/tree/trunk/test-data/spreadsheet) 的 `SampleSS.xlsx` 和 `WithDrawing.xlsx` 实测，重新生成后用 Calamine 核对工作表和缓存值，用 openpyxl 核对有内容的单元格及公式。外部验证工具不参与库实现。

参考 Microsoft 的 [SpreadsheetML 包结构](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/structure-of-a-spreadsheetml-document) 和 [单元格取值约定](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/how-to-retrieve-the-values-of-cells-in-a-spreadsheet)。
