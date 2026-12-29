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
- 段落边界由 [PAPX 的位置索引](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-doc/30461a5b-e3ad-44cd-a3fe-038f86639b13) 确定。落在同一段落内部的回车按手动换行处理，字符格式变化不会额外产生段后间距。
- 支持单级和多级列表。从 `PlfLst` 读取编号模板，再按 `PlfLfo` 的实例和各级覆盖值解析起始序号、编号文本及缩进。另存时为每个实例写出解析后的级别，保留段落的显式零缩进。原文件中共享模板的关系可能改变。
- `DocLimits` 可限制复合文件、正文 UTF-16 单元数和结构记录数。默认正文最多 16,777,216 个单元，结构记录上限 524,288。加密文档、越界引用或超限时会报错。
- `writeDoc(document)` 按 [Microsoft MS-DOC](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-doc) 生成 Word 97 兼容 FIB、单个 Unicode 正文片段、字符和段落格式页及其索引、样式与字体表和分节页面参数。普通表格通过单元格及行结束标记表示，每行最多 63 列。PNG、JPEG、EMF 和标准 WMF 图片作为内嵌图形写入 Data 流。读取 OfficeArt 中的压缩图元文件时会检查记录边界、解压长度和文档的嵌入数据总量。写回时重新压缩原始图元文件。
- 正文和页眉页脚各自维护锚点表、文本框故事和域位置。读取时按字符位置查找图形，再解析 OfficeArt 中的图片引用、矩形、文本框、直线和单层组合图。内嵌 SHAPE 域中指向同一对象的兼容预览只显示一次。
- 保存时保留识别到的绘图容器、原始图片和文本框文字，按当前正文长度重建图形编号、锚点、文本框和图片偏移。带图形的分节页脚支持内嵌图片和 PAGE 页码框。正文文字变化后，页脚与文本框的字符位置仍从各自的起点计算。

## 边界与验证

对文字支持常用直接格式、段落间距、缩进、对齐和分页。读取段落样式的父级和字符属性，按节处理纸张、边距、连续分节和行网格。支持普通表格、多段单元格及表头。各行总宽一致时，按行合并单元格边界以还原跨列宽度。先读取行默认内边距，再以单元格内边距覆盖，显式的零值也生效。另存时按连续列写出四边内边距，放不进格式页的行属性存入 Data 流。嵌套组合图、任意自选图形、文本框中的富文本、复杂分节和页眉页脚、高级样式与编号、单元格合并与嵌套、注释和修订仍可能简化或丢失。复杂域取可见结果。识别到的 OLE 对象可通过 `DocxRun.embedded` 和 [ObjectPresenter](../scoop.office.objects/README.md) 显示，写入 DOC 时仅生成占位文字。宏、ActiveX 和 OLE 均不执行。

在仓库根目录运行 `scoop test src/scoop.office.doc --release`。另用 [Apache POI 文档集](https://github.com/apache/poi/tree/trunk/test-data/document) 中的 `simple.doc`、`simple-table.doc`、`test2.doc`、`testPictures.doc` 和 `Word6.doc` 验证外部导入。中文、表格和图片输出曾用 Microsoft Word 16.118 只读打开，分别确认字符、表格和内嵌图形数量。
