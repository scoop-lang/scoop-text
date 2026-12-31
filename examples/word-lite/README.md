# Word Lite

文字、表格和演示的统一入口见 [Office Lite](../office-lite/README.md)。本目录保留原生文字窗口，支持 DOCX、DOC、ODT、WPS 和应用源文件。

用一份可编辑的中文文档验收[段落内核](../../src/scoop.text.layout/README.md)、[文档分页](../../src/scoop.document.layout/README.md)和[真实嵌入控件](../../src/scoop.text.layout.ui/README.md)。程序默认打开《把街道还给步行的人》。加 `--advanced` 打开[带目录、插图和注释的样本](src/advanced.scoop)。

**编辑校订样本**使用 `--editing`。双击正文公式可修改源码，工具栏提供逐条修订、批注讨论、本地校对和查找替换。[查看操作、扩展接口和限制](EDITING.md)。

**跳到远页**可点击左下角页码，或在正文获得焦点后按 Cmd/Ctrl + J。输入从 1 开始的页码并回车，退格更正，Esc 取消。试用单表的第 301 页或混合文档的第 127 页。顺排尚未到达时，状态栏显示“快速预览 · 正在核对页码”。[导航实测与使用边界](NAVIGATION.md)

**行高不规则的混合文档**使用 `--irregular`。快速预览时，试着跳到第 111 页，停在跨页表格中间。正式分页可能改动页码，窗口会尽量让正在阅读的同一行留在原处。[阅读位置与高速滚动验收](CONTINUITY.md)

**超大单表**使用 `--large-table`。2,050 行全部属于同一个表格。首屏可以操作审阅组件，第 9 条调查记录从第 1 页跨到后续页。向下滚动检查双行表头、跨列小结和页脚总数。单独使用 `--table-benchmark --strict` 可自动验收首帧、编辑或选择、滚动与暂停。详见[单表验收](TABLES.md)。

**长文档**使用 `--mixed`。首屏包含段落锚定的浮图、正文和表格内的审阅组件。第 2 页到第 3 页可以查看重复表头和同一行的续排。首次打开会显示占位。编辑触发重排时可暂时看到上一版页面，旧位置不接受正文点击。[首开实测、后台调度与限制](OPENING.md)

**只读浏览**使用 `--read-only`。可配合 `--irregular`、`--large-table`、`--long`、`--mixed`、`--advanced`、`--editing` 或 `--open`。只读窗口保留目录跳转、连续滚动、选区与复制。嵌入对象按静态外观绘制。窗口没有输入法连接、编辑历史或写入命令。原件的文件权限不受影响。[性能验收与限制](PERFORMANCE.md)

## 运行

在 `scoop-text` 根目录运行。需要 Python 3.11 以上、Scoop 工具链、`scoopup` 与图形依赖。本机通过的组合为 macOS ARM64、Python 3.13、Scoop 0.1.10 Release。平台字体变化会影响页数。

```sh
python3.13 examples/word-lite/run.py --irregular
python3.13 examples/word-lite/run.py --read-only --irregular
python3.13 examples/word-lite/run.py --continuity-benchmark --strict
python3.13 examples/word-lite/run.py --read-only --continuity-benchmark --strict
python3.13 examples/word-lite/run.py --navigation-benchmark --strict
python3.13 examples/word-lite/run.py --read-only --navigation-benchmark --strict
python3.13 examples/word-lite/run.py --large-table
python3.13 examples/word-lite/run.py --read-only --large-table
python3.13 examples/word-lite/run.py --table-benchmark --strict
python3.13 examples/word-lite/run.py --read-only --table-benchmark --strict
python3.13 examples/word-lite/run.py --mixed
python3.13 examples/word-lite/run.py --read-only --mixed
python3.13 examples/word-lite/run.py --opening-benchmark --strict
python3.13 examples/word-lite/run.py --read-only --opening-benchmark --strict
python3.13 examples/word-lite/run.py --editing
python3.13 examples/word-lite/run.py --read-only --long
python3.13 examples/word-lite/run.py --benchmark
python3.13 examples/word-lite/run.py --advanced
python3.13 examples/word-lite/run.py --test
python3.13 examples/word-lite/run.py --smoke
python3.13 examples/word-lite/run.py --advanced --preview target/proof
python3.13 examples/word-lite/run.py --open target/proof.wordlite.json --preview target/reopened
python3.13 examples/word-lite/run.py --open target/proof.docx
```

