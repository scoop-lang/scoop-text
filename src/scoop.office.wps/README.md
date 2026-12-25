# scoop.office.wps

针对金山 [WPS Office 的文档类型](https://open.wps.cn/documents/app-integration-dev/docs-center/online-preview-edit/format)提供兼容读写。根据实际数据选择二进制或 OOXML 解码器。微软 Works 与早期独立的金山 WPS 私有文件不在兼容范围内。

- `readWps/writeWps` 使用文字模型。实测[深圳市政府公开的三份 WPS 表单](https://www.sz.gov.cn/szzt2010/wgkzl/jcgk/jcygk/zdzcjc/content/post_11393887.html)和[龙华区申请表](https://www.szlhq.gov.cn/xxgk/xwzx/tzgg/content/post_11472720.html)均含 WordDocument、0Table 和 WpsCustomData。写出生成新的 Word 二进制内容与版本 3 兼容记录。
- `readEt/writeEt` 使用工作簿模型，写出 BIFF8 兼容内容。[罗湖区公开空白表单](https://www.szlh.gov.cn/zwfw/jyfw1/tzgg/content/post_10044030.html)的 ET 含 Workbook 和 ETExtData。读取并由调用者明确传回 `readWpsExtras(bytes)` 的结果可附带上述两种已知扩展流。它们作为不透明字节保管，编辑模型不会同步更新私有数据。
- `readDps/writeDps` 仅覆盖 PowerPoint 兼容内容，输出为二进制 PowerPoint 记录。兼容格式与普通 PPT 可能相同。已知后缀时，可通过 [scoop.office](../scoop.office/README.md) 的 `inspectOffice(data, "dps")` 或 `inspectOffice(data, "dpt")` 标明演示或模板。

WPT、ETT、DPT 模板分别使用 `readWps`、`readEt`、`readDps` 读取。只支持另存为文档。复合文件的末尾可以没有扇区填充，实际数据和元数据必须完整。

这些公开样本只作外部对照，不随包分发。未调用 WPS 客户端或云转换服务，不支持加密、厂商专有功能或宏执行。
