# 文档样式和多级编号

[样式与编号实现](src/styles.scoop)只依赖文字模型和集合。宿主在分页前按源段落顺序解析样式、生成编号，再把结果放进 `ParagraphInput` 和 `BlockFormat`。页码、续排片段数和重复表头都不参与计数。

## 样式继承

`DocumentStyle` 持有完整的字符和段落属性，以及段前段后距离、同页约束、跨页行数和标题级别。距离与段落排版使用相同单位，`heading = 0L` 表示正文。定义中的回调接收父样式，用值更新语法覆盖任意字段，也可以显式设成零或关闭继承的开关。

```scoop
import scoop.document.layout.*
import scoop.text.layout.*

val body = DocumentStyle(RunStyle(FontRequest(["sans-serif"], 16.0)), after = 8.0)
val styles = StyleSheet(body, [
    NamedStyle("正文"),
    NamedStyle("标题", Some("正文")) { p ->
        p.{
            run: p.run.{font: p.run.font.{size: 24.0, weight: 700}},
            keepNext: true,
            heading: 1L
        }
    }
])
val first = styles.resolve("标题") { p -> p.{after: 0.0} }
val text = plainParagraph(SourceStamp(1L, 1L), "第一节", first.run, first.paragraph)
val block = DocumentBlock(
    BlockContent.Text(text),
    BlockFormat(first.before, first.after, first.keepNext, first.keepTogether,
        first.widows, heading = first.heading)
)
```

构造 `StyleSheet` 时按继承关系计算一次快照。定义顺序自由，空名、重名、未知父样式和循环都会抛出 `IllegalArgumentException`。解析未知样式也会失败。直接覆盖只影响本次返回值。变更定义时重新构造样式表，给受影响的源段落分配新版本。文件格式由宿主保存名称和属性，回调本身不进文件。

## 列表计数

每条独立列表使用一个 `ListNumbering`，传入一至九个 `ListLevel`。API 的层级从零开始，模板中的占位符从一开始。空模板按层级生成带点编号，例如 `1.`、`1.1.`。模板可引用本级或上级，`%%` 输出一个百分号，也可直接写固定符号。

```scoop
val list = ListNumbering([
    ListLevel(pattern = "第%1章"),
    ListLevel(NumberFormat.UpperLetter, pattern = "%1（%2）")
])
val chapter = list.next()                          // 第1章
val section = list.next(1L)                        // 1（A）
val later = list.next(1L, restartAt = Some(3L))   // 1（C）
val next = list.next()                             // 第2章
val again = list.next(1L)                          // 2（A）
```

- `start` 与 `restartAt` 默认须为正数。`allowZero = true` 时可从零开始。跳过的上级按各自的起始值补齐。上级推进时下级默认重置，指定 `restartAfterParent = false` 或 `restartLevel = 0L` 可连续计数。正数 `restartLevel` 从一开始，指定该级或更高层级出现时重置。
- `legal = true` 使当前模板引用的各级编号都按阿拉伯数字显示。
- `next` 的非空 `pattern` 参数仅覆盖当前项。要跨段继续，保留同一计数器。要整条列表重新开始，调用 `reset()`。
- 支持十进制、两位补零、全角数字、中文计数与大写数字、大小写字母和大小写罗马数字。字母在 Z 之后继续 AA。罗马数字超过 3999 后使用十进制。无效级别、起始值或引用抛出 `IllegalArgumentException`，计数溢出抛出 `IllegalStateException`。失败不会消耗编号。
- `BlockFormat.marker` 单独存放生成的标记，`markerWidth` 由宿主预留。排版器只在首片段返回标记，正文 UTF-8 偏移保持不变。

## Word Lite 验收

[示例](../scoop.document.editor/src/styles.scoop)预置正文、两级标题和引用。在「样式」选择样式会更新光标所在段或选区覆盖的整段，一次撤销还原字符与段落属性。「开始」中的标题和正文仍按字符选区操作。示例按原有效样式与旧默认值的差异保留字符直接格式，无法区分恰好等于旧默认值的显式设置。

1. 选择四段并执行「样式 → 多级编号」。选中中间两段执行「降级」，应得到 `1.`、`1.1.`、`1.2.`、`2.`。
2. 复制 `%1（%2）`，保持中间两段选中并执行「自定编号」。两段应显示 `1（1）` 和 `1（2）`。点击「升级」返回上一层，使用默认模板。
3. 「重新编号」只重启选区首项。普通段落或项目符号默认中断编号，选中后面的编号段并执行「继续编号」可接续上一组。
4. 另存为原生 JSON 并重新打开，检查样式、级别、模板、锚定框和目录开关。原生 v1 的 `style` 数组仍为六项，可选字段 `styleName` 和 `numbering` 保存名称及 `[层级, 重启, 模板, 继续]`。旧文件按单级列表读取。
5. [DOCX 库](../scoop.office.docx/README.md)处理常见多级编号、字母与罗马数字、起始值、层级模板和覆盖。Word Lite 在应用层把列表转换为排版用的标记和缩进，重新生成 DOCX 时可能简化复杂的编号定义。RTF 导出仅保留生成的标记文本。

测试见[独立库](tests/styles.scoop)、[编辑与存储](../../examples/word-lite/tests/styles.scoop)和 [DOCX 交换](../../examples/word-lite/tests/office.scoop)。
