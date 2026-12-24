# 文档表格排版

`layoutTable` 使用同一组列宽，把表格放入高度可变的页面或分栏。它返回文字、边框和源位置，绘制和命中测试由宿主完成。作为文档块使用时，将同一份 `TableSpec` 交给 `BlockContent.Table`。

## 建表

下面的表格有两列。标题横跨两列，第一列的「华东」纵跨两个明细行。被覆盖的格子省略即可。示例中的 `engine` 由调用者管理，须保持打开直到排版结束。

```scoop
import scoop.document.layout.*
import scoop.text.layout.*
import scoop.text.layout.host.*

fun inventory(
    engine: LayoutEngine,
    style: RunStyle,
    remaining: Double,
    bodyHeight: Double
): TableLayout {
    val title = engine.prepare(plainParagraph(SourceStamp(1L, 1L), "分区库存", style))
    val area = engine.prepare(plainParagraph(SourceStamp(2L, 1L), "华东", style))
    val first = engine.prepare(plainParagraph(SourceStamp(3L, 1L), "上海  32", style))
    val second = engine.prepare(plainParagraph(SourceStamp(4L, 1L), "杭州  19", style))
    val pad = CellInsets(4.0, 4.0, 3.0, 3.0)
    val table = TableSpec(
        [ColumnConstraint(60.0, Some(90.0)), ColumnConstraint()],
        [
            TableRow([TableCell(title, 0L, columnSpan = 2L, padding = pad)]),
            TableRow([
                TableCell(area, 0L, rowSpan = 2L, padding = pad, alignment = CellAlignment.Center),
                TableCell(first, 1L, padding = pad)
            ]),
            TableRow([TableCell(second, 1L, padding = pad)], allowSplit = false)
        ],
        headerRows = 1L
    )
    return layoutTable(table, 240.0, { i -> if (i == 0L) remaining else bodyHeight })
}
```

## 在表内交付可见页

