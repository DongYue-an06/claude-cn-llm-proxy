# 安装 Claude Desktop 与汉化补丁

## 1. 适用范围与已验证基线

本 Skill 首版只面向 **Windows x64**（Windows 10 build 19041+ / Windows 11）。它不处理 macOS、Linux、Claude Code 独立安装，也不自动迁移旧版 EXE 安装。

已验证基线（2026-12-31）：

| 组件 | 基线 | 说明 |
| --- | --- | --- |
| Claude Desktop | `20.3155.2.0`（官方 MSIX） | 官方下载源 `https://downloads.claude.ai/releases/win32/x64/20.3155.2/...`；脚本使用 `scripts/known_good.json` 中固定 URL、大小与 SHA-256，并校验 Authenticode 签名（Anthropic, PBC） |
| 汉化补丁 | `javaht/claude-desktop-zh-cn` `1.4.39` | 第三方项目，不是 Anthropic 官方语言包；脚本固定 release tag 压缩包与关键文件哈希 |
| LiteLLM | `1.116.0`，Python 3.12 | 与 Claude Desktop 的 thinking/effort 透传行为配套验证 |

为什么固定版本而不是永远追最新：

- 汉化补丁按 Claude Desktop 版本适配；新版本可能新增文案或改动前端结构，但补丁词表尚未覆盖。
- 更早的尝试中，`20.10192.1` 的界面词表与 `1.4.39` 有明显缺口，且有一个 MSIX 升级后请求超时的公开问题；因此没有选择它作为基线。
- 自动模式只安装已验证基线；手动模式允许用户自己选择其它版本，但必须提示“汉化兼容性未验证”，并通过 `preflight.py` 如实报告版本是否匹配。自动模式绝不会为了使用旧补丁而静默降级更新版本的 Claude Desktop。

## 2. 自动 / 手动两种安装方式

**自动/手动同时作用于 Claude Desktop 和汉化补丁的下载与安装**（这是产品的默认选项；推荐自动）：

- **自动（推荐）**：`install_claude.ps1` 自动下载/校验/安装固定版本 MSIX；`install_zh_patch.ps1` 自动下载/校验/执行汉化安装器。需要用户同意 UAC 提示。
- **手动**：给出官方下载链接、汉化项目链接和步骤，由用户下载安装两者；完成后由 `preflight.py` 检查版本、汉化资源与 locale，再继续接入。

自动模式不是静默执行：用户在只读预检后确认“自动（推荐）”才会开始；UAC 取消、下载失败、哈希不符或版本不匹配都会停止，不留下半安装状态。

## 3. 自动安装 Claude Desktop

在用户确认后，由 Agent 运行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_claude.ps1" -Elevate
```

脚本行为：

1. 读取 `scripts/known_good.json` 获取固定版本的 MSIX URL、字节数、SHA-256。
2. 若本机同版本已安装且不是 `-ForceReinstall`，直接成功（幂等空操作）；若本机版本更新，拒绝自动降级；若较旧，升级安装。
3. 下载到 `%LOCALAPPDATA%\ClaudeLauncher\cache\`（使用 curl.exe 或 Invoke-WebRequest），校验字节数与 SHA-256，校验 Authenticode 签名为 Anthropic；任何不匹配都会拒绝安装。
4. 在 `%LOCALAPPDATA%\ClaudeLauncher\backups\pre-claude-install-<时间戳>\` 记录安装前的包版本/状态（不复制用户数据）。
5. 停止 `Claude.exe` / `cowork-svc.exe`，执行 `Add-AppxPackage -Path <msix>`，随后确认 `Get-AppxPackage -Name Claude` 的版本等于目标版本。
6. 用户提供 `-MsixPath` 时，若 SHA-256 与已验证基线不同，必须显式加 `-AllowUnverified`，否则拒绝；并仍校验签名。非基线版本不会被自动模式说成“已汉化兼容”。

未以管理员身份运行时，`-Elevate` 会通过 UAC 重新启动脚本；UAC 被取消则不改任何文件。没有桌面自动化工具时，用户可改为手动安装，或由用户自己在管理员 PowerShell 中运行该命令。

`-DryRun` 只检查当前状态并打印将执行的动作，不下载、不停止进程、不安装。

手动安装官方版本（用户执行或确认）：

1. 从官方下载页 `https://claude.com/download` 获取安装包，或使用固定版本 MSIX。
2. 完全退出 Claude Desktop。
3. 在管理员 PowerShell 中执行 `Add-AppxPackage -Path "<path>\Claude-...msix"`（或用官方安装器）。
4. 重新启动 Claude Desktop，但先不要登录 Claude 账号（若目标是纯第三方 API 配置）。

## 4. 自动安装汉化补丁

在 Claude Desktop 基线版本安装并确认后运行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_zh_patch.ps1" -Elevate -AllowTakeOwnership
```

脚本行为：

1. 要求已安装的 Claude Desktop 版本等于 `known_good.json` 中的基线；否则要求显式 `-AllowUnverifiedVersion` 才继续（并提示可能不兼容）。
2. 若未提供 `-ArchivePath`/`-RepoDir`，下载 `https://github.com/javaht/claude-desktop-zh-cn/archive/refs/tags/1.4.39.zip` 到本机缓存；也可由用户提前提供本地压缩包或克隆目录。
3. 校验压缩包 SHA-256、关键文件（`scripts/install_windows.ps1`、`scripts/patch_claude_zh_cn.py`、`resources/release.json`）的 SHA-256；不匹配默认拒绝，除非用户显式 `-AllowArchiveHashMismatch` 且你已说明风险。
4. 设置 `CLAUDE_ZH_SKIP_UPDATE_CHECK=1`，以管理员身份运行汉化项目的 `scripts/install_windows.ps1 -Action install -Language zh-CN -AllowTakeOwnership`。
5. 安装器会备份被修改的原始应用资源，再修改 `app.asar`、`ion-dist.asar`、`Claude.exe`、必要时 `cowork-svc.exe`；成功后会启动 Claude Desktop。安装器自己的日志在解压目录的 `install-windows.log`。
6. 脚本检查安装后的 `zh-CN.json` 是否存在；建议再用界面确认中文。

