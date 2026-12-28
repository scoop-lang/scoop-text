# scoop.document.layout

把段落和表格排成一份可以绘制、命中、继续编辑的文档。输入是内容、版式和已测量对象，输出是带源位置的页面快照。对单个文本框或标签，直接用 [scoop.text.layout](../scoop.text.layout/README.md) 即可。

运行时依赖文字内核。字体由调用者通过 `LayoutEngine` 提供。窗口、图片解码、文件交换、编辑历史和实际绘制归宿主所有。可参看 [富文档编辑器的文档适配](../scoop.document.editor/src/pages.scoop)和[绘制](../scoop.document.editor/src/drawing.scoop)。

横排正文的 `BlockFormat.leftOutset` 与 `rightOutset` 可以向左右页边距扩展可排区域，默认均为零。框内继续应用段落缩进。增量排版会以扩展后的宽度计算行数和复用位置。`DocumentNote.markerWidth` 是注释正文前的标号占位宽度，默认 24 个逻辑单位。宿主可以传入实际测量值。

当段末硬分页符后只剩段落标记时，宿主可把尾部空片段的 `BlockFormat.collapseEmpty` 设为 `true`。横排分页保留插入点几何信息，下一段从同一位置开始。此设置仅影响空片段。

## 从正文生成目录和脚注

```scoop
import scoop.document.layout.*
import scoop.text.*
import scoop.text.layout.*

fun composeReport(session: DocumentSession, style: RunStyle): DocumentLayout {
    val title = plainParagraph(SourceStamp(1L, 1L), "河岸走访", style)
    val text = plainParagraph(SourceStamp(2L, 1L), "石桥到码头步行约八分钟。", style)
    val foot = plainParagraph(SourceStamp(3L, 1L), "不含停留时间。", style)
    val blocks = [
        DocumentBlock(BlockContent.Text(title), BlockFormat(keepNext = true, heading = 1L)),
        DocumentBlock(BlockContent.Text(text))
    ]
    return session.layout(DocumentInput(
        PageFormat(660.0, 820.0, 54.0),
        blocks,
        notes = [DocumentNote(DocumentPosition(1L, 0L), foot)],
        contents = Some(Contents("目录", style, style))
    ))
}
```

在一个编辑会话内保留同一个 `DocumentSession(engine)`，由应用负责关闭引擎。一次性导出可用 `layoutDocument(engine, input)`。会话只供单一调用方顺序使用。取消、无效参数及无法放置的输入不会覆盖上次成功的结果。用 `clear()` 放弃复用。

## 输入怎样分层

| 输入 | 处理规则 |
| --- | --- |
| [样式、列表](STYLES.md) | 宿主先用 `StyleSheet` 解析继承和直接格式，再按源段落顺序调用 `ListNumbering`。把首片段的标记和预留宽度写入 `BlockFormat`。生成的前缀不占源字节。 |
| [页面和段落](src/blocks.scoop) | `PageFormat` 给出纸张、等宽栏、栏距和统一页边距。块的 `start` 可强制换栏或换页。给 `columns` 赋值会在新页开始一节，首块直接设置栏数。段前段后距、同页、段中不分和首尾最少行数都参与分页。超过整栏的约束会放宽，以便继续排版。竖排使用独立栏。 |
| [表格](TABLES.md) | `BlockContent.Table` 接受已准备的行数组或按行准备单元格的 `TableRowSource`。支持跨行、跨列、跨页拆行和重复表头。分片保留原来的行与单元格索引。表头副本可绘制，编辑时只改原文。 |
| [图片与浮动对象](src/regions.scoop) | `FloatAnchor.Page` 的页号从正文首页算起，矩形使用页内坐标。`Block` 的坐标相对栏左边与段首。段锚随重排移动，发生碰撞时尝试下移。横排可按矩形或多个局部矩形的并集绕排，支持单侧、上下和衬于文字下方。表格与竖排整体避让。 |
| [脚注与尾注](src/notes.scoop) | 按正文顺序提供 `DocumentNote`，锚点落在原文字素边界。脚注从引用所在页的页底开始分配空间，可跨页续排。尾注另起一页。页底预留量在一次求解中只增不减，引用移走后原页可能留白。默认上限为正文高度的 35%，64 轮仍未稳定会显式报错。 |
| [目录和域](src/contents.scoop) | `Contents` 收集标题级别，生成独立的前置目录页和目标页。为页码预留固定列。布局后用 `expand("第 {PAGE} 页，共 {NUMPAGES} 页", page)` 求页眉页脚文字，`{PAGEREF:0}` 指向第一个块。未知域按原样保留。 |

