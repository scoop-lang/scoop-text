# scoop.office.docx

用 Scoop 直接读取和生成 DOCX 字节。这个库只处理 WordprocessingML 和 DrawingML 的文档语义。它不依赖 Word、Python、图形后端、分页引擎或 Word Lite。

```scoop
import scoop.office.docx.*

fun create(): Array<Byte> {
    val title = DocxParagraph(
        DocxParagraphStyle(heading = 1L, keepNext = true),
        [DocxRun("调查记录", DocxFont(size = 16.0, bold = true))]
    )
    val body = DocxParagraph(DocxParagraphStyle(), [DocxRun("第一段正文")])
    return writeDocx(DocxDocument([DocxBlock.Paragraph(title), DocxBlock.Paragraph(body)]))
}

fun reflowSource(bytes: Array<Byte>): DocxDocument = readDocx(bytes)
```

## 接口约定

- `readDocx(bytes, limits)` 使用 [scoop.office.opc](../scoop.office.opc/README.md) 解析包与关系。可选的 `OpcLimits` 限制包大小和解压资源。只读取包内的图片，外部超链接作为字符串返回。
- `DocxDocument.blocks` 保留段落与表格的顺序。`sections` 的 `firstBlock` 从零开始。长度统一用磅，自动行距用倍率，百分比表宽用比例。列表层级从零开始，模板里的 `%1` 指第一级。
- `DocxParagraph.style` 和 `DocxRun.font` 已经合并文档默认值、表格样式、段落与字符样式继承、编号属性以及直接格式。普通文字、链接、内容控件标签、分页符、图片及注释引用由 `DocxRun` 表达。图片保留原始字节、尺寸、浮动方式和定位参照。
- 新建 `DocxDocument` 默认采用兼容模式 15。读取时若原件缺失模式，`compatibilityMode` 保留为空。`defaultTabStop` 表示文档默认制表距离。`DocxFont.kerningFrom` 保存启用字偶距的字号阈值，零表示关闭。段落标记字号与可见文字各自解析。
- `DocxRun.noteFont` 保存脚注或尾注正文的首个非空文字样式。`DocxDocument.separators` 区分普通分隔线与续页分隔线，写出时同步生成设置引用。复杂的多段注释及自定义分隔图形仍可能简化。
- `DocxTable` 提供网格、宽度、对齐、缩进、边框颜色以及统一的边框线宽。单元格单独保存段落数组、跨列数、纵向合并标记、填充和内边距。页眉、页脚按节保留默认、首页与偶数页变体。
- `writeDocx(document)` 生成新的 Transitional DOCX，包括正文、使用到的编号、设置、页眉页脚、图片、脚注尾注、关系和内容类型。它将已解析样式写成直接格式。编辑后重新生成不会逐字节保留源包、主题、样式定义或未知扩展。

## 边界

读取兼容常用 Transitional 与 Strict 命名空间。支持 PAGE、NUMPAGES 和常用编号格式，其他复杂域使用已保存的结果。批注与修订历史、复杂域更新、嵌套表、任意 DrawingML 形状、VML、宏和 OLE 不在当前往返范围。正文按接受修订后的可见文字读取。脚注内容保留为文本，图片紧密轮廓写回时简化为矩形。该库没有实现完整 ECMA-376 校验。

[Word Lite 适配器](../../examples/word-lite/src/office.scoop) 负责磅与显示单位的转换、选取本地字体、恢复组件、编辑偏移和分页。[导出适配器](../../examples/word-lite/src/office-export.scoop) 从编辑后的文档重建模型。未来的演示文稿与电子表格格式可以复用 OPC。ODF 和 WPS 按其实际容器独立选择解析层。

运行 `scoop test src/scoop.office.docx --release`，或查看 [10 份原件的 Word 对照](../../examples/word-lite/regression/README.md)。
