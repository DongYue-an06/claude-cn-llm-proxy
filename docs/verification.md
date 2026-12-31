# v0.1 验证记录

记录日期：2026-12-31（Asia/Shanghai）。本文件只记录可复核的结果与未验证边界；不包含 API Key、用户名或私人会话内容。

## 1. 环境与基线

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows 11 x64，管理员账户 |
| 首发宿主 | DSH 用户级 Skill：`%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy` |
| Claude Desktop | `20.3155.2.0`，包 `Claude_20.3155.2.0_x64__pzs8sxrjxfjjc` |
| 汉化补丁 | `javaht/claude-desktop-zh-cn` `1.4.39`（界面为简体中文） |
| 本地网关 | LiteLLM `1.116.0`，Python `3.12.16`（uv venv），监听 `127.0.0.1:4000` |
| 厂商路由 | DeepSeek Flash/Pro、Kimi K3.1 Pro/K3.2 Flash、Qwen4-Max/Qwen3.8-Flash；base 与 `[1m]` 共 12 条 |

## 2. 自动化检查

在仓库根目录运行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests\run_checks.ps1
```

结果：

- Python 单元测试：**12/12 通过**（`unittest`，不消耗 API 额度）。
- PowerShell 5.1 语法检查：5 个脚本与启动模板通过。
- `install_claude.ps1 -DryRun`：检测到基线版本已安装，按幂等路径退出 0。
- `install_zh_patch.ps1 -DryRun`：版本/目标/参数检查通过，退出 0；未在本次检查中下载或重打汉化。
- `install_gateway.ps1 -DryRun`：退出 0，未写文件。
- 临时目录沙箱：`setup_secrets.ps1 -FromEnv -NoAcl` 用 dummy Key 写入并确认输出不含 Key 值；随后 `install_gateway.ps1 -SkipVenv -NoStart -SkipTask -SkipProbe` 成功生成配置、启动/停止脚本与清单，不触碰真实网关。
- 将同一套检查在用户级安装副本上再次运行，全部通过。
- 单元测试覆盖：清单与别名、Qwen 钩子幂等与工具保留、网关配置生成与拒绝丢失已有厂商、3P 导入配置生成/脱敏/限制出站、用户与机器设置合并、备份恢复、证据解析、报告生成、模拟网关探测、预检不泄露 Key。

## 3. DSH 发现、加载与安装副本

- 复制到 `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy` 后，DSH 可用 Skill 列表中出现了 `claude-cn-llm-proxy`，描述包含“帮我安装…接入…”等触发语句。
- 调用 Skill 加载成功；返回的 base directory 指向该用户级目录。
- `SKILL.md` 未设置 `disable-model-invocation`，并设置了 `user-invocable: true`，因此既允许模型在自然语言请求下加载，也保留 `/claude-cn-llm-proxy` 显式入口。
- 仓库与安装副本逐文件 SHA-256 比对一致（排除 Python 缓存）。
- 在安装副本上运行 `scripts/preflight.py --providers deepseek,kimi,qwen --json`：版本匹配，`zh-CN` 资源存在，网关健康，6 个 3P 模型齐全，`recommendations` 为空。
- 在安装副本上运行 `scripts/probe_gateway.py --providers deepseek,kimi,qwen`：健康检查 HTTP 200，`/v1/models` 找到 12 条路由，无缺失。

**边界**：本次确认了 DSH 的目录发现、frontmatter 与 Skill 加载；没有另开一轮全新会话，仅用一句自然语言口令完成完整安装流程的自动化测试（当前机器已经配置完毕，不应为测试而重装）。

## 4. 官方应用内 3P 导入实测

这是 v0.1 最关键的可行性验证。当前机器原本已有一份生效的 3P 配置；测试使用 `generate_desktop_config.py` 基于现有配置生成官方导入 JSON，除把已密封的 Key 替换为官方导入所需的本地明文主 Key 外，与当前生效配置逐字段一致。测试前运行 `state.py backup --label pre-skill-ui-import`，生成 11 个文件的本地备份（含敏感文件，已限制 ACL，不随仓库分发）。

实际步骤与观察：

1. 打开 Claude Desktop（`20.3155.2.0`，中文界面，已有 3P 配置）。左下角账户菜单中有“设置、语言、配置、帮助、退出登录”。
2. 点击账户菜单的 **配置**（英文界面为 Setup），打开第三方推理配置窗口。窗口右侧配置选择器当时显示 `Default`。
3. 配置选择器 → **导入配置…**，在文件对话框选择 `export-config.json`；出现“导入配置”命名框，命名为 `skill-import-test` 并确认。
4. 配置被导入为新配置（`skill-import-test`），选择器切换到它，但此时尚未应用：`configLibrary/_meta.json` 的 `appliedId` 仍是原 `Default` 配置的 UUID；新生成的配置文件已存在，Key 字段已是应用密封后的长字符串（不是明文）。配置选择器随后显示 `Default` 与 `skill-import-test` 两项。
5. 点击底部 **应用更改**，出现“重新启动 Claude？”确认，选择 **立即重新启动**。
6. 重启后 `appliedId` 指向新导入配置；`configLibrary` 中两份配置的 Key 均为密封形式；新生效配置含 6 个模型、12 条价格、`autoModeEnabled=true`、`inferenceGatewayBaseUrl=http://127.0.0.1:4000`。
7. 重启后的界面：模型选择器列出 **DeepSeek Flash、DeepSeek Pro、Kimi K3.1 Pro、Kimi K3.2 Flash、Qwen4-Max、Qwen3.8-Flash**；思考深度子菜单列出 **低、中、高、额外、最高** 五档，并有 **Ultracode** 复选框；权限模式显示 **自动**；默认模型为 DeepSeek Pro。
8. 发送“只回复：收到”并收到回复“收到”（应用显示约 42k 输入 token、2 输出 token，估算费用约 US$0.028；这是标准验收中一次极短的付费冒烟调用）。
9. 主日志 `%LOCALAPPDATA%\Claude-3p\logs\main.log` 在导入/重启后出现 `ConfigHealth recomputed { state: 'provider_answered_a_test', provider: 'gateway' }`。
10. 清理：在配置选择器中切回 `Default` → 应用更改 → 立即重新启动；确认 `appliedId` 恢复为测试前的值；删除临时配置 `skill-import-test`，确认 `configLibrary` 只余原 `Default` 配置与 `_meta.json`；删除 `%LOCALAPPDATA%\ClaudeLauncher\import\` 下生成的 `export-config.json`（含明文主 Key）、脱敏副本与摘要；删除 Python 缓存。

**额外的新配置生成校验**：为覆盖全新安装时“没有既有 3P 配置”的生成路径，使用空 existing 配置生成仅 17 个字段的 fresh JSON，并通过同一应用内导入流程导入为临时配置 `skill-fresh-schema-test`。应用接受该配置，无校验错误；`configLibrary` 中新配置文件的 Key 已密封，`appliedId` 仍为原 `Default`。未对这份 fresh 配置执行应用更改/重启或付费测试；随后删除该临时配置与导入文件，并确认 `configLibrary` 恢复为仅含原 `Default` 配置。

**边界**：此实测覆盖“已有 3P 配置 → 应用内导入 → 应用更改 → 重启 → 菜单与一次消息 → 清理”，并校验了无既有配置生成的 fresh JSON 可被应用导入。未在全新机器/登录界面起始、账户菜单没有“配置（Setup）”入口的情况下重复；该分支按官方文档写作 `Enable Developer Mode → Developer → Configure Third-Party Inference…`，本版保留为文档路径而非已实测路径。

## 5. 开发机历史功能验收（打包前）

在本 Skill 打包前，开发机已用同一基线完成 DeepSeek、Kimi、Qwen 六模型的多轮功能验收；完整报告保留在开发机本地 `verification/`，未提交到本仓库。结论提炼在 `references/providers.md` 与 `references/verification.md`，摘要如下：

- 六个模型的文本对话、代理工具调用（Read/Bash/Write）与真实工具结果回传通过。
- 五档思考在 Claude Desktop 请求中以 `output_config.effort` 的 `low/medium/high/xhigh/max` 透传。DeepSeek 的缓存写入 token 恒为 0；同档后续轮缓存命中 100%；Kimi 与 Qwen 也观察到缓存行为（Qwen 需注意其缓存统计口径）。
- 多模态边界：DeepSeek Flash、Kimi、Qwen 可读取原生图片块；DeepSeek Pro 为纯文本，图片位显示 `[Unsupported Image]`。Claude Desktop 当前只原生传图片块，PDF/视频走文件引用与工具读取。
- 联网搜索与 WebFetch：三个厂商均验证到真实链接；Qwen 需本 Skill 的 system 标记兼容钩子，否则服务端 `web_search` 不生效。
- 1M 路由、自动压缩窗口、自动模式、Ultracode 开关、费用估算显示已配置并检查。

这些是开发机历史结果；`tests/run_checks.ps1` 不需要也不会重跑完整的付费/多模态/网页验收。

## 6. 本次未验证

- 全新 Windows 虚拟机/另一台干净机器：MSIX 实际下载与安装、汉化实际下载与安装（本次仅 dry-run 与沙箱检查）、从登录页开始的首次 3P 导入入口、全新机器上的应用更改/重启、UAC 接受/取消分支。无既有配置生成的 fresh JSON 仅验证了“可被应用内导入”，未做应用/重启/消息测试。
- 非管理员账户、企业策略/MDM、系统代理与企业 TLS、离线安装、非默认端口。
- 手工安装模式全流程（由用户安装 Claude/汉化后，Agent 继续接入）。
- 接近 1M 的长输入压力、严格 JSON Schema、并行工具、MCP、Ultracode 大型工作流。
- 豆包、WorkBuddy 等其它宿主；GLM、MiniMax 等其它厂商；macOS/Linux；Claude Code 独立安装。
- 可选 Auto 底栏标签前端增强补丁（本 Skill 不自动应用，Auto 功能本身在配置中开启）。
- 尚未用真实用户口令在全新会话中走完整安装链路（只验证了目录发现、Skill 加载与全部只读/沙箱路径）。

后续若在干净环境重复验证，请保留脱敏后的 `preflight.json`、`probe.json`、报告与截图，并按 `SECURITY.md` 检查后再公开。
