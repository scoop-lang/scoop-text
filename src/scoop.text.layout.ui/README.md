# scoop.text.layout.ui

用 `scoop.ui` 的真实子控件参与新内核排版。应用保留 `LayoutEngine` 和 `SkiaRenderer`，两者使用同一字体包，随宿主卸载后关闭。排版快照不会持有 View、窗口或事件回调。

```scoop
import scoop.ui.*
import scoop.ui.text.*
import scoop.graphics.text.InlineKey
import scoop.text.layout.*
import scoop.text.layout.skia.*
import scoop.text.layout.ui.*

fun report(button: View, engine: LayoutEngine, renderer: SkiaRenderer, base: RunStyle): View {
    val source = paragraphInput(SourceStamp(1L, 1L), base) {
        text("审批状态 ")
        objectItem(ObjectKey.Text("status"), "待审核", LogicalSize(0.0, 0.0))
        text("，请确认。")
    }
    return componentText(source, [inlineView(InlineKey.Text("status"), button)], engine, renderer)
}
```

- 输入沿用旧库的 `inlineView`。每个对象都有唯一的出现键，数字键与字符串键独立。控件可以按任意顺序传入。固定尺寸使用 `size`，否则按行内上限测量。横排跟随控件报告的基线，默认竖排居中。显式对齐使用旧的 `InlineViewAlignment.Explicit`。
- 自定义容器将 `InlineComponents.children` 作为子树。在 `measure` 中调用绑定的 `measure`，对返回的输入准备段落，按可见区域调用 `place`。多个片段的坐标需加各自原点。组件大小变化时重测并重排。一个出现位置只能放置一次，隐藏对象无需放置。
- 在 `scene` 中用 `drawComponentText` 绘制文字，再调用一次 `context.children()`。控件自行处理事件、焦点和绘制。导出到离屏画布时，宿主通过 `ObjectPainter` 提供静态外观。复制和辅助访问使用登记的替代文字。
