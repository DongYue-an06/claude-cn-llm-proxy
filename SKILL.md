---
name: claude-cn-llm-proxy
description: "克劳德接入国模：为 Windows 上的 Claude Desktop 安装/汉化，并按用户所选接入 DeepSeek、Kimi、Qwen（千问）等国产模型的本地 LiteLLM 网关，配置 1M、五档思考、自动模式、Ultracode、自动压缩与费用显示，并做分阶段验收与回退。适用于“帮我安装claude桌面版然后接入xxx”“帮我安装克劳德桌面版并接入 deepseek/kimi/qwen”“给 Claude 加一个国产模型”“验证/诊断/修复/回滚 Claude 接国产模型”等请求。先只读预检并确认，分阶段执行，不是一键静默安装。"
user-invocable: true
---

# 克劳德接入国模（claude-cn-llm-proxy）

## 0. 何时启动

只要用户明确要求：安装或汉化 Claude Desktop、接入 DeepSeek/Kimi/Qwen（千问）等国产模型、给现有 Claude 增加/移除模型厂商、验证或修复这些配置、回退此前的改动——加载本 Skill 并按其流程执行。

触发口令示例（自然语言即可）：
- “帮我安装 claude 桌面版然后接入 deepseek”
- “帮我安装克劳德桌面版，接入 kimi 和千问”
- “给我现在这个 Claude 加一个 Qwen”
- “验证一下 Claude 接的 DeepSeek 是否正常”
- “把 Claude 的国产模型配置回滚到之前”

也可以由用户输入 `/claude-cn-llm-proxy` 显式调用。

**重要：** 本 Skill 对模型可见，是为了让一句自然语言口令能自动加载它；但**第一句话不是变更授权**。任何写入、安装、修改配置或付费调用之前，都先完成第 2 节的只读预检和计划确认。

## 1. 铁律（先读，任何阶段都不可跳过）

1. **Windows 优先。** 当前版本只支持 Windows 10 build 19041+ / Windows 11 x64；macOS、Linux、Claude Code 独立安装不在本版本范围。不要假装支持。
2. **先只读预检，再确认，再变更。** 首轮只运行 `preflight.py` 等只读检查，展示计划并等待用户确认。用户没有明确确认前，不安装、不写文件、不启动网关、不发付费请求。
3. **密钥永远不在聊天里。** 绝不要求用户把 API Key 发到对话里，也绝不在回复、日志、报告里打印 Key 值。缺失的 Key 只能让用户在可见终端里运行 `setup-secrets.ps1`（输入被隐藏）或自行设置环境变量。`providers.env` 只保存于本机并限制 ACL。
4. **每个变更阶段前先备份。** 首次变更前运行 `state.py backup`；应用桌面/用户设置前再备份一次。备份目录可能含密钥，必须留在本机、不得提交。
5. **不做一键全自动。** 阶段之间有检查点；失败就停下，不绕过错误、不吞掉权限/UAC 提示、不擅自降级或强制覆盖。
6. **自动/手动只影响 Claude Desktop 与汉化补丁的下载安装。** 自动模式（推荐）= 自动下载并安装 Claude Desktop 与汉化插件；手动模式 = 给出官方链接和步骤，由用户安装，随后由你验证并继续网关/接入/验收。两种模式都只使用经过校验的版本；自动模式失败可退回手动。
7. **版本保护。** 自动模式使用 `scripts/known_good.json` 中已验证的 Claude Desktop 与汉化补丁版本。若本机 Claude Desktop 比已验证版本更新，自动模式拒绝自动降级；提示用户选择手动模式并先核对汉化兼容性。若用户手动提供其它 MSIX 或补丁包，只有显式传入 `-AllowUnverified` / `-AllowArchiveHashMismatch` 才继续，并说明风险。
8. **不谎报验证。** 只报告实际做过的检查；把“官方不支持”“Desktop 未透传”“工具间接可用”“未验证”分开写。基础验收通过不等于“所有上层功能全部验证”。
9. **可选增强不默认应用。** 旧版 Claude Desktop 的底栏 Auto 标签外观修复属于额外的本机前端补丁，本版本不自动应用；`autoModeEnabled: true` 仍会开启 Auto 能力。详见 `references/troubleshooting.md`。
10. **开放 WebFetch 出站是默认行为，但必须披露。** 为匹配已验证的完整体验，生成的配置默认设置 `coworkEgressAllowedHosts: ["*"]` 与 `skipWebFetchPreflight: true`，使 Code 的 WebFetch 可访问公开网页，同时也会放宽 Code 沙箱出站。用户不希望这样时加 `generate_desktop_config.py --restrict-egress` 并在计划中说明。不得静默开启遥测关闭；`--disable-telemetry` 仅在用户明确要求时使用。
11. **先保留现有配置。** 新增厂商时，最终厂商集合默认为“现有 ∪ 用户指定”；除非用户明确说“只要/替换/移除”，不要丢掉已有厂商。`setup_gateway.py` 在检测到会移除现有厂商时会拒绝，除非传 `--replace-existing`。用户设置中只替换本 Skill 拥有的模型别名，不动其它插件、设置与价格覆盖。
12. **用户的数据与正在使用的窗口优先。** 进行 Claude 安装/汉化/导入等需要退出或操作应用前，先说明会短暂关闭 Claude；不要删除用户会话或未保存文件。不要读取无关私人会话内容；验收证据只统计测试所需字段。

