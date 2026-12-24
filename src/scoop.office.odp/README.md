# scoop.office.odp

[OpenDocument 包](../scoop.office.odf/README.md)中的演示文稿读写，复用 [PptxPresentation](../scoop.office.pptx/README.md)。只处理内存中的 XML、图片和资源，不启动外部程序。

```scoop
import scoop.office.odp.*
import scoop.office.pptx.*

fun openSlides(bytes: Array<Byte>): PptxPresentation = readOdp(bytes)

fun saveSlides(slides: PptxPresentation): Array<Byte> = writeOdp(slides)
```

- 支持演示页、演讲者备注、文本框、常用图形、图片、表格、页背景与基本文本样式。页面坐标从英寸、厘米、毫米、磅、派卡和像素转换到磅。读取 `draw:page` 与样式时按命名空间定位，画布尺寸取首页对应的版式。
- `writeOdp` 生成新的 content.xml、styles.xml、mimetype、清单和资源。超链接仅作为地址处理。内嵌对象使用 `PptxShape.embedded` 与 [ObjectPresenter](../scoop.office.objects/README.md) 做静态占位，可用数据写入非激活扩展。
- 复杂分层母版、组合与旋转、列表、跨行跨列表格、形状路径、主题、动画、嵌入子文档和宏可能简化或丢失。请保留原件。

结构参考 [OpenDocument 1.3](https://docs.oasis-open.org/office/OpenDocument/v1.3/OpenDocument-v1.3-part3-schema.html)。运行 `scoop test src/scoop.office.odp --release`。
