# scoop.text

在同一份不可变字符串上查询 UTF-8 字节、Unicode 标量、UTF-16 单元、字素、词段与句子。字素沿用 `scoop.charset`，词段默认采用 Unicode 18 的标准词界。无需图形、字体、窗口或 PDF 后端。

```scoop
import scoop.text.*

val index = TextIndex("A中é")
val range = index.graphemeAt(Position(5L))!!
println(index.slice(range))
```

`e` 和组合重音占两个标量，落在字节 5 的位置仍然属于 `[4,7)`。`isBoundary` 判断标量边界，`isGrapheme` 判断用户可选边界。`snap` 按亲和性把字素内部位置移到边缘。`graphemeAt`、`wordAt` 和 `sentenceAt` 在空串返回 None，在两端返回唯一相邻段。

`byteAt` 与 `scalarAt`、`utf16At` 与 `byteAtUtf16` 分别提供两对逆转换。所有公开偏移均为 Long。超界、拆开 UTF-8 标量或 UTF-16 代理对、反向区间抛出 IllegalArgumentException。原文保留 CRLF 和组合字符。文档身份、段落修订和抽取字符序号由使用者持有。

`TextIndex(text)` 使用 [UAX #29 的默认词界规则](https://www.unicode.org/reports/tr29/tr29-49.html#Word_Boundaries)，等同于 `TextIndex(text, WordMode.Unicode)`。`unicodeWordBoundaries(text)` 返回标量序号，`index.words` 则返回 UTF-8 字节位置。例如竖排假名反复记号和下划线 `〱_` 按默认规则同属一段，标量边界是 `[0, 2]`，字节边界是 `[0, 4]`。

**兼容性变化**　原来的单参数构造仍可调用，`words` 和 `wordAt` 在词典定制的文字上可能给出不同结果。要继续使用原有的 `scoop.charset.wordBoundaries` 分段，改用 `TextIndex(text, WordMode.Dictionary)`。

`sentences` 保存默认句界。句尾的闭合标点、空格和段落分隔符归入前一句，连续 CRLF 不拆开。默认规则不推断语言特有的敬称缩写。使用 [UAX #29](https://www.unicode.org/reports/tr29/#Sentence_Boundary_Rules) 和 [Unicode 18 句界属性](https://www.unicode.org/Public/18.0.0/ucd/auxiliary/SentenceBreakProperty.txt)。从 UCD 的 auxiliary 目录执行 `python3 scripts/sentence_break.py <目录>` 可重新生成属性表与规范样本。许可见 [Unicode License](UNICODE-LICENSE.txt)。

## 方向、断行和书写系统

- `bidiParagraphs(text, BidiDirection.Auto)` 返回每个 Unicode 段落的标量起点、基级和各标量的级别。`line(first, end)` 使用段内半开标量范围，返回逐行重置后的级别和相对于这行的视觉顺序。用 `byteAt(paragraph.firstScalar + first + i)` 取得相应的 UTF-8 偏移。
- `bidiVisualOrder(levels)` 为已处理行末空白的原子项计算视觉顺序。它不拆开塑形簇或对象。`unicodeLineBreaks(index)` 返回每个字素后是否有默认断点，语言定制和禁则由排版端叠加。
- `unicodeScriptTag(ch)` 返回大端排列的四个 ISO 15924 ASCII 字节。`textUnicodeVersion()` 仅在所有公共数据来源版本一致时返回该版本。

## 复核 Unicode 数据

在仓库根目录，指定解压后的 [Unicode 18 UCD](https://www.unicode.org/Public/18.0.0/ucd/) 根目录，保留其中的 `auxiliary/` 和 `emoji/`。脚本检查输入文件摘要，重建词界属性、字素与词界规范样本。省略 `--normalization` 可跳过较大的正规化数据。

```sh
python3 scripts/index_data.py /path/to/ucd --normalization /tmp/normalization.bin
scoop test src/scoop.text --release
scoop run examples/normalization --release -- /tmp/normalization.bin
```

独立示例检查五列原文的字节和标量索引、UTF-16 位置往返，并单独核对 `scoop.charset.normalizeNfc` 的结果。构建库时无需下载语料。

## 连续编辑

`TextIndex(text, previous = Some(last))` 可以用上一个不可变索引加快默认 Unicode 分段。实现对照 UTF-8 字节，用两侧完整的 LF 作为重新分析的边界，重新合入当前索引登记的对象边缘。词典模式、缺少可复用的完整行时使用全量分析。索引数组和偏移表仍需线性复制。传给 `resolvedParagraph` 时使用 `previousIndex` 参数。

`index.fields('\n')` 与 `index.fields('\t', range)` 按单个 ASCII 分隔符切分，返回原文中的绝对 UTF-8 字节区间，保留连续分隔符和末尾分隔符产生的空项。参见[等价性测试](tests/incremental.scoop)。
