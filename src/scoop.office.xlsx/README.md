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
- `formula` 是不带起始等号的 A1 公式，`value` 保存缓存结果。文本以等号开头也保持为文本。读取共享公式时按相对坐标展开，保留带 `$` 的轴、字符串、引号中的表名。库只交换公式，重算由应用负责。
- `XlsxStyle` 记录字体、字号、粗斜体、下划线、删除线、对齐、换行、数字格式、四边样式及 RRGGBB 颜色。工作表还保留冻结行列数、筛选区域、列宽、行高、隐藏状态、合并与单元格链接。外链只作为元数据读取。
- `XlsxSheet.drawings` 按单元格定位。图像、图表、控件和嵌入对象经 [OfficeObject](../scoop.office.objects/README.md) 交给应用。可通过 `ObjectPresenter.register` 绑定自定义表示，读取时不加载外部内容、不运行控件或宏。支持的内嵌图像可重新打包，其他对象输出静态命名占位符。
- `readXlsx(bytes, limits, workbookLimits)` 的 `OpcLimits` 管理压缩包资源，`XlsxLimits` 限制工作表、实际单元格、字符串、样式和图形数量。

## 交换范围

读取 Strict 与 Transitional 主命名空间、共享字符串、内联字符串、常见样式和公式缓存。写出新的 Transitional 包。富文本片段会合为纯文本，精确主题色调、条件格式、数据透视表、独立图表页、定义名称、宏、签名和私有部件不保证保留。复杂表格请另存并保留原件。

运行 `scoop test src/scoop.office.xlsx --release`。另用 [Apache POI](https://github.com/apache/poi/tree/trunk/test-data/spreadsheet) 的 `SampleSS.xlsx` 和 `WithDrawing.xlsx` 实测，重新生成后用 Calamine 核对工作表和缓存值，用 openpyxl 核对有内容的单元格及公式。外部验证工具不参与库实现。

参考 Microsoft 的 [SpreadsheetML 包结构](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/structure-of-a-spreadsheetml-document) 和 [单元格取值约定](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/how-to-retrieve-the-values-of-cells-in-a-spreadsheet)。
