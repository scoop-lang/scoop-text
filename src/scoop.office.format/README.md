# scoop.office.format

在选定编辑器或读取整个文档前识别文件。库只依赖容器与元数据解析组件，不加载文字、工作簿、演示模型或图形引擎。

[Office 异常契约](../../docs/office-errors.md) 列出读写接口的效应行、错误分类和宿主恢复方式。

```scoop
import scoop.office.format.*

fun formatOf(data: Array<Byte>, suffix: String): String {
    val input = inspectOfficeInput(data, suffix)
    return input.format
}
```

`inspectOfficeInput` 返回 `OfficeInput`。使用 `family` 选择 `text`、`sheet` 或 `slide`，再将 `bytes` 交给 `format` 指向的解析器。识别失败或元数据冲突会抛出异常，文件内容的完整校验由对应的解析器执行。`macros` 仅提示发现了已知宏路径。

- ZIP 先验证目录和包头，读取 OOXML 内容类型、OpenDocument 媒体类型或 Scoop Office 工作区的内容类型。顺序读取在识别到元数据后停止。位于清单前的条目仍会经过 ZIP 读取器。
- 二进制复合文档按主数据流和 WPS 扩展流判断。仅在同一类的兼容格式间使用不带点的后缀提示。`documentFormat` 将 WPT、ETT、DPT 映射为可编辑的 WPS、ET、DPS。
- Word Lite 需要顶层版本字段。工作簿和演示工作区需要同时声明视图和对应载荷。
- 输入上限为 128 MiB。只有在完整的复合文档扇区后匹配到已知的 40 字节下载签章时，`officePayload` 才会返回去掉签章的副本。其他情况复用输入数组。
