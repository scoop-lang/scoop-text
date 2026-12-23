# 双页 PDF 消费示例

同一进程、同一份显式字体、同一个 PDF 页画布。上方是 `scoop.text.layout` 按实际页宽续排的片段，下方是旧版 `scoop.graphics.text` 的整行绘制。横线由 `scoop.graphics` 直接输出。示例先关闭排版引擎，再创建绘制器和 PDF 输出，验证片段可以独立使用。

## 从 registry 运行

[示例清单](Cone.toml)仅包含 registry 坐标，不引用相邻源码。主仓库的工作区不会把示例注册为发布成员。只需安装 Scoop 和当前平台的图形链接依赖。Linux 使用 GNU 目标，需要 GTK 4、Fontconfig、FreeType 和 HarfBuzz 开发包。

在 `scoop-text` 根目录运行。最后一个参数是待写文件，已有同名文件会被覆盖。

```sh
mkdir -p target
fonts=src/scoop.text.layout.skia/tests/data
scoop run examples/pdf --release -- \
  "$fonts/Roboto-Regular.ttf" \
  "$fonts/NotoSansCJK-VF-subset.otf.ttc" \
  target/comparison.pdf
```

也可以只复制本目录，改传两个匹配字体的实际路径。使用仓库内的固定字体时，第一张纸为 300 × 180 pt，第二张为 350 × 180 pt。第一张包含 `First office 是` 和 `Legacy office 是`，第二张包含 `Second é` 和 `Legacy é`。图形库不会自动把指定输入替换成系统字体。各个包的版本见清单。

## 独立检查

```sh
uv run --no-project --with pypdfium2==5.16.0 python examples/pdf/verify.py target/comparison.pdf
```

[回读脚本](verify.py)验证页数、页面尺寸和两行文字，保留原始 Unicode 序列供对照。只在等价性比较时规范化换行与 NFC。PDFKit 在本机回读第二页时把 e 和重音合为预组合字符，PDFium 保留组合序列。两种排版路径允许有不同墨迹边界，不能由此推导出文档级完全兼容。
