# scoop.document.editor

桌面与浏览器可直接依赖的富文档编辑器。它在 [scoop.document.editing](../scoop.document.editing/README.md) 的历史、权限和文本变换之上提供正文、样式、表格、对象、修订、校对与文件交换。窗口、文件系统、线程、词典来源以及示例内容由宿主提供。

[Office 异常契约](../../docs/office-errors.md) 列出读写接口的效应行、错误分类和宿主恢复方式。

## 建立会话

在当前仓库的示例目录下可使用与 [Word Lite](../../examples/word-lite/Cone.toml) 相同的本地依赖。其他项目将路径替换为自己的检出目录，并声明直接导入的文本和排版库。

```toml
[dependencies]
"scoop:scoop.document.editor" = { path = "../../src/scoop.document.editor", version = "0.2.3" }
"scoop:scoop.text" = { path = "../../src/scoop.text", version = "0.2.0" }
"scoop:scoop.text.layout" = { path = "../../src/scoop.text.layout", version = "0.2.1" }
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

## 章节、样式、表格和插图

- `wordHeadings` 提供当前章节和位置。`Editor.moveChapter` 以两个标题段落的起始字节和 `ChapterPosition.Before`、`After` 或 `Inside` 为参数，整章连同子标题、批注和对象锚点一起移动。选区随原文移动，一步即可撤销。移入本章子树、超过九级或拆分未处理的文字修订时返回 `false`。
- `Editor.insertContents` 在正文光标处插入目录，已有选区时替换选区。新目录取一至三级标题，按实际分页和节页码格式填写页码。标题和条目都可以选中、编辑、改格式。调用 `Editor.updateContents` 按当前标题更新光标所在的目录，若全文只有一份，光标可以在其他段落。
- `Story.wordFields` 以 UTF-8 字节范围关联字段指令和正文中的可编辑结果。DOCX 导出使用 Word 的 `TOC` 与嵌套 `PAGEREF` 域，标题书签与目录内链一同保存。已有 Word 目录无需私有标记即可更新。手工改写条目会在下一次重新生成目录时被标题文本覆盖。
- `Story.styles()` 和 `Editor.activeStyle` 返回有效定义和当前位置的样式 ID。`defineStyle` 可新增、重命名或修改定义，`applyNamedStyle` 将段落样式应用到所选段落，将字符样式应用到所选文字或随后输入的文字。更改父样式后，后代保留直接格式。`deleteStyle` 将引用回退到父样式或默认样式。
- `numberingAtCursor` 返回可编辑的九级编号模板。`applyNumbering` 默认同步同一编号实例和关联段落样式。传入 `linked = false` 可为所选段落建立独立列表。
- 文本中的 `U+000C` 和 `U+000B` 分别表示硬分页符和分栏符。它们各占一个字节，写出时保持段落内位置。版面修改会使导入的页码显示缓存失效，撤销回到原稿可恢复该缓存。
- `editTable("插入表格", "3 × 4")` 在空段或当前段落后插入表格。矩形表格还支持上方插行、下方插行、左侧插列、右侧插列、删除行、删除列和删除表格。含合并单元格的表格不支持局部行列变更。
- 从 Office 导入的行内图片保留原始字节，按需解码。布局时可用 `Story.embedded` 取得元数据，生成协作稿时用 `Story.objectKind` 取得完整描述。通过 `Studio(decodeExtra = ...)` 接入额外解码器时，返回的图片由 Studio 缓存并释放。无法解码的图片会显示占位提示。
- 导入的正文图形可随锚点移动，连续空段落上的图形会为后文留出空间。页脚可显示独立图片和页码框。保存编辑器存档时保留绘图和图片数据。
- 导入 Word 文档时，表格尾部的空段落、手动分页和节边界可共享页边的插入位置。连续的手动分页仍可产生空页。多栏连续切回单栏时，从前面各栏的最低位置继续排版。表格行末的分页符让下一行从下一页开始，编辑和另存时保留表格结构。
- `Book.paperAt(page)` 返回该页的纸张和边距，`Book.canvasPaper` 提供容纳各节的视口尺寸。自动行高按源字体估算，字体替代、复杂表格和浮动对象仍可能影响分页。
- `cropPicture` 调整光标附近的行内或浮动图片。`setCaption` 在表格或图片段落之后创建或更新题注，空字符串删除题注。题注是可编辑段落，独立于图片替代文本。

## 宿主接入

- 要在固定字体包和系统字体间统一常用西文的字宽，可用 `fontPack(documentFontEntries(entries))` 或 `openPlatformFonts(requests, resolve = ::documentFontEntries)`。在排版和绘制之前合并一次字体，原有的 Times New Roman、Arial、Calibri 优先使用。缺失时分别用 Liberation Serif、Liberation Sans、Carlito 的常规、粗体、斜体和粗斜体。通用无衬线字体使用 Liberation Sans 的字宽和基线度量。若宿主已注册 Noto Sans CJK SC，优先用它补齐缺失的汉字。文档仍保存原字体名。
- 字体文件来自 [Liberation Fonts 2.1.5](https://github.com/liberationfonts/liberation-fonts/releases/tag/2.1.5) 和 [Google Fonts 的 Carlito](https://github.com/google/fonts/tree/main/ofl/carlito)，保留原始字形和文件名。分发时请附带 [Liberation 许可](src/fonts/LICENSE-Liberation.txt) 和 [Carlito 许可](src/fonts/LICENSE-Carlito.txt)。
- 把 [EditorObserver](src/observer.scoop) 放入 `editor.observer`。历史和日志更新后会同步调用 `onCommit`。选区变化和临时预编辑不触发提交。回调内请避免重入编辑器。
- `load` 为打开的文档分配新版本，`reset` 保留传入快照的标记。两者都清除历史、撤销旧任务授权、使待完成的保存票据失效并调用 `onReplace`。`useRevision` 将恢复快照记录为当前会话内的一步可撤销编辑。
- `contribute(draft, steps, rich, author)` 一次提交已获授权的外部草稿。宿主按应用次序提供相对于每一步编辑前文本的 `TextSplice`，本地选区随变换移动。任一会话处于输入法组合态时不能提交。按选区授权与审批可使用 [StoryTask](src/coauthor.scoop)。
- `Actions` 提供命令、查找和校对。宿主可通过 `Vocabulary` 按需加载本地词表。`Studio` 支持系统字体或显式字体包，默认不绘制示例品牌。界面可用 `readingAnchor(book, viewport, stable = true)` 记录正式分页的阅读位置，在新分页完成后调用 `resolve`。
- [桌面示例](../../examples/word-lite/README.md) 和 [Web 示例](../../examples/web-word-lite/README.md) 都直接依赖此库。两端共用的演示文稿及页眉标签在[示例数据](../../examples/word-lite/src/sample.scoop)中定义。

在仓库根目录运行 `scoop test src/scoop.document.editor`，覆盖编辑通知、授权、阅读锚点、公式、标题输入和富文本剪贴板。完整窗口与导出测试见 [Word Lite 验收](../../examples/word-lite/README.md)。

### 段落属性与标题折叠

`Editor.selectedParagraphs()` 按文本顺序返回选区所及段落。选区恰好在下段开头结束时不包含下段。用 `Editor.editParagraphs` 变换这些段落，一次提交和撤销。回调只返回修改后的属性，勿在回调中再次操作编辑器。表格行、无效制表位或无法容纳正文的缩进会抛出 `IllegalArgumentException`。变换或校验失败时不会提交部分段落，回调自身的异常原样传给调用方。

`leftChars`、`rightChars` 和 `firstLineChars` 有值时优先于磅值。排版和导出按段首字号重新计算，负的首行值表示悬挂。对称缩进在偶数页逐片段交换左右边距，网格调整只影响排版。DOCX 保留字符单位和磅值，ODT 同时保存标准长度和补充属性。其他软件可能忽略补充属性。

`collapsed` 控制打开文档时的标题折叠状态。`Editor.toggleHeading()` 可切换这种标题的临时展开状态，定位到折叠内容时也会临时展开。临时状态不进入存档和撤销历史。`WordLayout` 默认生成编辑视图，`Typesetter` 和 `WordLayout(engine, expandHeadings = true)` 生成完整的打印视图。

## 文字编辑工具

宿主用 `tabs` 和 `tools` 生成工具栏。对 `isWordForm(name)` 返回真的命令，先用 `wordForm(editor, name, selected)` 取得当前选择、候选项、字段和说明。切换目标后重新取表单。确认时核对会话、文档版本和选区，将字段的字符串值交给 `applyWordForm`。跨 Wasm 边界可用 `wordAuthoringSource`、`wordFormSource` 和 `submitWordForm`。分页相关命令要提供当前引擎。时间由宿主采样，传入含本地时区偏移的毫秒数。

- 字体工具包括中文字号、字符底纹和边框、下划线颜色和线型、拼音、带圈字符、字符缩放、效果预设、数字、连字和样式集。OpenType 的实际字形取决于字体。效果颜色和线型使用有限的调色板，读入其它颜色时会选近似值。
- 段落设置、预览、页面与分节、页码、行号、断字和编辑标记都在库里处理。段落表单适用于表格外的正文。英文自动断字使用本地词缀规则。
- “开始”和“段落”的 ¶ 按钮一键显示空格、制表符、手动换行和段落标记。再次点击恢复“显示编辑标记”中的分项设置。支持 Cmd/Ctrl + Shift + 8，切换不会写入文档或撤销历史。
- “插入”里的图表和 SmartArt 使用原生 DrawingML 对象。用“编辑图表数据”修改标题、系列名、分类与数值，用“编辑 SmartArt”修改文本、层级、方向和布局。文档内保存数据和关系，预览不参与导出。旧版存为普通形状的图形继续按形状处理。艺术字是带效果的可编辑文字。嵌入的文件是被动副本，只有选中时才能提取，不激活 OLE 或跟随外链。
- 引用只查找本文档内的目标。目录、题注、交叉引用、脚尾注、文献、索引和引文目录可由编辑器创建和更新。域代码使用允许列表。其它应用更新域时可能按自己的样式生成文字。
- 标记选项只影响当前会话。原稿和终稿视图通过不可变快照生成。比较两份正文按段落匹配，支持定位和合并为修订，忽略纯格式和对象差异。本地校对、同义词和辅助功能检查是规则和有限词表。

非法选择、越界数值和不适用的命令由表单抛出 `IllegalArgumentException`，未结束输入等状态冲突由 `IllegalStateException` 报告。渲染、文档读写和宿主回调沿用各自的效应契约。表单先在隔离副本上执行，校验通过后一次性发布到历史。取消、校验失败和显示选项不建立撤销点。文件选择、系统截图、剪贴板和提示由宿主提供。
