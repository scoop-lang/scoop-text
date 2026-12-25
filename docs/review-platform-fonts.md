# 系统字体快照的静态审查

## API 和所有权

`scoop.text.layout.skia.platformFontPack(request, text, language)` 采集一个请求，也可传入多个 `PlatformFontRequest`。每个请求的有序字体族、字重、字宽和倾斜用于匹配主字面。`text` 提供需要预先覆盖的显示文字。正文、大小写展开、注音和自动标记有不同内容时，应把相应文字也交给采集器。

```scoop
val face = FontRequest(["sans-serif"], 18.0)
val pack = platformFontPack(face, "年度报告 2026", "zh-Hans")
val options = EngineOptions(fontMode = FontMode.Platform)
val page = skiaEngine(pack, options).use { engine ->
    val input = plainParagraph(
        SourceStamp(1L, 1L), "年度报告 2026", RunStyle(face, language = "zh-Hans")
    )
    engine.prepare(input).natural()
}
```

沿 `src/platform_fonts.scoop` 的 `discover` 逐层检查作用域。`withUtf8Bytes` 和 `withDataPointer` 只在同步调用期间借用原文、字素表与复制目标。管理器持有选中的字面，Scoop 立即复制元数据、坐标和字体流，`finally` 释放目录、流、字面及字体管理器。`platformSnapshot` 之后用同一份不可变字节重新验证集合索引和变轴。跨线程交付的是 `FontPack`，每个线程独立创建并关闭引擎和绘制器。

## 选择和失败边界

- `native/platform_fonts.cpp` 的 `systemManagers` 分别使用 CoreText、DirectWrite、Fontconfig 与 FreeType，以及 HarmonyOS 系统配置提供的字体目录。Android ARM64（API 30+）优先使用 Skia 的 NDK 字体管理器。若进程不能访问字体服务或未得到字体族，则读取 Android 系统字体配置。没有平台管理器时返回 Unsupported。不会让无系统字体的 Wasm 目标冒充可用。HarmonyOS 的目录扫描不提供完整的系统语言别名表。
- `primary` 接受具体字体族和常用通用别名。保留请求别名和系统返回的 `resolvedFamily`。每个请求至少需要一个可用主字面，显式家族全部不存在时为 FontMismatch，选中字面无法由字体流复现时为 Unsupported。附加的系统补字条目带 `fallback` 标志。复核 `FontPack.candidates` 后确认所有显式候选均在补字之前，即使补字字重更接近请求也是如此。
- `Catalog.complete` 先检查本次请求已有的字面，再按语言、样式和字素中的字符请求补字。一个候选必须覆盖该字素的全部有效标量，连接符、变体选择符及排版控制独立处理。字形是否真的可用仍由实际塑形检查。`Fail` 报告首个没有覆盖的字素偏移。`Placeholder` 允许继续搜集后面的字面，缺字诊断保留到排版阶段。
- `scoop_tl_platform_read` 对同一 `SkTypeface` 读取流、集合索引和当前变轴坐标，不按显示名重新猜测文件。索引指向**交付的流**，系统将集合字面导出成单字面时其索引是 0。流长先限制在现有原生后端可接收的范围内，复制后复核读到的字节数。通过字体系统模拟出的粗体或倾斜无法靠原始字节还原，拒绝捕获。显式合成仍可由 `FontRequest` 指定。
- 复核发现两类系统返回值会破坏快照语义。在本机部分 CoreText 字面能供系统绘制，但导出的独立字面流不能通过同一解码器重开。现先尝试重开并复核字形数，自动补字遇到不可复现的候选时再试其他已安装字面。另一个情况是 `.LastResort` 会为缺失的 Unicode 标量返回非零占位字形，故不纳入覆盖候选。
- 自动采样只在用户调用入口时发生。引擎与绘制器使用快照中已有的字面，不会为后来的新文本重新查询系统。采集结果保持 `FontMode.Platform`，默认 Pinned 引擎拒绝使用。字体变化后应重新采集，旧片段仍绑定原字体域。此接口不提供字体分发许可。

## 独立运行核验

本机 macOS、Scoop 0.1.9、Release 下，`tests/platform_fonts.scoop` 覆盖两个字重、跨线程创建引擎与离屏重绘、Helvetica 请求中文补字、仅缺字占位与严格错误、非法名称及 Pinned 误用。在 Android API 36 ARM64 模拟器上，使用 Scoop 0.1.12 交叉编译后运行了该适配器的 18 项测试，包括 sans-serif 的中文补字、缺字处理、跨线程重建与离屏重绘。其他平台的静态核对不作为运行证据。
