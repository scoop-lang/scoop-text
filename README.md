# scoop-text

**Scoop 办公文件读写、文档分页、段落排版与 Unicode 文本索引**

给定一段带样式的文字、固定字体或系统字面快照和可用空间，排出可以绘制、选择和继续排版的行。段落可以跨越宽度不同的栏，在图片两侧使用不相交的区间。引擎关闭后，片段仍保留字形位置、对象、文字映射和查询几何。

从[可编辑的 Word Lite](examples/word-lite/README.md)试用多栏分页、浮图、跨页表格、目录、脚注与嵌入控件，或查看[双页 PDF 示例](examples/pdf/README.md)和[本版实现与测试范围](docs/08-implementation.md)。设计文档 01 至 07 说明分层、约束和验收目标。正式调用请按下表中的包说明和源码签名，文件处理参见 [Office 异常契约](docs/office-errors.md)。

| Cone | 用途 |
| --- | --- |
| [scoop.text](src/scoop.text/README.md) | 原文索引、字素、词句边界、双向分析、脚本与断行。无需图形后端。 |
| [scoop.text.layout](src/scoop.text.layout/README.md) | 增量排版、断词与最优分行、绕排分页、竖排、注音、编辑和办公宿主。 |
| [scoop.office](src/scoop.office/README.md) | 识别、打开、生成和同类格式转换。文字、工作簿与演示文稿各有独立模型。 |
| [scoop.office.format](src/scoop.office.format/README.md) | 从文件内容识别 Office、OpenDocument、WPS 和 Scoop Office 格式，独立于编辑器和文档模型。 |
| [scoop.office.editing](src/scoop.office.editing/README.md) | 三类 Office 模型的[多来源协作、AI 回执、建议审批及协作视图](docs/09-collaboration.md)。 |
| [scoop.office.objects](src/scoop.office.objects/README.md) | 嵌入项的原始数据、预览与宿主自定义呈现。 |
| [scoop.office.cfb](src/scoop.office.cfb/README.md) | 二进制复合文件容器，供 DOC、XLS、PPT 和 [WPS 兼容文件](src/scoop.office.wps/README.md)使用。 |
| [scoop.office.odf](src/scoop.office.odf/README.md) | ODT、ODS、ODP 共享的 OpenDocument 包。 |
| [scoop.office.xlsx](src/scoop.office.xlsx/README.md) | 工作簿、工作表、单元格、样式与公式模型。 |
| [scoop.office.smartart](src/scoop.office.smartart/README.md) | 图示数据、层级编辑、布局与绘图缓存。 |
| [scoop.office.pptx](src/scoop.office.pptx/README.md) | 演示页、形状、文字、图片与备注模型。 |
| [scoop.office.opc](src/scoop.office.opc/README.md) | 基于 Scoop ZIP 和 XML 读写 OPC 包、部件、内容类型和关系。 |
| [scoop.office.docx](src/scoop.office.docx/README.md) | 独立解析和生成 DOCX，提供不依赖排版引擎或应用的文档模型。 |
| [scoop.document.layout](src/scoop.document.layout/README.md) | 文档流、样式和编号、分节多栏、表格分片、浮动锚点、脚注尾注、目录和增量分页。 |
| [scoop.document.view](src/scoop.document.view/README.md) | 可见页绘制、矢量页面缓存和只读 UI 组件。 |
| [scoop.document.editing](src/scoop.document.editing/README.md) | 保存点、撤销组、来源与权限、操作变换、回执、命令和检查器。 |
| [scoop.document.editor](src/scoop.document.editor/README.md) | 桌面与 Web 共用的富文档模型、编辑会话、修订、校对、绘制和文件交换。 |
| [scoop.text.layout.skia](src/scoop.text.layout.skia/README.md) | 字体包与系统快照、HarfBuzz 塑形、Skia 绘制、字形和源映射。 |
| [scoop.text.layout.compat](src/scoop.text.layout.compat/README.md) | 同源字体、新旧富文本同步构建、旧样式、位置和几何转换。 |
| [scoop.text.layout.ui](src/scoop.text.layout.ui/README.md) | 将 `scoop.ui` 的 `inlineView` 作为真实子控件测量、排版、绘制和交互。 |

## 试用 Office Lite

