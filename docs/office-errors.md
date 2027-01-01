# Office 导入、编辑和导出的异常契约

## 应用入口

面向不可信文件的调用方应使用以下入口。效应行由编译器逐个检查，包括依赖、隐式索引、强制解包和资源释放可能带来的异常。所有字节接口均在内存中工作，路径访问和目标文件提交归宿主负责。

| 阶段 | 公开入口 | 允许传播的异常 |
| --- | --- | --- |
| 容器识别 | `inspectOfficeInput`、`inspectOffice` | `OfficeErrors` |
| 全部 12 种格式的读写 | `readOffice`、`writeOffice`、`officeText`、`exportText` | `OfficeErrors` |
| OpenDocument 专用读写 | `readOdf`、`writeOdf` 及 ODT、ODS、ODP 对应接口 | `OfficeErrors` |
| 建立可编辑文档、恢复协作稿 | `importDocument`、`readStory` | `DocumentErrors` |
| 构造输出模型、序列化 | `documentModel`、`exportDocument`、`saveStory` | `OfficeErrors` |
| 交互排版 | `WordLayout.forDisplay`、`unavailable` | 空效应行。失败返回 `Book.unavailable`，可用 `displayFailure` 诊断 |

`scoop.office.format.OfficeErrors` 保留原有 `IllegalArgumentException` 校验错误，另含 `OfficeException`。前者表示类型无法唯一判定、字段或预算参数无效、模型与目标格式不匹配等。后者的 `kind` 供应用做穷尽匹配。原异常如有则保存在 `cause`，可能包含敏感文件内容，请勿直接在对话框或遥测中展示。

| OfficeFailure | 典型来源 | 宿主应对 |
| --- | --- | --- |
| Damaged | ZIP 截断或校验失败、XML 语法、UTF-8 和 JSON 解码错误、协作稿范围错误 | 保留当前稿，提示检查文件或恢复备份 |
| Unsupported | 不支持的归档算法、正文实际使用第十级列表、元数据无法编码 | 建议在来源应用中转换或简化内容 |
| Encrypted | 加密 Office 容器或 OpenDocument 清单 | 提示先在来源应用解除保护 |
| LimitExceeded | 输入超过 128 MiB、压缩包条目或解压总量超限 | 提示拆分或缩小文件 |
| Internal | 未预期的编解码器或清理错误 | 停止本次操作，保留诊断和原件 |

`scoop.document.editor.DocumentErrors` 在此基础上允许 `LayoutException`。公式测量和字体后端可能返回 `Cancelled`、`LimitExceeded`、`Unsupported`、`FontMismatch`、`MissingGlyph` 或 `BackendFailure`。已取消的工作不可发布结果。交互绘制使用 `forDisplay`，打印和导出必须使用严格的 `layout`，失败时不可把空白占位页当成成功输出。

## 边界和资源

- 识别只检查容器和元数据。随后仍须完整解析。先建立候选模型并校验列表索引与标记，再切换编辑会话。
- 直接调用底层 CFB、OPC、二进制格式、OOXML、WPS 等接口时，保留各包的校验异常和依赖的原始异常。可能包括 `IllegalArgumentException`、`IllegalStateException`、`ArchiveException`、`XmlException`、`CharacterCodingException`、编解码错误和运行时检查错误。可用 `officeCodec` 约束自定义的纯内存读写组合。文件系统、异步任务、宿主回调和渲染后端不应放入这个转换器。
- 完整分页、绘制、协作策略和回调按各自签名传播错误。调用者提供的回调可抛出任意 `Throwable`。用 `use` 或 `finally` 关闭拥有的资源，在工作线程、事件循环和外部回调出口处理最终失败。用户取消和存储失败均不应推进保存点。
- 可执行 Cone 在 `[diagnostics]` 中设置 `unhandled-throw = "error"` 检查入口。延后调用的函数要单独约束效应行，入口的捕获范围不延续到后续事件。
