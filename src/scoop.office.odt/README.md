# scoop.office.odt

使用原生 Scoop 读取并生成 [OpenDocument Text 1.3](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/part3-schema/OpenDocument-v1.3-os-part3-schema.html)。容器与清单由 [scoop.office.odf](../scoop.office.odf/README.md) 处理。文字、段落、节与表格共享 [DocxDocument](../scoop.office.docx/README.md) 模型，转换无需外部程序。

```scoop
import scoop.office.odt.*
import scoop.office.docx.*

fun fromDocx(bytes: Array<Byte>): Array<Byte> = writeOdt(readDocx(bytes))

fun toDocx(bytes: Array<Byte>): Array<Byte> = writeDocx(readOdt(bytes))
```

- `readOdt(bytes, limits)` 识别默认和命名样式、父样式、自动格式、标题、列表、超链接、脚注与尾注、图片、分页前属性、表格、页眉和页脚。按命名空间解析 XML，常见物理长度转换为磅。外部链接保持为文字元数据，图片仅取自包内。内嵌对象可通过 `DocxRun.embedded` 和 [ObjectPresenter](../scoop.office.objects/README.md) 交给宿主显示。
- 列表按 `text:level` 匹配前九级规则，允许样式中声明额外级别。正文列表实际超过九层时报告 `OfficeFailure.Unsupported`，损坏或重复的级别会被拒绝。参见 [Office 异常契约](../../docs/office-errors.md)。
- `OdtLimits` 另对重复单元格、重复行、文本空格的展开结果设置预算，默认最多 524,288 项和 16,777,216 个文字字符。样式链超长或循环、文档类型错误和超限输入会报错。
- `writeOdt(document)` 写出内容、样式与图片，保留常用字符和段落直接格式、首节纸张与边距、页眉页脚、标题、基本列表和表格。空格、制表符与行内换行使用 ODF 对应标记。嵌入控件输出静态占位文字。
- 多栏与多节、复杂编号、修订、批注、文本框、嵌套表格、任意绘图以及复杂对象和域可能简化或丢失。请保留原件。

在仓库根目录运行 `scoop test src/scoop.office.odt --release`。另以 [Apache Tika 的 ODT 样本](https://github.com/apache/tika/tree/main/tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-miscoffice-module/src/test/resources/test-documents) 验证页脚、样式、表格与图片，使用 OASIS 1.3 Relax NG 核对写出的 XML，并用 LibreOffice 打开独立验证。
