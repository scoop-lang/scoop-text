# DOCX 排版回归

[原件及旧版记录](before.csv)固定了文件名、来源和 SHA-256。八份来自 Apache POI 测试集，保留 [LICENSE](fixtures/Apache-POI/LICENSE) 和 [NOTICE](fixtures/Apache-POI/NOTICE)。另两份是项目已有的中文验收文件。对照版本为 Word for Mac 16.118，共 10 份、88 页。

## 复测

从仓库根目录运行。需要 [Word Lite 构建环境](../README.md)、Python 3.11 以上和 Pillow。输出目录必须尚不存在。下面给出使用独立 Python 环境的示例。在同一环境中已安装 Pillow 时可省略准备步骤。

```sh
python3.13 -m venv /tmp/word-lite-test-env
source /tmp/word-lite-test-env/bin/activate
python -m pip install Pillow
```

第一条命令使用保存在库中的 [Word 参照数据](word-mac.json)，可以在不启动 Word 的情况下运行。第二条在 macOS 上重新导出参照 PDF 并复开新生成的 DOCX，另需安装 Word、pdfplumber（`python -m pip install pdfplumber`）与 Poppler 的 `pdftoppm`。

```sh
python examples/word-lite/run.py --docx-regression /tmp/word-lite-check
python examples/word-lite/run.py --docx-regression ~/tmp/word-lite-live --refresh-word --check-export
```

首次运行可能需要允许自动化控制 Word，并授权 Word 访问 `~/tmp`。脚本把只读 DOCX 副本和临时 PDF 直接放在 `~/tmp`，两者使用相同的唯一文件名前缀。避免为每份文档新建子目录，以便 Word 复用同一文件夹的授权。脚本只关闭该副本，移出 PDF 后清理临时文件。已留存一套参照 PDF 时，可复用其中的原件 PDF 和 `version.txt`，并用已构建的程序独立复测。以下命令中的 `--check-export` 仍会调用 Word，并在指定 PDF 目录更新 `export-*` 文件。只复测应用时，将该选项改成 `--check-reimport`，即可用 Word Lite 再导入新 DOCX。

```sh
python examples/word-lite/regression/compare.py /path/to/word-lite ~/tmp/word-lite-compare \
  --pdf-dir ~/tmp/word-lite-live/Word-PDF --check-export --check-native
```

[原生 DOCX 库](../../../src/scoop.office.docx/README.md)负责文件读写。Python 仅调度构建和测试、校验原件摘要、读取参照 PDF 和对比应用输出。导入或导出文档本身不要求安装 Python、Word 或 PDF 工具。普通工作区测试会运行两库与应用的 Scoop 测试。视觉对照需要单独运行，使用同一台 Mac 和匹配的字体最容易重现。文档请求的字体不可用时，系统后备字体可能导致折行和分页变化。应用可使用本机 Word 附带的部分字体，仓库不分发这些字体。

## 如何判断结果

[比较脚本](compare.py)以原件在 Word 中导出的 PDF 为共同参照。`run.py --docx-regression` 默认检查导入、原生存档重开和生成件再导入。加 `--check-export` 后还会使用 Word 复开生成件。任何检查失败均以非零状态退出。报告和各路径的图片保存在独立输出目录中。

- **Word Lite 导入**。核对纸张、页数、可见图片、段落和表格结构。按每页 16 × 24 格分别统计 Word 的 96 dpi 参照图和 Word Lite 的 192 dpi 预览图。墨迹差为灰度反色后各格绝对差之和除以两张图的总墨迹，限值为 0.25。另以约 2 磅高的水平条检查上下错位，限值为 0.30。两个比值越小越好。
- **几何检查**。取 Word PDF 中的细横线，每个单元格的上下边线分别寻找最接近的线段，两端坐标最大误差须在 1 磅内。浮动图的坐标和尺寸误差须小于 1 磅。逐页核对全部 800 个站点及其顺序。标题、编号、首尾页眉页脚、脚注、双栏和嵌入控件还有独立结构断言。
- **Word Lite 重开**。`reopened/` 使用原生 JSON，`reimported/` 使用重新生成的 DOCX。两条路径的 `.layout.json` 和所有 PNG 均须与首次导入逐字节相同。生成件再导入也必须通过原件的结构、墨迹和几何检查。
- **Word 复开**。核对纸张、页数、站点、图片、墨迹和横线。两套 PDF 按每页文字基线分组，同组容差 0.8 磅，按横坐标排列非空白字符并做 Unicode NFKC 规范化。检查逐行文字摘要、行组数量、基线及每组最左端的坐标，位置误差上限为 1 磅。相同高度的多栏文字会合为一组。另对带首页变体的页眉页脚逐词检查，位置误差上限为 3 磅。这些断言不保证所有空格和单字坐标完全相同。