## 2. 阶段 0：只读预检与确认

用当前可用的 shell 工具运行（`<skill>` 指加载 Skill 时报告的基目录）：

```powershell
python "<skill>\scripts\preflight.py" --providers "deepseek,kimi,qwen" --json
```

- 把 `--providers` 换成能从用户口令中解析出的厂商。支持的显示/别名：DeepSeek（deepseek/深度求索）、Kimi（kimi/moonshot/月之暗面）、Qwen（qwen/千问/通义/通义千问）。无法判断时只问一个问题：“要接入 DeepSeek、Kimi、Qwen 中的哪些？可以只选一个或多个。”
- 读预检结果中的 `claude_desktop`、`localization`、`gateway`、`desktop_3p`、`user_settings`、`recommendations`。不要向用户复述密钥值（预检本来也不含）。
- 解析意图：`install`（首次安装/完整接入）、`add-provider`（给现有配置加厂商）、`verify`（只验证）、`repair`（修复）、`rollback`（回退）。用户只说“安装并接入”时按 `install`。
- 确定最终厂商集合：已有网关/3P 配置中的厂商 ∪ 本次指定厂商（除非用户明确要求替换）。只接入用户选中的厂商，不要自作主张安装全部。
- 计算所选厂商的模型列表与默认验收范围。

向用户展示一屏简明计划，至少包含：

- 当前状态（Claude Desktop 是否已安装/版本/是否已有汉化；网关/模型/配置概况）。
- 将安装或变更什么：Claude Desktop 基线版本、汉化补丁；所选厂商及模型；本地网关地址 `http://127.0.0.1:4000`；后续要导入的桌面配置；用户设置/自动压缩。
- 安装方式：**自动（推荐）**（自动下载安装 Claude Desktop 与汉化，需要 UAC 管理员确认）或 **手动**（给官方链接/步骤，用户安装后由我验证）。
- 默认验收：基础/混合验收（健康检查、模型路由、真实小请求、界面冒烟）；可选深度验收；说明会产生少量 API 用量。
- 默认开放 WebFetch 出站（第 1 节第 10 条），以及只在用户要求时应用遥测关闭。
- 版本/兼容性警告（如本机 Claude 版本不是已验证基线）。

然后只问一次确认：

> 回复“确认”即按 **自动（推荐）** 开始；想改为手动安装，或调整厂商/模型/验收范围，请直接说。

**在用户确认之前，只允许运行只读脚本**（`preflight.py`、`probe_gateway.py` 不带 `--live`；不要运行 `state.py backup` 之外任何写入命令；备份可在确认后进行）。

> 一句口令的体验：用户的一句话 → Skill 自动加载 → 预检 → 这一屏计划 → 一次“确认”。之后默认无需再逐步选择，除非出现需要用户亲自完成的动作（输入 Key、批准 UAC、完成手动安装或手动导入配置）。

## 3. 阶段 1：备份与密钥准备

