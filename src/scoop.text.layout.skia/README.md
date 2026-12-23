# scoop.text.layout.skia

从显式字体字节创建排版引擎和绘制器。使用 `scoop.graphics` 预编译的 HarfBuzz、SkUnicode 和 Skia，应用只链接一份 Skia。无需窗口或系统字体回退。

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

## 字体与绘制

- `FontEntry(family, data, collectionIndex, axes)` 支持单字体或集合字面。选择顺序先看请求的家族顺序，同名按倾斜、宽度、字重及登记顺序匹配，再按整个字素覆盖情况回退。不启用系统补字。缺字默认产生诊断，`EngineOptions(missingGlyph = MissingGlyphPolicy.Fail)` 可改为失败。
- `Feature` 和 `Axis` 分别控制 OpenType 特性与变轴。请求轴覆盖字体包内同名轴，越界值直接拒绝。Skia 与 HarfBuzz 使用相同源、集合下标与变轴。
- `Palette.resolve` 提供前景、背景、下划线、删除线。若片段有对象，`ObjectPainter.draw` 必须绘制宿主内容，画布已做片段平移。`paintBounds` 合并字形轮廓范围、背景、装饰和对象的声明尺寸，宿主自行追加对象溢出范围。
- 对同一连字内的分色，规范字形序列只记录一次，按可见范围裁剪重绘。PDF 是否能精确复制取决于最终文件及提取器。复杂字形缺失、分色和重叠区域需要独立回读。

## 验证范围

使用 `scoop.charset` 的字素边界、平台 SkUnicode 的双向级别和断行候选。自动方向根据首个有方向的文字 Script 或方向标志决定，混合方向建议显式指定。竖排对汉字、假名和主要全角区间启用 TTB，其他文字按横排后顺时针旋转。本版没有宣称通过完整 Unicode 双向、竖排朝向、词典断词和连字光标标准测试。

开发者从源码编译时需要匹配 `scoop.graphics 0.1.8` 的 `include/skia` 头文件，包含其 HarfBuzz 目录。CI 读取图形库发布归档，最终应用从 registry 使用目标包。工作区执行 `scoop test src/scoop.text.layout.skia --release`。测试字体及许可见 [tests/data](tests/data/README.md)。
