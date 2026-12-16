# MeowX-Custom

这是一个构建覆盖层。它在构建时固定拉取 `mmwx-group/meowC` 的上游提交，应用品牌资源与最小补丁，再构建独立的 Android 和 Windows 客户端。

Windows 和 Android 发布覆盖层的已审查基线为 `v0.6.7`，提交 `c03acde4926f04641da17023c802a932d6124768`。每日检查选择最新上游正式 GitHub Release，并固定当次构建的提交。自动检测忽略草稿、预发布及只有标签的版本。已发布客户端所用源码版本领先于上游正式 Release 时，自动任务等待正式 Release 追上，避免发布较旧源码。鸿蒙源码已从主项目维护范围移除。上游许可证为 GPL-3.0，发布源码包包含实际构建所需的上游源码、子模块与定制文件。

## 本地检查

```sh
python3 scripts/validate.py
python3 -m unittest discover -s scripts -p 'test_*.py'
```

本机没有 Flutter 时，无法完成客户端编译。GitHub Actions 使用上游声明的 Flutter `3.44.9`、Go `1.26.10`、Android NDK `28.2.13676358`。

## 品牌配置

通过 `config/branding.json` 的 `logo` 指定原图，当前使用 `branding/original/meowx-yellow.png`。软件名称、Android 包名和 Windows 应用标识中，应用标识首次发布后应保持稳定。Windows 与 Android 使用独立标识，因此可以与官方客户端并存。

## Secrets

Beta 和稳定渠道使用同一把固定 Android 发布密钥。配置 `KEYSTORE`、`KEY_ALIAS`、`STORE_PASSWORD`、`KEY_PASSWORD`，其中 `KEYSTORE` 使用 Base64 编码的 JKS 内容。构建核验 APK 签名证书是否符合 `android.signingCertificateSha256`。

## 发布

推送品牌、脚本或锁定文件会触发检查。每日定时任务只在上游版本或构建指纹变化时编译。手动运行支持指定上游 tag 或完整 commit SHA。发布阶段会生成安装包、SHA256 文件、更新清单及对应源码包。

准备阶段核验当次上游提交、定制所依赖的文件契约、Wintun 文件和补丁，再将源码实际版本传给品牌及更新器适配脚本。正常的上游版本号变化会自动进入编译。上游改动破坏定制依赖或补丁时，任务停止并报告具体文件，已发布版本继续供客户端下载。上游自有 CI 工作流不参与定制构建，其变化不会阻止编译。`upstream.lock` 和 `sourceVersion` 记录已审查基线，单独运行适配脚本时默认按此基线校验。回归检查覆盖新版传参、版本不匹配、完整提交 SHA 构建和契约范围。

## 配置与更新

`displayName`、`brandName` 和发布包文件名统一为 MeowX。Windows 运行时名称、核心、Helper 服务、安装目录、数据目录、互斥锁、注册表和安装器内部标识跟随上游源码。安装器使用旧版 AppId 维持升级关系，并同时识别旧版与上游历史 AppId 的 32 位、64 位注册表视图。安装时停止旧版进程和服务，迁移 `MeowXCustom` 安装目录、`%APPDATA%\MeowXCustom`、`%APPDATA%\kankankankankankan\MeowXCustom` 和 `%LOCALAPPDATA%\MeowXCustom`，统一写入当前数据目录，再清理旧计划任务和注册表键。迁移先复制数据，复制失败时保留原程序和源数据并中止安装。安装成功后再清理旧目录，清理失败时记录日志并保留占用文件。Android applicationId 继续使用 `com.kankankankankankan.meowxcustom`，用于覆盖升级已安装的旧 APK。构建使用 `logo` 生成 Android 自适应图标、启动图、Windows 图标、托盘图标，以及「我的」页面浅色和深色主题的默认头像。`colors.primary` 设置默认主题色。`links.website`、`links.help`、`links.support` 接受 HTTPS 地址，`features.showLinks` 与 `features.showCoreVersion` 控制关于页显示。

`panel.defaultUrl` 可设为客户端专用 HTTPS 入口。配置后，「我的」登录表单只显示账号和密码，由主控决定是否要求二步验证。留空时显示主控地址输入框。生产入口需通过主控签名证书的域名校验，并转发认证、头像和订阅请求。将真实面板地址保存在反代服务端配置中。签名证书、头像和订阅返回的地址均使用客户端入口。

