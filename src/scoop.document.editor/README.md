# scoop.document.editor

桌面与浏览器可直接依赖的富文档编辑器。它在 [scoop.document.editing](../scoop.document.editing/README.md) 的历史、权限和文本变换之上提供正文、样式、表格、对象、修订、校对与文件交换。窗口、文件系统、线程、词典来源以及示例内容由宿主提供。

## 建立会话

在当前仓库的示例目录下可使用与 [Word Lite](../../examples/word-lite/Cone.toml) 相同的本地依赖。其他项目将路径替换为自己的检出目录，并声明直接导入的文本和排版库。

```toml
[dependencies]
"scoop:scoop.document.editor" = { path = "../../src/scoop.document.editor", version = "0.1.0" }
"scoop:scoop.text" = { path = "../../src/scoop.text", version = "0.1.2" }
"scoop:scoop.text.layout" = { path = "../../src/scoop.text.layout", version = "0.1.2" }
```

```scoop
import scoop.document.editor.*
import scoop.text.*
import scoop.text.layout.*

val initial = story(plainParagraph(SourceStamp(2L, 7L), "河岸", body))
val editor = Editor(initial)
editor.type("东")
val snapshot = saveStory(editor.doc)
editor.undo()
```

`Story` 保存正文和富文档属性。`Editor` 管理本地选区、输入法预编辑、撤销和重做。范围使用原文 UTF-8 字节偏移。原生格式由 `saveStory` 与 `readStory` 读写，另有 [Office 文件转换](src/office-files.scoop) 和 [RTF 写出](src/rtf.scoop)。

## 宿主接入

- 把 [EditorObserver](src/observer.scoop) 放入 `editor.observer`。历史和日志更新后会同步调用 `onCommit`。选区变化和临时预编辑不触发提交。回调内请避免重入编辑器。
- `load` 为打开的文档分配新版本，`reset` 保留传入快照的标记。两者都清除历史、撤销旧任务授权、使待完成的保存票据失效并调用 `onReplace`。`useRevision` 将恢复快照记录为当前会话内的一步可撤销编辑。
- `contribute(draft, steps, rich, author)` 一次提交已获授权的外部草稿。宿主按应用次序提供相对于每一步编辑前文本的 `TextSplice`，本地选区随变换移动。任一会话处于输入法组合态时不能提交。按选区授权与审批可使用 [StoryTask](src/coauthor.scoop)。
- `Actions` 提供命令、查找和校对。宿主可通过 `Vocabulary` 按需加载本地词表。`Studio` 支持系统字体或显式字体包，默认不绘制示例品牌。界面可用 `readingAnchor(book, viewport, stable = true)` 记录正式分页的阅读位置，在新分页完成后调用 `resolve`。
- [桌面示例](../../examples/word-lite/README.md) 和 [Web 示例](../../examples/web-word-lite/README.md) 都直接依赖此库。两端共用的演示文稿及页眉标签在[示例数据](../../examples/word-lite/src/sample.scoop)中定义。

在仓库根目录运行 `scoop test src/scoop.document.editor`，覆盖编辑通知、授权、阅读锚点、公式、标题输入和富文本剪贴板。完整窗口与导出测试见 [Word Lite 验收](../../examples/word-lite/README.md)。
