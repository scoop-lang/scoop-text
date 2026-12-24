# Word Lite 网页版

[在线打开](https://registry.scoop-lang.org/artifacts/word-lite/index.html) · [桌面版](../word-lite/README.md)

用支持 WebAssembly GC 和模块 Worker 的新版浏览器打开。可拖入 DOCX，或从文件菜单新建、打开示例、下载 DOCX、Word Lite 源文件和当前页 PNG。文档只在本机内存中处理，离开前请下载。源文件便于保留应用特有的对象和编辑信息。

支持鼠标选区、方向键、中文输入法、纯文本剪贴板、撤销重做、查找替换与只读浏览。开始、插入、布局和审阅工具栏提供文字与段落格式、列表、图片、表格、公式、组件、分栏、页边距、脚注、批注、修订和基础校对。选中以制表符分列的段落后按「表格」可切换为表格。「公式」接受 `sqrt(x^2+1)/2` 等表达式。

## 实现边界

- `build.py` 在独立项目中按清单复用桌面版的 Story、Editor、Actions、WordLayout、Studio、应用扩展和 DOCX 映射。依赖从 registry 解析，构建时拒绝未发布的路径依赖。浏览器入口不需要桌面的文件系统、词典文件或窗口事件循环。
- [浏览器会话](web/session.mjs)分配三个独立的 Wasm Worker。编辑线程持有文档和历史，另外两个线程按顺序重放已接受的命令，并核对版本与选区。输入、撤销、保存都无需等待整篇分页。连续输入合并后台排版请求，迟到的旧版本结果会被丢弃。每个线程各自保留引擎和文档副本，会增加内存占用。
- [可见页与后台分页](src/pagination.scoop)复用桌面版的 `WordLayout`、`VisiblePages` 和阅读锚点。视口线程先取首屏，远跳时根据单表行索引、分节或正文密度定位。后台线程分批报告已经排好的页数。页码框允许跳到尚未排好的位置。总页数显示为「…」时，滚动范围和预览页码均为估算值，正式结果就绪时按阅读位置交接。全局目录、脚注和尾注仍需后台完成全篇排版才能显示。
- [界面](web/editor.mjs)优先绘制当前页、视口内其他页和相邻页，再处理左侧可见的缩略图。缩略图容器按纸张比例留白，只有图片成功解码才显示。只读和编辑模式共用这套调度。
- 网页使用随包 Noto Sans CJK SC，缺字、布局和分页可能与本机字体环境不同。组件按静态外观排版。只读开关用于浏览，无法限制下载。DOCX 会根据模型重新生成，未支持的 OOXML 结构可能丢失，请保留原件。

## 构建与验证

使用仓库指定的 Scoop 版本，准备 `wasm32-unknown-wasmgc` 目标、Emscripten、Python 3.13 和 Node.js 26。在此目录执行以下命令，输出目录须为空。

```sh
scoopup target add wasm32-unknown-wasmgc
python3.13 build.py /tmp/word-lite-site
python3.13 publish.py /tmp/word-lite-site
node check.mjs /tmp/word-lite-site
python3.13 -m http.server --bind 127.0.0.1 --directory /tmp/word-lite-site
```

访问 `http://127.0.0.1:8000/index.html`。有本地 Scoop UI 字体副本时可给构建命令加 `--fonts-dir ../../../scoop-ui/src/scoop.ui.component/examples/shadcn/web/fonts`。离线构建另需设置 `SCOOP_PACKAGE_CACHE_DIR` 并加 `--offline`。

验证脚本加载发布布局下的真实模块，覆盖编辑、历史、公式、嵌入对象、损坏文件恢复，以及[回归样本](../word-lite/regression/README.md)的导入、逐页栅格化、DOCX 导出与重开，核对正文和页数。与 Microsoft Word 的外部对照由桌面回归流程单独执行。

### 长文档回归

[两份压缩样本](tests/fixtures)由桌面 Word Lite 的 `--save-table` 和 `--save-mixed` 导出，再用 `gzip -n -9` 压缩。它们只用于测试，不随网页分发。使用[桌面验收](../word-lite/NAVIGATION.md)时的单表和混合文档，不按页数裁切。单表含两行表头和 2,048 行数据，混合文档含 16 节、跨页表格、浮图与嵌入组件。

| 文档 | 桌面基线 | 网页 Noto Sans CJK SC | 浏览器跳转目标 |
|---|---:|---:|---:|
| 单表 | 347 页 | 376 页 | 第 300 页 |
| 混合文档 | 144 页 | 160 页 | 第 120 页 |

`node check.mjs /tmp/word-lite-site` 还会在后台线程首次交付已排页时暂停该线程。两份文档均须在暂停期间完成首屏绘制、远跳、命中、输入、撤销和重做。恢复后检查增量页数递增、最终光标与文档版本。暂停只在 Node 测试中使用，部署无需共享内存。

加 `--all-pages` 可对每一页的预览和正式栅格做比对。样本的动态页脚含总页数，比对保留顶部和正文，跳过底部 42 个逻辑像素。

启动本地 HTTP 服务后，在有 Playwright CLI 的环境中运行以下命令，分别验证编辑和只读模式。首屏计时从选择本地文件到挂载首张位图，跳转计时到目标正文出现，输入计时到编辑版本确认。测试还检查正式分页接管后的页码、空白缩略图、只读保护和连续滚动到末页。

```sh
tests="$PWD/tests"
work=$(mktemp -d)
(
  cd "$work" || exit 1
  gzip -dc "$tests/fixtures/table.wordlite.gz" >table.wordlite
  gzip -dc "$tests/fixtures/mixed.wordlite.gz" >mixed.wordlite
  playwright-cli -s=word-lite open http://127.0.0.1:8000/index.html --browser=chrome
  playwright-cli -s=word-lite resize 1280 900
  playwright-cli -s=word-lite run-code --filename="$tests/browser.js"
  playwright-cli -s=word-lite close
)
```

## 部署

在主线通过 CI 且依赖完成发布后，手动运行 [Publish Word Lite](../../.github/workflows/publish-word-lite.yml)。流程先检查文件清单并运行上述测试，然后上传 `artifacts/word-lite/releases/<内容摘要>/` 下的资源。逐个从公网验证字节和 MIME 类型后更新 `artifacts/word-lite/index.html` 与目录入口。旧版本资源保留，已打开的标签页仍能加载。
