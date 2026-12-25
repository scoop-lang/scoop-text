# 多来源编辑、协作视图与 AI 回执

## 接入顺序

一个文档生命周期对应一个 `EditSession<M, O>`。宿主认证来源后发出端口。桌面窗口、浏览器请求、脚本、AI 工具和后台任务都通过端口发送操作。每个窗口有自己的视图游标。无窗口进程可以直接使用模型、增量日志和回执。

| 层次 | 已有入口 | 负责的工作 |
| --- | --- | --- |
| 通用事务 | [scoop.document.editing](../src/scoop.document.editing/src/sources.scoop) | 来源、权限、版本、去重、提议与决策、按来源补偿、增量回放 |
| 回执与检查 | [EditReceipt](../src/scoop.document.editing/src/receipts.scoop)、[TextEdits](../src/scoop.document.editing/src/patch.scoop) | 机器可读结果、修改前提、局部摘录、字素与位置变换 |
| Office 适配 | [scoop.office.editing](../src/scoop.office.editing/src/office.scoop) | 在 OfficeFile 三种模型上定位并修改文字，保留未受影响的结构 |
| 视图状态 | [EditView](../src/scoop.document.editing/src/views.scoop) | 本地消费进度、来源判别、建议和远端选区 |
| UI | [CollaborationLayer](../src/scoop.document.view/src/collaboration.scoop) | 按实际布局版本叠绘远端光标及选择区，允许宿主推迟采纳一帧 |

传输、登录、持久化、消息队列、AI 模型调用和各平台的窗口菜单由宿主负责。当前提供进程内的串行权威会话，可以放在本机、网页宿主或服务进程中。跨主机使用时，各请求应由同一个文档所有者按序执行。没有实现去中心化的离线合并、联网服务或云端账户。

## 来源如何划分

| 字段 | 例子与约束 |
| --- | --- |
| `documentId` | 标识文档本次打开的生命周期。替换文件、另起分支或者重建结构映射时分配新的标识 |
| `actor` 和 `kind` | 认证主体和 Human、Agent、Service 类别。同一人可有多个端口 |
| `instance` | 在当前会话内唯一，关闭后不可重用。作为排序、去重和撤销的边界 |
| `origin` | 由宿主指定的生产者名，例如键盘、语音、批处理或一种 AI 工具。框架不按字符串授予权限 |
| `onBehalfOf` | 委托方。建议获批后的事件仍分别记录 author 和 source |
| `EditAccess` | write 允许直接写和撤销，suggest 允许提议，review 允许审阅。接受建议还需要写权限 |

只向有权读取该文档的参与者发放端口。端口的 view 可以读到完整模型。局部摘录的长度上限仅控制体积，不能作为隐私边界。宿主可将受限 AI 放在工具适配层之后，只返回获准读取的目标和摘录。禁止让请求载荷指定自身身份、权限或委托方。提交前会对变换后的操作调用会话的 allow 回调。接受建议时使用审批者的写权限。断开端口即撤销其写入能力，既有待审建议仍由审阅者决定。

## AI 调用示例

以下代码在同一文档的某个文字节点上替换金额。先读取版本和原文，提交时同时声明期望原值。来源中的“工具”可以由任何平台适配。

```scoop
import scoop.document.editing.*
import scoop.text.*

val owner = EditSession<String, TextPatch>("report-42/open-7", "net 100 USD", TextEdits())
val ai = owner.connect(
    EditSource("assistant", "agent-run-73", ActorKind.Agent, "fix-amount", "user-7"),
    EditAccess(write = true)
)
val replacement = TextPatch(ByteRange(4L, 7L), "125", Some("100"))
val base = ai.revision
val original = ai.context(replacement)
val sequence = ai.nextSequence
val reply = ai.submit(sequence, base, replacement)
val nearby = ai.around(reply.revision, 2L)
```

