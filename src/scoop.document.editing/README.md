# scoop.document.editing

这是一个独立的编辑扩展包。它只依赖 `scoop.core`、`scoop.std` 与 `scoop.text`。宿主可以把状态、选择和操作上下文定义成自己的类型。此包无窗口、绘图库、文件格式和特定产品依赖。

| 入口 | 合同 |
| --- | --- |
| [EditHistory<T>](src/history.scoop) | 管理宿主提供的不可变快照。`commit` 形成一个撤销步骤并清除重做分支，`amend` 更新当前选区或预编辑状态。多次预编辑完成时先还原起点，再提交一次。新建或打开文档调用 `reset`。默认保留 150 步。 |
| [TextSplice](src/history.scoop) | 输入为编辑前的 UTF-8 字节半开区间和插入字节数。用 `map` 指定边界偏向，`untouched` 只映射不相交区间，交叠则返回 `None`。宿主自行决定交叠后合并、拆分或移除。拼接有可能改变邻近字素，使用新 `TextIndex` 核验边界。 |
| [EditorKit<C>](src/extensions.scoop) | 接受一组 `EditExtension<C>`。每个扩展提供稳定 ID、标题、命令和可选的源范围标记。空 ID、重复扩展 ID、重复命令 ID、未知命令都会显式失败。宿主按 ID 分派命令，自己解释显示标签、载荷和返回的提示。 |
| [TextInspector、Inspection](src/extensions.scoop) | 检查器只读输入，返回 `Finding` 列表。结果由 `Inspection` 汇总、验证字素边界并按源位置排序。使用 `get(current, i)` 前必须仍持有原来的文本索引。替换候选为空数组表示无自动处理，候选为空字符串表示可以删除。 |

## 最小扩展示例

```scoop
import scoop.document.editing.*
import scoop.text.*

val command = EditCommand<String>("sample.append", "追加") { context, payload ->
    context + payload
}
val module = EditExtension<String>("sample", "示例", [command]) { text ->
    [SourceMark(ByteRange(0L, text.byteLength), "highlight")]
}
val kit = EditorKit([module])
val next = kit.execute("A", "sample.append", "B")
val marks = kit.marks(next, TextIndex(next))
```

业务宿主可以把 `String` 换成只含必要编辑能力的上下文。框架不会改变文档或把标记直接写进源文本。状态保存、标记颜色、键盘路由、扩展数据的序列化及冲突处理由应用负责。注册表由实例持有，可以给不同应用提供不同组合。

[独立测试](tests/framework.scoop)使用自定义上下文和检查器。[Word Lite 接入](../../examples/word-lite/src/actions.scoop)展示如何从扩展生成工具栏并在用户操作中调用命令。[应用模块说明](../../examples/word-lite/EDITING.md)列出每层的职责和验收方法。

在仓库根目录执行 `scoop test src/scoop.document.editing --release`。该包的测试无需图形环境。

## 保存与撤销

- `currentPoint` 表示当前历史节点，`savePoint` 保存最近一次确认的节点。按节点身份计算 `isDirty`。同一深度的新分支拥有不同身份。光标和预编辑可用 amend，正文修改必须 commit。
- 文件写入前获取不可变快照并调用 beginSave，完成后调用 finishSave(ticket, success)。失败、重复确认、过期写入以及旧文档的票据都不能推进保存点。写入期间继续打字仍会保持未保存状态。同一路径的写入由宿主串行执行。
- markSaved 用于同步保存，invalidateSavePoint 表示失去持久基准。clearHistory 只释放撤销和重做数据。reset 开始新文档生命周期。
- `group("粘贴") { ... }` 合并为一个步骤，异常自动回滚。跨事件手势可用 beginGroup、endGroup、cancelGroup 和返回的令牌，按后进先出关闭。嵌套组以最外层名称记录。组内不允许撤销、重做或建立新保存点。
- undoLabel、redoLabel、undoCount、redoCount 供菜单与状态栏使用。容量淘汰不会把当前状态错误地标为已保存。

## 多来源编辑

[EditSession 与 EditPort](src/sources.scoop) 提供多个独立来源、按实例撤销、审批与去重。[回执](src/receipts.scoop) 提供结果码、下一步建议、实际操作和两侧摘录。详见[调用示例与冲突处理](../../docs/09-collaboration.md)。

## 授权范围与批量修改

[区间变换](src/splices.scoop)使用当前步骤执行前的 UTF-8 字节坐标。以 `A1 B2 C3` 为例，先在右侧把 `3` 换成 `67`，再在左侧把 `1` 换成 `54`。

```scoop
val edits = [
    TextSplice(ByteRange(7L, 8L), 2L),
    TextSplice(ByteRange(1L, 2L), 2L)
]
val changes = edits.resultRanges()
val undo = edits.inverseSplices()
```

- `resultRanges()` 把每一步投影到最终正文，按起点排列。这里得到 `[1, 3)` 和 `[8, 10)`。删除产生空区间。同一次提交中相交的后续修改可能让结果重叠。
- `inverseSplices()` 按撤销执行顺序返回反向变换。它只记录位置和长度。正文、样式和选区仍由宿主的撤销快照恢复。
- `d.follow(range)` 跟随范围内的替换，排除两端的插入。跨过授权边界的替换返回 `None`，应停止原授权。只有明确授权跟随全文或允许本任务在边界追加时才传 `includeEdges = true`。
- `d.changeAt(range)` 区分范围外、内部和边界变化。普通文本引用用 `untouched`。依赖完整段落时，对段落正文使用 `untouchedStrict`，可检测首尾插入和删除相邻换行符。两者都需在每次变换后使用更新后的区间。

[测试](tests/framework.scoop)覆盖固定范围、空文档、段落边界、正反向多步变换和不同执行顺序。
