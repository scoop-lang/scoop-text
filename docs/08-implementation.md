# 08 · 实现入口与验证范围

[总览](../README.md) · [实施顺序](07-roadmap.md) · [验收用例](06-validation.md) · [双页 PDF 示例](../examples/pdf/README.md)

01 至 07 描述设计、调用场景和验收目标。下面按数据流对应实际的公开入口。每项都可从源文件追到负责维护不变量的实现，审查记录另列运行验证。

## 从原文到页面

| 验收 | 实现和调用条件 | 静态审查 |
| --- | --- | --- |
| T01 | [TextIndex](../src/scoop.text/src/index.scoop) 保留原文。字节、标量、UTF-16 互转与字素吸附分开。默认采用 Unicode 词界，保留原有词典定制可指定 `WordMode.Dictionary`。 | [原文位置](review-index.md)、[Unicode 规则](review-runtime.md) |
| T02、T03 | [输入](../src/scoop.text.layout/src/input.scoop)用 `SourceStamp` 区分版本，登记过的 U+FFFC 形成独立对象边界，未登记的占位符按普通文本处理。[续排游标](../src/scoop.text.layout/src/flow.scoop)用 `pendingEmpty` 表示尚未提交的空末行。 | [输入和行提交](review-composition.md) |
| T04、T05 | [双向段落](../src/scoop.text/src/bidi)先解析完整段，再在[行内](../src/scoop.text.layout/src/bidi.scoop)复位并重排。[连字](../src/scoop.text.layout/src/ligature.scoop)的光标、命中和分色共用分隔点。字体 GDEF 不可用时退回字素等分。 | [方向](review-direction.md)、[塑形](review-typography.md) |
| T06、T07 | [条带求交](../src/scoop.text.layout/src/compose.scoop)在升高时以相同游标重试。空洞、跳过、超高和无进展分别处理。未接受整行前不消费输入。 | [区域](review-composition.md) |
| T08、T09 | [分词](../src/scoop.text.layout/src/dictionary.scoop)、[断词](../src/scoop.text.layout/src/hyphenation.scoop)和[断点重塑](../src/scoop.text.layout/src/reshape.scoop)分开。词典由调用方按语言提供。[截断](../src/scoop.text.layout/src/truncate.scoop)后隐藏部分无几何，自动标记不进入复制。 | [断点和生成内容](review-composition.md) |
| T10、T11 | [制表位](../src/scoop.text.layout/src/measure.scoop)按逻辑起边对齐字段。[地区规则](../src/scoop.text.layout/src/east-asian.scoop)控制禁则、压缩、悬挂、汉西间距和网格。[均分](../src/scoop.text.layout/src/justify.scoop)保留保护位置与连字。 | [行内规则](review-composition.md) |
| T12、T13 | [注音与纵中横](../src/scoop.text.layout/src/group_shape.scoop)分别处理显示与基文。用 [fontPack](../src/scoop.text.layout.skia/src/model.scoop) 固定输入字节，或用 [platformFontPack](../src/scoop.text.layout.skia/src/platform_fonts.scoop) 采集需要的字面，再明确选择平台模式。 | [竖排和字面](review-typography.md)、[系统字体](review-platform-fonts.md) |
| T14 | [行高求解](../src/scoop.text.layout/src/line-height.scoop)分别计算基线、行推进量、对象约束与溢出。字体不提供所需的 BASE 数据时可查基线回退诊断。 | [度量](review-composition.md) |
| T15、T19 | [更新](../src/scoop.text.layout/src/edit.scoop)验证新旧编辑区间，[重塑](../src/scoop.text.layout/src/shape-reuse.scoop)和[行复用](../src/scoop.text.layout/src/line-cache.scoop)分别检查安全边界。[缓存](../src/scoop.text.layout/src/cache.scoop)报告工作量和回退原因。[EditorPresenter](../src/scoop.text.layout/src/host/presentation.scoop)只发布当前请求的完整结果。 | [缓存、线程和编辑](review-runtime.md) |
| T16 | [兼容层](../src/scoop.text.layout.compat/README.md)提供 `pairedContent`、`PairedFonts`、样式、选择框和行投影。来源不明的字体集合和缺少已解析样式的旧富文本返回 `Unsupported`。 | [转换合同](review-composition.md) |
| T17 | [宿主接口](../src/scoop.text.layout/src/host)提供文本框、列宽和区域等基础能力。[文档布局](../src/scoop.document.layout/README.md)处理样式和编号、分节分栏、跨页表格、浮动对象、脚注尾注、目录、页码与增量分页。编辑模型和真实控件接入见 [Word Lite](../examples/word-lite/README.md)。 | [文档验收](../src/scoop.document.layout/tests)、[办公宿主](review-composition.md)、[编辑和辅助访问](review-runtime.md) |
| T18 | [片段](../src/scoop.text.layout/src/snapshot.scoop)保留原文字节与规范字形序列，[绘制](../src/scoop.text.layout.skia/src/renderer.scoop)支持分色、装饰、对象及轮廓。高级 PDF 分页与标记输出在独立的 [scoop.pdf.layout](https://github.com/scoop-lang/scoop-pdf/tree/main/src/scoop.pdf.layout) 中。 | [效果与源映射](review-typography.md) |
| T20 | [Optimal](../src/scoop.text.layout/src/optimize.scoop)使用实际候选边及连续断词代价求完整路径。必须从段首按固定宽度排完整段。变宽、块限制、行数限制和中途续排按配置拒绝或给出贪心降级诊断。 | [路径与代价](review-composition.md) |

## 核验范围

- [阅读位置与跨缓存滚动](../examples/word-lite/CONTINUITY.md)覆盖不规则行高、重复表头、跨页长行、浮图及正文和表格内的组件。编辑和只读窗口都按原文位置核对预览切换与快速往返。
- [远页导航](../examples/word-lite/NAVIGATION.md)在编辑和只读窗口验证了首批仅有一页时的跨区跳转、滚轮突发输入、反向滚动和最终位置校验。
- [单表分页](../examples/word-lite/TABLES.md)在编辑和只读窗口验证 2,050 行连续表格，暂停后续行的加载时，窗口可以先提交第一页。
- [长文档首开](../examples/word-lite/OPENING.md)用同一份包含跨页表格、浮图和嵌入控件的 144 页原生文件测试编辑和只读窗口。验收同时覆盖排版线程暂停时的界面提交、增量结果与完整分页的逐页比对、编辑中止旧任务和文件操作。
- [性能验收](../examples/word-lite/PERFORMANCE.md)使用同一份 800 段中英混排文档，分别测量编辑、拆合段落、跨页绘制、只读缓存和真实窗口提交。增量索引验证覆盖 3,600 种上下文和编辑组合。

- 本轮在 macOS ARM64、Scoop 0.1.10 Release 上检查十个包，执行 164 项库测试和 [Word Lite](../examples/word-lite/README.md) 的 78 项应用测试，共 242 项。桌面交互和 [10 份 DOCX 共 88 页的 Word 对照](../examples/word-lite/regression/README.md) 单独验收。
- [编辑扩展验收](../examples/word-lite/EDITING.md)覆盖公式像素、源码草稿与撤销、逐条修订决定、校对建议过期、批注讨论、组合输入和嵌入对象。连续编辑回归使用四组固定种子，共 320 步，每步均保存、重开并验证拒绝全部修订可以还原原文。
- [回归用例](../src/scoop.text.layout/tests/host.scoop)覆盖带缩进时的绕排与省略号空前缀的命中。注册对象和后续组合标记的相邻情况见[兼容用例](../src/scoop.text.layout.compat/tests/migrate.scoop)。[系统字面回归](../src/scoop.text.layout.skia/tests/platform_fonts.scoop)在本机使用 Helvetica 排连续数字，宽 30，仅请求首行。长度 64、128、256 时，准备后额外塑形的字素数从 2,013、8,125、32,637 降为 18、18、18。这是工作量计数。对全段塑形、耗时和其他字体不作相同保证。
- [断点筛选](../src/scoop.text.layout/src/candidates.scoop)使用可证明的宽度下限，覆盖更远的候选反而变窄的情况。无稳定推进量保证时继续测量，最坏开销依赖字体与文本。上面的塑形计数不含准备阶段及原生桥接层的额外验证。详见[后端承诺](../src/scoop.text.layout/README.md)和 [Skia 检查](../src/scoop.text.layout.skia/README.md)。
- [文档回归](../src/scoop.document.layout/tests/document.scoop)比较 420 段的增量和全量分页，等高替换第 188 段后只重排 1 段。保留的 419 段包含旧片段实例。另核验插入、删除、栏宽变化、锚点碰撞、超高同页约束、注释续排和取消恢复。[表格回归](../src/scoop.document.layout/tests/tables.scoop)包括 1,002 行跨 251 个区域以及合并单元格在不同栏高下的源范围守恒。
- 历史记录在 Apple ARM64 上用 Scoop 0.1.9、固定字面、当前工作区源码和静态图形库完成 Release 模式核验。索引 12 项、排版 43 项、Skia 14 项、兼容 8 项。系统字体行为取决于宿主字体管理器。其他系统的实际运行状态见 [Actions](https://github.com/scoop-lang/scoop-text/actions)。
- Unicode 18 语料逐项比较了字素 853 例、词界 1,944 例、句界 512 例、断行 19,346 例和[双向次序](../examples/bidi/README.md) 861,948 例。[正规化样本](../examples/normalization)用于核对原文及上游 NFC 行为，索引不会自行转换原文。
- [五行绕图样例](06-validation.md#fixture)第一区域消费到字节 33，公式矩形为 `(40,10,10,20)`。回退末行后，下一栏首行覆盖字节 24 到 36。另以固定度量后端比较了 320 次编辑与无缓存重排。
- 上述结果不包含任意版本办公软件的等价性、平台输入法与辅助技术的实际交互、所有字体与 PDF 提取器的回读质量或长期内存峰值。缓存统计是估计值，不能代表系统分配量。
