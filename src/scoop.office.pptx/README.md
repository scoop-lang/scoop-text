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
- `writePptx` 生成新的主题、母版、版式、演示页、备注和资源。备注母版使用独立的主题部件。按[占位符继承规则](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-oi29500/3ec954b2-37a6-41da-8973-04a592c91fb2)为页面生成对应版式，重复或越界的占位索引退化为独立形状。复杂组合变换、母版背景图、合并单元格、图表子资源、自定义路径和多媒体动画、宏和未映射的扩展会简化或丢失。请保留原件。

## 标识、分节和放映

`identifyPresentation` 给新文档中的幻灯片和对象补齐标识。打开 PPTX 时已完成这一步。页标识对应 `p:sldId`，对象标识对应页内的 `p:cNvPr`。重排时保留原标识，复制页时分配新页标识，复制对象时分配新的页内标识。在同一会话中避免复用已删除的标识。

- `PptxSection` 的 GUID 和名称随页保存。连续页面属于同一节时共享 GUID。写出时按顺序生成 [p14:sectionLst](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-pptx/5bd8a237-8753-4d05-b757-c5e84e5d1ba6)。
- `PptxTheme` 保存主主题名称、标题字体、正文字体和十二个 DrawingML 颜色槽。页面保存 `layout`、`layoutName` 和占位对象的几何。多母版文件以已解析的页面内容和首个主主题导出。
- `PptxTransition` 的时长和定时换页均以毫秒表示，`advance = -1L` 关闭自动换页。`click` 单独控制单击换页。时长采用 [p14:dur](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-pptx/99b95b35-568a-4652-9cba-df3d1175952f) 并提供标准速度档位。
- `PptxAnimation` 以对象 ID 为目标。按数组顺序编排出现、淡化、擦除、飞入和缩放，支持退出、延迟以及 `click`、`with`、`after` 三种触发。删除对象时一并移除指向它的效果。`pptxTimeline` 算出相对每个单击组起点的毫秒时间，组零进入页面即播放。
- 标准演示时间线和常见过渡可写回 PPTX。未识别的预设会简化，交互触发器、按段落的子时间线、声音、视频和自定义运动路径无法完整还原。PPT、ODP 和旧版 DPS 适配器尚未映射这些新字段。

结构参考 [Microsoft PresentationML](https://learn.microsoft.com/en-us/office/open-xml/presentation/working-with-presentation-slides)。运行 `scoop test src/scoop.office.pptx --release`。

## 编辑几何

`pptxArrange` 通过稳定的形状 ID 对齐、等距分布、统一宽高、旋转或翻转。默认参照所选对象外框，传入页面宽高可改为按页对齐。`pptxResizeTable` 在保留形状 ID 和既有单元格文字的前提下调整行列。调用方通过 `PresentationPatch` 提交新快照，协作、撤销和只读检查沿用同一入口。
