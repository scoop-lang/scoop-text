# scoop.text.layout.compat

在 `scoop.graphics.text 0.1.7` 和新的段落内核间迁移现有内容。旧应用仍可继续用 `Paragraph.layout`。单个宿主可在同一画布上分别绘制两种结果进行对照。

```scoop
import scoop.text.layout.*
import scoop.text.layout.skia.*
import scoop.text.layout.compat.*
import scoop.graphics.text.*

val converted = convertPlain(SourceStamp(1L, 1L), "office", style, paragraphStyle())
val fragment = skiaEngine(pack).use { engine ->
    engine.prepare(converted.input).layout(180.0, converted.options).fragment
}
skiaRenderer(pack).use { renderer ->
    renderer.draw(canvas, fragment, palette = converted.palette)
}
```

`style` 是旧库的 `TextStyle`，`pack` 和 `canvas` 由宿主提供。`graphicsFonts(pack)` 使用同一组字节、集合索引、别名与变轴生成独立的 `FontCollection`，由调用方关闭，默认不访问系统回退。

| 入口 | 规则 |
| --- | --- |
| `convertPosition`、`convertRange`、`convertKey`、`convertRect` | 原样保留 UTF-8 位置、亲和性、半开区间、对象键和局部坐标。`toGraphics…` 提供逆转换。 |
| `convertStyle`、`convertPlain` | 字体参数、语言、变轴、特性与字距进入运行样式，颜色进入调色板。行高保持倍率。物理左右对齐按方向转换，行数上限和省略号进入 `FlowOptions`。 |
| `convertResolvedContent` | 宿主提供原有的完整样式区间。外部物件按键关联尺寸，保留备用文字。区间空隙沿用基础样式。 |
| `convertContent` | 旧版 `StyledText` 没有公开已解析的样式。非空 span 返回 `Unsupported`，避免仅复制纯文本造成样式丢失。 |

`Conversion.Exact` 表示设置可准确表示。实际断点和字体选择仍需按样例对照。重复或不完整的物件度量会被拒绝。

新内容使用 `pairedContent` 同时构建两份输入。`PairedFonts` 持有旧集合及源字体包，`convertFonts` 检查集合身份和注册版本。未保留来源或后来改过注册的集合返回 `Unsupported`。

`convertTextBox` 和 `toGraphicsSelection` 保留不连续的选区。`toGraphicsLines` 仅转换旧模型可表达的横排行，分段绕排、竖排和多个可见来源区间返回 `Unsupported`。

在工作区运行 `scoop test src/scoop.text.layout.compat --release`。集成测试将同一份内容的两套结果画到离屏图像的不同区域，再逐区检查像素。
