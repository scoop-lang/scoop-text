# 01 · 系统边界与旧库接入

[总览](../README.md) · [数据模型 →](02-model.md)

> 本章记录完整设计目标。对应的源码入口、适用条件与验证记录见[实现与验证范围](08-implementation.md)。

## 1. 分工

`scoop.text.layout` 是独立的段落排版内核。在给定的段落、字体环境、语言规则、行内对象尺寸和可用区域内，决定字符如何组成字形、字形如何组成行、行内各项如何定位，以及剩余内容如何继续。内核可以独立于窗口、编辑器和文件格式运行。

| 层 | 负责的决策 | 交给下一层的数据 |
| --- | --- | --- |
| 文档与格式适配 | 样式继承、主题、编号、域、修订可见性、文档位置及单位转换 | 扁平段落输入、投影映射、对象度量 |
| 文档布局 | 页与栏、段间距、表格尺寸、浮动锚点、脚注、孤行、跨段约束 | 区域、排除图形、待续段落、回退位置 |
| **文字布局** | 字体选择、塑形、断行、基线、行内调整、编辑几何 | 段落片段、续排位置、绘制项、诊断 |
| 绘制与导出 | Canvas 变换、裁剪、光栅化、对象绘制、PDF 字体嵌入及语义 | 屏幕、打印、文件 |
| 编辑与辅助技术 | 文档选区、输入法会话、撤销、焦点、屏幕阅读顺序 | 带版本的选区、预编辑投影、交互命令 |

[scoop.document.layout](../src/scoop.document.layout/README.md) 提供独立的文档布局层和可选的样式、编号工具。`scoop.text.layout.host` 中已有的单段适配、表格度量与区域接口继续可用。[Word Lite](../examples/word-lite/README.md) 负责把编辑模型投影到这些布局输入，再把输出的局部几何映射回正文。

[scoop.document.editing](../src/scoop.document.editing/README.md) 单独提供通用的快照历史、位置变换、命令、检查器与标记接口。它只依赖文字索引和基础库。具体公式语法、修订记录、词典、语法规则与文件字段都由 [Word Lite 扩展](../examples/word-lite/EDITING.md) 持有，单独使用排版库的宿主无需引入编辑包。

列表编号可由上层生成首行前缀和悬挂缩进。公式引擎给出宽、高、基线与对象键，并自行处理公式内部的光标。图片锚点求解在文档层，文字内核只看排除后的区间。单元格列宽和文本框字号适配由宿主求解，文字层提供固有宽度、布局结果与溢出信息。

