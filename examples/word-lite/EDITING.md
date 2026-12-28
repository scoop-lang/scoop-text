# Word Lite 的编辑扩展

在仓库根目录运行 `python3.13 examples/word-lite/run.py --editing`。示例《两点之间，有多远？》包含两条行内公式、三处未决修订和带回复的批注。末尾的英文练习故意保留一个拼写错误和一个主谓一致错误。

## 窗口验收

1. 双击第一条公式。左边编辑源码，右边实时预览。全选后输入 `sqrt(x^2+1)/2`，回车写入。上下文随高度变化重新排版。撤销一次应恢复原公式。再试输入 `sqrt(`，错误应留在面板里，按 Esc 取消。通过「公式 → 新建公式」也能从选中文字创建公式。[更多语法和模板](FORMULA.md)
2. 在「修订」中点「下一修订」，状态栏显示作者、类型与内容。保留第一处「沿直线走」，单独拒绝第二处删除，查看「足足」恢复，第三处强调格式仍可决定。撤销、重做，或另存再打开。用「修订」按钮开启或停止记录，复制名字后点「设置作者」切换署名。
3. 点「校对 → 检查文档」。`Teh` 应有红色波浪线，`two paths is` 中的 `is` 应有蓝色波浪线。依次点「应用建议」改成 `The` 和 `are`。实际输入有变化后，旧标记会消失，过期建议不能直接改写新正文。可跳转、轮换候选、忽略一处或将一个词加入当前会话词典。开启修订时，校对替换也可以单独拒绝。
4. 通过「审阅 → 下一批注」找到「图书馆」，状态栏显示原批注和回复。复制回复内容后用「回复批注」追加，或切换「解决批注」来解决与重新打开。删除整个讨论后可以撤销。
5. 在「查找」用选中文字建立查询，可切换英文大小写与全词匹配，按方向定位，复制替换文字后执行单处或全部替换。「全部替换」是一个撤销步骤，开启修订后各处可分别决定。

## 代码边界

桌面和 Web 示例都直接依赖 [scoop.document.editor](../../src/scoop.document.editor/README.md)。窗口与公式面板由宿主实现。

| 位置 | 负责内容 |
| --- | --- |
| [scoop.document.editing](../../src/scoop.document.editing/README.md) | 宿主状态的撤销和重做、文本位置变换、扩展命令、只读检查接口及源标记验证。只依赖文本索引和基础库。 |
| [scoop.text.layout](../../src/scoop.text.layout/README.md) 和 [scoop.document.layout](../../src/scoop.document.layout/README.md) | 行内对象尺寸与基线、字形位置、分页和命中几何。 |
| [应用装配](../../src/scoop.document.editor/src/actions.scoop)、[窗口](src/window.scoop)、[绘制](../../src/scoop.document.editor/src/drawing.scoop) | 选定本应用启用的扩展。工具栏由扩展标题、命令和稳定 ID 组成。窗口提供剪贴板、焦点和输入法，绘制层把逻辑范围投影到当前页。 |
| [公式](../../src/scoop.document.editor/src/formula)、[嵌入内容适配](../../src/scoop.document.editor/src/objects.scoop) | 数学语法、模板、测量绘制、源码草稿与实时预览。每次出现都有独立对象键，复制粘贴时重分配键。框架只看普通行内对象。 |
| [修订](../../src/scoop.document.editor/src/review)、[文档](../../src/scoop.document.editor/src/document.scoop)、[编辑器](../../src/scoop.document.editor/src/editor.scoop) | 可逆内容、作者、修订合并与决定策略，批注回复和解决状态。 |
| [校对](../../src/scoop.document.editor/src/proofing) 和 [查找](../../src/scoop.document.editor/src/search.scoop) | 英文词表、候选生成、中英文规则、会话词典、查找选项和替换命令。 |
| [原生存储](../../src/scoop.document.editor/src/storage.scoop) 和 [DOCX 导入](../../src/scoop.document.editor/src/office.scoop)与[导出](../../src/scoop.document.editor/src/office-export.scoop) | 编码和校验应用数据，决定外部格式支持的子集。 |

要接入新的操作组，创建返回 `EditExtension<Actions>` 的应用函数，在 `wordKit` 中注册。提供稳定且唯一的命令 ID。需要源标记时返回 `SourceMark`，新的视觉效果在绘制层定义。若增加校对服务，实现 `TextInspector`，在 `ProofSession` 构建 `Inspection` 时加入提供者。若要嵌入新的可序列化内容，可在 `inlineTypes` 注册源码到 `InlineArt` 的适配。具有独立交互状态的组件可直接使用 [inlineView](../../src/scoop.text.layout.ui/README.md)。

