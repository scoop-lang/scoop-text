# scoop.office.smartart

独立的 DrawingML 图示库。以不可变的 SmartArt 图为编辑单位，依赖 OPC 和 XML，不依赖 PPTX、界面或字体引擎。宿主负责图示外框、主题、选择和撤销。

```scoop
import scoop.office.smartart.*

fun example(): SmartArt {
    val team = newSmartArt("总办\n\t人事\n\t研发", "hierarchy")
    val revised = smartArtEdit(team, 2L, "child", "工程组")
    return smartArtDesign(revised, "hierarchy", false, ["20578A", "19766B"])
}
```

- `nodes` 为深度优先的语义节点，`points` 和 `connections` 提供原始图关系。索引从零开始，操作保留未删除节点的 ID。`outline()` 每行一个节点，Tab 表示层级，U+2028 表示节点内的段落分隔符。`smartArtOutline` 一次替换大纲。
- `writeSmartArt` 按宿主目录写入 Word 或演示文稿的图示部件。Word 的绘制缓存关系挂在图示数据部件上。只更改文字时可先检查 `canReuseLayout()`，再调用 `textParts()` 获取更新后的数据和绘制缓存字节。结构或布局发生变化时该接口抛出 `IllegalArgumentException`，应通过 `writeSmartArt` 重新布局。
- `smartArtEdit` 支持 text、before、after、child、assistant、up、down、promote、demote 和 remove。移动和删除按子树进行。最多支持 4096 个语义节点和 64 层。无效输入会抛出 IllegalArgumentException。
- `readSmartArt` 从宿主关系读取数据、布局、快速样式、颜色和缓存绘图，只解析包内资源。宿主可按 `drawingPath` 用原生 DrawingML 渲染器绘制。只改标签时会同步更新数据和缓存，保留其余节点样式。重复插入同一图时，宿主要给 `writeSmartArt` 传入包内唯一编号。
- `smartArtCatalog()` 枚举 167 个标准布局和旧版纵向流程。每个条目提供布局键、标准 ID、中文名称、类别、排版系列和几何形状。`smartArtLayoutInfo` 可以用布局键或完整 ID 查找。常用的 process、list、hierarchy 等旧键保持兼容。
- `readSmartLayout(bytes)` 读取不超过 8 MiB 的 DrawingML 布局 XML。`smartArtDesign(art, definition)` 可以应用目录之外的定义。自定义 ID 和原始 XML 随文件一起保存。库本身不读取系统目录，也不要求安装 Office。
- 无缓存或结构变化时，`layoutSmartArt` 返回图示框内以磅为单位的图元。解析器按大纲展开 `layoutNode`、`forEach`、`presOf` 和 `choose`，支持命名循环、方向变量、层级、位置及兄弟过渡。嵌套线性、环形、网格和组合布局在局部坐标中计算，具名约束可以引用后面的节点。
- 独立创建的图示同时写入大纲、绘图缓存和可重算的组合布局。各个图元以外框为参照计算位置，装饰图形使用空选择，文字图形绑定到大纲节点。节点数发生变化时，第三方编辑器可以切换到动态排列分支，Scoop 则重新生成布局。若新增的同级节点超过原始布局的 chMax 上限，导出时会保留原始布局和扩展排列两个分支，节点数恢复后可继续使用原定义。
- 层次结构为助理保留单独的分支。图文布局分别绑定图片和标签。扇区、圆环、齿轮、时间线、靶心、金字塔等使用参数化算法，可随节点数重新分配空间。若标准定义产生重叠、超出边界或缺少标签，会尝试同类布局重排。
- `readSmartArt` 的可选参数 `resolveColor` 接收带有 DrawingML 颜色元素的填充，返回宿主母版解析出的六位 RGB。主题色独立于 `palette`，显式设置调色板后优先使用新颜色。

结构变化后，库按节点 ID 保留未改写的文本段、图片填充及扩展数据。几个相近的布局会使用相同的排版算法。库尚未覆盖所有自定义规则、三维效果和图片特效。替换标签时混排文字可能统一使用首段样式。PowerPoint 还可能根据自身布局定义重新排版。

运行 `scoop test src/scoop.office.smartart --release` 检查数据关系、编辑和布局，再运行 `scoop test src/scoop.office.pptx --release` 检查演示文稿宿主中的读写。