1. 用户确认后，先备份：

```powershell
python "<skill>\scripts\state.py" backup --label pre-setup --json
```

记下返回的 `backup_dir`（后续回退与报告要用）。若备份失败，停止，不要继续修改。

2. 检查密钥存在性：预检的 `gateway.required_keys` / `master_key_present` 只显示“有/缺”。只针对本次选中的厂商。
3. 有缺失的 Key 时，**不要在对话里索要 Key 值**。让用户在可见的 PowerShell/终端中亲自运行（输入隐藏）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\setup-secrets.ps1" -Providers "deepseek,kimi,qwen"
```

- 说明：脚本会提示输入所选厂商的 Key，隐藏输入；缺失的本地网关主 Key 会随机生成并显示为“generated”。已有的 Key 默认保留，除非用户加 `-Force`。
- Qwen 默认使用按量付费端点；Token Plan 使用不同端点与 `sk-sp-` Key，需让用户在 `api_bases.json` 或环境变量中覆盖端点（见 `references/gateway.md`）。
- 如果当前 Agent 宿主有可见终端/桌面工具，可代为打开终端窗口运行该命令；但不要试图通过对话消息收集 Key。用户完成后再回到流程。
- 运行 `preflight.py` 确认所选 Key 已存在（仍然只看存在性）。

## 4. 阶段 2：安装 Claude Desktop 与汉化补丁

### 自动模式（推荐）

先告诉用户将出现 UAC 提示，需要同意；如取消则不会继续修改。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_claude.ps1" -Elevate
```

- 脚本下载并使用 `known_good.json` 中固定的官方 Claude Desktop 20.3155.2.0 MSIX，校验 SHA-256 与 Authenticode 签名，再用 `Add-AppxPackage` 安装。已安装同版本时是幂等空操作；若本机版本更新则默认拒绝自动降级。
- 若脚本返回失败：停止，保留错误信息，提供手动回退；不要强行覆盖。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_zh_patch.ps1" -Elevate -AllowTakeOwnership
```

- 脚本下载/使用 `javaht/claude-desktop-zh-cn` 的已固定版本（当前 `1.4.39`），校验压缩包 SHA-256 与关键安装文件哈希，再以管理员身份运行官方汉化安装器 `-Action install -Language zh-CN -AllowTakeOwnership`。
- `-AllowTakeOwnership` 会在必要时接管 WindowsApps 应用目录写入权限（官方汉化安装器行为）；这是可逆风险操作，必须在计划里说明。若用户拒绝接管权限，改用手动模式或让用户按补丁项目 README 自行安装。
- 安装完成后，汉化安装器可能重新打开 Claude；正常现象。

### 手动模式

读取 `references/install.md` 的“手动安装”部分，向用户给出：
- 官方下载页 `https://claude.com/download`（或固定版本 MSIX 链接）；
- 汉化项目 `https://github.com/javaht/claude-desktop-zh-cn` 的版本与安装步骤；
- 需要用户完成后回复“已完成”。随后运行 `preflight.py` 检查版本、`zh-CN.json` 资源与 locale；不匹配则说明并让用户修正。
- 手动模式下载的其它 Claude 版本若与本 Skill 基线不同，需提醒“汉化兼容性未验证”；在得到用户确认后可继续非汉化部分，但不要把未验证版本宣称为已验收。

阶段完成判据：`preflight.py` 中 `claude_desktop.version_matches_known_good`（或用户确认的非基线版本）与 `localization.zh_cn_resource_present` 满足预期；否则停下。