重要风险与说明：

- 汉化补丁是 **非官方第三方修改**，会改写应用资源并使 `Claude.exe` 的 Authenticode 签名失效；它不上传账号数据。是否安装必须由用户明确同意。
- 非交互模式下，汉化安装器默认不接管 WindowsApps 目录所有权；`-AllowTakeOwnership` 会在必要时把目录所有者/权限改为管理员可写以完成安装。安装器提供备份与卸载恢复，但这属于对系统受保护目录的修改，必须事先披露并在计划中得到确认。
- 微软商店（Microsoft Store）版本受 Process Trust Label 保护，不能直接打补丁；请使用官网 MSIX。若本机是旧版 EXE 安装，先按官方文档移除旧版；本 Skill 不自动卸载它。
- 自动更新会覆盖汉化与本地补丁；第三方推理配置中已设置 `disableAutoUpdates: true` 保护当前状态。升级流程见 `references/troubleshooting.md`。

手动汉化（用户执行）：

1. 打开汉化项目 `https://github.com/javaht/claude-desktop-zh-cn`，下载与当前 Claude Desktop 版本兼容的发布版（当前已验证 `1.4.39`）。
2. 解压后运行 `install-windows.bat`，选择 `1` 安装中文补丁；按 UAC 提示授权；若系统提示接管目录权限，核对项目说明后确认。
3. 安装器完成后 Claude 会自动重启；若界面仍是英文，按项目说明在左下角账号菜单选择 Language → 简体中文；新版可能自动生效。
4. 回到 Agent，运行 `preflight.py` 确认 `zh_cn_resource_present` 与 locale；如果安装失败，按汉化项目 README 恢复原版（重新运行入口选 `2` 或重装 Claude Desktop）。

## 5. 验证安装

```powershell
python "<skill>\scripts\preflight.py" --providers "<selected>" --json
```

关注：

- `claude_desktop.version`、`version_matches_known_good`、`legacy_exe_dir_exists`；
- `localization.zh_cn_resource_present`、`zh_cn_backups_count`、`locale`；
- `auto_chip_state`（仅作可选外观补丁的识别，不是汉化或 Auto 功能是否可用的判据）。

界面检查（手动或 computer-use）：

- 启动 Claude Desktop，界面应为简体中文；
- 设置/左侧导航/模型菜单没有明显英文残留（个别新文案可能仍是英文，属汉化词表尚未覆盖的已知缺口）；
- 汉化安装器的日志中可能有“Slash command gloss skipped”等非阻塞警告，不影响菜单、聊天、模型选择、五档与 Ultracode。

## 6. 可选：Auto 标签外观增强

20.3155.x 的 Code 界面会在当前权限模式为 Auto 时隐藏底栏模式标签。**Auto 模式本身仍然可用**（`+ → 权限模式` 可以选择自动，`autoModeEnabled: true` 也会让 Claude 标签页支持自动）。

曾经验证过一处本地前端修复：将 `ion-dist.asar` 中渲染条件 `f=u&&!d||(e.permissionModeShown??l?.mode)==="auto"` 改为 `f=u&&!d||!1`，并同步 `Claude.exe` 中内嵌的 ASAR 头哈希。这会进一步修改应用二进制并影响完整性校验；**本 Skill v0.1 不自动应用它**，只在 `references/troubleshooting.md` 说明可选的备份/检查思路。不要为了这个外观标签而误以为接入失败，也不要未经用户明确同意尝试二进制补丁。

## 7. 卸载汉化 / 回退 Claude Desktop

卸载汉化（停止 Claude 后，管理员）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_zh_patch.ps1" -Action uninstall -Elevate
```

- 汉化安装器的卸载会用备份还原应用资源并恢复用户语言设置，可能重启 Claude。
- 本 Skill 的配置回退见 `references/troubleshooting.md` 与 `scripts/rollback.ps1`；它不会自动卸载 Claude Desktop，也不会删除用户的会话/插件数据。

如果自动安装/汉化本身失败：

- 安装 Claude 失败：没有改动旧应用（或旧版本仍在）；根据脚本错误检查网络、MSI/MSIX 安装策略、签名与 UAC；可改用手动安装。
- 汉化失败：不要反复强制写入；保留安装器日志与 `preflight.py --json` 输出，尝试卸载汉化或重装官方基线 MSIX 恢复原版；用户数据保留在 Claude 的 `Claude-3p` 数据目录。

安全与分发：

- 不随本 Skill 分发 Claude Desktop 安装包或汉化包；只引用官方/上游来源并在下载后校验。
- 不引导用户从第三方镜像下载 Claude；固定版本 MSIX 使用官方下载域名。
- 代理/网关出站仅绑定 `127.0.0.1`，不要暴露到公网。
