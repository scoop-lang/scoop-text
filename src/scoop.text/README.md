# scoop.text

在同一份不可变字符串上查询 UTF-8 字节、Unicode 标量、UTF-16 单元、字素、词段与句子。字素和词段沿用 `scoop.charset`。无需图形、字体、窗口或 PDF 后端。

```scoop
import scoop.text.*

val index = TextIndex("A中é")
val range = index.graphemeAt(Position(5L))!!
println(index.slice(range))
```

`e` 和组合重音占两个标量，落在字节 5 的位置仍然属于 `[4,7)`。`isBoundary` 判断标量边界，`isGrapheme` 判断用户可选边界。`snap` 按亲和性把字素内部位置移到边缘。`graphemeAt`、`wordAt` 和 `sentenceAt` 在空串返回 None，在两端返回唯一相邻段。

`byteAt` 与 `scalarAt`、`utf16At` 与 `byteAtUtf16` 分别提供两对逆转换。所有公开偏移均为 Long。超界、拆开 UTF-8 标量或 UTF-16 代理对、反向区间抛出 IllegalArgumentException。原文保留 CRLF 和组合字符。文档身份、段落修订和抽取字符序号由使用者持有。

`sentences` 保存默认句界。句尾的闭合标点、空格和段落分隔符归入前一句，连续 CRLF 不拆开。默认规则不推断语言特有的敬称缩写。使用 [UAX #29](https://www.unicode.org/reports/tr29/#Sentence_Boundary_Rules) 和 [Unicode 18 句界属性](https://www.unicode.org/Public/18.0.0/ucd/auxiliary/SentenceBreakProperty.txt)。从 UCD 的 auxiliary 目录执行 `python3 scripts/sentence_break.py <目录>` 可重新生成属性表与规范样本。许可见 [Unicode License](UNICODE-LICENSE.txt)。

## 方向、断行和书写系统

- `bidiParagraphs(text, BidiDirection.Auto)` 返回每个 Unicode 段落的标量起点、基级和各标量的级别。`line(first, end)` 使用段内半开标量范围，返回逐行重置后的级别和相对于这行的视觉顺序。用 `byteAt(paragraph.firstScalar + first + i)` 取得相应的 UTF-8 偏移。
- `bidiVisualOrder(levels)` 为已处理行末空白的原子项计算视觉顺序。它不拆开塑形簇或对象。`unicodeLineBreaks(index)` 返回每个字素后是否有默认断点，语言定制和禁则由排版端叠加。
- `unicodeScriptTag(ch)` 返回大端排列的四个 ISO 15924 ASCII 字节。`textUnicodeVersion()` 仅在所有公共数据来源版本一致时返回该版本。
