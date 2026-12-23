# 03 · 公共 API

[← 数据模型](02-model.md) · [总览](../README.md) · [排版算法 →](04-composition.md)

> 本章记录完整设计目标。0.1.0 已交付的接口、与设计的差异和测试结果见[实现与验证范围](08-implementation.md)。

以下为拟议的 Scoop 接口摘要，省略实现、可见性修饰和导入。`Type.member` 表示所属类型，工厂和 builder 在对应包中公开。表中的 `=` 仅标记默认值。所有来源于旧库的类型均在适配器边界出现。完整字段语义见[数据模型](02-model.md)。

## 1. 入口与所有权

| 接口 | 契约 |
| --- | --- |
| `fontPack(entries: Array<FontEntry>): FontPack` | Skia 适配包。每条输入为别名、字体字节、集合索引和可选默认轴。保留注册顺序，验证数据后冻结，独立于原调用者。 |
| `skiaEngine(pack: FontPack, options: EngineOptions = defaults()): LayoutEngine` | 创建当前线程拥有的引擎。默认只用显式字体。缺少必要能力时构造失败。 |
| `skiaRenderer(pack: FontPack): SkiaRenderer` | 当前绘制线程单独打开同一字体包。可与引擎独立关闭。 |
| `LayoutEngine.environment: EnvironmentInfo` | 实际字体身份、后端和 Unicode 数据版本、可用能力、精度和规则版本。 |
| `LayoutEngine.prepare(input: ParagraphInput, control: WorkControl? = None): PreparedParagraph` | 验证输入、解析段落上下文，准备可复用分析。延迟塑形不得改变调用结果。 |
| `LayoutEngine.update(previous: PreparedParagraph, input: ParagraphInput, changes: ChangeSet, control: WorkControl? = None): PreparedParagraph` | 新旧输入完整可用。差量用于加速，不作为正确性的唯一依据。旧准备仍可用。 |
| `LayoutEngine.trimCaches(targetBytes: Long): CacheStats` | 尝试收缩非活动缓存，返回实际值。不能使已发布数据或活动准备失效。 |
| `LayoutEngine.close()`、`SkiaRenderer.close()` | Closeable，创建线程释放，允许重复关闭。关闭引擎后禁止使用其准备对象继续计算。 |

`FontPack` 是可分享的只读字节与描述值。`PreparedParagraph` 借用所属引擎，标识一个不可变输入，提供 `input`、`environment` 和 `start: LineCursor`。原生临时缓冲区在调用结束前归还，准备对象不独占待手动释放的句柄。`ParagraphFragment` 是脱离引擎的值快照，关闭引擎后仍能进行几何查询和读取绘制数据。

`EngineOptions` 包含规则配置、字体回退模式、缺字策略、Unicode 数据要求和缓存预算。`Pinned` 模式需显式字体与已核实的数据版本，禁止系统回退。`Platform` 模式允许系统候选并记录环境，精确字面无法跨线程恢复时仅承诺在原环境中绘制。

### 入口参数与能力协商

| 公开类型 | 字段或成员 | 用途 |
| --- | --- | --- |
| `FontEntry` | `family: String`、`data: Array<Byte>`、`collectionIndex: Int = 0`、`axes: Array<Axis> = []` | 显式字体包条目。拒绝空家族、空数据、不可用索引和非法坐标。 |
| `EngineOptions` | `fontMode`、`rules`、`required: Array<Capability>`、`missingGlyph`、`allowDegradation`、`cacheBytes: Long?` | 默认 Pinned、通用规则、基本能力、缺字框、不允许隐式降级和后端建议预算。预算 0 关闭闲置缓存。 |
| `RuleProfile` | `id: String`、`version: Long`、Unicode 数据要求、语言定制表及词典身份 | 值与版本同时进入缓存。未指定版本的 Pinned 模式使用构建时固定的数据版本，并把实际值写入环境信息。 |
| `Capability` | Basic、Vertical、LigatureCarets、SafeConcat、DictionaryBreaks、Hyphenation、Ruby、Optimal、SystemFonts | 语言特有能力在 EnvironmentInfo 中另列覆盖语言。Basic 包括双向分析、字素、换行、字体匹配、横向塑形及有定位的字形输出。 |
| `WorkControl` | `isCancelled(): Boolean`、`maxCandidates: Long?`、`maxBandQueries: Long?` | 只读取消源和可选上限，预算仅对一次请求生效。 |
| `FlowOptions` | `fit: FitPolicy`、`maxLines: Long?`、`onLimit: LimitAction` | `LimitAction` 为 Continue、Clip 或 Ellipsis(String)。 |