将固定列宽和按需供行的 `TableRowSource` 交给 [DocumentPager](README.md#渐进分页)。下面的 `prepareRow` 在排版线程为指定行切分单元格并准备段落，`post` 把只读结果交给窗口。首批请求一页，后续沿用同一次分页的跨行单元格和段落游标。

```scoop
val col = ColumnConstraint(160.0, Some(160.0))
val rows = TableRowSource(rowCount) { r -> prepareRow(r) }
val grid = TableSpec([col, col, col], headerRows = 2L, source = Some(rows))
val source = DocumentSource(paper, 1L) { _ -> DocumentBlock(BlockContent.Table(grid)) }
val pager = DocumentPager(engine)
val finished = pager.paginate(source, firstPages = 1L, control = Some(control)) { prefix ->
    post(prefix)
}
post(finished)
```

- `TableSpec.rows` 继续接受现成数组。使用 `source` 时让数组保持为空，通过 `rowCount` 读取含表头的总行数。回调从 0 开始按顺序提供不可变行。同一块本次排版中重复表头或重试锚点会复用已经提供的行。再次求解可以重新调用提供器。
- 所有列的最小值和最大值相等时，文档分页器可跳过全表宽度测量。遇到纵向合并，先测量由跨度连在一起的行，保证高度分配一致。一个很长的单元格仍需测出整格高度。自动列宽依赖其余行的固有宽度，需要先遍历所有行。独立的 `layoutTable` 保持完整列宽诊断和完整结果。
- 跨页时先封存本页所有单元格，包括尚未结束的纵向合并。分栏时以物理页为单位交付。部分结果里的 `knownBlocks` 包含已经能定位首页的表格。表尾是否结束还要看 `isComplete`。最后一页可继续容纳后续段落。
- 每行在首次加载时校验。后续行有错误或请求取消时，已发布页保持不可变。宿主要处理失败或取消，不能把部分结果用于完整导出。编辑时请中止旧请求并使用新快照。分页器不会把半张表当成完整检查点回放，也不会在检查点里保留供行回调。

[框架测试](tests/tables.scoop)覆盖中断重启、多栏、合并、浮动锚点和后续行失败。[Word Lite 的单表验收](../../examples/word-lite/TABLES.md)包含编辑与只读窗口的首帧测量。

## 跳到尚未顺排的单表页面

[TablePageIndex](src/navigation.scoop)给单栏、固定列宽、等高纸张上的单表提供独立的导航预览。正文各行可以拆页、跨列，不能有跨行依赖。表头可以重复。每个索引由一个排版线程持有，字体、几何、对象尺寸或文档改变后重建。滚动只改变查询范围。

```scoop
val column = ColumnConstraint(160.0, Some(160.0))
val index = TablePageIndex(
    paper, [column, column, column], rowCount, 2L,
    { row -> shapeKey(row) },
    { row -> prepareOriginalRow(row) }
)
val window = index.preview(300L, pageCount = 3L, control = Some(control))
```

- 页、行下标都从 0 开始，行总数含表头。这里查询第 301 页起的 3 页。超过估算末页时从估算末页返回。`previewStart` 为预览起始页，`pageCount` 为右侧开区间边界，`isComplete` 为假。两者之间是当前有效范围。不能将上界用作文档总页数。
- `shapeKey` 相同的行预计有相同的行高、可拆分性与分页行为。索引按需扫描行键，对首次遇到的形状抽样测量，复用相同起始高度的分页结果。每个页边界保留跨入该页的原始行和起始高度。查询时仅从该行开始实际续排。即使预测使用了相同样本，绘制与命中仍使用目标行自己的段落。宿主提供的 `rowAt` 允许乱序和重复调用，区别于只按顺序供行的 `TableRowSource`。
- `indexedRows` 表示已扫描的行进度，包含跳过的相似行。`estimatedPages` 只有扫描到表尾才有值。首次远跳仍需读取到目标之前的行键。所有行形状都不同或单行特别长时，构建索引的收益会减小。近似行键可能导致估计页码变化。请标明预览状态，并在正式分页到达后替换。
- 预览使用独立的排版引擎。不要把其他线程准备的 `PreparedParagraph` 传入。可用 `WorkControl` 取消当前查询并继续在同一线程查询其他页面。[测试](tests/tables.scoop)检查了 1,002 行表格跳到第 301 页时的实际行读取次数，并核对了跨多页长行在每一页的文字范围与几何。

## 坐标和源范围

- 行、单元格、列和区域都从 0 编号。`rowIndex` 和 `cellIndex` 指向原行和该行内的单元格。使用数组时对应 `table.rows[rowIndex].cells[cellIndex]`。示例中「杭州」的 `cellIndex` 是 0，实际列号是 1。
- `regionHeight` 按区域序号递增调用，每个序号至多调用一次。首区域传入已有正文下方的剩余高度，其余区域可按浮动对象或脚注占用量分别计算。为判断是否该推迟一行，排版器可能提前读取下一处有空间的区域。
- `box`、`textX`、`textY` 使用段落引擎的距离单位，坐标原点是该区域中表格可用范围的左上角。绘制时加上区域原点。命中测试时从指针位置减去区域原点和文字原点，再调用 `fragment.hitTest`。
- `first` 与 `last` 表示原格边框的起止。短格已经排完或某个格的首行尚放不下时，仍有边框，`fragment` 可以是 `None`。空段落和末尾换行产生的空白行仍带真实片段。
- 原文位置由 `fragment.stamp` 和 `fragment.consumed` 给出，后者是相对于单元格段落的 UTF-8 左闭右开字节范围。分页使用 `LineCursor` 续排，末尾空白行可能有零长度范围。重复表头沿用原始行号、格号和字节范围。复制或汇总原文时应跳过 `repeatedHeader`。
- `lastRegion` 是表格排到的最后一个区域号。`usedHeight` 只计该区域所占的高度，包含重复表头。空行集返回 0、0.0 和空片段数组，不调用高度回调。

## 列宽、行高和跨页

1. 每格提供一个已准备的横排段落，内部可包含多种样式、硬换行和段内对象。列从左向右排列，起止内边距随段落基方向交换。`solveColumns` 同时考虑正文与合并格的固有宽度。`fill` 默认填满可用宽度，仍遵守列上限。最小宽度超过可用空间时检查 `columns.overflow`。受列上限阻挡的格子见 `columns.unmet`，索引按原行、原单元格顺序展开。
2. 行高先满足 `minHeight` 和普通单元格，再按跨度从小到大，将合并格所缺的高度均摊给所跨各行。`minHeight` 包含内边距，跨区域时按已用高度抵扣。每个有文字的分片保留上下内边距。完整格支持顶端、居中、底端对齐，拆开的格子从顶端续排。
3. 默认按完整文字行分割。`allowSplit = false` 优先把整行推到下一个区域。原表头尽量和首个正文行同栏，后续栏按 `headerRows` 重复完整表头。如果重复后容不下正文，或去掉重复表头后可以保住整行，就省去这一次重复。原表头本身过高时仍按普通行分页。
4. 遇到过矮的空栏，仅在下一栏更高时继续推迟，每轮最多尝试 8 次。超出可用整栏高度的不可拆行会按文字行拆开。如果连一行或一个段内对象也容不下，会保留完整首行并允许显式溢出，此时 `box.height` 或 `usedHeight` 可大于区域高度。强制列上限使文字没有任何可用宽度时，仍保留原格宽度和完整文字，文字片段可能超出格子。宿主可据此选择裁剪或提示溢出。

## 输入限制

至少提供一列。跨度须为正数且位于表内，不能互相重叠或纵跨表头与正文的分界。宽度、高度和内边距应为非负有限值。无效输入抛出 `IllegalArgumentException`，竖排单元格抛出 `LayoutException`，类型为 `LayoutError.Unsupported`。

高度为 0 的区域会被跳过。连续 256 个零高区域、同一行超过 4,096 个连续无文字的未完分片、距离溢出或浮点精度不足以继续前进时，以 `LayoutError.LimitExceeded` 结束。`WorkControl` 可取消排版。底层段落排版和高度回调抛出的异常会原样传递。
