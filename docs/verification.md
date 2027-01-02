# 验证记录

本文件记录各版本的实测结果与未验证边界；不包含 API Key、用户名或私人会话内容。

## v0.2.0 DSH Bundle 验证（2027-01-01）

### 环境与打包内容

- Windows 11 x64；DSH `0.4.0-rc.2`（`desktop` profile，运行时 Host 版本经 Runtime 查询确认）；本地 Node.js `v26.15.1`、npm `11.21.3`、pnpm `12.31.0`。该 profile 已启用 HMR。
- npm 包：`dsh-claude-cn-llm-proxy@0.2.0`，Host-only Bundle。`package.json` 声明 `dsh.bundle.patch` 与 `engines.dsh: ^0.4.0-rc.2`；`cordis.patch.yml` 插入 `claude-cn-llm-proxy-skill` 行；`index.js` 仅使用 Node 内置模块，向 `ctx.skills` 注册一个 `bundled` 候选（rank 600，资源基准为安装包根目录），加载时读取随包 `SKILL.md` 并剥离 YAML frontmatter。
- 包内提供 `locale/en.json`、`locale/zh.json`、原创 `icon.svg`、`docs/plugin-en.md`、`docs/plugin-zh.md`。无 `dependencies`、无生命周期安装脚本。`files` 使用显式白名单。
- 实际 `npm pack`：45 个文件、包 105,412 字节、解包约 330 KB；tarball 中 `__pycache__`/`.pyc` 条目数为 0，无 `.env`、日志、`export-config.json`、`.git` 或 `.github`。首次实验中 `files` 使用目录条目时 npm 打入了运行 Python 测试生成的 `__pycache__`；已改为显式文件白名单并把“不得包含 Python 缓存”加入回归断言。
- 本地检查：Python 单元测试 12/12；Node 自检（清单与 patch、Skill 描述与插件常量一致、frontmatter 剥离、资源基准、展示元数据、图标结构、`npm pack` 内容）通过；`tests/run_checks.ps1` 全部通过（含 PowerShell 语法、dry-run 与临时目录沙箱）。GitHub Actions `windows-checks`（Windows + Python 3.12 + Node 22）在 commit `9ed8f9d` 上通过：https://github.com/DongYue-an06/claude-cn-llm-proxy/actions/runs/53001641695 。

### 在真实 DSH profile 中安装与加载

测试前备份 profile 的 `package.json`、`cordis.patch.yml`、`cordis.yml`、`pnpm-lock.yaml`、`pnpm-workspace.yaml`，并临时将用户级 `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy\SKILL.md` 移开，避免同名用户级 Skill（rank 400）遮蔽 Bundle（rank 600）。以下安装均通过 DSH 的 `plugin_manager`（`install_bundle` / `remove_bundle`）执行：