段内嵌入组件沿用 `ParagraphInput` 的对象键、尺寸和基线。可用 [scoop.text.layout.ui](../scoop.text.layout.ui/README.md) 测量真实子控件。浮动图片使用独立的几何，宿主以 `FloatPlacement.index` 查对应图像。

## 绘制和编辑

- 块、页、表格行和行内单元格索引从零开始。域展开成从一开始的显示页码。返回的所有页号已经包含目录偏移，`pageOf(block)` 指向正文块的首片段。
- `pieces` 给出正文片段和页内原点。先把指针转换到页内再调用 `hit(page, point)`。用 `locate(DocumentPosition(...))` 找回源片段，按 `x`、`y` 平移其局部光标和选区。偏移为段内或单元格内的 UTF-8 字节，单元格位置还要带上 `row` 和 `cell`。
- `borders` 包含所有单元格边框，包括文字已经排完的续格。`objects` 是浮动对象。`generated` 为目录、页码引用与注释，`references` 给出注号位置。生成项与重复表头不应写入可编辑正文。见[完整签名](src/document.scoop)。

## 增量分页和验证

[会话](src/session.scoop)保留上次成功的首轮与末轮分页。[复用检查](src/incremental.scoop)要求保留未变块或未变段落输入的实例。段落内容发生变化时保持段落 ID，更新源版本。已完整排好的数组表格按块复用。按需供行的表格在新版本中重新请求，宿主可以复用未变化的单元格段落。页面参数、脚注保留高度或相关区域的浮动对象变化时重新检查。起排位置变化后可复用满足下方条件的整段。传入 `WorkControl` 可取消工作。

`stats` 中的 `composedBlocks`、`reusedBlocks` 和变化范围描述最后一轮正文分页，`passes` 记录求解轮数。文档适配、匹配检查、快照组装、目录和注释仍有额外工作。[420 段用例](tests/document.scoop)中，等高编辑只重排 1 段，复用 419 段。插入、删除与改栏后还会对照独立全量结果。这个数字不能推算整次按键的耗时。

在具备 Skia 头文件的工作区执行 `scoop test src/scoop.document.layout --release`。更多用例见[表格](tests/tables.scoop)、[样式和列表](tests/styles.scoop)与 [Word Lite 验收](../../examples/word-lite/README.md)。

当前分节共用纸张和页边距，段锚定位到块首，固定页对象的纸张边界与页底注释避让由宿主控制。暂未覆盖连续分节的末页平衡、任意曲线紧密绕排、通用域表达式或 Word 特定兼容模式。

## 连续滚动与只读查询

