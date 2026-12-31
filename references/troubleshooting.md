# 排障与可选增强

## 1. 先收集事实

```powershell
python "<skill>\scripts\preflight.py" --providers "<selected>" --json
python "<skill>\scripts\probe_gateway.py" --providers "<selected>" --json
```

把输出保存到临时 JSON（不要贴到公开渠道）；只截取必要字段与用户沟通。再看：

- 网关日志目录：`%LOCALAPPDATA%\ClaudeLauncher\gateway\logs\`；最新路径在 `gateway\gateway.logs`。
- Claude Desktop 主日志：通常 `%LOCALAPPDATA%\Claude-3p\logs\main.log`（普通模式可能为 `%LOCALAPPDATA%\Claude\logs\main.log`）。
- 安装日志：`%LOCALAPPDATA%\ClaudeLauncher\logs\install-claude-*.log`、`install-zh-*.log`、`install-litellm.log`。
- 备份：`%LOCALAPPDATA%\ClaudeLauncher\backups\skill-*`。

**隐私提醒**：日志与会话可能包含用户内容、路径或密钥（后者不应出现）；不要整段复制到公开报告。分享前脱敏。

## 2. 安装阶段

| 现象 | 可能原因与处理 |
| --- | --- |
| `install_claude.ps1` 报需要管理员 | 使用 `-Elevate` 同意 UAC；取消则无改动。不要绕过 UAC 直接写 WindowsApps。 |
| 版本比基线新，脚本拒绝降级 | 这是保护行为。选手动模式；先到汉化项目确认新版本是否已适配，再安装/重打汉化。不要自动降级。 |
| MSIX 下载失败/哈希不符 | 检查网络到 `downloads.claude.ai`；脚本会拒绝哈希不符的文件。手动从官方下载页获取后，用 `-MsixPath` 并确认哈希/签名；非基线版本需显式 `-AllowUnverified`。 |
| Add-AppxPackage 失败（如 0x80073CFF） | 检查系统策略“允许安装受信任的应用”、包是否损坏、是否需管理员；从“设置→应用”查看已有 Claude 版本；查看脚本日志。 |
| 旧版 EXE 安装存在 | 官方文档建议先按卸载步骤移除 `%LOCALAPPDATA%\AnthropicClaude` 与开始菜单快捷方式；本 Skill 不自动卸载，避免误删用户程序。 |
| 汉化安装器失败/无权限 | 确认 Claude 已完全退出；使用 `-Elevate -AllowTakeOwnership`；若用户拒绝接管所有权，走手动模式按补丁项目 README 操作。不要反复强写。 |
| 汉化后界面仍是英文 | 看 Claude 左下角账号菜单 → Language → 简体中文；确认 `zh-CN.json` 资源存在；重启应用。 |
| 安装后显示登录页/无法进入 3P | 先确认已通过官方导入流程应用 `export-config.json` 并重启；再检查预检中 `desktop_3p.inferenceProvider`、网关 URL、`key_state`。已有 3P 配置时：左下角账户菜单 → 配置（Setup）；全新登录界面时：左上角 ☰ → Help → Troubleshooting → Enable Developer Mode → Developer → Configure Third-Party Inference…。 |

## 3. 汉化与版本升级

- 升级 Claude Desktop、重装汉化或卸载汉化可能覆盖汉化与本地补丁；本 Skill 生成的配置会设置 `disableAutoUpdates: true` 以保护当前状态。
- 需要升级时：先确认汉化项目是否已支持目标 Claude 版本；备份；安装目标 MSIX；重新运行 `install_zh_patch.ps1`（或手动安装）；再跑预检与验收。升级后五档/Ultracode/模型菜单需要重新确认。
- 汉化安装器日志中的 `Slash command gloss skipped` 等警告属于非阻塞文案缺口，不影响菜单、中文主体、模型、档位、工具。
- 汉化安装器的备份在 Claude 应用资源目录的 `.zh-cn-backups\` 下；汉化卸载会使用这些备份。不要手动删除该目录，除非已保留其它恢复方案。

## 4. Auto 底栏标签（可选外观增强，不自动应用）

在 Claude Desktop 20.3155.x 中，Code 标签页在权限模式为 Auto 时会隐藏底栏的模式标签；**Auto 模式本身正常**。检查：

- Code 输入框 `+ → 权限模式` 中是否有“自动”，选择后是否生效；
- Claude 标签页的权限菜单是否提供自动/手动；
- 预检中 `desktop_3p.autoModeEnabled` 是否为 `true`。

如用户坚持要恢复底栏显示，这是一个额外的本机前端修改（非官方、版本强相关、会使签名/完整性相关状态进一步偏离官方）。它**不在本 Skill v0.2 的自动步骤里**，也不应默认执行。仅在用户明确要求、愿意承担升级后重打/回退成本时，参考旧版验证记录（本机备份中保存了修改前 `ion-dist.asar` 与 `Claude.exe`）谨慎处理：修改 `ion-dist.asar` 中 JS 渲染条件、更新 ASAR 头哈希并同步 `Claude.exe` 内嵌哈希，同时完整备份、校验应用能启动。升级或重装汉化后通常会覆盖该修改。不要把“标签不显示”当作接入失败，也不要为了标签破坏应用完整性。

## 5. 网关阶段

| 现象 | 处理 |
| --- | --- |
| 缺少 Key 报错 | 在可见终端运行 `setup-secrets.ps1 -Providers ...`；检查 `providers.env` 仅存在性。不要让用户把 Key 发给 Agent。 |
| `uv` 不存在 | 与用户确认后用 `winget install --id=astral-sh.uv -e` 安装，或使用已有 Python 3.12 的 `py -3.12 -m venv`；不要随意替换 Python 大版本。 |
| LiteLLM 安装失败 | 看 `install-litellm.log`；检查网络、代理、磁盘与 Python 版本（基线 3.12 / LiteLLM 1.116.0）。重试前确认没有损坏的 `.venv` 残留；必要时删掉 `.venv` 重装（先备份网关配置）。 |
| 端口 4000 已占用 | 先确认是否已有本网关实例；`stop-gateway.ps1` 只停止属于网关目录的进程。若被其它程序占用，用户需停止该程序或修改网关端口（同时要更新 export-config、生成脚本；更复杂，不在默认流程）。 |
| 健康检查失败 | 看 `logs/gateway-*.err.log` 与 `.out.log`；常见是配置解析、缺少 Key、模型名无效或依赖版本问题。尽量只截取错误摘要；不要把完整日志发给外部。 |
| `/v1/models` 缺路由 | 重新运行 `install_gateway.ps1` 或 `setup_gateway.py`；检查 `config.yaml`、`gateway.manifest.json`；确认没有在不支持的 provider 前缀上打转。 |
| `/v1/models` 里看到 12 条但 `probe` 说缺某条 | 检查该厂商的模型别名是否被意外改动；网关配置应与 `providers.json` 一致。 |
| 计划任务没有自动启动 | 检查 `Get-ScheduledTask -TaskName ClaudeLocalModelGateway`；任务以当前用户 Interactive 身份运行；首次登录后需等待几秒。未通过真实注销验证时，不承诺登录瞬间一定就绪；可手动 `start-gateway.ps1`。 |

## 6. 3P 配置导入与模型菜单

- **官方路径优先**：打开应用内配置窗口（已有 3P 配置时：左下角账户菜单 → **配置 / Setup**；全新登录界面按官方文档走 `Enable Developer Mode` → `Developer → Configure Third-Party Inference…`），通过配置选择器的 **导入配置… / Import configuration…** 导入 `export-config.json`，再 **应用更改 / Apply Changes** → **立即重新启动 / Relaunch now**。
- 不要直接把 JSON 复制进 `configLibrary`：官方说明本地 `configLibrary` 中的 Key 会按 OS 用户加密；把其它设备/账户的 `configLibrary` 复制过来会导致“无法读取已保存密钥”。在新设备上，用官方导入对话框（或手填）是正确路径。本机同用户回退备份可恢复原 `configLibrary`。
- 导入后 `key_state` 应为 `sealed`。2026-12-31 在 20.3155.2.0 实测：点“导入配置”并在命名框确认后，应用已把新配置的 Key 密封保存在 `configLibrary`，但此时尚未应用；点“应用更改”并重启后才切换 `appliedId`。若仍是 `plaintext`，可能还没经过应用保存，或导入了错误文件。
- 模型菜单没有新模型：确认导入的 `export-config.json` 含有对应 `inferenceModels`、已重启、`desktop_3p.models` 里有对应标签；若本机还有同名冲突配置/托管策略，检查 `%LOCALAPPDATA%\Claude-3p\configLibrary\_meta.json` 的 `appliedId` 与预检输出。
- 若 `ConfigHealth` 不是 `provider_answered_a_test`：先查网关 `/health/liveliness`、`/v1/models`、本地主 Key 是否与密封前一致（若轮换过主 Key，需重新导入配置）。
- 3P 模式登录选项：若重启后显示登录页，选择进入第三方推理/3P；不要用普通 Claude 账号登录来期待 3P 路由。
- `inferenceModels` 使用 `claude-*` 风格的别名是为了通过 Claude Desktop 校验并得到五档/Ultracode 行为；直接把 `deepseek-flash` 等原生 ID 写进选择器可能被视为非 Claude 路由。不要随意改这些别名。

## 7. 模型/搜索

- **Qwen 联网搜索没有真实结果**：
  1. 预检中 `gateway.qwen_hook_exists` 应为 true，`qwen_callback_configured` 应存在；
  2. 检查 `config.yaml` 中 `model: "anthropic/qwen..."`，而不是 `dashscope/...`；
  3. 确认不是只看界面“已搜索 1 次”——检查 WebSearch 工具 `tool_result` 是否含真实链接，或运行 `probe_gateway.py --live --qwen-search`；
  4. 若仍未通过，查看 Qwen 端点/Key 是否匹配（按量 vs Token Plan），并查看网关日志错误。
- **DeepSeek Pro 看不到图片**：官方纯文本模型的预期行为。需要视觉请选 DeepSeek Flash、Kimi 或 Qwen。
- **PDF/视频附件不生效**：Desktop 当前只传引用；不是安装失败。按 `references/providers.md` 边界与 `references/verification.md` 的测试方式验证工具读取/抽帧；Kimi 无原生 PDF/video 块，Qwen 官方块未被 Desktop 透传。
- **联网搜索/WebFetch 被权限卡住**：Auto 模式仍可能弹出 `Needs your answer`；按提示交互。不要修改用户权限偏好来“解决”。
- **缓存命中率波动**：DeepSeek 自动缓存 best-effort，换 effort、修改系统提示或上下文变化会导致冷缓存；同档后续轮才有参考意义。不要把界面估算当账单。

## 8. 回退

```powershell
# 先停止 Claude 与网关，再恢复配置（需要用户确认）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\rollback.ps1" -BackupDir "<backup_dir>" -StopProcesses -RestartGateway
# 如汉化需卸载
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_zh_patch.ps1" -Action uninstall -Elevate
```

- 恢复后重启 Claude Desktop，运行 `preflight.py` 核对。
- 回退只覆盖本 Skill 纳入备份的文件；不会删除用户会话、插件或 Claude 应用本身。
- 若备份目录遗失，可用主流程重新生成配置，或按 Claude Desktop 官方文档人工重置/重装；不要在未确认的情况下清理用户数据目录。