[在线打开](https://registry.scoop-lang.org/artifacts/office-lite/index.html)或使用[桌面启动器](examples/office-lite/README.md)。文字、表格和演示各自保留一份文档，可选择下载格式。文件在本机处理，兼容范围见[格式说明](src/scoop.office/README.md)及[网页构建与验收](examples/web-word-lite/README.md)。

```sh
python3.13 examples/office-lite/run.py --open demo.xlsx
python3.13 examples/office-lite/run.py --open proposal.odp --read-only
python3.13 examples/word-lite/run.py --convert report.doc report.odt
```

## 原生 Word Lite

运行 `python3.13 examples/word-lite/run.py --open demo.docx` 直接打开文档。用[自动化排版回归](examples/word-lite/regression/README.md)复测 10 份原件，并在安装了 Word 的 Mac 上核对重新生成的 DOCX。

[远页跳转和高速滚动](examples/word-lite/NAVIGATION.md)适用于编辑和只读窗口。点击左下角页码或按 Cmd/Ctrl + J，输入页码并按回车。顺排尚未到达时，窗口先显示目标附近的快速预览。正式页码可能变化，窗口会按原文行校正阅读位置。[不规则行高与跨缓存滚动验收](examples/word-lite/CONTINUITY.md)

运行 `python3.13 examples/word-lite/run.py --large-table` 打开一张 2,050 行的表格。首页就绪即可查看和编辑，剩余行在后台续排。加 `--read-only` 切换为只读。[单表验收与复测](examples/word-lite/TABLES.md)

运行 `python3.13 examples/word-lite/run.py --mixed` 体验带跨页表格、浮图和嵌入控件的长文档，加 `--read-only` 查看只读模式。两种窗口都在后台分页。可见页就绪后即可操作，已提交的编辑或选区会保留到完整文档加载完毕。[首次打开与慢排版验收](examples/word-lite/OPENING.md)

运行 `python3.13 examples/word-lite/run.py --read-only --long` 浏览 800 段文档。省略 `--read-only` 可编辑同一份样本。[只读接入](src/scoop.document.view/README.md)和[性能验收](examples/word-lite/PERFORMANCE.md)包含窗口测试和离屏测试入口。

用 `python3.13 examples/word-lite/run.py --editing` 打开[编辑校订样本](examples/word-lite/EDITING.md)，试用公式编辑、逐条修订、本地校对、批注讨论和查找替换。这些功能由 [scoop.document.editor](src/scoop.document.editor/README.md) 提供。

在仓库根目录用 `python3.13 examples/word-lite/run.py --advanced` 打开带目录的可编辑样本。启动时跟随正文光标，点「上一页」回到目录，点条目可跳到目标页。桌面环境、导出和验收步骤见 [Word Lite](examples/word-lite/README.md)。

应用开发可在同一编辑会话中保留 [DocumentSession](src/scoop.document.layout/README.md)，用同一份分页结果绘制正文、放置子控件、处理命中和输出页码。已有段落或旧版图形控件仍可独立使用。

## 快速接入

在应用的 `Cone.toml` 声明直接使用的包。下面的例子使用现有 `Canvas` 和调用方提供的字体字节 `bytes`。

```toml
[dependencies]
"scoop:scoop.core" = "0.1.0"
"scoop:scoop.std" = "0.2.0"
"scoop:scoop.graphics" = "0.2.0"
"scoop:scoop.text.layout" = "0.2.0"
"scoop:scoop.text.layout.skia" = "0.2.0"
```

```scoop
import scoop.graphics.*
import scoop.text.layout.*
import scoop.text.layout.skia.*

val pack = fontPack([FontEntry("Body", bytes)])
val base = runStyle(FontRequest(["Body"], 16.0))
val input = plainParagraph(SourceStamp(1L, 1L), "First office\nSecond line", base)
val page = skiaEngine(pack).use { engine ->
    val paragraph = engine.prepare(input)
    paragraph.flow(paragraph.start, rectRegion(260.0, Some(120.0)))
}
skiaRenderer(pack).use { renderer ->
    renderer.draw(canvas, page.fragment, Point(10.0, 10.0))
}
```

真实分页需按 `page.stop` 区分完成、区域不足、主动截断和无法放置。需要续排时保持原引擎和准备结果有效，使用 `page.next` 在下一区域继续。局部文字位置必须绑定相应源版本。

## 构建与运行

普通消费者从 [Scoop Registry](https://registry.scoop-lang.org/) 拉取目标包，Skia 沿用 `scoop.graphics` 的发布制品，无需重新构建。GNU/Linux 上使用 UI 图形栈的开发包，包含 `libgtk-4-dev`、`libfontconfig-dev`、`libfreetype-dev`、`libharfbuzz-dev`。

Android ARM64（API 30+）可用 `scoop.text.layout.skia` 处理自带字体和系统字体。安装 `aarch64-linux-android` 目标并设置 `ANDROID_NDK_HOME` 后，文末的工作区验证命令传入该目标可交叉编译并链接排版适配器的测试程序。

CI 与发布使用 [Scoop 0.1.14](.github/scoop-version)。在 GNU/Linux 上同时使用静态 Skia 与 GTK 时，建议使用该版本或更高版本，以便链接器分别解析两者的 HarfBuzz 符号。

只运行纯值和核心测试可直接执行以下命令。

```sh
scoop test src/scoop.text --release
scoop test src/scoop.text.layout --release
```

Linux x86-64 作业覆盖全部工作区成员和 Word Lite。Windows 只单独测试依赖原生图形栈的排版适配器、文档视图、编辑器和 Word Lite。Android 作业从 Linux 交叉编译并链接 Skia 适配器测试。Office 文件格式等纯 Scoop 库的独立测试只在 Linux 运行。

源码开发原生适配器需要匹配已发布 Skia 的头文件。可并列检出 `scoop-ui` 后按 [CI 脚本](.github/scripts/workspace.py)准备临时 sysroot 并运行全部测试。工作目录为本仓库根目录。以下命令适用于 Apple ARM64，GNU/Linux x64 用 `x86_64-unknown-linux-gnu`，Windows x64 用 `x86_64-pc-windows-msvc-ucrt`。

```sh
python3 .github/scripts/workspace.py test --target aarch64-apple-darwin --ui ../scoop-ui
```

**选择排版策略**。固定行宽且可以一次看到全段时能使用 `LineAlgorithm.Optimal`。跨栏、绕图和逐行交互使用贪心策略。段落、字体与词典均可显式指定。编辑器通过可见帧提供输入法和辅助访问所需的几何，文档宿主负责页、栏和浮动对象的安排。旧版 `StyledText` 已封装的样式如不可读，使用宿主保留的已解析区间或 `pairedContent`。详见[能力对照](docs/08-implementation.md)。

## 长期设计边界

一段正文排到第一页底部，左边有图，第二行有一个比文字高的公式，下一页换成双栏。用户在公式前输入一个字。

1. 文档层给出段落内容、公式尺寸和第一页的可用区域。排版层根据实际行高查询图旁还能放多少字。
2. 本页放不下下一行时，排版层交回已排好的行和续排位置。文档层可以回退一行以避免孤行，再用第二页的栏宽继续。
3. 屏幕、输入法和导出端读取相同的行、字形与源文本映射。编辑后，旧帧仍然可读，新结果通过版本检查后一次替换。
4. 第二页之后能否复用，取决于文档层的分页状态。仅凭本段结束位置相同无法推断后续页面一致。

这条路径贯穿[接口示例](docs/03-api.md#scenarios)、[断行算法](docs/04-composition.md#band)、[验收样例](docs/06-validation.md#fixture)和[实施计划](docs/07-roadmap.md)。

## 设计决策

| 问题 | 选择 |
| --- | --- |
| 与 `scoop.graphics.text` 的关系 | 两条路径并存。已有控件继续走 SkParagraph。新库独立控制断行，通过可选适配层接入旧库。 |
| 依赖方向 | 核心独立于图形、窗口和文档格式。首个后端使用现有 Skia 原生制品、HarfBuzz 与 Unicode 服务。 |
| 排版单位 | 每次准备一个逻辑段落，按整行消费。支持同一行有多段可用空间、不同页有不同宽度。 |
| 标识与坐标 | 段内使用 UTF-8 字节半开区间。排版使用逻辑行内轴和块轴，查询与绘制使用片段局部物理坐标。 |
| 结果 | 不可变片段保存字形、位置映射、行内对象、绘制顺序和诊断。视图缩放、选择高亮不改变断行。 |
| 兼容目标 | 先实现可重复验证的通用办公排版。Word 的差异规则逐项登记，按指定配置和样本验收。 |

## 长期设计文档

| 文档 | 阅读目的 |
| --- | --- |
| [01 · 系统边界与旧库接入](docs/01-architecture.md) | 当前源码依据、依赖方向、原生接口、迁移与回退 |
| [02 · 数据模型](docs/02-model.md) | 输入、单位、索引、样式、字形、行片段、续排状态 |
| [03 · 公共 API](docs/03-api.md) | 构造与调用、逐行和整段接口、几何查询、渲染、异常 |
| [04 · 排版算法](docs/04-composition.md) | 多语言塑形、断行、两端对齐、绕排、中文、竖排、截断 |
| [05 · 运行时与增量布局](docs/05-runtime.md) | 资源、并发、缓存、取消、编辑重排、平台交付 |
| [06 · 验证与验收](docs/06-validation.md) | 可手算案例、标准数据、属性测试、兼容与性能基准 |
| [07 · 分阶段实施](docs/07-roadmap.md) | 前置条件、里程碑、交付物、退出条件与风险处理 |

## 后续阶段的验收目标

- **文字内核完成**要求在相同有效约束下，默认断行策略的整段布局、逐行布局、跨区域续排和增量布局得到等价结果。多语言文字、中文禁则、竖排、复杂行内对象、编辑几何和字体可复现性都有独立验收。
- **办公应用接入完成**要求正文、文本框和单元格三个调用方共享文字内核，并用同一份布局结果完成绘制、定位和文本导出。真正的页、表格、浮动锚点和文件格式由各自的上层负责。
- **现有 UI 保持可用**要求旧应用无需迁移。切换某个控件的排版路径必须经过并行对照和显式选择。