- 窗口跟随光标，`--advanced` 样本初始在正文第 2 页，点「上一页」回到目录。使用滚轮连续滚动，或用右上角按钮翻页，单击放置光标，双击选词，三击选段，拖动或配合 Shift 扩选。使用系统命令剪切、复制、粘贴和撤销。Ctrl 或 Cmd 配合 B、I、U 切换字体效果，F 查找所选，G 转到下一处，O 打开，S 另存为，W 关闭。关闭或新建前请主动保存。
- `--test` 跑 [9 项基础验收](tests/acceptance.scoop)、[9 项样式与编辑测试](tests/styles.scoop)、[6 项文档集成测试](tests/document.scoop)、[8 项修订测试](tests/review.scoop)、[7 项扩展集成测试](tests/editing.scoop)、[12 项后台排版、只读与滚动测试](tests/reading.scoop)、[8 项远页导航与阅读位置测试](tests/navigation.scoop)及 [14 项原生 DOCX 集成测试](tests/office.scoop)。在仓库根目录另跑 `scoop test src/scoop.document.editor` 验证[公式](../../src/scoop.document.editor/tests/formula.scoop)、标题输入、剪贴板和编辑通知。`--smoke` 需要桌面会话，首帧提交后触发控件切换并插入一行，确认重测并提交下一帧后退出。
- `--preview` 接受输出前缀，生成每页 PNG 和原生 JSON、RTF、DOCX、排版报告 `.layout.json` 各一份。每次使用新前缀。先在窗口另存为 JSON，再用 `--open` 配合 `--preview` 导出编辑后的文件。
- 启动脚本优先使用 SDK 内置头文件，否则从本地包缓存复制对应版本的 Skia 到临时 SDK。首次缺依赖时需要联网并使用同级 `scoop-ui` 的图形构建脚本。可用 `--ui`、`--sysroot` 和 `--package-cache` 指定位置。已有完整依赖时可加 `--offline`。

## 六页样本怎么验收

| 页 | 操作和预期 |
| --- | --- |
| 1 · 自动目录 | 点样例目录第一项跳到正文，点末项跳到附录。在正文放置光标，点击「插入 → 目录」将旧版目录换为当前位置的可编辑段落。选中条目改字色。修改正文标题后，点击「插入 → 更新目录」检查层级和页码。 |
| 2 · 控件与浮图 | 点「待审阅」或让它获得焦点再按 Enter。宽度从 80 变成 94，显示「已确认」。翻页再返回，确认同一实例保留状态。在图片前添加文字，检查图片随段首移动，文字在图旁换行。 |
| 2 · 样式与编号 | 检查「下一次走访」下的两级编号。选中连续段落，试用「样式」中的多级编号、升级、降级、重新编号和继续编号。可复制 `%1（%2）` 后执行自定编号。详见[样式和列表](../../src/scoop.document.layout/STYLES.md)。 |
| 3 · 双栏与页底脚注 | 修改左栏内容，检查向右栏及下页续排。复制一条说明，在正文放置光标，点击「审阅 → 脚注」。脚注按源位置排序并占用页底空间。用「尾注」将说明排到文末。 |
| 4 至 5 · 跨页表格 | 对照两页的四列表头以及第 15、16 行。向第一个单元格插入长文，检查拆行后源文字没有重复或丢失。跨页切点的光标按上、下游亲和性选页。 |
| 6 · 尾注 | 核对附录段首的注号和末页说明。复制 `第 {PAGE} 页，共 {NUMPAGES} 页` 后点「文件 → 页脚」，再改页数。也支持 `{PAGEREF:0}` 这样的正文块引用。 |

### 更多操作

- 用「插入 → 组件」增加审阅按钮。可对跨段选区设字色、粗斜体、字号、高亮、上下标、下划线或删除线。文档内剪贴保留样式和对象，系统剪贴板向外提供文本和替代文字。剪切并粘贴一段带图片或脚注的文本，检查锚点移动与撤销。
- 「插入 → 图片」读本地图片并按原比例放到当前段。点击「文件 → 移除图片」删除该段插图。「插入 → 锚定框」随正文移动，「文本框」固定在正文页。可先从剪贴板提供文字。
- 每行一段，用 Tab 分隔单元格，选中这些段落点「插入 → 表格」。对开头连续的行切换「表头」，使它们跨页重复。编辑界面按等宽列建表，短行最后一格占用余下各列。通用的跨行、跨列合并和列宽约束通过[表格 API](../../src/scoop.document.layout/TABLES.md)提供。
- 试用对齐、缩进、行距和段距，切换横竖排、纸张方向、页边距和分栏。改变栏数会另起一节。若布局约束无法满足，窗口会提示撤销或调整，并停止使用之前版本的光标和命中位置。
- 「查找」提供前后定位、单处和全部替换。「审阅」提供批注、回复、解决、书签和链接。替换文字和附加说明来自剪贴板。「修订」可逐条或批量决定。

