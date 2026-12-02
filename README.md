# MeowX-Custom

这是一个构建覆盖层。它在构建时固定拉取 `mmwx-group/meowC` 的上游提交，应用品牌资源与最小补丁，再发布独立的 Android 与 Windows 客户端。

当前锁定上游版本为 `v0.6.4`，提交 `1a0c4da9051b27ecbe84f97fabaceba3ec6866aa`。上游许可证为 GPL-3.0，发布源码包包含实际构建所需的上游源码、子模块与定制文件。

## 本地检查

```sh
python3 scripts/validate.py
```

本机没有 Flutter 时，无法完成客户端编译。GitHub Actions 使用上游声明的 Flutter `3.44.9`、Go `1.26.10`、Android NDK `28.2.13676358`。

## 品牌配置

修改 `config/branding.json` 与 `branding/original/avatar.jpg`。软件名称、Android 包名和 Windows 应用标识首次发布后应保持稳定。Windows 与 Android 使用独立标识，因此可以与官方客户端并存。

## Secrets

Beta 构建可以在缺少 Android 签名密钥时生成明确标记的测试 APK。稳定渠道要求配置 `KEYSTORE`、`KEY_ALIAS`、`STORE_PASSWORD`、`KEY_PASSWORD`。`KEYSTORE` 使用 Base64 编码的 JKS 内容。

## 发布

推送品牌、脚本或锁定文件会触发检查。每日定时任务只在上游版本或构建指纹变化时编译。手动运行支持指定上游 tag 或完整 commit SHA。发布阶段会生成安装包、SHA256 文件、更新清单及对应源码包。

[PROTOCOL]: Update this header on change, then check AGENTS.md
