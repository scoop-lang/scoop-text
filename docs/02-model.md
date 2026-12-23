# 02 · 数据模型

[← 系统边界](01-architecture.md) · [总览](../README.md) · [API →](03-api.md)

> 本章记录完整设计目标。0.1.0 已交付的接口、与设计的差异和测试结果见[实现与验证范围](08-implementation.md)。

本章规定字段语义、索引和不变量。类型签名用于评审，`T?` 表示 `Option<T>`，`None` 表示明确缺省。值记录优先用不可变 `struct` 或带载荷的 `enum`。含索引表的大快照、受控构造器和原生资源使用 `class`。所有数组在发布时冻结，元素不引用可变的宿主对象。

## 1. 标识与文本位置

| 类型 | 字段或取值 | 规则 |
| --- | --- | --- |
| `SourceStamp` | `paragraphId: Long`、`revision: Long` | 由宿主分配，在一份文档内唯一标识一次段落内容版本。内容或排版样式变化要换版本。不可据此直接命中跨文档缓存。 |
| `ByteRange` | `start: Long`、`end: Long` | 原始段落 UTF-8 半开区间 `[start,end)`，端点必须在标量边界。 |
| `Affinity` | `Upstream / Downstream` | 同一位置选前一段内容的末边或后一段内容的始边，与左右方向无关。 |
| `Position` | `offset: Long`、`affinity: Affinity` | 默认取 Downstream。只在对应源快照中使用。宿主跨修订移位。 |
| `ObjectKey` | `Number(Long) / Text(String)` | 两类键互不相等，段内唯一。 |
| `PreparationId` | 引擎分配的不透明身份 | 绑定一次准备的完整输入、后端、字体和规则。公开续排位置只在该准备实例内有效。 |
| `FontKey` | 字体源身份、字面索引、规范化轴值、合成参数 | 字节字体按内容身份和集合索引识别。系统字体键限于可验证的字体环境。 |

**四种索引分别保存。** UTF-8 源偏移用于 API，UTF-16 和标量位置只用于平台转换，字素边界用于编辑，字形索引用于绘制。塑形簇和字素是两套多对多关系。内部 `BoundaryIndex` 记录标量起点、UTF-16 累计量、扩展字素边界、词段、强制断行点和可选断行点。允许分块或稀疏存储。

- 不改写原始文本。大小写转换、软连字符、隐藏内容等通过 `SourceMap` 保留来源。
- 单次输入代表同样式规则的一段。CRLF 整体、CR、LF、NEL、LS、PS 均强制换行。BiDi 段落分隔按 UAX #9 的 B 类边界处理，CRLF 归并，LS 等软换行保留段落上下文。需要独立段落样式时由上层拆分输入。
- 文档中的位置是宿主的内容节点加段内位置。引擎不保存全篇绝对位置。IME 可报告字素内部的标量位置，视觉光标按亲和性吸附，源位置仍保留。
- 所有前缀和、字节数与绑定层长度转换都检查溢出。后端索引空间不足时报告 `LimitExceeded`，不得直接截断或在任意字节拆段。

## 2. 段落输入

| 类型 | 字段 | 约束 |
| --- | --- | --- |
| `ParagraphInput` | `stamp: SourceStamp`、`text: String`、`base: RunStyle`、`runs: Array<StyleRun>`、`objects: Array<InlineItem>`、`ruby: Array<RubySpan>`、`style: ParagraphFormat` | 同一输入可在不同引擎中重新准备。空段用 base 度量。 |
| `StyleRun` | `range: ByteRange`、`style: RunStyle` | 已经完成继承的完整样式。非空、按起点递增、无重叠。空隙使用 base。 |
| `RunStyle` | `font: FontRequest`、`language: String`、`features: Array<Feature>`、`tracking, wordSpacing, baselineShift: Double`、`scaleInline: Double`、`heightFactor: Double?`、`orientation: Orientation`、`transform: TextTransform`、`paintId: Long` | 默认语言 und、间距和位移 0、缩放 1、自然高度、方向 Mixed、原文、画笔 0。升高基线使用正值。 |
| `FontRequest` | 有序 `families`、`size`、`weight`、`width`、`slant`、`axes`、`synthesis` | 家族非空。字号大于 0。默认字重 400、宽度级别 5、直立、不合成。范围与旧库一样取 1…1000、1…9。 |
| `Feature / Axis` | 四字节 ASCII 标签和 `Int / Double` 值 | 标签唯一。特性值非负，轴值须在精确字面允许范围。 |
| `InlineItem` | `key`、`range`、`alternateText`、`size: LogicalSize`、`alignment: ObjectAlignment` | 明确标记的一个 U+FFFC 占三个字节。零大小仍有身份。字面 U+FFFC 可以是普通文本。 |
| `RubySpan` | 基文 `range`、注音 `text`、`style: RunStyle`、位置、对齐、允许的分组边界 | 基文起止为字素边界，组间可断，禁止交叉、嵌套、覆盖对象或硬换行。 |
| `PaintStyle` | 前景、背景、下划线、删除线、着重号、描边与阴影 | 由绘制端的 `Palette` 按 paintId 查找。颜色使用非预乘 sRGB。会占用额外排版空间的注音或着重号预留量由输入单独指定。 |

