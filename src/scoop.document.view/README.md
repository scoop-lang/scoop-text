# scoop.document.view

这个包提供只读分页视图、打印绘制和 PDF 导出。视图使用 `scoop.document.layout`、`scoop.graphics` 和 `scoop.ui`，PDF 生成使用 `scoop.pdf.writer`。纯排版或服务端查询只需使用 [文档布局包](../scoop.document.layout/README.md)。

## 接入

宿主在打开文档时准备一次 `DocumentLayout`，提供纸张逻辑尺寸和一段绘制回调。下例的 `drawSheet` 由应用提供，用既有渲染器绘制正文、页眉页脚、图片、表格和行内对象。

```scoop
import scoop.document.layout.*
import scoop.document.view.*
import scoop.graphics.*
import scoop.ui.*

fun openPages(layout: DocumentLayout, size: Size,
    drawSheet: (Canvas, Long) -> Unit): ReadOnlyPages =
    ReadOnlyPages(layout, size, 12L, drawSheet)

fun pageStack(pages: ReadOnlyPages, offset: Double, height: Double): View {
    val viewport = PageViewport(pages.layout.pageCount, pages.size.height, height, 16.0, offset)
    return readOnlyDocument(pages, viewport)
}
```

- `PageViewport` 的纸张高度、间距、可见高度和偏移都用窗口逻辑单位。缩放时传入缩放后的纸张高度。用 `scrollBy` 或 `show` 得到新视口，保持原来的 `ReadOnlyPages`，再传给 `readOnlyDocument`。组件水平居中。父容器负责输入、滚动和布局约束。
- `drawVisible(canvas, viewport, x)` 提供相同的可见页绘制，适合需要自定义菜单、选择和导航的窗口。传入视口左上角的画布和纸张的水平偏移。单页输出可用 `draw(canvas, page)`。页码从 0 开始。
- `viewport.pageAt(y)` 返回所在页，间隙和视口外返回 `None`。用 `(x - left) / scale` 与 `(y - viewport.top(page)) / scale` 转换到页内坐标，再调用 `layout.hit`。选择、高亮等动态内容单独叠绘。
- 宿主将控件转换成可静态绘制的内容。只读组件不安装文本输入、命令或可交互子控件。宿主仍需控制自己的写入入口。示例见 [Word Lite 只读窗口](../../examples/word-lite/src/reader.scoop)。

## 所有权与开销

`ReadOnlyPages` 独占一组按最近使用顺序淘汰的矢量绘制记录。默认最多保留 12 页，容量为 0 时直接绘制。只绘制可见页，首次访问会调用回调，回看和改变显示比例可以重放。上限按页计，单页图像和绘制指令的内存开销随文档变化。打开长文档时可直接显示 [DocumentPager](../scoop.document.layout/README.md) 的首批页面。

同一次分页的后续中间快照可调用 `pages.extend(next, drawSheet)` 并更新视口。若已发布页的外观保持不变，回看时会继续命中缓存。新文档、其他批次、回退的页数和最终快照均拒绝扩展。最终总页数和交叉引用会改变页眉页脚，请新建视图并关闭旧视图。示例见 [Reader.advance](../../examples/word-lite/src/reader.scoop)。

在绘图线程使用。回调只在本次调用内借用画布，不能重入、清空或关闭当前缓存。回调应绘制完整的页内静态内容，避免依赖屏幕像素或把临时状态录进去。录制失败保留原来的其他页面。跟踪 `hits`、`misses` 和 `retained`，`clear()` 清除缓存并保留累计计数。

更换主题、外部图片或视觉状态后调用 `clear()` 并请求重绘。文档或字体几何改变后创建新的分页快照和视图。宿主在卸载后调用 `close()`，并最后释放绘图资源。`close()` 可重复执行。关闭后绘制会抛出异常。

[缓存和释放测试](tests/cache.scoop) · [视口边界测试](../scoop.document.layout/tests/viewport.scoop) · [性能验收](../../examples/word-lite/PERFORMANCE.md)

## 协作标记

[CollaborationLayer](src/collaboration.scoop) 在现有画布上单独绘制协作者选区与光标。传入布局版本和针对实际文档的几何投影。只有会话、已采纳视图、布局的版本一致时才会绘制。详见[多来源视图约定](../../docs/09-collaboration.md)。

## 打印和导出 PDF

[PrintDocument](src/print.scoop) 接受稳定的页数、逐页尺寸和页内绘制函数。页号从 0 开始。纸张尺寸和绘制坐标按每英寸 96 个逻辑像素计算，原点在左上角。下例生成一页纵向、一页横向的 Letter 纸。

```scoop
import scoop.document.view.PrintDocument
import scoop.graphics.*

fun printPages(paint: (Canvas, Long) -> Unit): PrintDocument =
    PrintDocument(2L, { page ->
        if (page == 0L) Size(816.0, 1056.0) else Size(1056.0, 816.0)
    }, paint)
```

调用 `doc.size(page)` 查询纸张，`doc.draw(canvas, page)` 在已变换到页面原点及缩放比例的画布上预览或打印单页。绘制先裁剪到纸张并填白底。回调结束后还原画布。页数、页号或尺寸无效时抛出 `IllegalArgumentException`。

`doc.pdf()` 按页绘制到 SkPDF，返回完整的 `Array<Byte>`。尺寸会从逻辑像素换算为 PDF 点。文字和图形按渲染器提供的绘制命令输出，需栅格化的效果使用 288 dpi。生成时无需为每页保留整张位图。输出仍在内存中，沿用 writer 默认上限 1 万页和 128 MiB。生成失败或绘制抛错时调用方不会收到半份文件。

宿主在同步绘制结束前保留字体、图像和排版快照，只在回调内使用借来的画布。文字文档、工作表和幻灯片各自决定分页并提供静态绘制。文件保存、系统打印对话框以及浏览器下载由宿主处理。

[尺寸、裁剪及异常测试](tests/print.scoop) · [文字排版接入](../../examples/word-lite/src/drawing.scoop)
