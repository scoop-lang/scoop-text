# scoop.office.cfb

按 [MS-CFB 复合文件头](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-cfb/05060311-bfce-4b12-874d-71fd4ce63aea) 和[目录项](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-cfb/60fe8611-66c3-496b-b70d-a504c94c9ace)组织 Office 二进制流。

- `readCfb(bytes, limits)` 读取 512 或 4,096 字节扇区，支持 FAT、扩展 DIFAT、MiniFAT、根小流和多层存储。路径用斜线连接，无前导斜线。`cfbStream(streams, "Workbook")` 按名称访问。
- `writeCfb(parts, limits, rootClassId)` 生成版本 3，自动安排小流、目录、扇区及分配表，可选 16 字节根 CLSID。
- `CfbLimits()` 默认最多 128 MiB、65,536 个目录槽，目录遍历深度 96。拒绝重复占用、越界、截断和循环引用。只保留流和层级，空存储、时间戳、存储标志等元数据不作无损往返。没有激活对象的功能。
