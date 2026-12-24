# scoop.office.odf

[OpenDocument 1.3 包规范](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/part2-packages/OpenDocument-v1.3-os-part2-packages.html)的共用读写层。文字、工作簿和演示文稿由 ODT、ODS 和 ODP 包分别解释。

- `readOdf(bytes, options)` 读取 ZIP、媒体类型和清单，返回 `OdfPackage(kind, content, styles, files)`。附属文件提供相对路径、媒体类型和字节，`file(path)` 可查询内嵌资源。默认限制输入 128 MiB、8,192 项，单项最多 64 MiB，解压累计 256 MiB。
- `writeOdf(pkg)` 接受 `text`、`spreadsheet` 或 `presentation`。文件首先写出未压缩、无额外字段的 mimetype。当前所有成员按存储模式写入，并在本地头补齐 CRC 和尺寸，以兼容顺序扫描 ZIP 的读取器。
- 不加载外部资源，不接受加密内容。包内 XML 以 UTF-8 交换，当前接口面向 ZIP 包，不含扁平 XML。