「我的」账户卡在未登录时显示品牌头像。登录后显示主控返回的昵称和个人头像，头像缺失或加载失败时显示昵称首字，昵称缺失时显示账户图标。切换头像地址会重建显示状态，避免保留上一张头像。个人资料沿用主控登录应答与现有的手动刷新接口。

`channel` 默认 `beta`。客户端通过 `updateUrl` 读取 COS CDN 的 `tools/meowx-custom/{channel}/latest.json`，并从同一前缀的 `releases/` 下载版本化安装包。`updateUrl` 支持 HTTPS 地址和 `{channel}` 占位符。原更新地址已撤下时，旧版客户端需手动安装新版一次，之后从 `tools/` 检查更新。GitHub 保留各版本完整源码。首次发布为 prerelease。测试和正式包共用单调递增的构建序号。定制版本采用 `1.0.<Actions 运行序号>`，发布详情的 `build.json` 记录对应上游版本、提交和核心提交。

编译前比较同渠道上次发布记录中的上游和定制提交，将更新说明写入 Actions 摘要。发布时将本次说明写入 GitHub Release，将版本历史写入 `latest.json` 的 `changes`。客户端在「发现新版本」弹窗中按版本显示高于当前版本的条目。接入功能之前的历史清单允许缺少 `changes`。

发布后检查 CDN 清单的 `Content-Type` 为 `application/json`。`1.0.13` 至 `1.0.15` 收到 `text/plain` 时会把清单当成字符串，误报已是最新版。客户端现在直接解析响应正文中的 JSON，格式错误时显示检查失败。

## 构建和恢复

Actions 每日 UTC 19:23 检查正式 Release，并响应构建输入的变更。GitHub 定时任务实际启动时间会受队列影响。需要手动编译时，进入 **Actions → Track, build and publish MeowX → Run workflow**，分支选 `main`。`ref` 可手动指定上游 tag 或完整提交 SHA，留空自动选最新正式 Release。`channel` 选 `beta` 发布测试版，留空使用 `config/branding.json` 的默认渠道。`force` 默认不勾选。勾选后会重新编译本次选中的源码版本。自动选择仍保护已发布的较新上游源码，明确指定 `ref` 时按指定版本构建。Actions 摘要记录选中的标签、提交和跳过编译的原因。GitHub 默认令牌负责发布。独立的 COS 镜像任务复用 `cloud-rules-sync` 中的上传配置。标准公开仓库 runner 编译，临时 artifacts 保留 3 天，缓存由 GitHub 自动回收。

请备份 Android 发布 JKS 和对应密码。已安装 `testkey` 旧版的用户需先备份配置、卸载旧版并安装固定签名版。从固定签名版起可覆盖升级。Windows 安装包保留上游核心哈希校验，尚无商业签名，SmartScreen 可能提示未知发布者。

编译或补丁失败时查看失败步骤与 `upstream.lock` 中对应契约，修正后重新运行。客户端可继续使用已有安装。需要撤回一条测试更新时，将 `channels` 分支的 `beta/latest.json` 恢复至上一条已验证清单。更新器只安装更高版本，恢复已安装版本须使用备份与已验证的旧安装包。COS 镜像从已公开的 Release 读取清单，上传并重新校验安装包后更新对应渠道。CDN 清单要求实时校验，安装包按版本缓存。

后续发布提供 Android ARM64、通用 APK 和 Windows AMD64 安装包，更新清单包含 Android 与 Windows。云同步兼容历史三平台清单。

Windows 安装器在静默卸载时保留用户数据。交互卸载仍询问是否删除。安装器统一目录末尾分隔符后比较路径，迁移时先复制数据，安装成功后才清理旧文件。复制失败时保留原程序及源数据。旧文件被占用而清理失败时写入日志。现有自定义安装目录继续使用，`MeowXCustom` 目录迁移到同级 `MeowX`。在线更新显式传入安装目录与 `installer.log` 路径，安装成功后启动目标程序。失败时保留安装包和日志。Windows 冒烟测试执行客户端生成的更新脚本，验证真实注册表路径末尾带 `\` 的连续覆盖升级，再验证文件占用导致迁移失败时保留原程序和数据，以及解除占用后的重试。