## 数据和限制

- 原生文件保持现有版本，使用可选字段。对象记录第八项是类型，公式的替代文字就是可编辑源码。批注可带回复和解决状态。`changes` 存放按原文排列、互不重叠的修订及其恢复片段。恢复片段禁止继续嵌套未决修订。**分享原生文件前请检查待处理修订，其中包含可恢复的已删除文字。**
- 文档展示当前正文。插入和替换使用绿色下划线，格式使用紫色下划线，删除以红色位置标记显示。相交编辑会合并为一处可恢复的修订，保留原始富文本。停止记录后仍会随编辑移动未决范围，直接修改范围内部时会重新计算该条记录。支持文字、字符与段落格式、行内对象的修订，页面设置、浮动对象属性及批注操作使用撤销历史。作者是本地显示名。
- 拼写检查读取可用的本地 `/usr/share/dict/words`，提供常见错拼和相邻交换、增删、替换字母的候选。在缺少系统词表的平台使用内置常见错误。为控制开销，每次最多为 64 个可疑词进行近似搜索。语法覆盖部分英语主谓一致、重复词、中文常见误用与标点，可能误报或漏报。检查由用户发起，不上传正文。忽略状态和自定义词条仅在会话中有效。
- DOCX 导出使用当前正文，数学源码通过 `scoop.math` 内容控件回读。其他软件可能显示线性源码。未实现原生 OMML、Word 修订记录或批注线程交换。RTF 将公式写为文字。PNG 保留公式排版，不包含临时校对标记或修订线。
- 查找的忽略大小写模式只折叠 ASCII 英文字母，全词边界由文本索引确定。当前没有多人实时协作、权限管理或完整语言模型校对。

验证入口包括[框架](../../src/scoop.document.editing/tests/framework.scoop)、[公式](../../src/scoop.document.editor/tests/formula.scoop)、[逐条修订](tests/review.scoop)、[应用集成](tests/editing.scoop)和[文件交换](tests/office.scoop)。

## 有限授权的文字任务

[StoryTask](../../src/scoop.document.editor/src/coauthor.scoop) 由宿主在编辑器队列创建。每次附加选区分配独立任务，保留到接受、拒绝或撤销授权。即使选区恰好覆盖全文，默认也排除用户或其他任务在两端的插入。明确的全文授权需要传入整篇的初始字节范围和 `document = true`，可跟随空稿首次输入与文首文末的增删。

- `events(after)` 按提交返回事件，过滤本任务的回声。共用作者名称的其他任务仍能收到通知。每个事件的 `ranges` 使用该版本提交后的 UTF-8 坐标，逐项按当时的授权裁剪。兼容字段 `affected` 只取第一项。不能用空事件列表判断正文未变。
- `since(base)` 包含本任务自己的修改。`outside` 表示没有涉及本范围的修改，`inside` 表示范围内有变化，`boundary` 表示触碰边界。历史过期、跨任务时段、组合输入期间或变动无法判断时返回 `unknown`。先核对版本，发生边界变化时重新确认范围。
- `boundary(ref)` 将引用转换为首尾敏感的依据。`paragraph(ref)` 在当前版本取得引用所在的完整段落，要求整段都在授权范围内。将它们加入 `StoryPlan.reads`。提交和决定时都重新验证，段尾追加、拆段和合段会使旧依据失效。
- 宿主预览后可调用 `acceptChecked(request, expectedRevision)`。这需要审核权限。若版本又发生变化，抛出 `Recheck` 并保持待审。已决定的请求重试只返回原决定。旧接口 `decide` 仍由可信宿主检查权限。
- `reviews(after)` 和 `reviewVersion` 记录审批终态。取消、拒绝及历史过期均主动追加回执。正文和审批各保留最近 256 条，游标越界返回 `None`。当变换日志开始淘汰提案依赖的记录，提案变为 `Refresh / HistoryExpired`。撤销授权后仍可核对回执。

## 打印文字

输入法完成提交后，宿主用 `WordLayout(studio.layout).layout(editor.doc)` 取得完整布局，再调用 `studio.printDocument(book)`。局部预览、等待分页和排版失败均返回 `IncompleteLayout` 错误。打印沿用正文、页眉页脚、表格和行内对象的实际布局，省略选择、光标、批注高亮、临时校对和修订标记。直到预览或 PDF 生成结束，宿主都应保持 `Studio` 有效。

[授权和审批回归](tests/coauthor.scoop) · [打印回归](tests/print.scoop) · [公共打印接口](../../src/scoop.document.view/README.md)