`results.json` 记录各页的墨迹差、表格边线偏差、重开一致页码、Word 复开行组及坐标偏差。使用 `--refresh-word` 或 `--pdf-dir` 时，`reference.json` 记录原件的测量结果。复开后 `exported.json` 提供同样的测量项。更新 [离线基准](word-mac.json) 前应核对版本与原件，勿用生成件替代原件。

## 本机对照结果

本次在 Word for Mac 16.118 上重新导出了 10 份原件和 10 份新文件。每份文件的页数都与原件相同。88 页的 2,006 个文字行组逐行摘要相同，最大基线偏差为 0.00 磅，最大行首偏差为 0.48 磅。Word Lite 的生成件和原生存档重开各有 88 页与导入 PNG 相同。120 个单元格的上下边线端点相对 Word 最多相差 0.80 磅。

下表统计每份文件中墨迹差最大的一页。第一列数值取自此次改动前的原生导入版本，与 [更早的历史记录](before.csv) 分开统计。每个数值保留四位小数。

| 文件 | 页数 | 修改前导入 | 修改后导入 | Word 复开 | 主要检查项 |
| --- | ---: | ---: | ---: | ---: | --- |
| ScoopRiver800 | 74 | 0.1496 | 0.0565 | 0.0000 | 800 段的逐页位置、页眉、页脚 |
| IllustrativeCases | 4 | 0.2004 | 0.0855 | 0.0003 | 8 张表、混合字号、负缩进和制表位 |
| table-alignment | 1 | 0.0520 | 0.0421 | 0.0000 | 6 张表的宽度、行高和对齐 |
| WithGIF | 1 | 0.0549 | 0.0512 | 0.0000 | 浮图坐标、尺寸、层级及换行 |
| table_footnotes | 1 | 0.1756 | 0.1483 | 0.0000 | 表内上标、注释正文和分隔线 |
| DiffFirstPageHeadFoot | 2 | 0.0857 | 0.0688 | 0.0000 | 首页差异、位置制表符和段距 |
| ComplexNumberedLists | 1 | 0.0598 | 0.0636 | 0.0000 | 多级编号、重启、续排和悬挂缩进 |
| heading123 | 1 | 0.1138 | 0.0668 | 0.0000 | 三级标题层次、字号和上下间距 |
| sample | 1 | 0.0621 | 0.0533 | 0.0000 | 19 行正文、字偶距、行尾标点 |
| WordLite | 2 | 0.1558 | 0.0428 | 0.0019 | 双栏、嵌入控件、表格和页码域 |

按 88 页等权统计，导入平均墨迹差从 0.1010 降为 0.0541，水平条平均墨迹差从 0.3874 降为 0.0763。编号样本的粗网格差略升，水平条差从 0.2289 降为 0.1261。细线、字体栅格化和局部字距仍有差别，表格脚注页的墨迹差最大。四舍五入后显示为零的格子也不代表逐像素相同。数值限于这些输入与本机字体环境。

## 实现边界

[scoop.text.layout](../../../src/scoop.text.layout/README.md) 处理行内度量、行距分配和制表原点。[scoop.document.layout](../../../src/scoop.document.layout/README.md) 处理段落伸入页边距及注释标号宽度。[scoop.office.docx](../../../src/scoop.office.docx/README.md) 负责格式语义和包关系。Word 兼容规则、字体选择、间距合并和嵌入控件的呈现由 [Word Lite](../README.md) 适配。样本名称、预期页数与具体内容只出现在回归数据和断言中。
