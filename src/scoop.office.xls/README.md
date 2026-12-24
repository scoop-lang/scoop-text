# scoop.office.xls

使用 Scoop 解析和生成 Excel 97–2003 的 BIFF8 Workbook 数据流，由 [scoop.office.cfb](../scoop.office.cfb/README.md) 处理复合文件。接口复用 [XlsxWorkbook](../scoop.office.xlsx/README.md)。

```scoop
import scoop.office.xls.*
import scoop.office.xlsx.*

fun load(data: Array<Byte>): XlsxWorkbook = readXls(data)
fun save(book: XlsxWorkbook): Array<Byte> = writeXls(book)
```

## 支持范围

- 全局记录和工作表分开处理。读取 BoundSheet8 偏移、活动表、隐藏状态、日期基准、FONT、XF、FORMAT、PALETTE、行高、列宽、合并区和冻结窗格。写出时重建工作表偏移、格式表和共享字符串索引。
- 支持 LabelSst、Label、Number、RK、MulRK、BoolErr、Blank、MulBlank、Formula 和随后的 String 缓存。SST 可跨多个 Continue，并可在段边界更换字符宽度。富文本只保留可见字符串。
- `formula` 保留可识别公式的 A1 表达式。支持数字、文本、布尔、行列相对或绝对引用、连续范围、常用算术和比较、SUM、IF、ROUND、COUNTIF 等函数。由应用负责重算。无法解释的 BIFF 令牌通过 `XlsxCell.tokens` 暴露，重新导出时只写缓存值。新输入的公式超出可编码子集时会报错。跨表公式、共享公式、数组公式、外部名称及引用不保证无损。
- 读取的独立嵌入流以 `OfficeObject` 交给应用做自定义表示，缺少定位时放在首表左上角。BIFF 绘图层、控件、图表、宏、外部链接和专有流在写出时省略。ISO 日期和时长文本原样写为文字，需要数值日期的调用者应提供序号与数字格式。
- 行列从零开始，最大 65,536 行和 256 列。写出超过目标上限、越界合并或单记录内容过大时会报错。仅读取未加密 BIFF8，拒绝受密码保护的数据，不运行宏。

运行 `scoop test src/scoop.office.xls --release`。用 [Apache POI](https://github.com/apache/poi/tree/trunk/test-data/spreadsheet) 的 `Simple.xls` 与 `SampleSS.xls` 原生读写后，用 xlrd 和 Calamine 重开，核对工作表数据和公式缓存。兼容 BIFF8 的 WPS 表格也可读取 Workbook 部分，写出普通 XLS 时不复制厂商扩展。

格式依据 Microsoft [MS-XLS](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-xls/)，包括 [Workbook 流](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-xls/f682f4b0-8c6b-444e-83f8-52d156f1e8ba)、[共享文本](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-xls/173d9f51-e5d3-43da-8de2-be7f22e119b9) 和 [单元格引用令牌](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-xls/fc7c380b-d793-4219-a897-e47e13c4e055)。