创建时逐项检查 required。缺少任何必需能力都以 Unsupported 失败，错误中附能力名、目标和实际版本。准备段落时再核对样式隐含能力。例如竖排需要 Vertical，注音需要 Ruby。自动检测到的缺失也必须显式报告。仅对文档规定了替代算法的可选项允许降级，例如缺少连字光标表时按字素分配位置。对无法准确定位的竖排禁止自动转为横排。

## 2. 输入构造

| 入口 | 说明 |
| --- | --- |
| `plainParagraph(stamp: SourceStamp, text: String, base: RunStyle, style: ParagraphFormat = paragraphFormat()): ParagraphInput` | 纯文本快捷入口。 |
| `paragraphInput(stamp: SourceStamp, base: RunStyle, style: ParagraphFormat = paragraphFormat(), build: ParagraphBuilder.() -> Unit): ParagraphInput` | 一次性构建，返回扁平不可变快照。 |
| `ParagraphBuilder.text(value: String)` | 以当前样式追加原文，U+FFFC 不自动变成对象。 |
| `ParagraphBuilder.span(style: RunStyle, children: ParagraphBuilder.() -> Unit)` | 进入完整样式，退出时恢复外层样式。可嵌套。 |
| `ParagraphBuilder.objectItem(key: ObjectKey, alternateText: String, size: LogicalSize, alignment: ObjectAlignment)` | 追加有身份的 U+FFFC，验证键和尺寸。 |
| `ParagraphBuilder.ruby(value: String, annotation: RubyAnnotation)` | 追加基文和独立注音数据，返回时只有基文计入源偏移。 |
| `resolvedParagraph(stamp, text, base, runs, objects, ruby, style): ParagraphInput` | 对应数据模型的同名字段，适合已有 rope、文档树和旧库适配器。验证全部源范围。 |
| `runStyle(font: FontRequest, configure: RunStyleBuilder.() -> Unit = {}): RunStyle` | 构建完整运行样式。`RunStyle.copy(configure)` 从当前值派生。 |
| `paragraphFormat(configure: ParagraphFormatBuilder.() -> Unit = {}): ParagraphFormat` | Builder 属性与模型同名。排版时不访问可变主题。 |

`RubyAnnotation` 提供文字、样式、位置、对齐和相对基文的分组边界。可用公共值构造器创建 `SourceStamp`、`FontRequest`、`ByteRange`、`LogicalSize`、`Position` 和字面输入记录。`PreparationId`、`LineCursor`、`PreparedParagraph` 及各结果类型只由引擎构造。

## 3. 三种布局方式

以下均为 `PreparedParagraph` 成员。繁重计算方法另接受可选尾参数 `control: WorkControl? = None`。控制器只用于取消和工作预算，不改变布局策略。

