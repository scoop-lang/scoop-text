# scoop.office

统一的输入识别和模型转换入口。只需要单个格式时可直接选用下列库。解析、生成和转换均在 Scoop 中完成。

[Office 异常契约](../../docs/office-errors.md) 列出读写接口的效应行、错误分类和宿主恢复方式。

只需根据文件内容选择解析器时，可以单独依赖 [scoop.office.format](../scoop.office.format/README.md)。`inspectOfficeInput` 返回可交给解析器的字节和检测结果。原有的 `inspectOffice` 接口仍支持同类文件的 WPS 兼容后缀提示。

| 文档类型 | 模型 | Office Open XML | 二进制格式 | OpenDocument | WPS 兼容 |
|---|---|---|---|---|---|
| 文字 | `DocxDocument` | [DOCX](../scoop.office.docx/README.md) | [DOC](../scoop.office.doc/README.md) | [ODT](../scoop.office.odt/README.md) | WPS |
| 工作簿 | `XlsxWorkbook` | [XLSX](../scoop.office.xlsx/README.md) | [XLS](../scoop.office.xls/README.md) | [ODS](../scoop.office.ods/README.md) | ET |
| 演示文稿 | `PptxPresentation` | [PPTX](../scoop.office.pptx/README.md) | [PPT](../scoop.office.ppt/README.md) | [ODP](../scoop.office.odp/README.md) | DPS |

```scoop
import scoop.office.*

fun convert(source: Array<Byte>, target: String): Array<Byte> {
    val file = readOffice(source)
    return writeOffice(file, target)
}
```

- `inspectOffice(bytes)` 按复合文件的流、包内的内容类型或 ODF 媒体类型返回格式、类型和已识别的宏标记。该标记只作提示。兼容格式可能没有可辨别的厂商特征。可用 `inspectOffice(bytes, "dps")` 传入不带点的后缀，在内容匹配的类型内区分 WPS 兼容格式。后缀不会将文字识别为演示，也不会覆盖 ODF 类型。
- `readOffice` 可读 WPT、ETT、DPT 模板。应用应当新建副本，用 `officeDocumentFormat` 得到 WPS、ET、DPS 工作格式并另存。`writeOffice` 不支持模板输出。
- `readOffice(bytes)` 自动识别。已知格式时可传无点后缀作为第二个参数，例如 `readOffice(bytes, "odt")`。返回 `OfficeFile.Document`、`OfficeFile.Workbook` 或 `OfficeFile.Presentation`。跨类型写出会报错。
- `writeOffice(file, "xlsx")` 等均按目标规范生成新文件。各格式共有的模型字段可以转换，未建模的结构、厂商私有字段以及宏可能在生成时丢失。始终保留原件。
- [OPC](../scoop.office.opc/README.md)、[CFB](../scoop.office.cfb/README.md) 和 [ODF 包](../scoop.office.odf/README.md) 负责容器。[嵌入对象](../scoop.office.objects/README.md) 独立传递未执行的数据。[WPS](../scoop.office.wps/README.md) 有单独的兼容范围。

在工作区根目录运行 `scoop test src/scoop.office --release`。
