# scoop.office.objects

文档、单元格绘图与幻灯片中的嵌入项使用 `OfficeObject`。宿主能读出种类、名称、程序标识、媒体类型、原始数据和可选预览。宿主可以将这些信息传给自己的排版组件，或按注册顺序生成静态视图。

```scoop
import scoop.office.objects.*

fun describe(item: OfficeObject): ObjectView {
    val presenter = ObjectPresenter()
    presenter.register { obj ->
        if (obj.program == "Company.Chart")
            Some(ObjectView("趋势图", obj.preview, "图表控件"))
        else None
    }
    return presenter.present(item)
}
```

回调返回 `None` 会尝试下一个回调，最后使用对象名称、程序标识或类型作为占位文字。默认不实例化 ActiveX、OLE 或宏。预览与原始字节都来自外部文件。