| 签名 | 用法 |
| --- | --- |
| `intrinsics(): IntrinsicSizes` | 求单元格最小宽度、文本框自然宽度。 |
| `layout(inlineExtent: Double, options: FlowOptions = flowOptions()): FlowResult` | 从 start 开始排无限块高的矩形。 |
| `natural(): ParagraphFragment` | 保留硬换行，按自然宽度布局。居中和末端对齐以实测自然宽度为参照。 |
| `flow(from: LineCursor, region: Region, options: FlowOptions = flowOptions()): FlowResult` | 跨页、分栏、非矩形区域。每次从目标区域块位置 0 开始。 |
| `nextLine(from: LineCursor, region: Region, blockStart: Double, fit: FitPolicy = FitPolicy.Defer): LineStep` | 从指定块位置尝试排出完整一行，可含多个区间，不隐式跳过空带。 |
| `boundaries(range: ByteRange, unit: BoundaryUnit): Array<Long>` | 读分析边界，返回区间内含端点的实际边界，单位可取 Scalar、Grapheme、Word、Sentence、LogicalLine。 |
| `wordAt(position: Position): ByteRange` | 返回所在词段，包括空白或标点段。首尾无可选段时取最近段，空文本返回空范围。 |

`rectRegion(inlineExtent: Double, blockLimit: Double? = None): Region` 构建简单区域。`bandRegion(inlineExtent, blockLimit, gridOrigin, source): Region` 注入 `BandSource`。该接口只有 `available(query: BandQuery): BandAnswer`，其输入和返回见[区域模型](02-model.md)。同一调用期间返回值必须稳定，禁止依赖调用次数或重入该引擎。`gridOrigin` 为本区域网格零线相对块起点的位置。

### 单行状态机

| `LineStep` 变体 | 调用方下一步 |
| --- | --- |
| `Placed(fragment, nextBlock, after)` | 片段只含当前一行，放于请求的 blockStart。nextBlock 为区域内下一行起点。`after: LineCursor?` 缺省表示段落结束。 |
| `Advance(nextBlock)` | 此处有障碍。移到严格更大的 nextBlock，用同一个游标再试。 |
| `NoSpace(reason, requiredBlock)` | 不消费字符，requiredBlock 为可知时所需的最小块尺寸。换区、改变约束或明确允许溢出。 |

`FitPolicy.Defer` 遇到块向容量不足返回 NoSpace。`AllowFirstOverflow` 只允许在区域起点放入一个块向超高的完整行，同时标记溢出。它不能越过排除区或凭空制造行内宽度。行内超长词按段落断行策略处理。

### 整段结果与截断

`FlowOptions` 包含 `fit`、`maxLines: Long?`、`onLimit`。默认 Defer、None 和 Continue。maxLines 有值时须为正且只限制本次调用。`FlowResult` 包含 `fragment`、`stop`、`next: LineCursor?` 和 `checkpoints: Array<LineCursor>`。每个已提交行存其行前游标，行后状态由下一检查点或 next 得到。空结果的高度和行数均为 0。

| `stop` | `next` | 语义 |
| --- | --- | --- |
| `Complete` | None | 包括可能的空末行在内全部完成。 |
| `RegionFull / LineLimit` | Some | 本次已经提交行，剩余内容从 next 开始。最后一行恰好完成时优先返回 Complete。 |
| `NoSpace(reason)` | Some(from) | 一行都无法提交。重复相同请求不会取得进展。 |
| `Truncated` | None | 调用方明确选择 Clip 或 Ellipsis(text)。片段记录可见范围与未显示内容，不能当作分页完成。 |

`onLimit` 同时约束容量用尽和行数上限。Continue 不插入省略号。Clip 与 Ellipsis 只在至少一行可排时生效。显式截断不能回传续排位置，宿主要继续阅读需按 Continue 重新请求。尾部空行被截断时即使 hidden 的字节长度为零，仍通过 Truncated 标明。逐行接口只做续排，不执行截断。

<a id="queries"></a>
## 4. 编辑几何

所有查询在 `ParagraphFragment` 上完成。不调用字体匹配、塑形或 Canvas 测量。输入点、输出矩形和移动确立的参考位置均在本片段坐标系中。