[WordprocessingML 的 Story 结构](https://learn.microsoft.com/en-us/office/open-xml/word/structure-of-a-wordprocessingml-document)说明页眉、正文和脚注可有独立内容。不要把页号、段落样式继承或 OOXML 元素存进字形记录。

## 2. 现有实现能复用到哪一步

下表对应 `scoop-ui@bee8dfe` 的调研快照。本版以 `scoop.graphics 0.1.8` 和 `scoop.graphics.text 0.1.7` 为基线，已可通过 [SkPDF 画布](../examples/pdf/README.md) 导出两种文字路径。

| 已核实的接口 | 对新设计的影响 |
| --- | --- |
| [Paragraph.layout](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/paragraph.scoop#L39) 和[原生实现](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/native/shared/text_layout.cpp#L27) | 每次构造 SkParagraph 并按一个宽度布局。适合整段 UI。逐行宽度、同一行多个区间和跨栏续排由新引擎控制。 |
| [StyledText](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/content.scoop#L13) | 公开 `text` 和 `inlineObjects`。`runs`、`TextSpan.content` 是 Cone 内部成员。外部只读 `text` 会丢失富文本样式。 |
| [样式](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/style.scoop#L64) 和 [InlineMetrics](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/inline.scoop#L71) | 可以显式转换公开字段。旧 `TextStyle.lineHeight` 是倍率，不能直接当作固定行高。对象键、替代文本和 U+FFFC 的字节范围保持不变。 |
| [FontCollection](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/fonts.scoop#L6) 与[同别名回退](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/native/shared/fonts.cpp#L82) | 可复制、注册和观察 revision。没有公开枚举现有注册集合、取得底层字体句柄的完整路径。旧模式优先匹配样式，再按注册顺序试同别名其他字面。 |
| [TextLayout](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/layout.scoop#L52) 与 [NativeTextLayout](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/native/layout.scoop) | 沿用同一几何服务绘制和查询的原则。旧原生接口是命中、光标等查询回调，不能提取原始塑形结果。 |
| [TextResource](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/src/resource.scoop#L8) 与 [Canvas.withSkiaCanvas](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics/src/native/canvas.scoop) | 旧资源有创建线程限制。可以在借用回调内提交字形，禁止留存画布指针。 |
| [SkUnicode 后端选择](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.graphics.text/native/shared/text.cpp#L3) 和 [UI 字素分段](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/src/scoop.ui/src/text/editor/filter.scoop#L117) | Apple 和其他目标的原生 Unicode 来源不同，UI 部分路径使用 `scoop.charset`。同次编辑应使用当前快照的一组边界。 |
| [Skia 固定依赖与构建](https://github.com/scoop-lang/scoop-ui/blob/bee8dfe20fdf2b256119569a70d8b99306050d04a7e271ec95ff9271447abf5e/vendor/skia/README.md) | 复用匹配版本的原生制品。基线关闭 PDF，输出端先验证字形与源文本导出，PDF 后端另行接入。 |

## 3. 依赖方向

箭头表示左侧使用右侧的公开 API。下图的三个新 Cone 是预期发布边界，按阶段建立。

```text
scoop.document.layout  ───────────────→ scoop.text.layout
                                             ↑
scoop.text.layout.skia ──────────────────────┘
        └─────────────────────────────→ scoop.graphics
                                             ↑
scoop.text.layout.compat ─────────────→ scoop.graphics.text
        ├─────────────────────────────→ scoop.text.layout
        └─────────────────────────────→ scoop.text.layout.skia
```

- **`scoop.text.layout`** 仅依赖基础 Cone。提供段落算法、不可变值和查询。后端协议位于同一 Cone 的 `scoop.text.layout.backend` 包。跨 Cone 用显式公开、版本化的技术接口，普通应用不必接触。
- **`scoop.text.layout.skia`** 依赖核心和 `scoop.graphics`。实现 Unicode 服务、字体访问、HarfBuzz 塑形和 Skia 绘制。通过工厂把后端传给核心，核心不反向导入具体后端。
- **`scoop.text.layout.compat`** 可选，单独声明所用 Cone 的直接依赖。负责旧类型转换、差异报告和旧字体源接入。仅使用核心的服务端不需要安装旧 UI。
- **`scoop.graphics.text`** 保持现有 API、依赖、资源所有权和默认行为。若未来需要从旧 API 调用新引擎，应先把双向适配放在上层，禁止形成环。

不在新仓库复制一套 Skia 或解析旧库的私有 C++ 对象布局。每个目标只链接一份匹配的 Skia/HarfBuzz 制品。若现有包不提供某项能力，按[原生验证清单](05-runtime.md#native)补齐交付物或明确限制支持范围。

## 4. 为什么保留两条路径

| 方案 | 结论 |
| --- | --- |
| 按每行宽度截取子串，再分别构建旧 Paragraph | 丢失整段方向、字体上下文和跨行映射，测量结果也没有可靠的续排状态。只用作对照实验。 |
| 深度修改 SkParagraph | 需要持续维护上游断行、Bidi、命中与资源的分支。在可控的原生边界满足前提下优先避免。 |
| 直接消费塑形结果，自行组行 | 采用。让测量、逐行续排、命中、竖排和输出使用同一组字形定位。 |

固定版本 Skia 的 `SkShapers::HB::ShapeDontWrapOrReorder` 可做水平排版对照。调研版本的 `SkShaper::RunHandler::Buffer` 没有返回完整断行安全标记，HarfBuzz 路径按层级设置 LTR 或 RTL。首选直接接入 HarfBuzz，验证竖向度量、断点重塑与连字光标。详见[算法](04-composition.md)。

## 5. 旧库接入和版本演进

| 环节 | 现有公开接口即可完成 | 需要旧库后续可选扩展 |
| --- | --- | --- |
| 纯文本、字符样式、段落样式 | 转换公开属性，保持字号、间距、locale、方向、特性与变轴 | 无 |
| 富文本 | 宿主从同一内容模型分别生成两套输入 | 建议为 `StyledText` 新增只读 `resolvedRuns()`，输出带源范围、已解析样式和对象键的无句柄记录 |
| 字体 | 应用保留原始字节、集合索引、别名和注册顺序，分别创建旧集合和新字体包 | 已存在的任意 `FontCollection` 需新增可持有的只读字体快照接口，支持候选枚举和精确字面访问 |
| 几何 | 可转换偏移、亲和性、矩形和方向，在上层进行双轨对比 | 若接入旧原生无障碍接口，另建满足回调生命周期的只读几何桥 |
| 绘制 | 使用独立的 Skia 绘制器 | 旧 `Canvas.drawText(TextLayout)` 保持原义 |

字体桥建议由旧库提供带版本、大小和能力位的只读函数表。只导出不透明的快照与字面引用、候选选择、字体表读取和引用计数操作，按创建线程限制使用。支持同一精确字面的绘制借用需要单独核对 Skia ABI。若无法获取一致的字面和度量，返回不支持。禁止将系统字体名当成精确字面重新打开。

适配器应明确报告 `Exact`、`Approximate(differences)` 或 `Unsupported(reasons)`。这里的精确指输入语义能完整表达，排版结果仍需对照。旧接口不能表达多区间、垂直文字或非矩形裁剪时，直接使用新片段接口。对于只读文字也不允许隐式丢掉富文本格式。

### 字段级转换

| 旧输入 | 新输入与校验 |
| --- | --- |
| `TextStyle.families / fontSize / weight / width / slant / variations` | 按原顺序构造 FontRequest，保留具体轴坐标。实际字面和集合索引由 FontPack 或只读桥验证。 |
| `locale / features / letterSpacing / wordSpacing / lineHeight` | 转为 RunStyle 的 language、features、tracking、wordSpacing、heightFactor。空 locale 使用 und，并在依赖平台默认语言时记录差异。行高缺省保留为自然值。 |
| `color` 与局部 `SpanStyle` | 旧层先完成样式继承。显式空特性数组、空变轴列表和清除行高都要保留效果。颜色映射到 Palette，不能因变色打断字形塑形。 |
| `ParagraphStyle.direction / alignment` | 显式 Ltr 或 Rtl 按原值转换。横排 Left 在 Ltr 中对应 Start，在 Rtl 中对应 End。Right 反向换算。Start、End、Center、Justify 保留逻辑含义。 |
| `maxLines / ellipsis` | 没有限制时 Continue，有限制且省略串非空时 Ellipsis，空串时 Clip。旧式截断用于显示，不作为分页续排入口。 |
| `InlineObject / InlineMetrics` | 依键连接内容与度量，检查一对一。原位置为 UTF-8 三字节占位，独立保存替代文本。旧物理尺寸按书写模式转为逻辑尺寸。 |
| `TextPosition / TextRange / TextBox` | 同源原文可直接换算偏移和亲和性。选择产生多个框时保留每个框的方向。旧式单一 visibleRange 不能表示多个可见区间时拒绝有损反向转换。 |

### 上游最小扩展提案

`resolvedRuns(): Array<ResolvedRun>` 中每项包含 `range: TextRange`、`style: TextStyle` 及 `objectKey: InlineKey?`。对象的备用文字从旧 inlineObjects 取。结果按源顺序连续覆盖，空内容返回空数组，重复调用不分配原生布局。适配器只读一次结果，无需访问 TextSpan 的内部表示。

`FontCollection.withNativeFontSnapshot` 建议沿用旧 `withNativeLayout` 的作用域借用形式。调用时在创建线程捕获集合和修订，显式 retain 后才可在回调外保存。每个字面与快照关联，引用按拥有方规定的顺序释放。上游若不能保证线程可移交，兼容模式保持线程内使用。兼容适配器将这种字体源标为 Platform，不能仅凭原集合的 revision 切换到 Pinned。

## 6. 迁移顺序与回退

1. 新库使用显式字体包和专用示例独立验证，旧库无需先发布新版本。
2. 增加可选适配器，使用相同输入离屏计算两套结果，只展示宿主明确选中的一套。
3. 先试用固定文本框和单元格，再试用可编辑段落。每次切换同时替换绘制、命中、IME 和辅助技术几何。
4. 全部对照通过后，按控件或文档显式启用。某项能力缺失时，允许宿主拒绝打开该模式，或在旧路径足够表达的前提下整段回退并呈现差异报告。
5. 已经排版的页面遇到字体变化时，用同一输入版本重新排版受影响范围。禁止只为绘制回退到另一个字体或后端。

默认不移除、不重命名、不弃用任何旧库类型。只有在现有测试、平台能力和使用方迁移都得到验证后，才另行讨论合并实现。
