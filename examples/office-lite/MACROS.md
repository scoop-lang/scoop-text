# Office Lite 的宏边界与 V8 试验

本版不开启文档脚本。格式库只解析数据。部分容器中的宏标记可由 `inspectOffice` 识别，未检出标记也不能说明文件没有脚本。生成新文件时可能丢失宏，编辑前应保留原件。OLE 或 ActiveX 的静态展示走 [OfficeObject](../../src/scoop.office.objects/README.md)，不会为呈现对象启动脚本。

## 本机试验

在 Apple Silicon 的独立试验程序中使用 [scoop.v8 0.1.3](https://github.com/scoop-lang/scoop-v8/tree/ce5ef6a)，线程栈为 8 MiB。通过 `JsRuntime.registerFunction` 注册只读的 `amount(index)`，仅允许 0 和 1 两个下标，取值分别为 12、1680。用 `defineModule` 加载固定的 ES 模块。

```js
export const result = amount(0) * amount(1)
```

调用 `evaluate().result()` 得到模块命名空间，读取 `result` 得到 20160。试验未加载外部文件或文档提供的代码。Office Lite 本身没有引入 V8 依赖。当前绑定依赖原生引擎，无法直接用于本项目的 Wasm GC 浏览器目标。V8 支持 JavaScript，[Office VBA](https://learn.microsoft.com/office/vba/api/overview) 的语言、对象模型及事件机制仍需单独实现。

## 后续边界

- V8 绑定在宿主进程内执行，当前关闭了 V8 Sandbox。未来若启用扩展脚本，应由应用显式授权，在受限进程中运行。限定运行时间和内存，用 `interruptKey` 与 `interruptJs` 发出中断，必要时由宿主终止独立进程。
- 按需提供工作表范围、文字选区或演示页的不可变快照。默认不传入文件系统、网络、原生对象和外部模块加载能力。脚本仅返回修改请求，宿主核对权限、文档版本、只读状态和数据范围，再按一次可撤销事务提交。
- 浏览器需单独设计隔离及授权。表格公式目前使用[限定语法解释器](../web-word-lite/web/calculate.mjs)，不执行单元格中的 JavaScript。
