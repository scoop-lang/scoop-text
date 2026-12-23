# scoop-text

**Scoop 段落排版与 Unicode 文本索引 · 0.1.0**

给定一段带样式的文字、明确的字体字节和可用空间，排出可以绘制、选择和继续排版的行。段落可以跨越宽度不同的栏，在图片两侧使用不相交的区间。引擎关闭后，片段仍保留字形位置、对象、文字映射和查询几何。

先看[双页 PDF 示例](examples/pdf/README.md)或[本版实现与测试范围](docs/08-implementation.md)。设计文档 01 至 07 保留了后续目标。正式调用请按下表中的包说明和源码签名。

| Cone | 用途 |
| --- | --- |
| [scoop.text](src/scoop.text/README.md) | 共享 UTF-8、UTF-16、标量、字素与词段索引。无需图形后端。 |
| [scoop.text.layout](src/scoop.text.layout/README.md) | 段落准备、整行试排、跨区域续排、断行回退、行内对象、查询和绘制协议。 |
| [scoop.text.layout.skia](src/scoop.text.layout.skia/README.md) | 显式字体集合、HarfBuzz 塑形、SkUnicode 分析、Skia 绘制与字形源映射。 |
| [scoop.text.layout.compat](src/scoop.text.layout.compat/README.md) | 旧文字样式与位置转换、独立字体集合和显式解析的富文本适配。 |

## 快速接入

在应用的 `Cone.toml` 声明直接使用的包。下面的例子使用现有 `Canvas` 和调用方提供的字体字节 `bytes`。

```toml
[dependencies]
"scoop:scoop.core" = "0.1.0"
"scoop:scoop.std" = "0.1.0"
"scoop:scoop.graphics" = "0.1.8"
"scoop:scoop.text.layout" = "0.1.0"
"scoop:scoop.text.layout.skia" = "0.1.0"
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

CI 和发布使用 [Scoop 0.1.8](.github/scoop-version)。在 Ubuntu 26.04 x86_64 上，Scoop 0.1.9 链接带 GTK 和 Skia 的应用时可能报 HarfBuzz 隐藏符号错误。可用 `scoopup toolchain install 0.1.8 --skip-docs` 安装已验证版本，再用 `scoopup run 0.1.8 scoop build . --release` 构建应用。

只运行纯值和核心测试可直接执行以下命令。

```sh
scoop test src/scoop.text --release
scoop test src/scoop.text.layout --release
```

源码开发原生适配器需要匹配已发布 Skia 的头文件。可并列检出 `scoop-ui` 后按 [CI 脚本](.github/scripts/workspace.py)准备临时 sysroot 并运行全部测试。工作目录为本仓库根目录。以下命令适用于 Apple ARM64，GNU/Linux x64 用 `x86_64-unknown-linux-gnu`，Windows x64 用 `x86_64-pc-windows-msvc-ucrt`。

```sh
python3 .github/scripts/workspace.py test --target aarch64-apple-darwin --ui ../scoop-ui
```

**首版范围。** 支持贪心分行、基础双向和竖排、同源字形绘制和保守更新。正文变化仍按整段重新准备。复杂竖排、完整中文标点规则、词典断词、注音、最优分行和任意文本增量重塑等仍待实施。旧版 `StyledText` 的已解析样式未公开，需由宿主显式提供。详见[能力对照](docs/08-implementation.md)。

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