`ObjectAlignment` 支持相对于 Alphabetic 或 Ideographic 基线的指定偏移、基线上方、基线下方，以及行框起端、中央、末端。基线偏移以对象块轴起点为 0。复用旧接口时保留原始对象键及替代文本。

格式边界可处于同一个字素内部。影响塑形的属性以字素首个标量为准，出现冲突时记录 `StyleBoundaryAdjusted`。纯绘制边界保留源范围，内部连字着色规则见[算法](04-composition.md#paint)。相邻相容的样式片段合并塑形。

## 3. 段落格式与单位

| `ParagraphFormat` 属性 | 取值、默认及含义 |
| --- | --- |
| `writingMode`、`baseDirection` | HorizontalTb、VerticalRl、VerticalLr。默认横排，方向 Auto 按首个强字符决定，无强字符回落 Ltr。允许显式 Ltr、Rtl。 |
| `alignment`、`lastAlignment` | Start、End、Center、Justify、Distribute。默认均为 Start。旧物理 Left、Right 依据横排基方向换算。 |
| `startIndent`、`endIndent`、`firstLineDelta` | 段内逻辑长度，默认 0。首行额外偏移可为负，悬挂缩进通过正的 startIndent 和负的 firstLineDelta 组合。缩进后不能越过区域。 |
| `lineHeight` | Natural、Multiple(倍率)、AtLeast(长度)、Exact(长度)。有参数时均为正。 |
| `tabs`、`defaultTab` | 升序显式制表位，每项带距离、Start、End、Center 或 Decimal 对齐、分隔符和前导符。默认间隔为 4 倍基准字号，显式值须为正。 |
| `breakPolicy`、`hyphenation` | 默认按语言规则断行，超长内容 EmergencyGrapheme。断词支持 Off、Manual、Dictionary，默认 Manual。 |
| `eastAsian` | 禁则表、标点挤压和悬挂、汉西和汉数字间距、严格程度及网格。按配置解析，不自动推断 Word 版本。 |
| `whitespace`、`wrap` | 默认 Preserve、Wrap。支持保留换行的空白折叠、NoWrap。保留原文及映射。 |
| `algorithm` | 默认 Greedy。可选 Optimal，只用于提前知道全部行宽的受支持场景。 |
| `emphasisReserve`、`grid` | 默认 0 和 None。网格包含可选字距、基线步长和相位，换区域时由宿主传入新的网格原点。 |

所有布局长度为有限 `Double`，同一次请求使用同一种逻辑单位。文档推荐 pt，1 pt 等于 20 twip 或 12,700 EMU。UI 可整段使用原有逻辑单位。转换只在边界发生。不得把 Word 自动行距的 240 分之一行当成 twip。字号、缩放和倍数严格为正，字距可以为负。

为保证临界断行复现，建议在后端度量进入核心时以每逻辑单位 65,536 格进行一次最近偶数舍入。约束、度量、间距和对齐计算采用检查溢出的 `Long`，对外恢复 Double。分摊余数按视觉行进顺序处理。此精度为待验证的设计值，精度变化需要升级规则版本。像素吸附只在绘制端发生。

## 4. 几何与区域

- `LogicalSize(inline, block)` 表示沿行前进和沿行间推进的长度。`Interval(start, end)` 使用行内轴半开区间，起点小于终点。
- `Region` 有限行内宽度、可选块轴容量、网格相位及 `BandSource`。简单矩形使用整行区间。行内宽度允许 0，空条带需要显式说明下一次尝试位置。
- `BandQuery(blockStart, blockExtent)` 请求整个行高覆盖范围内都可用的区间。结果为 `Open(intervals)`、`SkipTo(block)` 或 `End`。Open 的区间有序、无重叠且在区域内。相接区间先合并。SkipTo 必须严格前进。
- `LayoutPoint(x,y)`、`LayoutRect(x,y,width,height)` 使用片段左上角为原点的物理坐标。`LayoutSize(width,height)` 是片段布局框尺寸。均独立于图形库类型。

定义沿字行前进的坐标为 i，块方向坐标为 b。I 为区域行内长度，B 为最终片段实际占用的块向长度。令 u 为正向时的 i 或反向时的 I−i，正反向由段落基方向决定。边界点转换如下。

| 书写模式 | 物理点 (x, y) | 行推进方向 |
| --- | --- | --- |
| HorizontalTb | (u, b) | 向下 |
| VerticalRl | (B−b, u) | 向左 |
| VerticalLr | (b, u) | 向右 |

轴变换定位边界点，矩形取四角包围盒。字形自身朝向由塑形与逐字旋转决定，不能再对字形做镜像。局部 BiDi 重排仅改变行内片段顺序。宿主用块起点对齐片段，VerticalRl 的物理右边贴合宿主给定的块起边。

## 5. 从字符到字形

| 记录 | 核心字段 | 归属 |
| --- | --- | --- |
| `Analysis` | 源范围、段落基级、每段嵌入级、Script、语言、字素与断行表 | 准备阶段内部 |
| `SourceMapEntry` | `source: ByteRange`、目标片段编号和局部范围、`kind`、锚点 | 贯穿转换、塑形、输出 |
| `ShapeRun` | 源范围、FontKey、语言、Script、方向、级别、塑形特性、字形缓冲区 | 可复用的未断行结果 |
| `Cluster` | 源范围、局部字形范围、字素边界、advance、安全标记 | 逻辑序有索引，字形范围可为空 |
| `PlacedGlyph` | `id: Int`、`origin: LayoutPoint`、advance、旋转角、簇编号、墨迹范围 | 最终定位，绘制端无需重新排字 |
| `GlyphRun` | `font: FontKey`、字号、行内缩放、方向、嵌入级、源范围、簇和已定位字形 | 输出的视觉顺序。具体字体与字形编号配对使用。 |

`SourceMapEntry.kind` 区分 Original、Transformed、Object、Suppressed、Generated 和 Annotation。自动连字符、前导符、自动省略号为生成内容，锚在一个空源范围。手动软连字符仍有源范围。隐藏文字可以没有目标字形。预编辑内容先由编辑器生成投影输入，编辑器保留文档到投影的映射。

对于单个连字覆盖多个字素，簇记录多处光标停靠点。对于方向控制符等零宽内容，源偏移保留，可见查询遵循[查询约定](03-api.md#queries)。禁止假设按视觉顺序遍历的偏移单调递增。

## 6. 行与片段

| 输出 | 必需内容 |
| --- | --- |
| `IntrinsicSizes` | `minimum`、`preferred`。按默认语言断行可达到的最小宽度和仅保留硬换行时的自然宽度。另报告最大不可分项。 |
| `LineSegment` | 实际占用的区间、源范围、视觉序 GlyphRun、对象位置、使用宽度、含尾随空格的宽度、悬挂量。 |
| `LineBox` | 段内行序号、源范围、去硬换行后的内容范围、可见源范围数组、逻辑行框、基线组、ascent、descent、行间空白、断行原因、全部 LineSegment。 |
| `CaretStop` | Position、段内行序号、区间编号、嵌入级、局部位置、高度与方向。允许几处停靠点物理重合。 |
| `ObjectPlacement` | 键、源范围、行与区间编号、物理矩形、基线。未布局或被截掉的对象不产生命中框。 |
| `ParagraphFragment` | 来源及环境标识、`consumed`、`hidden`、`lines`、`size`、`usedBlock`、`inkBounds`、`overflow`、对象、绘制项、映射、诊断和查询索引。 |

`LineBox.range` 包含硬换行及尾随空格。`contentRange` 只去掉硬换行。尾随空格可能不参与对齐，但保留编辑位置。`visibleRanges` 可有多个区间，禁止用单一左右包围范围代表所有可见字符。墨迹外溢、布局框溢出和源文本未消费分别记录。

行在算法中使用逻辑坐标。已发布片段内的字形、光标和对象均为片段局部物理坐标。逐行调用产生的独立行片段以本行块起点为原点，同时返回该行在目标区域中的块位置。整段组装统一变换，禁止对已定位结果重复累加偏移。

## 7. 续排状态

`LineCursor` 是不可伪造的只读值。外部可读 `offset: Long`、`lineOrdinal: Long` 和 `pendingEmpty: Boolean`，内部还包含 PreparationId、段首状态、断词上下文、必要的续接信息与算法计划身份。没有页号、区域坐标、旧行宽或渲染句柄。

| 当前状态 | 消费行为 | 后继 |
| --- | --- | --- |
| 普通内容 | 至少一个完整字素或原子对象，可带硬换行 | 下一位置，或完成 |
| 末尾的硬换行 | 消费整个换行 | 在文本末尾产生 pendingEmpty |
| 空段或 pendingEmpty | 排一行空内容，使用有效样式度量 | 完成，不再返回游标 |
| 暂无空间 | 不消费源内容 | 返回原游标，宿主换区或采用明确的溢出策略 |
| 显式截断 | 未显示的源内容记入 hidden | 本次显示结束，不产生可续排游标 |

只有被接受的行改变游标。可在任意已接受行之后取得检查点。回退由调用方保留此前的游标完成，不在引擎内部修改全局指针。相同 offset 不代表相同续排状态，尤其是空末行、连字符和首行缩进。