| 签名 | 返回语义 |
| --- | --- |
| `hitTest(point: LayoutPoint, mode: HitMode = HitMode.Nearest): Hit?` | 命中的 Position、行号、区间号、对象键、是否落在内容上。Strict 在区间外或空洞内返回 None。无行时均返回 None。 |
| `caret(position: Position, thickness: Double = 1.0): CaretGeometry?` | 包含主矩形、可选次矩形、行号及书写方向。厚度非负。合法但未排入此片段的位置返回 None。 |
| `snap(position: Position): Position?` | 字素内部的合法标量位置可按亲和性向前或向后吸附。仅投影视觉光标。 |
| `selection(range: ByteRange, mode: SelectionMode = SelectionMode.Line): Array<SelectionBox>` | 按行、区间与视觉方向拆框。Line 用行高，Tight 用字形或对象度量。空选区为空数组。 |
| `move(position: Position, command: Move, preferredInline: Double? = None): MoveResult` | 返回 Moved、AtBoundary 或 Unavailable。上下行导航保留目标行内位置。 |
| `lineAt(position: Position): Long?` | 返回片段内从 0 开始的行索引，与原段的 lineOrdinal 区分。 |
| `objectAt(key: ObjectKey): ObjectPlacement?` | 已布局的零尺寸对象可查，未显示对象返回 None。 |
| `copyText(range: ByteRange): String` | 仅允许本片段已消费的源范围，按逻辑顺序还原，行内对象替换为备用文字。整篇复制由文档层完成。 |

`Move` 包含逻辑前后字素、逻辑前后词、物理左/右/上/下、视觉行首尾、逻辑行首尾、段首尾。`AtBoundary` 报告目标方向、锚点及保留的目标列，宿主决定跨片段、跨栏和跨段行为。选择范围只要求标量边界，部分覆盖不可分字素时几何按整字素外扩，复制仍按原始范围。

当两个片段共享同一软换行偏移时，Upstream 属于前一片段，Downstream 属于后一片段。普通段首、段尾无另一侧时回落到唯一有效位置。若有空末行，末尾 Downstream 属于空行。BiDi 重合点选择可逆的等价停靠位置，不能假设任意点击都能恢复唯一源偏移。

## 5. 绘制、导出和兼容接口

| 签名 | 用途 |
| --- | --- |
| `ParagraphFragment.visit(visitor: PaintVisitor)` | 按视觉层序访问背景范围、字形批次、行内对象和装饰锚点。只读、同步，回调异常原样传回。 |
| `ParagraphFragment.glyphRuns(): Array<GlyphRun>` | 导出最终字形、字体键、簇和源范围，不触发重新测量。 |
| `ParagraphFragment.sourceMap: SourceMap` | 双向查询 `targets(range)`、`sourceOf(itemIndex, glyphIndex)`，关联源文本、生成字符和注音。 |
| `SkiaRenderer.draw(canvas, fragment, origin, palette, objects)` | Canvas 和 Point 来自 scoop.graphics。`Palette` 提供 paintId 对应的 PaintStyle，`ObjectPainter` 接收对象键与已定位矩形。绘制前验证字体环境及资源。 |
| `SkiaRenderer.paintBounds(fragment, palette): LayoutRect` | 在墨迹上加入下划线、描边、阴影的保守范围。外部对象越界墨迹由宿主另行合并。 |
| `convertStyle(style, paragraph, inlineMetrics): Conversion<ConvertedStyle>` | compat 包。转换旧 TextStyle、ParagraphStyle、InlineMetrics，分离字符样式、段落选项和截断策略。 |
| `convertContent(stamp, content, paragraph, inlineMetrics): Conversion<ConvertedInput>` | 完整保留旧 StyledText 的前提是可读已解析样式。缺少该能力时返回 Unsupported。 |
| `convertPosition(position): Position`、`toGraphicsPosition(position)` | 在同一原文字节序列上无损换算旧 TextPosition 和 Affinity。宿主另行验证版本。 |