成功时 `reply.applied` 为真，`before.selected` 为 100，`after.selected` 为 125，摘录还保留两侧的 net 和 USD。生效前版本为 0，生效后为 1。修改期间如果另一个来源在前面插入内容，`requested` 保留最初传入的坐标，`effective` 和 `event.operation` 记录实际操作。回执只确认文档模型已提交，磁盘写入、云端复制和页面绘制分别确认。

| 需要回答的问题 | 应读取的值 |
| --- | --- |
| 这一次发生了什么 | `applied`、`code`、`advice`、`replayed`，以及文档、来源和序号 |
| 修改的内容和位置 | `requested`、`effective`、`beforeRevision`、`revision`、`before` 和 `after` |
| 附近原来写了什么 | 摘录含 target、start、end、prefix、selected、suffix、clipped。两侧默认各 96 字节，选中内容默认 512 字节，截断保留完整字素 |
| 哪次编辑引起冲突 | `conflictRevision` 和 `around(conflictRevision, radius)`，可见相邻操作的来源、意图、前后摘录。仅含已经提交的事件 |
| 当前实际内容是什么 | 用 `context(operation)` 重新查看。它读取最新模型。回执中的摘录保留当时的值 |
| 响应在传输中丢失 | `receipt(sequence)` 查询当前端口保留的成功回执。也可以用原序号、原基准、原载荷重发。不得为超时自动换新序号 |
| AI 只能提出建议 | `suggest(base, operation, request)` 使用单独的单调请求号。返回 PendingReview，不能报告已写入。审批方用 accept 或 reject。原始端口用 `suggestion(request)` 查询最终回执，也可读 `proposal.outcome` |

失败不消耗写序号，不改变模型、撤销栈或已提交日志。立即返回的失败回执由调用方保存。成功回执可在有界窗口内再次读取。返回 `None` 表示缺少对应信息，例如目标已消失、无读权限或历史超出保留范围，不能当成空文本。审核冲突不自动批准，也不丢弃提议。

| 结果 | 建议处理 |
| --- | --- |
| Applied | 使用有效操作和实际版本确认目标。replayed 为真表示取回原结果，副作用只执行一次 |
| PendingReview、Rejected | 等待决策或交还用户。查看 proposal 的状态、审核人及 outcome |
| PreconditionFailed、NoChange | 对照当前摘录和预期原值。目标已满足时可结束任务，避免盲目重写 |
| InvalidRange、SplitGrapheme | 用当前 TextIndex 从 UTF-16 或标量转换到 UTF-8 字节半开区间，重新选择完整字素 |
| MissingTarget、Unsupported | 检查结构地址。公式、字段、图片与嵌入项需要对应的语义操作，禁止降级成纯文本覆盖 |
| Overlap | 检查冲突版本和当前范围。投影范围仅供检查。需要重新读取后明确提出新操作 |
| SequenceGap、ReusedSequence | 核对 nextSequence 或 nextSuggestion，补交缺失请求。已成功序号不能绑定新操作 |
| HistoryExpired、ReceiptExpired、FutureRevision | 从当前快照核对内容与版本，无法证明原请求是否成功时不得重复写入 |
| NoPermission、Disconnected | 向宿主申请明确授权或重新连接。无法通过更换来源字符串提权 |
| NoHistory、QueueFull、UnknownProposal、ModelFailure | 分别检查可撤销历史、审阅队列、提议归属和模型适配器。宿主应记录错误与请求关联信息 |

## 模型和并发

模型接收不可变输入，校验完成后一次性产生新模型与逆操作。一个 O 可以是一个原子领域事务。模型插件实现 apply、validate、same、rebase、mapFocus、inspect。所有回调必须纯且不可重入。默认保留最近 256 个提交及其结果。长期审计、进程故障恢复和失败尝试的持久化需要宿主日志。

