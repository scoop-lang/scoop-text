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
- 分节的 `gridMode`、`linePitch` 和 `gridInTables` 控制行网格与表格适用范围。段落的 `snapToGrid` 可显式覆盖继承值。`characterSpacingControl` 保存东亚标点压缩设置。仅提供 `beforeLines` 或 `afterLines` 时，以 12 磅为参考行高换算，另存时使用换算后的磅值。
- `DocxPicture.art.graphic` 保存行内或浮动的原生 Word 图表和 SmartArt。`DocxGraphic.source` 是自包含的部件包，包括可达的图表样式、颜色、图片、工作簿和图示绘制缓存。`readDocxGraphic` 可恢复它。`DocxGraphic.chart` 与 `diagram` 分别提供 `XlsxChart` 与 `SmartArt` 视图。`art(width, height)` 的 `parts` 仅供本地预览。导出时每次放置重新分配部件名和宿主关系 ID，内部关系保持原有作用域。
- `docxChart` 从同一组分类和多个等长系列创建图表与内嵌 XLSX。`editChart` 在原有数据区域内修改标题、系列名、分类与数值，支持一维 A1 引用、空点、横排和纵排数据。更新同时应用于图表缓存和工作表，其他工作表、样式和工作簿部件不重建。遇到公式目标、外部工作簿、复杂引用或不匹配的区域会抛出 `IllegalArgumentException`，调用方应保留旧对象并显示原因。
- `docxSmartArt` 从结构化节点与布局创建图示。`editSmartArt` 使用制表符缩进的大纲，文字修改同步调整节点和绘图缓存。改动层级或布局时重新计算几何。布局库不支持的专有样式可能在重新布局后简化。没有可编辑模型的已识别图表仍可带原部件保存。每个图形最多 512 个部件、2048 条内部或外部关系和 64 MiB 部件内容，不请求外部链接。
- `DocxPicture.art` 也描述来自旧式 OfficeArt 的绘图。矢量部分由 `DocxShape` 表示，支持矩形、文本框、直线、箭头和一级组合。DOCX 中使用 VML 保存这些图元和文字，位图及图元文件保留图像数据。重新导入可恢复本库写出的图形，复杂样式和任意嵌套 VML 仍可能简化。
- `DocxRun.noteFont` 保存脚注或尾注正文的首个非空文字样式。`DocxDocument.separators` 区分普通分隔线与续页分隔线，写出时同步生成设置引用。复杂的多段注释及自定义分隔图形仍可能简化。
- `DocxTable` 提供网格、宽度、对齐、缩进、边框颜色以及统一的边框线宽。单元格单独保存段落数组、跨列数、纵向合并标记、填充和内边距。单元格中块级内容控件内的可见段落按原顺序读取。页眉、页脚按节保留默认、首页与偶数页变体。
- `DocxDocument.styles` 保存段落和字符样式。`DocxStyleSheet.resolve` 逐级合并命名样式，`character` 在段落字体上应用字符样式。`DocxNamedStyle.defined` 和直接格式的 `direct` 位标记区分继承、显式关闭和数值零。制表位按位置合并，可以清除父样式中的单个制表位。
- `DocxLevel` 记录每级编号的占位符、起始值、重启规则、对齐、缩进、后缀、字符格式和关联段落样式。`DocxPicture.crop` 对应 DrawingML 源矩形，左、上、右、下各用千分之一百分比计量，原图字节保持不变。
- `DocxMarker` 的 `fieldStart` 和 `fieldEnd` 保留跨段 `TOC` 及嵌套 `PAGEREF` 域。域代码、更新标志和锁定状态由 `DocxField` 保存，区间中的普通文字表示可编辑的显示结果。另存时写成 Word 复合域。
- 简单和复合的 `PAGE`、`NUMPAGES` 域通过 `DocxRun.field` 标识，`text` 保存原显示值。文档包含目录时保留动态页码和已有显示结果，避免给页码额外标记更新或请求打开时全局刷新。其他文档继续给页码域标注更新标志。
- `writeDocx(document)` 生成新的 Transitional DOCX，包括正文、段落及字符样式定义、使用到的编号、设置、页眉页脚、图片、脚注尾注、关系和内容类型。编辑后重新生成可能简化主题和未知扩展。

## 自定义对象

`DocxRun.embedded` 保存 [OfficeObject](../scoop.office.objects/README.md)。读取内嵌 OLE 或 ActiveX 时，保留可取得的持久化字节、预览和程序标识。宿主可以按 `kind`、`program` 或 `mime` 注册自己的组件，未匹配时显示 `run.text`。库不会启动对象、执行脚本或访问外部地址。

```scoop
import scoop.office.objects.*

fun presenter(): ObjectPresenter {
    val views = ObjectPresenter()
    views.register { item ->
        if (item.kind == "ole") Some(ObjectView("嵌入对象", item.preview)) else None
    }
    return views
}
```

写出 DOCX 时，正文使用普通内容控件保存占位文字，原始对象数据和预览写入额外的惰性部件。用本库重新读取可恢复 `embedded`。其他编辑器可能删除这些扩展部件。控件原有的交互行为不会被重新激活。

## 边界

读取兼容常用 Transitional 与 Strict 命名空间。支持 PAGE、NUMPAGES 和常用编号格式，其他复杂域使用已保存的结果。`DocxRun.marker` 表示批注、书签、插入范围和删除内容。支持常规文字批注、按行回复、解决标记和文字增删修订。格式修订、多层回复作者、复杂域更新、嵌套表、任意 DrawingML 形状、通用 VML 图形、宏和活动控件不在当前往返范围。正文中的普通文本仍是最终可见文字。删除的文字只保存在标记内。脚注内容保留为文本，图片紧密轮廓写回时简化为矩形。该库没有实现完整 ECMA-376 校验。

[富文档编辑器适配器](../scoop.document.editor/src/office.scoop) 负责磅与显示单位的转换、选取本地字体、恢复组件、编辑偏移和分页。[导出适配器](../scoop.document.editor/src/office-export.scoop) 从编辑后的文档重建模型。[DOC](../scoop.office.doc/README.md) 和 [ODT](../scoop.office.odt/README.md) 共用本文档模型。

运行 `scoop test src/scoop.office.docx --release`，或查看 [10 份原件的 Word 对照](../../examples/word-lite/regression/README.md)。