`Conversion<T>` 为 Exact(T)、Approximate(T, differences) 或 Unsupported(reasons)。`ConvertedInput` 包含 ParagraphInput、Palette 和 FlowOptions。原生桥只能在有匹配 ABI 的版本启用。公开查询不导出原生句柄。

### 绘制访问顺序

`PaintVisitor` 的四个必需回调为 `background(range, rect, paintId)`、`glyphs(run, paintId, clip)`、`objectItem(placement)`、`decoration(range, baseline, bounds, paintId)`。所有位置都是片段局部物理坐标，clip 可为 None。绘制时只能依照访问顺序提交。颜色与装饰由 `Palette.resolve(paintId: Long): PaintStyle` 提供，对象由 `ObjectPainter.draw(canvas, placement)` 在已经应用片段平移的坐标系中绘制。对象绘制必须恢复画布状态。

`glyphRuns()` 只返回规范化后的最终字形序列，重复着色所需的裁剪批次不会重复字形。导出端以这份序列和 sourceMap 恢复源映射，不能按 `PaintVisitor` 的回调次数累加文本。`sourceOf` 的 itemIndex 指向规范化序列，glyphIndex 指向该项的局部字形。注音和生成字符使用显式类型，避免误复制。

## 6. 失败与诊断

| 情况 | 处理 |
| --- | --- |
| 不合法 UTF-8 端点、范围越界、非法厚度、重叠样式、非法区间、重复键 | `IllegalArgumentException`，含字段与范围。直接 caret 要求字素边界。 |
| 使用关闭的引擎、错误线程、重入、外来的或过期的游标 | `IllegalStateException`，不尝试用 offset 恢复。 |
| 后端失败、能力不可用、字体环境不符、尺寸或工作上限溢出、取消 | `LayoutException` 携带 BackendFailure、Unsupported、FontMismatch、LimitExceeded 或 Cancelled 及可用上下文。 |
| 字体缺字 | 默认显示缺字字形并附 MissingGlyph 诊断，严格模式以 MissingGlyph 错误终止。 |
| 合法查询但几何不存在 | None、空数组或明确的边界状态。 |
| 排版策略降级 | `Diagnostic(code, sourceRange, detail)`，记录缺字、回退、压缩、溢出或算法变化。结果带诊断，调用方可提升为失败。 |

错误与取消不发布半成品。准备对象仍可重新布局。用户回调抛错时先释放借用资源。已提交给 Canvas 的命令不能撤销，宿主需要原子绘制时先录制到离屏目标。

<a id="scenarios"></a>
## 7. 三种调用过程

### 正文换栏并回退一行

1. 使用 `prepare(input)`，记起点为 `p.start`。第一页区域左侧绕图，选择 `flow(p.start, page1)`。
2. 结果中有三行，stop 为 RegionFull。试排下一栏发现只有一行尾行。宿主依据孤行规则选择第一片段的 `checkpoints[2]`。
3. 用相同区域从 p.start 重新调用 flow，限制 maxLines 为 2 且 onLimit 为 Continue。核对其 next 与保留的检查点等价，使用重排后的两行片段。
4. 将新 next 传入第二栏的 flow。保留段首状态和段落方向，重新查询行宽。两栏共享偏移的两种亲和性由各自片段响应。

### 文本框自适应

宿主从字号候选表中选择一档，按该档的字号和行距重新准备。用有限矩形及 Continue 判断是否 Complete 且没有禁止的溢出。存在固定尺寸对象、网格时不假设字号和结果严格单调。所有档位失败后，调用方明确选择裁剪、省略或扩大框体。每档试排都从自己的 start 开始。

### 单元格与编辑

列宽求解前调用 intrinsics，求解后对每个单元格传入扣除内边距的实际宽度。宿主对片段整体做垂直对齐或旋转。点击时先逆变换，再 hitTest。编辑后用 update 产生新准备，比较增量结果与完整重排。多个单元格间的选择和溢出显示由网格层协调。