- 对同一份不可变结果重复调用 `layout.page(n)`，可直接取得该页 `pieces`、`borders`、`objects`、`generated` 和 `references` 在原数组中的下标。稀疏索引保留绘制顺序，空页得到空数组，越界页抛出异常。根据块号定位采用二分查找。重复表头保留原文字归属。
- `PageViewport(count, height, extent, gap, offset)` 适用于统一高度的纸张。按 `first..<limit` 遍历与可见区相交的页。`top(page)` 返回相对于视口的页顶。`pageAt(y)` 对页间隙返回 `None`。滚动与跳页都返回新视口并把偏移限制在文档内。`reveal(page, y, size, padding)` 按页内纵坐标和高度最小幅度滚动，适合让活动光标或查找结果保持可见。各参数使用与视口相同的单位。目标高于视口时优先显示起点。见[实现](src/viewport.scoop)和[只读 UI](../scoop.document.view/README.md)。
- 文档开头插入或删除内容后，未拆分的横排段落在相同栏宽、无绕排、无基线网格且空间足够时可平移复用。当页尾不足以放下整段，且孤行规则或段内不分页要求整段移入下一栏时，下一栏仍需满足上述条件。命中和页码使用新的放置坐标。`reusedBlocks` 包括这些平移块，`firstChanged` 和 `lastChanged` 记录重新组合的块，局部重绘仍需考虑位移。整份快照仍保存全部块和页面的几何信息。
- 段落准备结果和可用宽度都未变化时，保留同页约束所需的整段或首行高度。分页时会重新计算相邻段落的组合高度与段间距。

## 可见区优先排版

可在单独的排版线程使用 [TablePageIndex](TABLES.md#跳到尚未顺排的单表页面) 预览远处的表格页。对能从强制分页点独立组合的正文，先排局部文档，再用 `previewSection(section, firstPage, objects)` 映射页码和浮图下标。块号属于局部文档，宿主负责把位置映射回原文。

当 `previewStart` 有值时，有效范围是 `previewStart!!..<pageCount`。预览不加入正式分页序列，不能复用为完整检查点，不能用 `extendsPrefix` 续接已有页面绘制缓存。正式分页覆盖目标后再切换。参见 [Word Lite 的线程调度与验收](../../examples/word-lite/NAVIGATION.md)。

## 渐进分页

在排版线程创建并保留一个 [DocumentPager](src/progressive.scoop)。宿主可从同一份不可变的段落快照按序提供内容，在绘图线程消费已完成页面。以下的 `blockAt` 接受从零开始的块号，`post` 把快照放入宿主的 UI 队列。

```scoop
val pager = DocumentPager(engine)
val source = DocumentSource(paper, count, objects) { i -> blockAt(i) }
val finished = pager.paginate(source, firstPages = 1L, step = 4L, control = Some(control)) { prefix ->
    post(prefix)
}
post(finished)
```

- 宿主可以用 `emptyDocumentLayout()` 得到一张没有正文的空白页，无需创建引擎。窗口自行标记等待状态。空白页属于占位内容，不参与实际页数、命中查询和首屏计时。
- 每次调用按序加载每个访问到的块一次。排版器只预读同页约束所需的连续块。跨入下一页后，前面的完整页面可发布。段落以整段为单位。长表在表内跨页时即可交付，固定宽度的列支持[按需供行](TABLES.md#在表内交付可见页)。
- `firstPages` 指从文首到可见区域末尾所需的页数，下限为 1。后续增量至少为 `step` 页，并随已发布页数增长，减少重复构造前缀快照的开销。回调在调用线程同步运行，宿主可合并投递，避免占用窗口线程。
- 中间快照的 `isComplete` 为假，`pageCount` 表示可用页数，`knownBlocks` 给出已有首页定位的块数。仅查询已发布范围。页脚的 `{NUMPAGES}` 在最终结果返回前显示省略号。`extendsPrefix` 只接受同一次分页中严格增长的两个中间快照。完整结果由返回值交付，最后一页不会被提前封存。
- 源内容、字号或控件尺寸改变后，通过 `WorkControl` 取消旧任务，在同一个排版线程用新输入重启。对未变的块保留实例有助于复用检查点。调用方应丢弃旧版本已入队的消息，切换文件时可用 `clear()` 释放检查点。回调内不得重入分页器。宿主负责关闭引擎。
- 此接口处理正文、分栏、表格、嵌入对象和浮动锚点。自动目录和脚注尾注需要跨页求解，使用 `DocumentSession.layout`。导出和打印需要完整结果。

[Word Lite 线程与取消管理](../../examples/word-lite/src/background.scoop) · [快照一致性与取消测试](tests/document.scoop)
