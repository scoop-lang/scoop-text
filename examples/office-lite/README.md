# Office Lite 桌面入口

用 Python 3.13 和支持 WebAssembly GC、模块 Worker 的现代浏览器，运行[网页端](../web-word-lite/README.md)相同的文字、工作簿和演示文稿界面。Chrome、Edge 或 Chromium 可用时优先使用独立应用窗口。程序通过本机回环地址读取本地静态资源，文档处理全程在本机进行。

## 启动

下列命令从仓库根目录运行。`--site` 接受本机构建好的发布目录，内含 `index.html` 和 `releases/<摘要>/`。使用该方式无需安装 Scoop，断网也能运行。

```sh
python3.13 examples/office-lite/run.py --site /path/to/site
python3.13 examples/office-lite/run.py --site /path/to/site --open "工作簿.xlsx"
python3.13 examples/office-lite/run.py --site /path/to/site --open "提案.odp" --read-only
```

不指定 `--site` 时，启动器会调用 [build.py](../web-word-lite/build.py) 构建临时网页包。编译环境和包缓存要求与网页端相同。下面的离线示例要求事先准备好本地字体和 `SCOOP_PACKAGE_CACHE_DIR`。

```sh
python3.13 examples/office-lite/run.py --open "记录.doc"
python3.13 examples/office-lite/run.py --offline \
  --fonts-dir ../scoop-ui/src/scoop.ui.component/examples/shadcn/web/fonts \
  --open "记录.odt" --read-only
```

只读模式用于防止误编辑。打开时使用所选文件的内存快照，保存通过下载完成。启动器不会覆盖原文件。关闭窗口前请先下载修改后的版本。

[在线试用](https://registry.scoop-lang.org/artifacts/office-lite/index.html)和桌面版均可编辑[三类文件](../../src/scoop.office/README.md)。使用下载按钮旁边的下拉框选择同类格式。原生批量转换入口见 [Word Lite](../word-lite/README.md)。不执行文件里的脚本，详见[宏与 V8 试验](MACROS.md)。

## 运行方式

- 默认优先打开独立窗口，使用一次性浏览器配置目录。独立进程退出后，启动器关闭本地服务并清理临时目录。
- `--browser system` 交给默认浏览器打开，`--browser serve` 仅输出本地访问地址。使用这两种形式时请保留终端，结束后按 Ctrl+C 停止服务。找不到支持应用窗口的浏览器时也会使用系统浏览器。
- 每次启动都只在 `127.0.0.1` 的随机端口监听，地址使用单次会话专属的随机前缀。不要分享本地地址。静态资源经过发布清单和摘要校验，服务不会列出目录或按请求读取任意路径。请使用可信的本地构建包。
- `--open` 最多读取一个 128 MiB 的普通文件。页面通过同源的 `./__document__` 读取快照，响应头只包含编码后的文件名。刷新页面时仍使用原始快照。未使用 `--open` 时没有这个端点。启动器不接受上传或写回请求。

## 测试

```sh
python3.13 -m unittest discover -s examples/office-lite -p 'test_*.py'
```

测试使用临时发布目录和本地回环套接字，核对资源类型、文档快照、访问范围、只读参数、离线构建参数以及应用退出后的清理。
