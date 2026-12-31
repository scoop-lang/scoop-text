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
- `PptxParagraph.layout` 保存左右边距、首行缩进、首个左对齐制表位、行距和段前段后间距。`hangingPunct` 保留从母版或段落解析出的行末标点悬挂选项。缩进相对于左边距，负值表示悬挂缩进。`PptxSpacing.points(single)` 可将比例间距按单倍行高换算为磅。`PptxFont.spacing` 是以磅为单位的附加字距，`baseline` 是相对于原字号的偏移比例。
- `pptxTextInsets(shape)` 按左、上、右、下返回导入文本框的内边距，缺少文本框属性时返回空数组。`pptxShapePaths(shape)` 读取自定义形状中的数值路径，支持移动、直线、二次和三次贝塞尔曲线及闭合命令。遇到未支持的公式或弧线时返回空数组，调用方可回退到常规形状绘制。
- 改写 `shape.text` 时，`pptxRewriteRuns` 按字素边界重新映射文字范围。未变的开头和结尾保留原样式，中间被替换的内容按原范围的比例分配。段落、链接和字段保存在 `paragraphs`。可用 `pptxShapeProperty` 对整个对象设置字号、字色或字体。
- `PptxPresentation.templates` 保存母版、版式和备注母版，包括未使用的版式及其形状。页面通过 `layoutId` 引用版式，版式通过 `parent` 引用母版。`pptxManageTemplate` 可新建、复制、重命名、删除或应用版式。`pptxTemplateProperty` 修改模板对象，`pptxResolveTemplates` 重新计算仍在继承的占位符位置。页面直接移动过的对象保留本地坐标。
- 通过 `pptxDecorations` 和 `pptxBackgroundImage` 获取适用于本页的背景图形和图片。图片保留字节和 MIME 类型。组合的 `children` 保留局部坐标，`viewport` 对应子坐标系原点和范围。逐层应用缩放、翻转和旋转。可通过 `pptxGroupMember` 按 ID 编辑任意层成员。`pptxDuplicateShape` 给所有后代分配新 ID。
- 表格纯文本按换行分行、制表符分列。`pptxTable` 返回行高、列宽、跨行跨列、样式 ID、带状行等条件区域以及各单元格覆盖值。`pptxTableBoxes` 解析显示尺寸和样式，跳过合并区域中被覆盖的单元格。`pptxTableCommand` 用从零开始的行、列定位单元格，支持合并、拆分、设置行高列宽、填充、边框、对齐和字体等。
- `pptxAppearance` 返回原始填充、线条、渐变、阴影、裁剪和文字排版参数。文稿的 `fonts` 保留各字形样式的嵌入资源。
- [SmartArt](../scoop.office.smartart/README.md) 使用独立的图示模型。`pptxNewSmartArt` 新建对象，`pptxEditSmartArt` 修改大纲、节点和设计，`pptxSmartArtShapes` 返回绘制用图形。缓存中的 ID 和幻灯片图形 ID 分开管理。对图示进行结构编辑会触发重排。
- `pptxSmartArtLayouts()` 返回 168 个布局键，配合 `pptxSmartArtLayoutCategory` 和 `pptxSmartArtLayoutName` 生成分类菜单。`pptxWithSmartArtLayout(shape, bytes)` 也可直接应用 DrawingML 布局定义。`pptxSmartArtLayoutFile` 仅为已知的标准布局返回文件名，未知键返回空字符串。
- `pptxAppearance(shape)` 解析填充、轮廓、图片裁剪与亮度、阴影、文字方向和图表样式。透明度、裁剪边距和渐变位置用比例表示，角度用度数表示。编辑填充或线条后，渲染器应重新查询外观。
- `pptxLineStyle(shape)` 合并主题和局部线条设置。用 `pptxWithLineStyle(shape, style)` 替换整组属性，或用 `pptxLineProperty(shape, "lineDash", "custom:8 3 1 3")` 修改单项。线宽以磅计，自定义虚线按线宽倍数交替指定实段和间隔。支持实线和 10 种预设虚线、端帽、连接与斜接限制、内沿或居中、五种复合线，以及纯色、透明度、渐变和 54 种图案填充。可用 `pptxPatternNames` 枚举图案。
- `PptxStroke.start` 对应路径起点 `headEnd`，`end` 对应终点 `tailEnd`。每一端独立指定 `none`、`triangle`、`stealth`、`diamond`、`oval` 或 `arrow`，用 `w` 和 `len` 分别选择 `sm`、`med`、`lg`。渲染器沿实际路径的端点切线绘制，宽度垂直于切线。
- `PptxPresentation.fonts` 按字体族和字形样式保留原始嵌入资源。库本身不安装字体。宿主可以在显示该文稿期间解码和注册字体，保存时保留原始字节。
- `pptxNewChart` 创建嵌入图表，`pptxChartData` 和 `pptxEditChart` 使用首行系列名、首列类别的制表符分隔文本。图表模型与 [XLSX](../scoop.office.xlsx/README.md) 共用。未编辑图表保留原部件和嵌入工作簿。改写数据时同时更新图表缓存和内嵌工作簿，按系列建立新工作表，原工作簿内的公式和其他工作表不会迁移到新工作簿。
- `pptxNotesMaster`、`pptxNotesPage`、`pptxNotesNumber` 读取或更新备注页码。新备注使用标准的 `sldNum` 占位符和 `slidenum` 字段。页面排序后刷新字段显示值。备注正文、逐页覆盖和母版分别保存，备注母版使用独立主题。
- OLE 和 ActiveX 等对象经过 [ObjectPresenter](../scoop.office.objects/README.md) 提供非激活预览，不执行控件。SmartArt 自定义布局重排、部分内置表格样式和主题效果、外部数据链接、宏及未映射的扩展仍有限制。编辑复杂文件前请保留原件。