1. **本地目录安装**：目标为仓库根目录，结果为 `application: "applied"`、`warnings: []`、`version: "0.2.0"`；profile 依赖记录为指向本地仓库的 `link:` 路径。随后 Skill 目录重新出现 `claude-cn-llm-proxy`，`skill` 工具成功加载，资源基准指向该本地链接目录。卸载返回 `application: "applied"`、`warnings: []`。
2. **正式包名的预构建 tarball 安装**：同一实际构建的 `.tgz` 经 `install_bundle` 安装，结果为 `application: "applied"`、`warnings: []`，包被复制到 profile 的 `node_modules\dsh-claude-cn-llm-proxy`（真实目录，非符号链接）；`skill` 目录再次出现该技能。由于**同一个 DSH Host 进程**刚刚加载过同名 `link:` 模块，HMR 在本次切换后仍显示旧链接模块的资源基准路径；直接以 Node 加载安装目录中的 `index.js` 验证得到资源基准为 `%USERPROFILE%\.dsh\profiles\desktop\node_modules\dsh-claude-cn-llm-proxy\`，且文件存在。这是同一进程内同名模块切换的缓存现象，未在“干净 DSH 进程只安装 tarball”下复核。
3. **独立包名的等价 tarball 对照**：为排除上述缓存影响，将 tarball 中的包名与 patch 行名改为 `dsh-claude-cn-llm-proxy-verify`、版本 `0.2.0-verify.1`（代码、Skill 与资源不变）后重新打包并安装。结果 `application: "applied"`、`warnings: []`；一名独立子代理在其新会话中调用 `skill` 加载 `claude-cn-llm-proxy`，报告资源基准为 `%USERPROFILE%\.dsh\profiles\desktop\node_modules\dsh-claude-cn-llm-proxy-verify\`，其 `index.js` 存在；随后成功卸载。
4. **清理**：移除两个测试 Bundle；恢复用户级 `SKILL.md`；profile 依赖恢复为原有三项（`@deepseek-ai/dsh-experimental-plugin-market-bundle`、`@deepseek-ai/dsh-subagent-claude-code`、`dshmarket`），`node_modules` 中无测试 Bundle 目录；删除测试 tarball 与临时打包目录。
5. **v0.2.0 发布资产安装复核**：从 GitHub Release 下载 `dsh-claude-cn-llm-proxy-0.2.0.tgz`（SHA-256 `6791e5e79e24addbe43a00cc4465eae41bd8b0f1f6e922578fd5f83b897a6038`，与本地构建一致），在临时移开用户级 Skill 后，用 `plugin_manager.install_bundle` 以本地绝对路径安装该下载件：`application: "applied"`、`warnings: []`、`version: "0.2.0"`；随后卸载（`application: "applied"`、`warnings: []`），恢复用户级 `SKILL.md` 和 profile 文件。将同一个 GitHub Release URL 直接作为 `install_bundle` 目标时，本机 pnpm/Node 报 `UNABLE_TO_VERIFY_LEAF_SIGNATURE`，安装未开始（`changed: false`，profile 未改动）；这是本机 TLS 证书链验证问题，因此当前说明让用户先下载再填本地路径。正常网络上的远端 URL/Git 安装未在本机验证。
6. **npm registry 正式包安装复核（2027-01-01）**：npm 包 `dsh-claude-cn-llm-proxy@0.2.0` 已发布，registry 的 `dist-tags.latest=0.2.0`，`dist.integrity=sha512-KdOMNNEk09NdAlFEM0O5wRGb3VwLKQYPo7t/uB6RzVdEmKXhrKD7uSxfjZjOVTNt+FbXE+MA6fnMpih+ZB5BUw==`，`dist.shasum=4b2889fcbe5e276429f85c7f346e50d199b16d36`，`gitHead=69052b441fbf3e71843ce73d0acfa381415982d7`。首次发布期间 registry 曾短暂只显示 `0.0.0-stage` 占位版本（npm staged publishing 机制），随后正常出现 `0.2.0` 且 `latest` 指向 `0.2.0`。在临时空目录执行 `npm install --ignore-scripts dsh-claude-cn-llm-proxy@0.2.0` 成功，包内包含 `SKILL.md` 与 `index.js`，无 Python 缓存；随后在 DSH profile 中临时移开用户级 Skill，用 `plugin_manager.install_bundle` 以 `dsh-claude-cn-llm-proxy@0.2.0` 为 target 从 registry 安装，结果 `application: "applied"`、`warnings: []`、`version: "0.2.0"`，安装为 profile 的 `node_modules\dsh-claude-cn-llm-proxy` 真实目录（非链接，无 `__pycache__`/`.pyc`）。一名独立子代理在其新会话中调用 `skill` 加载 `claude-cn-llm-proxy`，报告资源基准为 `%USERPROFILE%\.dsh\profiles\desktop\node_modules\dsh-claude-cn-llm-proxy\`，其 `scripts\preflight.py` 与 `index.js` 均存在。卸载返回 `application: "applied"`、`warnings: []`；恢复用户级 `SKILL.md`，并从测试前备份还原 profile 文件（含 pnpm 自动写入的 `minimumReleaseAgeExclude`），确认依赖恢复为原有三项、`node_modules` 中无测试 Bundle。

### 未验证或未完成

- 插件页/发现页中的标题、描述、详情与图标渲染尚未做截图级验证；文件存在且 Node 检查通过，`plugin_manager` 安装结果无 warnings。
- 本机直接把 GitHub Release HTTPS URL 填为 DSH 安装目标会因 TLS 证书链校验失败；远端 URL/Git 安装与插件页 UI 渲染未验证。下载后的 Release `.tgz` 以本地路径安装已复核。
- npm 发布与 registry 安装已完成并验证（见上面步骤 6）。发布前 npm 网站登录/注册曾返回 HTTP 403，用户完成注册、双因素认证并恢复访问后由维护者登录 CLI 发布；registry 的 `latest` 已为 `0.2.0`。DSH 插件市场中实际被收录后的一键安装与插件页 UI 渲染仍待验证。
- `awesome-dsh-plugin` 收录：PR [#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692) 于 2027-01-01 00:59（Asia/Shanghai）提交，来自 fork 分支 `DongYue-an06:add/dongyue-an06-claude-cn-llm-proxy`。首次检查中 `PR check` 通过（2m14s），`Submission gate` 仅因仓库“0.0 days old (needs 1)”失败。仓库于 2027-01-02 00:10:44 满 1 天；02:24 运行的 `regate` 成功结束，但日志显示它只处理了 `20 blocked, 11 to re-validate, 94 stale-pass candidates` 中最早的一批（`re-queued 1 pull request(s)`），我们的 PR 因队列未能被自动重跑。随后在 npm 已发布的背景下把条目中不再需要的可选 `tarball` 字段移除并推送到 fork 分支（commit `b360a45f`，有实际内容的更新，不是空提交或强推），重新触发检查：`PR check` 通过（3m30s，run 53184838983），新的 `Submission gate` 通过（run 53185282824 / check run 164698764699）。**2027-01-02 03:41:30（Asia/Shanghai）由维护者 fkysly 合并**，合并提交 `e0c6fab4ce1e19912008725f6e67a2d770728735`；上游 `data/plugins/DongYue-an06__claude-cn-llm-proxy.yml` 已存在（blob `b20009dd`）。npm 上的目录包 `dsh-plugin-catalog@2027.102.45115`（2027-01-02 14:58 +08 发布）已包含本插件：`name=dsh-claude-cn-llm-proxy`、版本 `0.2.0`、`engines.dsh=^0.4.0-rc.2`、市场页 `https://awesome-dsh-plugin.com/p/DongYue-an06/claude-cn-llm-proxy/`。因此已进入社区插件目录/索引；dshmarket 读取该目录，若本地尚未显示可刷新市场或稍等其缓存更新。dshmarket 界面中的本插件搜索结果未做截图级验证。

