# scoop.office.doc

使用原生 Scoop 读写 Word 97–2003 二进制 DOC。公开模型和 [scoop.office.docx](../scoop.office.docx/README.md) 相同，尺寸统一用磅。程序运行时无需安装办公软件。

```scoop
import scoop.office.doc.*
import scoop.office.docx.*

fun convert(original: Array<Byte>): Array<Byte> = writeDocx(readDoc(original))

fun create(): Array<Byte> {
    val p = DocxParagraph(DocxParagraphStyle(), [DocxRun("说明", DocxFont(bold = true))])
    return writeDoc(DocxDocument([DocxBlock.Paragraph(p)]))
}
```

## 读取和写出

- `readDoc(bytes, limits)` 用 [CFB](../scoop.office.cfb/README.md) 读取 WordDocument、0Table 或 1Table 和 Data 流。由 FIB 与 CLX 定位正文片段，分别解码单字节和 UTF-16LE。按文件偏移查找字符与段落格式页，支持 Data 中的扩展段落属性。早期 Word 6 的单片段西文正文有独立的兼容读取路径。
- `DocLimits` 可限制复合文件、正文 UTF-16 单元数和结构记录数。默认正文最多 16,777,216 个单元，结构记录上限 524,288。加密文档、越界引用或超限时会报错。
- `writeDoc(document)` 按 [Microsoft MS-DOC](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-doc) 生成 Word 97 兼容 FIB、单个 Unicode 正文片段、字符和段落格式页及其索引、样式与字体表和主节页面参数。普通表格通过单元格及行结束标记表示，每行最多 63 列。PNG 和 JPEG 图片作为内嵌图形写入 Data 流。

## 边界与验证

对文字支持常用直接格式、段落间距、缩进、对齐和分页。支持普通表格、多段单元格、表头与首节纸张、边距。多节、复杂继承和编号、单元格合并与嵌套、页眉页脚、注释、修订和浮动布局可能简化或丢失。复杂域取可见结果。识别到的 OLE 对象可通过 `DocxRun.embedded` 和 [ObjectPresenter](../scoop.office.objects/README.md) 显示，写入 DOC 时仅生成占位文字。宏、ActiveX 和 OLE 均不执行。

在仓库根目录运行 `scoop test src/scoop.office.doc --release`。另用 [Apache POI 文档集](https://github.com/apache/poi/tree/trunk/test-data/document) 中的 `simple.doc`、`simple-table.doc`、`test2.doc`、`testPictures.doc` 和 `Word6.doc` 验证外部导入。中文、表格和图片输出曾用 Microsoft Word 16.118 只读打开，分别确认字符、表格和内嵌图形数量。
