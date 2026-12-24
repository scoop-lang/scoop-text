# scoop.office.ods

OpenDocument 表格读写。使用 [scoop.office.odf](../scoop.office.odf/README.md) 读写 ODF 包，复用 [XlsxWorkbook](../scoop.office.xlsx/README.md) 的稀疏工作簿模型。

```scoop
import scoop.office.ods.*
import scoop.office.xlsx.*

fun open(data: Array<Byte>): XlsxWorkbook = readOds(data)
fun save(book: XlsxWorkbook): Array<Byte> = writeOds(book)
```

- 支持多表、活动表、隐藏表、行高列宽、合并区、数值、布尔、文本、ISO 日期和时长、链接、缓存值、常见样式与内嵌图像。行和列从零开始，列宽按每标准字符 5.25 磅近似换算。
- `readOds(bytes, limits)` 对实际展开的单元格和图形施加 `XlsxLimits`，跳过没有内容的重复尾行或尾列。重复非空单元格会根据行列偏移平移公式。写入时用重复节点压缩空白间隔，合并覆盖区域最多展开一百万个位置。
- 读取 OpenFormula 的常见方括号引用、范围和参数分隔符，转换成应用层 A1 公式。保存时生成 `of:=` 表达式。缓存和表达式分别传递，库不运行公式。文档私有函数、命名区域、矩阵表达式、货币符号、复杂样式和设置可能简化。
- 图像、嵌入对象与 OLE 通过 `XlsxDrawing.item` 提供 [OfficeObject](../scoop.office.objects/README.md) 和可选预览。应用可以注册自定义显示逻辑。可识别图像可写回，其他对象写出静态文本框。宏不执行，未知部件不会逐字节保留。

运行 `scoop test src/scoop.office.ods --release`。用 [Calamine 的公开样本](https://github.com/tafia/calamine/tree/master/tests) `issues.ods`、`any_sheets.ods`、`date.ods` 验证了 11 张工作表。将 Scoop 生成的文档交给 Calamine 核对表名与数据，并用 odfpy 复读包结构。

参考 OASIS [OpenDocument 1.3 表格结构](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/part3-schema/OpenDocument-v1.3-os-part3-schema.html) 和 [OpenFormula](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/part4-formula/OpenDocument-v1.3-os-part4-formula.html)。
