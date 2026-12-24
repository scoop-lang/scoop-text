# scoop.office.pptx

在 [OPC](../scoop.office.opc/README.md) 上原生读写 PresentationML。演示文稿、幻灯片和图形由不可变的 `PptxPresentation`、`PptxSlide` 和 `PptxShape` 表示。[PPT](../scoop.office.ppt/README.md) 与 [ODP](../scoop.office.odp/README.md) 使用同一模型。

```scoop
import scoop.office.pptx.*

fun example(): Array<Byte> {
    val title = PptxShape("沿河而行", 48.0, 48.0, 560.0, 84.0, font = PptxFont(36.0, bold = true))
    val cover = PptxSlide([title], "封面", "FAF7EF", "介绍观察路线")
    return writePptx(PptxPresentation([cover]))
}
```

- `readPptx(bytes, limits)` 按根关系、幻灯片列表和各部件的独立关系读取，支持 Transitional 与 Strict 主命名空间。可传 `OpcLimits` 限制包大小。超链接只返回字符串，不访问外部文件。
- 幻灯片画布与形状的坐标、尺寸、字号以磅为单位，旋转使用角度。颜色为不含井号的六位 RGB，空填充表示透明。数组顺序决定页序和叠放顺序。
- `shape.text` 可直接编辑。文字未变时可复用 `paragraphs` 内各段的字体、超链接与对齐。要统一改字形应同时置空 `paragraphs`。表格使用换行分行、制表符分列。图片保留字节和 MIME 类型。
- 形状读取可继承版式和母版中的占位坐标，以及部分主题字体与颜色。组合按平移与缩放展开。图表、OLE、ActiveX 等可通过 `shape.embedded` 与 [ObjectPresenter](../scoop.office.objects/README.md) 自定义呈现。写出时仅已读取的对象数据和预览以非激活扩展随包保存，原控件不会执行。
- `writePptx` 生成新的主题、母版、版式、演示页、备注和资源。备注母版使用独立的主题部件。按[占位符继承规则](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-oi29500/3ec954b2-37a6-41da-8973-04a592c91fb2)为页面生成对应版式，重复或越界的占位索引退化为独立形状。复杂组合变换、母版背景图、合并单元格、图表子资源、动画、宏和未映射的扩展会简化或丢失。请保留原件。

结构参考 [Microsoft PresentationML](https://learn.microsoft.com/en-us/office/open-xml/presentation/working-with-presentation-slides)。运行 `scoop test src/scoop.office.pptx --release`。
