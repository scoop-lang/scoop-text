# scoop.office.ppt

使用 [CFB](../scoop.office.cfb/README.md) 原生读写 PowerPoint 97–2003 二进制演示文稿，接口复用 [PptxPresentation](../scoop.office.pptx/README.md)。

```scoop
import scoop.office.ppt.*
import scoop.office.pptx.*

fun modernize(data: Array<Byte>): Array<Byte> = writePptx(readPpt(data))

fun legacy(doc: PptxPresentation): Array<Byte> = writePpt(doc)
```

- `readPpt(data, limits)` 从 Current User 定位最新编辑，沿历史链合并持久化目录，按演示页列表读取当前版本。支持大纲占位文字、Unicode 与单字节文字、演讲者备注、常见图形及其坐标、基本颜色、部分字形、PNG 和 JPEG。可传 `CfbLimits` 限制输入，缺失主流、加密文件或越界记录会报错。
- `writePpt` 写入 PowerPoint Document、Current User 和有图片时的 Pictures，包含主母版、标题与正文等占位符、OfficeArt、文字样式及一轮完整编辑。有备注时额外写入备注母版和备注页。不保留历史版本。每个绘图最多写 1,022 个对象，每个文件最多 4,095 个绘图及 4,095 个图片引用。长度以磅计，位置按八分之一磅量化。
- 读取到的 OLE 使用 `PptxShape.embedded` 暴露非激活占位和可用预览，应用可注册 [ObjectPresenter](../scoop.office.objects/README.md)。写为旧格式时表格和未映射对象退化为文字，不能恢复控件二进制。
- 字符级格式、组合变换、主题、动画、复杂图形、矢量图片、链接、隐藏状态及宏不能完整往返。写出时使用单字体表和每个形状的一组字形属性。请保留原件。

## PowerPoint 兼容性

写出时将根目录的类标识设为 PowerPoint.Show.8，同时生成 SummaryInformation 和 DocumentSummaryInformation 两个文档属性流。虽然 [MS-PPT](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/) 2.1.4 和 2.1.5 将它们列为可选项，实测在 macOS 上缺少两者时 PowerPoint 会要求修复。每个流共 72 字节，仅含一个最小属性集，使用 [MS-OLEPS CodePage](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-oleps/b8910736-7f4a-469a-9644-aed68a71d7d1) 指定 UTF-16 代码页 1200，不添加作者或时间等个人信息。

本次使用 macOS 版 PowerPoint 16.118 验证了 7 份导出文件，共 12 页。样本包括空白页、单页文字、双页备注、Office Lite 示例及来自 [Apache POI](https://github.com/apache/poi/tree/trunk/test-data/slideshow) 的 basic_test_ppt_file.ppt、WithLinks.ppt、ppt_with_png.ppt。全部直接打开，无修复提示，演讲者备注可见。该验证覆盖打开、页数和备注，未对全部页面做像素比对。

结构参考 [MS-PPT](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/)，特别是[持久化目录](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/6214b5a6-7ca2-4a86-8a0e-5fd3d3eff1c9)。运行 `scoop test src/scoop.office.ppt --release`。
