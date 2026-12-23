# Unicode 双向文字一致性检查

先从 Unicode 18 的 [UCD 目录](https://www.unicode.org/Public/18.0.0/ucd/) 取 `BidiTest.txt` 与 `BidiCharacterTest.txt`。在仓库根目录运行以下命令，最后一个参数使用绝对路径。

```sh
python3 scripts/bidi_cases.py /path/to/ucd /tmp/bidi.bin
scoop run examples/bidi --release -- /tmp/bidi.bin
```

生成器先核对原始文件摘要，再将显式标量样本和每套类别样本声明的所有方向编码为独立输入。后者为每种类型选用一个代表字符，ON 使用无配对属性的星号。正行号指向 BidiCharacterTest，负行号的绝对值指向 BidiTest。模式 0、1、2 分别是左至右、右至左、自动。逐项比较基级、所有有定义的级别和 L2 视觉顺序。这里只测试 Unicode 的单行算法。字形塑形、字体、换栏及编辑几何另行验证。

括号索引由 `python3 scripts/bidi_brackets.py /path/to/ucd/BidiBrackets.txt` 再生。脚本和属性表的来源见 [Unicode 许可](../../src/scoop.text/UNICODE-LICENSE.txt)。