## 5. 阶段 3：本地网关与所选厂商

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_gateway.ps1" -Providers "deepseek,kimi,qwen"
```

- 脚本先调用 `setup_gateway.py` 按 `scripts/providers.json` 生成 `config.yaml`、`start-gateway.ps1`、`stop-gateway.ps1`（以及 Qwen 时的 `qwen_compat_hook.py`）；不写入密钥值。
- 若缺少 `uv`，脚本会提示安装（`winget install --id=astral-sh.uv -e`）或以 `py -3.12` 回退；这是网关依赖，未获用户同意前不要自行安装系统软件。若用户已有可用 `gateway\.venv` 可跳过安装。
- 脚本会创建 Python 3.12 `.venv` 并安装固定版本 `litellm[proxy]==1.116.0`（首次可能需要几分钟），然后启动网关、等待 `/health/liveliness` 为 200、注册当前用户登录自启任务 `ClaudeLocalModelGateway`（可用 `-SkipTask`、`-NoStart`、`-SkipVenv` 精确控制），最后做只读基础 probe。
- 如脚本报告 key 缺失，回到阶段 1 让用户运行 `setup-secrets.ps1`，再重新运行本阶段。
- **Qwen 特殊要求**：Qwen 路由必须是通用 `anthropic/qwen4-max` / `anthropic/qwen3.8-flash`，并加载 `qwen_compat_hook.proxy_handler_instance`；它只给 `claude-q1/q2`（及 `[1m]`）的 `system` 前置 `x-anthropic-billing-header: cc_entrypoint=cli;`。不要让 Qwen 走 LiteLLM `dashscope/` 路由，也不要用 HTTP 头代替 system 标记，否则服务端 web_search 不生效。详见 `references/providers.md`。
- 其它厂商接入（GLM、MiniMax 等）不在 v0.1 的自动脚本里；按 `references/providers.md` 的适配清单扩展 `providers.json` 并重新验证，不要直接照搬这三家。

阶段完成判据：`probe_gateway.py --providers <选中的>` 基础探测 `ok=true`（health 200，所有预期 base 与 `[1m]` 路由存在）；否则查看日志并停下。

## 6. 阶段 4：生成并导入 Claude Desktop 第三方推理配置

1. 再备份一次（桌面配置/设置阶段前）：

```powershell
python "<skill>\scripts\state.py" backup --label pre-desktop-config --json
```

2. 生成官方可导入的 JSON：

```powershell
python "<skill>\scripts\generate_desktop_config.py" --providers "deepseek,kimi,qwen" --json
```

- 输出：`%LOCALAPPDATA%\ClaudeLauncher\import\export-config.json`（含本地网关 Key 的明文，供官方导入对话框使用，**只留在本机**）、`export-config.redacted.json`（可审阅/可报告）、`desktop-config-summary.json`。
- 它会按所选厂商写入模型别名、1M 标记、最大 effort、自动压缩、价格估算、`autoModeEnabled`、`disableAutoUpdates`、`deploymentMode: 3p`、`inferenceProvider: gateway` 等；保留已有配置中的非本 Skill 模型/价格/其它字段。
- 默认开放 WebFetch 出站；用户如果不接受，加 `--restrict-egress` 重新生成。`--disable-telemetry` 仅在用户明确要求时使用。
- 绝不要把 `export-config.json` 贴进聊天或提交到版本库；导入成功后删除它。

3. **用 Claude Desktop 官方应用内配置窗口导入**（这是官方支持的本地配置路径；不要把 JSON 直接复制进 `configLibrary`，更不要跨设备/账户复制 `configLibrary`）。使用当前宿主的 computer-use/桌面工具执行；如果没有，就按下面步骤让用户手动完成并确认。

**已在已有 3P 配置的机器上实测的路径**（2026-12-31，Claude Desktop 20.3155.2.0 中文界面）：
  1. 打开 Claude Desktop。左下角账户菜单 → **配置**（英文界面对应 **Setup**）打开配置窗口。
  2. 配置窗口右上角的配置选择器 → **导入配置…**（Import configuration…），选中 `export-config.json`。弹出命名框后输入临时配置名（例如 `skill-import-test`）→ **导入配置**。
  3. 导入后配置选择器会切到新配置，但**尚未生效**；此时 Key 已被应用以密封形式保存到 `configLibrary`（不是明文），`appliedId` 仍是原配置。点击窗口底部 **应用更改**（Apply Changes）→ 提示“重新启动 Claude？”→ **立即重新启动**（Relaunch now）。
  4. 重启后才会切到新配置（`appliedId` 变为新配置）。校验：`preflight.py --providers ... --json` 应显示 `desktop_3p.config_exists=true`、`key_state="sealed"`、网关 URL 为 `http://127.0.0.1:4000`、所选模型齐全；应用主日志应出现 `ConfigHealth ... provider_answered_a_test`（路径通常为 `%LOCALAPPDATA%\Claude-3p\logs\main.log`；若在普通 Claude 数据目录，见 `%LOCALAPPDATA%\Claude\logs\main.log`）。
  5. 若重启后出现登录方式选择，选第三方推理/3P 入口（配置里已设 `deploymentMode: 3p` 时通常直接进入；此分支未在全新环境实测）。
  6. 验证通过后，可在配置选择器中切回原配置（如 Default）→ 应用更改 → 重启，并删除临时测试配置；随后立即删除 `export-config.json`（确认已密封保存后）。如导入失败，保持在配置窗口记录错误，必要时用阶段 1 备份回退，或改用手动导入/手动配置。

