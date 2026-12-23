# 双向分析和书写系统的静态审查

逐项对照 [UAX #9](https://www.unicode.org/reports/tr9/) 及 [Unicode 18 配对括号表](https://www.unicode.org/Public/18.0.0/ucd/BidiBrackets.txt)。输入类别来自 `scoop.text.backend`，未在字体后端猜测强方向。

## 段落和隔离区

- `bidiParagraphs` 按段落分隔符保存标量起点。自动模式先在每个隔离区的直接内容中记录首强方向，外段与嵌套区分别取值，避免 FSI 套 FSI 时反复扫描。空文本、空隔离区和未闭合隔离区有确定的默认级别。
- 逐分支检查 Embeddings 的入栈、显式覆盖、PDI 和 PDF。栈只保存合法级别，过深的嵌入与隔离区分别计数。PDI 先弹出相应隔离区再赋级。孤立终止符不能弹掉栈底。X9 忽略的控制符仍在原串占有索引，但不出现在单行视觉序列中。
- 核对每个级别段在过滤前后记录的原标量下标。隔离序列只沿匹配关系向后链接。计算 sos 与 eos 时取未加隐式级别的原嵌入层，隐式级别写入另一数组，避免前序输出改变后序输入。

## 弱方向、中性字符和重排

- W1 保留原始类别供括号后的组合标记使用。W2 必须先记住 AL，再在 W3 化为 R。检查单个数字分隔符、连续货币符和 W7 的强方向更新。中性段按左右强方向决定，数字在 N0 至 N2 中取 R。
- BD16 使用有界栈识别括号，超深时放弃整组配对，错配时移除被跨过的开括号。成对索引按开括号顺序处理。生成器将两个规范等价的括号变体归到同一个键。N0 只看仍为 ON 的括号，并把括号方向传播给紧随其后的原 NSM。
- `BidiParagraph.line` 按传入行范围执行 L1，不改写段级数组。L2 沿降序级别反转连续片段。标量行和塑形后的原子簇共享反转实现。单行可见下标相对本行，段首标量下标相对整个输入，二者均与 UTF-8 字节下标区分。

## 书写系统和数据来源

`unicodeScriptTag` 用 Unicode 18 的 [Scripts](https://www.unicode.org/Public/18.0.0/ucd/Scripts.txt) 和 [PropertyValueAliases](https://www.unicode.org/Public/18.0.0/ucd/PropertyValueAliases.txt) 构建区间表。生成器校验两份输入摘要，按首标量排序后仅合并相邻同值区间。运行时缺省值为 Zzzz。分段和后端公开的数据版本不一致时 `textUnicodeVersion` 返回 None，不能声称固定数据可重现。

独立核验方式见[规范输入消费者](../examples/bidi/README.md)。本地逐项比较了 861,948 组方向与字符序列的级别和视觉次序，未发现差异。该结果不涵盖字体是否实际提供镜像字形。
