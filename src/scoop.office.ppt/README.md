# scoop.office.ppt

使用 [CFB](../scoop.office.cfb/README.md) 原生读写 PowerPoint 97–2003 二进制演示文稿，接口复用 [PptxPresentation](../scoop.office.pptx/README.md)。

```scoop
import scoop.office.ppt.*
import scoop.office.pptx.*

fun modernize(data: Array<Byte>): Array<Byte> = writePptx(readPpt(data))

fun legacy(doc: PptxPresentation): Array<Byte> = writePpt(doc)
```

- `readPpt(data, limits)` 从 Current User 定位最新编辑，沿历史链合并持久化目录，按演示页列表读取当前版本。支持大纲占位文字、Unicode 与单字节文字、演讲者备注、常见图形及其坐标、基本颜色、部分字形、PNG 和 JPEG。可传 `CfbLimits` 限制输入，缺失主流、加密文件或越界记录会报错。
- `writePpt` 写入 PowerPoint Document、Current User 和有图片时的 Pictures，包含独立主控页、OfficeArt、文字记录及一轮完整编辑。不保留历史版本。每个绘图最多写 1,022 个对象，每个文件最多 4,095 个绘图及 4,095 个图片引用。长度以磅计，位置按八分之一磅量化。
- 读取到的 OLE 使用 `PptxShape.embedded` 暴露非激活占位和可用预览，应用可注册 [ObjectPresenter](../scoop.office.objects/README.md)。写为旧格式时表格和未映射对象退化为文字，不能恢复控件二进制。
- 字符级格式、组合变换、主题、动画、复杂图形、矢量图片、链接、隐藏状态及宏不能完整往返。写出时使用单字体表和每个形状的一组字形属性。请保留原件。

结构参考 [MS-PPT](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/)，特别是[持久化目录](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/6214b5a6-7ca2-4a86-8a0e-5fd3d3eff1c9)。运行 `scoop test src/scoop.office.ppt --release`。
