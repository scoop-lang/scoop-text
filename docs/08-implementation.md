# 08 · 0.1.0 实现与验证范围

[总览](../README.md) · [完整目标](07-roadmap.md) · [双页 PDF 示例](../examples/pdf/README.md)

本页说明本版已实现的接口。01 至 07 保留长期设计与验收目标，具体签名以链接的源码为准。

## 入口与边界

| 能力 | 已实现的入口 | 使用条件 |
| --- | --- | --- |
| 文本位置 | [TextIndex](../src/scoop.text/src/index.scoop) | 同一份源串的 UTF-8 字节、Unicode 标量与 UTF-16 单元互转。查询按字素和词段吸附。原文不规范化。 |
| 段落输入 | [plainParagraph、paragraphInput、resolvedParagraph](../src/scoop.text.layout/src/input.scoop) | 样式可嵌套，最后固化为带版本的扁平记录。行内对象按键和显式 U+FFFC 登记，必须占一个独立字素。 |
| 准备与更新 | [LayoutEngine](../src/scoop.text.layout/src/prepare.scoop)、[ChangeSet](../src/scoop.text.layout/src/edit.scoop) | 源文、运行区间、字体、方向和对象均相同时可跨颜色和段落格式复用字形。其他情况重新准备。所有更新生成新游标域。 |
| 行与分页 | [PreparedParagraph](../src/scoop.text.layout/src/flow.scoop)、[条带求交](../src/scoop.text.layout/src/compose.scoop) | 支持固定宽度、自然宽度、单行、整段、回退、多个可用区间和任意后续栏宽。容量不足不消费文字。 |
| 结果查询 | [片段与绘制访问](../src/scoop.text.layout/src/snapshot.scoop)、[几何](../src/scoop.text.layout/src/geometry.scoop) | `sourceMap` 是 `Array<SourceMapEntry>`。`sourceOf` 在片段上按规范化字形序列查询。复制替换对象，保留原始硬换行。生成省略号只带零长度锚点。 |
| 后端 | [LayoutBackend](../src/scoop.text.layout/src/backend.scoop)、[原生实现](../src/scoop.text.layout.skia/native/shaping.cpp) | 一次分析整个输入，按可兼容的样式、方向、字体和文字系统塑形。后端按完整字素选择显式字体，字形使用 HarfBuzz 输出的实际位置。 |
| 绘制 | [skiaEngine、fontPack](../src/scoop.text.layout.skia/src/model.scoop)、[skiaRenderer](../src/scoop.text.layout.skia/src/renderer.scoop) | 片段可在引擎关闭后读取。绘制器需同一个字体包，原生资源在创建线程使用及关闭。绘制端提供字形、分色裁剪、背景、装饰和对象回调。 |
| 旧库 | [位置、样式和内容转换](../src/scoop.text.layout.compat/src/model.scoop)、[同源字体集合](../src/scoop.text.layout.compat/src/fonts.scoop) | 直接转换纯文本。旧 StyledText 仅能从宿主提供的已解析样式安全迁移。没有这些信息时报告 Unsupported。 |

## 测试结果

使用 Scoop 0.1.8 在 Apple ARM64 桌面运行 release 构建。字体样本与 `scoop.graphics.text` 的固定夹具一致。原生源码编译读取 `scoop.graphics 0.1.8` 对应 Skia 头文件，链接已发布的目标归档。平台构建及测试以本次提交的 [Actions](https://github.com/scoop-lang/scoop-text/actions) 记录为准。

| 实际运行的测试 | 结果 | 对应设计目标 |
| --- | --- | --- |
| [原文索引](../src/scoop.text/tests/index.scoop) | 4 组通过 | T01 的组合重音、ZWJ、UTF-16、CRLF、空串和非法边界 |
| [固定度量后端](../src/scoop.text.layout/tests/layout.scoop) | 8 组通过 | T02、T03、T06、T07、T09 和连续绕图样本，以及 T10、T14、T15、T19 的部分用例 |
| [真实字体和离屏图像](../src/scoop.text.layout.skia/tests/native.scoop) | 4 组通过 | T04、T12、T13、T15、T18 的连字、分色、同名回退、竖向字形、集合、变轴与存活性用例 |
| [同进程双栈](../src/scoop.text.layout.compat/tests/migrate.scoop) | 4 组通过 | T16、T18 的已解析样式、物件、同源字体及同一画布共绘 |
| [独立 PDF 消费](../examples/pdf/README.md) | 两页文字分别回读，另经 Poppler 渲染查看 | 新片段和旧整行在同一输出中的联调。覆盖连字、重音、中文、线条和页面大小。 |

[五行样例](06-validation.md#fixture)的第一区域实际消费到字节 33，公式矩形为 `(40,10,10,20)`。撤回末行后，下一栏从 24 排到 36。冻结对象备用文字和选择几何后，关闭引擎仍能复制。

## 保留的限制

- 目前是贪心断行。完整词典断词、软连字符发射与断点重塑、段落最优分行和跨脚本高级均分未实现。分段采用 `scoop.charset`，其他 Unicode 服务来自平台 SkUnicode。未通过完整脚本与 Unicode 一致性矩阵。
- 仅使用显式字体。自动基方向基于首个可辨别方向的文字或控制标志。竖排仅处理基本直立与横转，复杂双向竖排、注音、纵中横、完整中文禁则与标点挤压仍在规划。连字内部光标按字素数近似分配。没有 Word 等价性承诺。
- `update` 做保守重用。编辑文本时仍属于重新准备路径。当前使用有限 Double 度量。字形数据通过逐簇和逐字形的原生调用传输，尚无分块缓存、跨任务持久化、内存基准和长期压力报告。
- `FlowOptions.onLimit` 支持继续、裁剪与省略。省略号在当前末段放不下时执行裁剪。宿主负责跨页、孤行、浮动锚点、文本框和表格求解。未包含完整输入法、无障碍宿主、PDF 结构树或现有 PDF 编辑。
- 目标清单表示打包范围，桌面、移动和浏览器各自的运行验证分开记录。不要根据一个目标的通过结果推断其他平台均已验证。