同位置插入按所有者接受顺序排列。互不交叠的修改按已提交操作逐次变换。重叠替换返回冲突。位置投影允许 AI 查看发生冲突的最新文本，不会将投影直接用于写入。变更后重新核验字素边界，组合符与前一个字符结合时扩展逆操作的范围。文本操作可以附带 expected 前置条件。

单用户编辑使用 [EditHistory](../src/scoop.document.editing/src/history.scoop)。多人编辑使用各端口自己的逆操作，在当前版本上重新定位。撤销和重做本身也是有来源的事务，事件的 compensates 指向被补偿的版本。其他来源的写入不会清空本人的重做栈。无法安全补偿时必须返回冲突。按来源撤销不能恢复旧的整份共享快照。导出时记录实际序列化的版本。文件的保存点和每个客户端已确认的传输版本独立。

## 三种 Office 模型与嵌入扩展

`OfficeEdits` 可以直接操作 `readOffice` 产生的 OfficeFile，结果可以交给 `writeOffice`。目前提供顶层普通段落的 Run、已有文本单元格 Cell、幻灯片文字 SlideRun 和备注 Notes。块、工作表、幻灯片等结构坐标从 0 开始。事务保持其他样式、超链接与被动对象。结构坐标只在结构不变的文档生命周期内有效。

增删行列、跨段替换、合并单元格、改公式和移动对象需要新的领域操作。扩展时以稳定的节点标识定位，记录插入、删除和移动时的身份变换，在临时模型上校验整组操作后再发布。插入组件可使用 OfficeObject 的被动数据和宿主呈现接口，组件内部协作由它自己的模型适配器定义。没有适配器时保留数据及预览。

## 视图刷新与增量分页

1. 每个视图独立调用 `port.view()`。首帧或日志缺失时采用完整快照，其余帧按 `changes` 失效对应段落、单元格或幻灯片。UI 采纳以后再 acknowledge。拒绝采纳的帧可以重读。
2. 预编辑、当前焦点和滚动位置由本地视图持有。提交输入法结果时产生一次领域事务。远端编辑经过预编辑范围时，宿主应先完成组合输入或进入冲突处理。
3. `presence` 独立传递目标、选区锚点和活动端，不写历史。远端选区映射到新版本时保留方向。只读端可以观察变更。
4. `CollaborationLayer.refresh` 交付帧。`draw` 接收实际布局的版本与投影回调，只在版本一致时绘制 PeerMark。尚未排好的页面允许留白。选区单独叠绘，不进入静态页缓存。需要显式跟随操作才滚动到他人的光标。
5. 现有 DocumentPager、可见页预览和 ReadOnlyPages 继续由应用调度。旧任务结果必须核对内容版本。只有同一次分页的已完成前缀可以复用。建议审批、远端选区和 AI 生成中的临时预览本身不触发正文重排。

## 参考和验证

编辑器的变更事件、用户动作与 AI 修改审阅分开建模，参考 [VS Code API](https://code.visualstudio.com/api/references/vscode-api) 和 [审阅代理修改](https://code.visualstudio.com/docs/agents/run/review-code-edits)。并发位置、来源和客户端视图的取舍参考 [Zed 协作概览](https://zed.dev/docs/collaboration/overview) 和 [Zed 文本 CRDT 设计](https://zed.dev/blog/crdts)。共同编辑和接受修订的产品交互参考 [Word 共同编辑](https://support.microsoft.com/en-us/word/training/collaborate-in-word) 和 [逐条接受或拒绝](https://support.microsoft.com/en-us/word/accept-or-reject-tracked-changes-in-word)。这些属于接口设计参考，本文不推断 Word 的内部同步协议。

可执行示例见[多来源与 AI 回执测试](../src/scoop.document.editing/tests/collaboration.scoop)、[三种文件写出重读测试](../src/scoop.office.editing/tests/office.scoop)、[原生画布与滞后布局测试](../src/scoop.document.view/tests/collaboration.scoop)以及[保存点测试](../src/scoop.document.editing/tests/save-point.scoop)。