**全新环境 / 账户菜单没有“配置（Setup）”入口时**（以下为官方文档流程；本版尚未在全新环境重复实测）：在登录/启动界面的左上角应用菜单（☰）→ **Help → Troubleshooting → Enable Developer Mode**（帮助 → 故障排除 → 启用开发者模式），再 ☰ → **Developer → Configure Third-Party Inference…** 打开配置窗口，然后按上面的第 2–4 步导入、应用并重启。

**导入配置属于敏感操作**：窗口会显示本地网关 Key。不要在截图/报告中暴露该值；截图前如可能，遮住 Key 字段或只截取模型列表/状态部分。用户手动完成时，只需其确认结果，不要索取 Key。

## 7. 阶段 5：用户设置、自动压缩与价格显示

```powershell
python "<skill>\scripts\configure_user_settings.py" --providers "deepseek,kimi,qwen" --apply-feature-defaults --json
```

- 默认应用的功能默认值（仅在用户确认“完全体/最高可用功能”时）：`enableWorkflows: true`、`language: "chinese"`、`idleCompaction: false`。如果用户只想接入模型、不改这些，请去掉 `--apply-feature-defaults`；不要擅自覆盖用户明确拒绝的设置。
- 为所选模型写入 `.claude/settings.json` 的 `modelSettings.<alias>.autoCompactWindow`：DeepSeek/Kimi 1,000,000；Qwen4-Max / Qwen3.8-Flash 983,616（Qwen 思考模式官方最大输入）。
- 若 `C:\Program Files\ClaudeCode\managed-settings.json` 存在且可写，会合并所选模型的价格覆盖（不影响其它覆盖）；不可写时只警告，不失败。`--skip-managed` 可跳过机器级价格。
- 脚本自己会备份 `settings.json` 与 `managed-settings.json`，并保留无关插件/键。

阶段完成判据：`preflight.py --providers <选中的> --json` 的 `user_settings.owned_model_settings` 与 `managed_settings.owned_overrides` 符合预期；否则说明未完成部分。

## 8. 阶段 6：混合验收、报告与收尾

### 默认（标准混合验收，已包含在确认的计划里）

1. 保存预检与网关探测结果并运行**极短的真实调用**（每个所选模型一条“只回复：OK”，会产生很小的付费 token；若用户在确认时明确拒绝付费测试，则跳过 `--live` 并在报告标注）：

```powershell
python "<skill>\scripts\preflight.py" --providers "deepseek,kimi,qwen" --json > "<run>\preflight.json"
python "<skill>\scripts\probe_gateway.py" --providers "deepseek,kimi,qwen" --live --json > "<run>\probe.json"
```
（在 PowerShell 5.1 中重定向 UTF-8 时请使用 `Out-File -Encoding utf8` 或让脚本输出到文件；以实际可用方法为准。）

2. 用 computer-use/桌面工具做**关键界面冒烟**（如果宿主没有桌面工具，则给用户一个简短勾选清单并请其确认）：
   - Claude Desktop 正常启动，界面为简体中文（汉化成功）。
   - 模型选择器列出本次所选厂商的模型（例如 DeepSeek Flash / DeepSeek Pro / Kimi K3.1 Pro / Kimi K3.2 Flash / Qwen4-Max / Qwen3.8-Flash 中已选的那些）。
   - 任选一个已选模型，打开“思考深度”能看到五档（低/中/高/额外/最高）与 Ultracode 开关；关闭菜单。
   - 在 Code 标签页任选一个已选模型发送一条极短消息（如“只回复：收到”）并得到回复；确认底部显示模型标签与“自动”。（若 Auto 标签因版本默认隐藏，确认 `+ → 权限模式` 有自动；详见 `references/troubleshooting.md`，不要因此判定接入失败。）
   - 这一步只做冒烟；不要为了冒烟跑 1M 压测或昂贵的图像/视频矩阵。

