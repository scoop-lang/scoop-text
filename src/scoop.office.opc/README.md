# scoop.office.opc

这个独立 Cone 读写基于 ZIP 的 Open Packaging Conventions 包。它处理部件路径、[Content_Types].xml、默认类型与覆盖类型、包关系和部件关系。它只依赖 Scoop 基础库。DOCX、PPTX、XLSX 可以分别在其上定义自己的部件和文档模型。

```scoop
import scoop.office.opc.*

fun makePackage(): Array<Byte> {
    val packageBuilder = OpcBuilder()
    packageBuilder.add("data/index.xml", "application/xml", "<root/>".toByteArray())
    packageBuilder.relate("", OpcRelationship("entry", "urn:example:main", "data/index.xml"))
    return packageBuilder.build()
}

fun readMain(data: Array<Byte>): Array<Byte> {
    val pkg = readOpc(data)
    val link = pkg.relationships()[0L]
    return pkg.requireBytes(link.target)
}
```

- 路径用包内相对路径，例如 `word/document.xml`。源路径空串表示包根。关系 ID 只在自己的源部件中唯一。读取时按源部件解析相对目标，写入时传规范化包路径。
- `OpcPackage.replacing(changes)` 按包内路径替换已有部件，返回新包。未修改部件的内容字节原样复制，ZIP 封装可改变。目标不存在时抛出 `IllegalArgumentException`。调用方负责保证替换后的类型、关系和引用一致。
- 外部关系仅记录地址，`external` 为真。库不会打开 URL，也不会把包内容解压到文件系统。
- `OpcLimits` 默认限制压缩包 128 MiB、8192 项、单部件 32 MiB、展开总量 256 MiB。按输入规模传入更小的限额。解压与校验使用 `scoop.archive.zip`，XML 使用 `scoop.xml`。
- 读取在内存内完成。重复路径、越界的相对路径、损坏的包以及生成时引用不存在的内部部件都会报错。范围不含加密包、数字签名、完整 Pack URI 规范化或分片部件。

运行 `scoop test src/scoop.office.opc --release` 验证类型、不同作用域的关系、Unicode 路径、非法引用和资源限制。