### 嵌入自己的 View

[组件包示例](../../src/scoop.text.layout.ui/README.md)展示了如何给 `objectItem` 和旧版 `inlineView` 分配相同的出现键。单段控件直接用 `componentText`。多页宿主参考 [WordRoot、Desk 与 ReviewBadge](src/window.scoop)。宿主先测量子项，按片段坐标放置当前页可见项，最后用 UI 子树独立处理绘制、焦点和事件。每次粘贴创建新键。不同段落横排、竖排混用时只转换逻辑轴，子控件始终保持测量得到的物理宽高。离屏预览绘制静态外观。

## 文档和文件交换

[后台线程](src/background.scoop)独占正文排版引擎。[WordLayout](../../src/scoop.document.editor/src/pages.scoop)按需提供段落和表格。长文档通常通过 `DocumentPager` 分批返回可用页，短文档和含目录、脚注或尾注的文档通过 `DocumentSession` 在后台返回完整结果。两条路径都能取消过期任务。离屏导出使用独立的完整排版结果。

原生 `.wordlite.json` 保存字符和段落属性、样式名称、编号模板、对象键、图片数据、锚点、目录开关、脚注尾注、批注、书签与链接。原生文件还会保存公式源码、批注讨论和可恢复的未决修订。撤销栈、校对缓存和 View 私有状态不进文件。窗口直接读写原生 JSON，可导出当前页 PNG 或 RTF。RTF 只导出，使用替代文字和生成的编号。

使用 [scoop.office](../../src/scoop.office/README.md) 可在没有窗口的情况下转换同类文件。用 `python3.13 examples/word-lite/run.py --convert source.xls output.ods` 把工作簿另存为 ODS。输出必须是新文件。DOC、ODT 和 WPS 在文字窗口里使用同一套编辑模型，未支持的结构、宏及嵌入项可能降级或丢失，务必保留原件。

[scoop.office.docx](../../src/scoop.office.docx/README.md) 直接读写 DOCX 字节。可用 `--open 文件.docx` 或窗口的打开命令载入，另存时指定 `.docx`。命令行的 `--read-only` 和 `--preview` 也使用同一[导入适配器](../../src/scoop.document.editor/src/office.scoop)。它把段落和字符样式、编号、表格网格、图片、脚注、页边距与页眉页脚转换为应用模型。审阅组件和公式通过 `scoop.review` 和 `scoop.math` 标签恢复，由应用决定如何显示和编辑。

[导出适配器](../../src/scoop.document.editor/src/office-export.scoop) 用当前正文生成新文档。**请保留原件和原生文件。** 样式写为直接格式，目录使用可在 Word 中更新的原生域，页码通过书签定位。未决修订、批注讨论和未知扩展仍可能简化。单元格内以软换行划分多个源段落，分别保存段落格式与段落标记字体，编辑时仍共享部分排版属性。导入的内容控件未激活时按其文字的实际度量占位，激活后按组件尺寸重新排版。字偶距按当前字号解析成开关，调整字号后可能无法恢复源阈值。嵌套表格、不同纸张的多节、复杂域和图形轮廓环绕仍有限制。

## 验收范围

本机六页样本从原生文件重开后，所有 PNG、JSON 和 RTF 逐字节一致。DOCX 回读的正文相同。macOS `textutil` 可独立读取 RTF 与 DOCX。桌面验收包括点击真实嵌入控件、目录跳转、翻页后状态保留、关闭快捷键和编辑后两帧重测。

[10 份 DOCX 与 Word for Mac 的对照](regression/README.md)包含逐页自动校验、生成后复开及剩余差异。未覆盖各平台输入法候选窗口、屏幕阅读器和打印输出。仍未覆盖任意图形化合并单元格、完整数学标记语言和多人协作。排版库的边界见[实现与验证范围](../../docs/08-implementation.md)。