3. 可选深度验收（用户明确要求“全面验证/全功能验收”时）：按 `references/verification.md` 的清单与素材逐项测试——五档思考逐档发送（用会话 JSONL 核对 effort）、缓存同档后续轮命中、图片/文本文件/PDF/视频边界、代理工具、WebSearch/WebFetch（检查真实链接）、各模型差异（DeepSeek Pro 纯文本、Kimi Messages 仅图片块、Qwen 服务端搜索标记）；用 `scripts/verify_evidence.py` 汇总证据。不要默认做深度测试或接近 1M 的输入。

4. 生成报告：

```powershell
python "<skill>\scripts\build_report.py" --preflight "<run>\preflight.json" --probe "<run>\probe.json" --providers "deepseek,kimi,qwen" --mode standard --out "<run>\setup-report.md"
```
（深度验收可加 `--evidence` 与 `--mode deep`。）报告默认脱敏 `%USERPROFILE%` 路径，不含 Key 值；不要手动把 Key 或完整私人会话内容加入报告。`<run>` 可选 `%LOCALAPPDATA%\ClaudeLauncher\verification\<timestamp>\` 之类的本机目录。

5. 收尾：
   - 删除 `%LOCALAPPDATA%\ClaudeLauncher\import\export-config.json`（仅在本机成功导入后删除；`export-config.redacted.json` 可留作审计）。
   - 不删除用户原有的 Claude 会话/插件/设置；只清理本次测试产生、且你明确登记过的临时文件。
   - 运行一次最终 `preflight.py --providers ...`；向用户报告：成功项、未验证/不支持的项、备份路径、回退方法、报告路径、下一步使用方式（打开 Claude，在模型菜单选择对应模型）。
   - 若最终检查失败，不要宣布成功；保存错误，给出回退命令。

### 混合验收的最小可信度标准

- 网关探测：health 200；模型列表包含所有预期 base 与 `[1m]`；`--live` 每个所选模型 HTTP 200。
- 3P 配置：已应用、key 已密封、网关 URL 正确、模型列表包含所选模型；`ConfigHealth` 为 `provider_answered_a_test`。
- 中文资源存在且界面为中文（按实际查看/用户确认记录）。
- 模型菜单能看到所选模型、五档与 Ultracode，且至少一条界面消息成功返回。
- 对未执行项目（深度多模态、搜索真实链接、近 1M、严格 JSON Schema、并行工具、MCP、Ultracode 工作流等）明确写“未验证”，不要用“应该可以”替代。

## 9. 失败、回退与权限等待

- **UAC 被取消/权限不足**：脚本不会写入；告诉用户如何以管理员重试或改用手动模式。
- **汉化补丁失败**：立即停；参考 `references/install.md` 的恢复步骤（官方汉化安装器 `-Action uninstall`，或从应用备份/系统重装恢复）。不要反复重试或强行写入。
- **网关配置/启动失败**：查看 `%LOCALAPPDATA%\ClaudeLauncher\gateway\logs\` 最新日志与 `--help`/脚本错误；不得把日志中可能出现的请求内容/密钥复制到公开报告。修复后重跑阶段 3；若改坏了配置，用备份回退。
- **3P 导入失败**：保留配置窗口错误；重新检查 `export-config.json` 是否为目标版本支持的键；必要时回退备份，或让用户在自己的 Claude Desktop 中手动导入/配置；不要直接改写 `configLibrary` 绕过官方导入（尤其跨设备/账户会触发“无法读取已保存密钥”）。
- **模型/搜索失败**：DeepSeek Pro 不处理图片、Kimi/Qwen 的桌面附件边界等属于预期能力边界，不是配置故障；Qwen 搜索不返回真实链接时才检查 `qwen_compat_hook.py` / `callbacks` / 路由是否为 `anthropic/`，并参考 `references/providers.md`。
- **回退命令**（需要用户确认；会停止 Claude 与网关并恢复本 Skill 改动过的配置）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\rollback.ps1" -BackupDir "<backup_dir>" -StopProcesses -RestartGateway
```

  汉化卸载另需：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_zh_patch.ps1" -Action uninstall -Elevate
