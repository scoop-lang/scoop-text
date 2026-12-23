# scoop.text

在同一份不可变字符串上查询 UTF-8 字节、Unicode 标量、UTF-16 单元、字素和词段。分段沿用 `scoop.charset`。无需图形、字体、窗口或 PDF 后端。

```scoop
import scoop.text.*

val index = TextIndex("A中é")
val range = index.graphemeAt(Position(5L))!!
println(index.slice(range))
```

`e` 和组合重音占两个标量，落在字节 5 的位置仍然属于 `[4,7)`。`isBoundary` 判断标量边界，`isGrapheme` 判断用户可选边界。`snap` 按亲和性把字素内部位置移到边缘。`graphemeAt` 和 `wordAt` 在空串返回 None，在两端返回唯一相邻段。

`byteAt` 与 `scalarAt`、`utf16At` 与 `byteAtUtf16` 分别提供两对逆转换。所有公开偏移均为 Long。超界、拆开 UTF-8 标量或 UTF-16 代理对、反向区间抛出 IllegalArgumentException。原文保留 CRLF 和组合字符。文档身份、段落修订和抽取字符序号由使用者持有。
