# scoop.text.layout

独立于窗口、绘图库和文档格式的段落排版内核。普通应用通过 `scoop.text.layout.skia` 创建引擎。需要其他字形服务的程序可以实现 `scoop.text.layout.backend.LayoutBackend`。后端把整段的双向级别、换行机会和逻辑顺序的字形簇交给核心，自己拥有字体资源。

## 按区域续排

下例中的 `engine` 由宿主持有，`Body` 是已登记的字体别名。每个已接受行的行前位置都可以作为回退点。

```scoop
import scoop.text.*
import scoop.text.layout.*

val base = runStyle(FontRequest(["Body"], 12.0))
val input = paragraphInput(SourceStamp(1L, 0L), base) {
    text("Chapter one\n")
    objectItem(ObjectKey.Text("formula"), "x²", LogicalSize(18.0, 14.0))
    text(" after the equation")
}
val prepared = engine.prepare(input)
val first = prepared.flow(prepared.start, rectRegion(140.0, Some(24.0)))
when (first.next) {
    case Some(val cursor) -> {
        val second = prepared.flow(cursor, rectRegion(90.0))
        println(second.fragment.copyText(second.fragment.consumed))
    }
    case None -> Unit
}
```

调用方应检查 `stop`。`NoSpace` 表示没有接受任何行，应换区、调整约束或显式允许首行超高。切勿用相同约束循环重试。`RegionFull` 与 `LineLimit` 都可在下一区域续排。`Truncated` 表示主动截断，只有未显示范围，无续排游标。`Complete` 包括硬换行产生的空末行。

## 能力与边界

- `SourceStamp` 标记源版本。`scoop.text.ByteRange`、`Position` 沿用原文的 UTF-8 字节位置。`ParagraphInput` 固化样式、物件尺寸和备用文字，单独登记的 U+FFFC 才是行内对象。
- `prepare` 按字素聚合样式，纯画笔变化可以跨颜色塑形。`update` 检查两侧编辑范围。画笔变化保留原塑形。改动文字时重新检查段落方向、字素和连写边界，复用可安全拼接的簇与行。无法证明一致时重新准备，`cacheStats()` 报告工作量和原因。每次产生新游标域。`reusedItems` 给出复用的簇和控制项数。
- `natural`、`layout`、`nextLine` 和 `flow` 共用排版路径。支持同一行多个可用区间、动态行高与重新求交、显式缩进、最小和固定行高、基线网格、制表位、对齐和字素簇级紧急断行。`BandSource` 对相同输入必须给出稳定答复。`WorkControl` 在候选与条带间检查取消和预算，无法中断已进入的原生调用。
- `ParagraphFragment` 持有独立的行、对象、源映射和最终字形。关闭引擎后仍可命中、查光标、移动、选择、复制和访问绘制项。`glyphRuns()` 每个字形簇只出现一次。`visit` 可以为连字分色重复绘制同一个簇。生成的省略号记录为零长度来源，不进入复制结果。
- 几何单位由调用方选定，坐标原点为片段左上角。逐行执行双向重排。连字内光标优先使用字体 GDEF 的合法位置，无法完整分隔时按字素等分并记录近似诊断。竖排支持正立、侧转、注音与纵中横。
- `WordDictionary` 选择语言相关词界，`HyphenDictionary` 保存词内断点。两者分别配置。软连字符与自动生成的连字符分开记录。禁则、标点压缩、悬挂、汉西间距和网格见 `EastAsianRules`。
- `LineAlgorithm.Optimal` 在固定宽度、没有块或行数限制、从段首开始时求完整断行路径。其他场景按设置拒绝或返回带诊断的贪心结果。规则与地区表可配置，不能据此推断指定办公软件版本的行为。
- `scoop.text.layout.host` 提供 `fitTextBox`、`solveColumns`、`layoutCell`、`wrappedRegion` 和 `paginate`。编辑器使用 `editorProjection` 和 `EditorPresenter` 发布一帧，再查询 `imeSnapshot()` 和 `accessibilitySnapshot()`。坐标变换、绘制提交与平台事件仍由宿主处理。
- `EngineOptions.required` 可以拒绝后端缺失的能力。`cacheStats` 与 `trimCaches` 只涉及本引擎。外部持有的片段不随逐出而失效。缓存字节数是逻辑估计值。

工作区中执行 `scoop test src/scoop.text.layout --release`。固定度量后端只放在测试目录。回归用例包含设计稿的五行绕图、对象回退、双向与竖排几何、截断、编辑、取消和错误输入。