```

  回退完成后手动重启 Claude Desktop。回退不会自动卸载 Claude Desktop 本身；如确实要卸载，让用户在 Windows“设置 → 应用”中自行操作，不要替用户静默卸载。

## 10. 权限等待与宿主适配

- Auto 模式下首次使用某些工具（Bash/Write/WebSearch/WebFetch 等）时，Claude Desktop 仍可能弹出“Needs your answer”提示；这属于宿主权限交互。按界面提示让用户确认或交互，不要绕过、不要修改权限策略来“消掉”提示。
- 如果当前宿主没有桌面控制/截图工具：跳过自动 UI 步骤，改用清单让用户查看/操作并确认；脚本与基础/网关验收仍可自动执行。不要假装做了界面验证。
- 本 Skill 面向 Windows 的 DSH 首发；豆包/WorkBuddy 等宿主后续适配。脚本保持 PowerShell/Python 实现，参考资料按宿主无关方式书写；新宿主只需增加对应的 UI 操作指引与 Skill 包装，不改动厂商矩阵的核心知识。
- 保持最小足迹：不读取无关会话内容，不在公开报告里写本机用户名、个人路径或密钥，不修改与任务无关的系统设置。

## 11. 参考文件（按需加载）

| 文件 | 内容 |
|---|---|
| `references/install.md` | Claude Desktop 版本选择、自动/手动安装、汉化补丁、UAC、安全与回退、已验证基线 |
| `references/gateway.md` | LiteLLM 网关安装、providers.env、ACL、路由生成、登录自启、端点覆盖、Qwen 钩子、回退 |
| `references/providers.md` | DeepSeek/Kimi/Qwen 官方能力矩阵、Desktop 多模态边界、effort 映射、缓存/费用、已知坑、新厂商接入模板 |
| `references/verification.md` | 混合验收矩阵、口令测试、五档/缓存证据、界面与 API 检查、报告与未验证边界 |
| `references/troubleshooting.md` | 常见故障、Auto 标签外观增强（可选、手动）、版本升级后重打补丁、Qwen 搜索无真实结果、权限提示 |
| `references/portability.md` | 未来豆包/WorkBuddy 等宿主的适配方式与脚本接口约定 |

脚本入口：

| 脚本 | 作用 |
|---|---|
| `scripts/preflight.py` | **只读**环境预检与建议 |
| `scripts/setup-secrets.ps1` | 在可见终端中隐藏输入所选厂商 Key + 生成本地网关主 Key |
| `scripts/install_claude.ps1` | 自动下载/校验/安装固定版本 Claude Desktop MSIX |
| `scripts/install_zh_patch.ps1` | 自动下载/校验/执行汉化补丁（也可卸载） |
| `scripts/setup_gateway.py` | 按所选厂商生成网关配置与启动模板 |
| `scripts/install_gateway.ps1` | 生成配置、安装 LiteLLM venv、启动网关、注册任务、基础探测 |
| `scripts/generate_desktop_config.py` | 生成官方可导入的 3P JSON（含明文 Key 的私有文件 + 脱敏副本） |
| `scripts/configure_user_settings.py` | 合并自动压缩/功能默认值/价格覆盖 |
| `scripts/probe_gateway.py` | 健康、模型路由与可选极小真实调用 / Qwen 搜索标记探测 |
| `scripts/verify_evidence.py` | 从 Claude 会话 JSONL 汇总模型/档位/工具/真实链接/缓存证据 |
| `scripts/build_report.py` | 生成脱敏 Markdown 报告 |
| `scripts/state.py` | 备份/恢复配置（含敏感文件，ACL 保护） |
| `scripts/rollback.ps1` | 停止相关进程并回退配置，可选重启网关 |
