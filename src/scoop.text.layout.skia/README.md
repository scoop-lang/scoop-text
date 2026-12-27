# scoop.text.layout.skia

用显式字体数据或系统字体快照创建排版引擎和绘制器。塑形与绘制复用 `scoop.graphics` 的 HarfBuzz 和 Skia，文字分析来自 `scoop.text`。显式字体模式不依赖窗口或系统补字。

```scoop
import scoop.graphics.*
import scoop.text.layout.*
import scoop.text.layout.skia.*

val pack = fontPack([FontEntry("Body", bytes)])
val style = runStyle(FontRequest(["Body"], 18.0))
val input = plainParagraph(SourceStamp(1L, 1L), "office", style)
val fragment = skiaEngine(pack).use { engine ->
    engine.prepare(input).layout(240.0).fragment
}
skiaRenderer(pack).use { renderer ->
    renderer.draw(canvas, fragment, Point(12.0, 8.0))
}
```

`bytes` 是调用方的字体数据，`canvas` 可为离屏、屏幕、录制或 PDF 页画布。显式声明所导入的 Cone。片段保留字形坐标与 UTF-8 源范围。即使调用方先关闭引擎，绘制器仍能使用同一个 `FontPack` 恢复精确字面。不同字体包不混用。`FontPack` 可跨线程传递，打开的原生引擎和绘制器只在创建线程操作并关闭。

## 多线程复用已解码字面

`openFonts(entries)` 直接从显式 `FontEntry` 创建可共享的 `SkiaFonts`，无需系统字体服务。`openPlatformFonts(requests, missing)` 用与 `platformFontPack` 相同的请求创建可关闭的 `SkiaFonts`。字体文件和已验证的不可变字面只需解码一次。排版线程调用 `faces.engine()`，绘图线程调用 `faces.renderer()`。两者使用相同的字体域，各自持有独立的字体缩放、可变轴设置、绘制和塑形状态。可以把排好版的片段交给另一线程的绘制器。

在所有消费者创建完毕后关闭 `faces`，关闭过程中不能新建消费者。已创建的引擎和绘制器仍然有效，必须在各自的创建线程关闭。见 [Word Lite 启动流程](../../examples/word-lite/src/desktop.scoop)与[跨线程测试](tests/platform_fonts.scoop)。

鸿蒙优先从 Native Drawing 查询字体目录。独立原生进程无法加载图形服务时，读取系统字体目录。请求 `system-ui` 或 `sans-serif` 时优先匹配 HarmonyOS Sans。可变字体的命名实例使用集合成员下标与变体坐标分别保存，字重匹配保留实例的实际值。

在仓库根目录设置 `OHOS_NDK_HOME` 指向 SDK 的 `openharmony/native` 后，可执行 `python3 .github/scripts/workspace.py test --target aarch64-unknown-linux-ohos --ui ../scoop-ui`。脚本按鸿蒙的目标条件选择相应图形包的头文件，并在隔离目录中构建测试二进制。在目标设备上运行该二进制可验证系统字体、回退和重新绘制。

## 字体与绘制

- `FontEntry(family, data, collectionIndex, axes)` 支持单字体或集合字面。选择顺序先看请求的家族顺序，同名按倾斜、宽度、字重及登记顺序匹配，再按整个字素覆盖情况回退。显式字体包不启用系统补字。缺字默认产生诊断，`EngineOptions(missingGlyph = MissingGlyphPolicy.Fail)` 可改为失败。
- `platformFontPack(request, text, language)` 可预采集系统字面和补字。传入 `EngineOptions(fontMode = FontMode.Platform)` 创建引擎。应一并提供要显示的注音、大小写展开和自动标记。参见[系统字体快照](../../docs/review-platform-fonts.md)。
- `Feature` 和 `Axis` 分别控制 OpenType 特性与变轴。请求轴覆盖字体包内同名轴，越界值直接拒绝。Skia 与 HarfBuzz 使用相同源、集合下标与变轴。
- `Palette.resolve` 提供前景、背景、下划线、删除线、着重号、描边和阴影。若片段有对象，`ObjectPainter.draw` 必须绘制宿主内容，画布已做片段平移。`paintBounds` 合并字形轮廓范围、背景、装饰和对象的声明尺寸，宿主自行追加对象溢出范围。
- 对同一连字内的分色，规范字形序列只记录一次，按可见范围裁剪重绘。PDF 是否能精确复制取决于最终文件及提取器。复杂字形缺失、分色和重叠区域需要独立回读。

## 窄栏字偶距

部分系统字面会将连续数字之间的每个位置都标为需要重塑。对于完整、横排、默认特性、单字形逐字符对应的长 ASCII 数字串或字母串，桥接层会检查字距表。只有单个水平格式 0 `kern` 子表、没有其他相关定位方式，且关闭字偶距后所有边界可独立断开、字形和簇完全一致时，才会标记内部推进量稳定。断点两侧仍用原有特性重新塑形，保留首尾字偶距。

带 AAT `morx` 的字面还要逐表检查。仅支持一条 v2 链，要求稀疏类别表不含本次字形、连字状态机始终停在初态，链尾允许逐字形映射。遇到其他状态机或无法验证的表结构时继续完整搜索。编辑拼接时，只要旧簇或局部结果带有内部宽度标记，就对完整请求重新取形。

该检查对符合条件的串增加一次线性原生塑形。`WorkStats.shapedGraphemes` 统计排版引擎向后端请求的字素量，原生内部对照不另计。可用 [系统字面测试](tests/platform_fonts.scoop) 对照连续数字在窄栏内的请求量、独立塑形宽度和各字形位置。

## 字形效果与导出

- 字体请求中的合成参数进入字面键。塑形和绘制同时设置合成粗体与倾斜，下一次选择普通字面时重置。大小写映射只作用于显示字符串，大小写展开仍对应原字素。
- `PaintStyle` 可带 `TextStroke`、`TextShadow` 和 `Emphasis`。宽度、偏移、模糊标准差均用布局单位。阴影与描边先于填充。着重号在非空白字素旁绘制，排版时用 `emphasisReserve` 为其预留空间。墨迹范围保守计入三倍模糊标准差和对象声明框。
- `GlyphOutput.Source` 保持所有文字绘制。`Canonical` 只为带源字形的首次裁剪绘制附上源字节，后续分色、注音和自动生成文字画轮廓。`Outlines` 全部画轮廓。需要轮廓但字体只有位图时抛错，不能保证任意提取器还原逻辑顺序。
- 竖排按 Unicode 竖排方向与字体替代能力选择直立、替代或旋转。注音和纵中横的子布局保留自己的度量及基文范围。详见[静态审查](../../docs/review-typography.md)。

## 验证范围

由 `scoop.text` 提供字素边界、段落方向、双向级别、书写系统与断行候选。内核逐行重排。Unicode 数据版本与字面来源分别记录在引擎环境里。见[方向处理审查](../../docs/review-direction.md)和[运行时审查](../../docs/review-runtime.md)。

开发者从源码编译时需要匹配 `scoop.graphics 0.1.11` 的 `include/skia` 头文件，包含其 HarfBuzz 目录。CI 读取图形库发布归档，最终应用从 registry 使用目标包。工作区执行 `scoop test src/scoop.text.layout.skia --release`。测试字体及许可见 [tests/data](tests/data/README.md)。