## 编辑示例

```scoop
fun changeTable(table: PptxShape): PptxShape {
    val merged = pptxTableCommand(table, 0L, 0L, "merge", rows = 1L, columns = 2L)
    val shaded = pptxTableCommand(merged, 0L, 0L, "fill", "E1EDFA")
    return pptxTableCommand(shaded, 0L, 0L, "size", "20")
}
```

## 标识、分节和放映

`identifyPresentation` 给新文档中的幻灯片和对象补齐标识。打开 PPTX 时已完成这一步。页标识对应 `p:sldId`，对象标识对应页内的 `p:cNvPr`。重排时保留原标识，复制页时分配新页标识，复制对象时分配新的页内标识。在同一会话中避免复用已删除的标识。

- `PptxSection` 的 GUID 和名称随页保存。连续页面属于同一节时共享 GUID。写出时按顺序生成 [p14:sectionLst](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-pptx/5bd8a237-8753-4d05-b757-c5e84e5d1ba6)。
- `PptxTheme` 保存主主题名称、标题字体、正文字体和十二个 DrawingML 颜色槽。页面保存 `layout`、`layoutName` 和占位对象的几何。导出时保留原来的母版与主题关系，新增版式会挂到相应的母版。
- `PptxTransition` 的时长和定时换页均以毫秒表示，`advance = -1L` 关闭自动换页。`click` 单独控制单击换页。时长采用 [p14:dur](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-pptx/99b95b35-568a-4652-9cba-df3d1175952f) 并提供标准速度档位。
- `PptxAnimation` 以对象 ID 为目标。按数组顺序编排出现、淡化、擦除、飞入和缩放，支持退出、延迟以及 `click`、`with`、`after` 三种触发。删除对象时一并移除指向它的效果。`pptxTimeline` 算出相对每个单击组起点的毫秒时间，组零进入页面即播放。
- 标准演示时间线和常见过渡可写回 PPTX。未识别的预设会简化，交互触发器、按段落的子时间线、声音、视频和自定义运动路径无法完整还原。PPT、ODP 和旧版 DPS 适配器尚未映射这些新字段。

结构参考 [Microsoft PresentationML](https://learn.microsoft.com/en-us/office/open-xml/presentation/working-with-presentation-slides)。运行 `scoop test src/scoop.office.pptx --release`。

## 编辑几何

`pptxArrange` 通过稳定的形状 ID 对齐、等距分布、统一宽高、旋转或翻转。默认参照所选对象外框，传入页面宽高可改为按页对齐。`pptxResizeTable` 在保留形状 ID 和既有单元格文字的前提下调整行列。调用方通过 `PresentationPatch` 提交新快照，协作、撤销和只读检查沿用同一入口。
