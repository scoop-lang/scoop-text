# scoop.office.editing

`OfficeEdits` 实现 `EditModel<OfficeFile, OfficePatch>`。可在不创建窗口的情况下读入文件、接收多方操作、查询回执和生成新文件。

支持普通段落文字、已有文本单元格、幻灯片文字和备注。目标地址的索引从零开始，文本使用 UTF-8 字节范围。在同一个会话内保持文档结构不变。结构变化后应重新建立会话。公式、嵌入对象和图片不可用文字操作覆盖。

[多来源与 AI 接口说明](../../docs/09-collaboration.md) · [三种文件的可运行示例](tests/office.scoop)