### 插件市场简介更新（2027-01-02）

- 用户提供新版简介并要求替换 `awesome-dsh-plugin` 收录条目的简介。上游规则：`description.en`/`zh` 必须为单行，`description.en` 必填；awesome-dsh-plugin 站点生成的 `plugins.json`（dshmarket 使用）保留完整简介，而 npm 上的 `dsh-plugin-catalog`（DSH 自带 Discover 使用）会将每种语言的简介截断到 160 字符并追加 `…`。
- 用户删减版两行合并成单行后为 167 字符；最终稿仅去掉 8 个中英文之间的可选空格（不删词）并补句末标点，因此中英文稿均为 160 字符（含句末标点），不会触发 160 字索引截断。中文保留了用户原文表述（包括“A畜”等）。
- 已提交简介更新 PR [#29089](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/29089)（2027-01-02 18:27 +08；fork 分支 `DongYue-an06:update/description-dongyue-an06-claude-cn-llm-proxy`，commit `c2901fdb`），仅修改 `data/plugins/DongYue-an06__claude-cn-llm-proxy.yml` 的 `description`。`PR check` 通过（3m14s，run 53284624147 / job 165015018604），`Submission gate` 通过（run 53284970441 / check run 165016737072）；截至 2027-01-02 18:33 +08 尚未合并，等待维护者审核。未改动 npm 包版本（仍为 `0.2.0`）或安装源。

---

# v0.1.0 验证记录（2026-12-31）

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
