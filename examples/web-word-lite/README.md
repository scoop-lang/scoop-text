# Word Lite 网页版

[在线打开](https://registry.scoop-lang.org/artifacts/word-lite/index.html) · [桌面版](../word-lite/README.md)

用支持 WebAssembly GC 和模块 Worker 的新版浏览器打开。可拖入 DOCX，或从文件菜单新建、打开示例、下载 DOCX、Word Lite 源文件和当前页 PNG。文档只在本机内存中处理，离开前请下载。源文件便于保留应用特有的对象和编辑信息。

支持鼠标选区、方向键、中文输入法、纯文本剪贴板、撤销重做、查找替换与只读浏览。开始、插入、布局和审阅工具栏提供文字与段落格式、列表、图片、表格、公式、组件、分栏、页边距、脚注、批注、修订和基础校对。选中以制表符分列的段落后按「表格」可切换为表格。「公式」接受 `sqrt(x^2+1)/2` 等表达式。

## 实现边界

- `build.py` 在独立项目中按清单复用桌面版的 Story、Editor、Actions、WordLayout、Studio、应用扩展和 DOCX 映射。依赖从 registry 解析，构建时拒绝未发布的路径依赖。浏览器入口不需要桌面的文件系统、词典文件或窗口事件循环。
- `web/worker.mjs` 独占 Wasm 编辑会话。浏览器按可见页和缩略图请求位图。命中、光标、选区和绘制共用同一份分页结果。版本号避免旧页面覆盖新编辑。页面更改时优先绘制视口，当前实现的完整分页仍在工作线程内同步执行，打开大文档时编辑命令要等待分页完成。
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

在主线通过 CI 且依赖完成发布后，手动运行 [Publish Word Lite](../../.github/workflows/publish-word-lite.yml)。流程先检查文件清单并运行上述测试，然后上传 `artifacts/word-lite/releases/<内容摘要>/` 下的资源。逐个从公网验证字节和 MIME 类型后更新 `artifacts/word-lite/index.html` 与目录入口。旧版本资源保留，已打开的标签页仍能加载。
