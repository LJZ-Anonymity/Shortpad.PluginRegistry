# Shortpad 插件市场索引

本仓库维护经过审核的插件版本目录。Shortpad 可读取默认分支的 `index.json` 展示市场。插件二进制由作者的 GitHub Releases 托管。

## 收录流程

1. 使用 [Shortpad 插件模板](https://github.com/LJZ-Anonymity/Shortpad.PluginTemplate) 开发插件。
2. 在作者仓库创建 Release，上传单个托管 DLL。记录文件大小和 SHA-256。
3. 在 `index.json` 添加插件和版本，提交 PR。格式见 `examples/index.json`。
4. CI 校验格式，维护者检查源码、发布者身份、版本来源和二进制后合并。

示例仅用于展示格式，尚未收录任何插件。请勿将示例的哈希用作实际文件哈希。

已登记的官方 RecycleBin 和 MemoryCleaner 版本由 `sync-releases.yml` 每六小时检查一次，也可手动运行工作流。它下载新 Release 的 DLL 和清单 JSON，验证两者的发布工作流与标签来源证明，核对清单内的 DLL 哈希和大小，再读取宿主版本及平台声明。已有待审核的自动更新 PR 时不重复创建。合并 PR 后市场才会更新。早期没有 JSON 的已知版本使用脚本中逐版本核对的兼容记录，其他版本缺少证明时停止同步。

仓库的 Actions 设置需要允许 GitHub Actions 创建 PR。工作流使用内置 `GITHUB_TOKEN`，无需跨仓库写入权限。首次收录其他插件仍需维护者添加元数据和可信发布规则。

Windows 可通过 `Get-FileHash ./Plugin.dll -Algorithm SHA256` 获取哈希。文件大小单位为字节。

## 索引协议

- `schemaVersion` 当前为 1，客户端应拒绝未知版本。
- `id` 与插件模块 Id 一致，保持稳定，大小写不区分。
- `repository` 为作者的 GitHub 仓库地址，下载地址必须指向该仓库的 Release 资产。
- `version` 使用三段版本号，可附预发布后缀。每个插件内版本唯一。
- `minHostApi` 为最低宿主协议版本。当前模板使用 10。
- `platforms` 为 `["portable"]` 或由 `windows`、`linux`、`macos` 组成的数组。
- `url` 指向固定 Release 标签下的 DLL。必须记录实际文件的 `sha256` 和 `size`。

## 本地检查

使用 Python 3.10 或更新版本。

```sh
python tools/validate.py
python -m unittest discover -s tests
```

## 审核与安全

CI 只检查索引格式，尚不下载、运行或审计插件。维护者应核对 Release 资产哈希、模块 Id、版本、协议和平台声明，检查源码及构建来源。

插件以用户权限执行。哈希用于校验下载内容与索引一致，来源可信度依赖索引审核。建议启用分支保护、必需检查及发布者审核。支持不可变 Release 的作者可启用该功能。

有风险的版本可加入顶层 `revocations` 数组，每项包含 `id`、`version`、`sha256` 和 `reason`。客户端加载索引后应阻止安装和恢复该版本。已安装插件的后台提醒和签名撤销列表尚待实现。
