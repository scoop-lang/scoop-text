# scoop.office.editing

`OfficeEdits` 实现 `EditModel<OfficeFile, OfficePatch>`。可在不创建窗口的情况下读入文件、接收多方操作、查询回执和生成新文件。

支持普通段落文字、已有文本单元格、幻灯片文字和备注。目标地址的索引从零开始，文本使用 UTF-8 字节范围。在同一个会话内保持文档结构不变。结构变化后应重新建立会话。公式、嵌入对象和图片不可用文字操作覆盖。

[多来源与 AI 接口说明](../../docs/09-collaboration.md) · [三种文件的可运行示例](tests/office.scoop)

## 演示文稿的结构化协作

`PresentationEdits` 复用 `EditSession`。文档首次建立时调用 `identifyPresentation`，把产生的同一份快照和版本号分给各来源。每个来源独立持有 `EditPort`。宿主负责身份、传输和串行调度，投递前绑定写入、建议及审核权限。

```scoop
val deck = identifyPresentation(initial)
val shared = EditSession<PptxPresentation, PresentationPatch>(
    "briefing", deck, PresentationEdits()
)
val agent = shared.connect(
    EditSource("assistant", "job-42", ActorKind.Agent, "service"),
    EditAccess(write = true)
)
val patch = PresentationPatch(deck, edited)
val result = agent.submit(1L, 0L, patch)
```

一个操作可以同时修改多页。传入所读版本的不可变快照和基于它生成的编辑结果。`targets` 列出变化字段，应用时只合并这些字段。独立的页序、对象层次、对象位置、填充描边、文字内容、章节、版式、动画、切换与备注可以跨版本保留。若原目标已被删除、两次编辑相互覆盖或时间线引用失效，整次操作被拒绝。对象时间线按页作为一个有序整体，富文本按对象作为一个整体。

调用方应保留请求序号、基线和操作以便原样重试，检查 `applied`、`code`、`advice`、`conflictRevision`、`before` 和 `after`。摘要描述首个变化目标。完整多目标内容可查 `event.operation` 和 `around`。接收文档快照的服务应只把授权范围内的摘录发给外部参与者。各来源独立撤销，接收者通过 `view().read()` 增量读取事件。

参见[多来源演示测试](tests/deck.scoop)。
