# 设计说明（v0.2）

## 目标与原则

目标：让用户用一句自然语言口令，在 Windows 上获得一个“完全体”的汉化 Claude Desktop，并让它通过本机 LiteLLM 网关使用所选国产模型；过程可检查、可回退、证据可审计。

原则：

1. **先读后写**：首轮只读预检；用户确认后才开始变更。
2. **关键知识固化**：厂商能力、Desktop 边界、Qwen 标记、版本兼容、计费口径都在 `references/`，不靠模型临场记忆。
3. **确定性工作交给脚本**：生成配置、校验哈希、备份、探测、证据统计、报告。
4. **判断与许可留给用户**：安装、UAC、第三方补丁、API Key 输入、付费测试、外部发布。
5. **默认最小足迹**：只改本任务相关的文件；保留已有插件/会话；不删除用户数据；不捆绑第三方二进制。
6. **机器可审阅**：每一步都有可执行命令、明确成功判据与备份/回退路径。

## 分层

- **Skill 包装层**：`SKILL.md`、frontmatter、触发口令、阶段检查点。
- **DSH Bundle 包装层（v0.2 新增）**：`package.json` 声明 `dsh.bundle.patch`；`cordis.patch.yml` 插入 `claude-cn-llm-proxy-skill` Host 行；`index.js` 是无运行时依赖的 ESM 插件，只在 `ctx.skills` 上注册一个 `bundled` 候选（rank 600），并把随包 `SKILL.md` 所在目录作为 Skill 的资源基准。Bundle 不复制或改写 Skill 知识；`package.json` 的 `files` 使用显式白名单，避免把 Python 缓存、本地密钥或运行产物带进 npm 包。
- **厂商数据层**：`scripts/providers.json`、`scripts/known_good.json`；生成网关与桌面配置的单一数据源。
- **操作脚本层**：Python 负责数据/配置/证据/报告；PowerShell 负责 Windows 安装、ACL、计划任务、UAC、可见终端交互。
- **参考资料层**：`references/*.md` 记载官方事实、实测边界与故障处理。

## 关键流程与状态

1. `plan`：只读预检（`preflight.py`），输出计划，等待确认。
2. `prepare`：备份（`state.py`）＋用户隐藏输入 Key（`setup-secrets.ps1`）。
3. `install-claude`：`install_claude.ps1`（版本保护、哈希/签名、MSIX 安装）。
4. `localize`：`install_zh_patch.ps1`（固定补丁版本、哈希校验、UAC、安装器）。
5. `gateway`：`setup_gateway.py` 生成配置；`install_gateway.ps1` 创建 venv、启动、注册任务、基础探测。
6. `desktop-config`：`generate_desktop_config.py` 生成官方导入 JSON；通过 Claude Desktop 的官方 UI 导入（Agent 桌面工具或人工清单）；检查密封 Key/模型列表/健康日志。
7. `settings`：`configure_user_settings.py` 合并自动压缩/功能默认值/可选价格覆盖。
8. `verify`：`probe_gateway.py`、界面冒烟、可选深度验收、`verify_evidence.py`、`build_report.py`。
9. `cleanup`：删除含明文 Key 的临时导出文件、登记过的测试产物；最终预检。
10. `rollback`（任意阶段失败/用户要求）：停止进程 → `state.py restore` / `rollback.ps1` → 重启；汉化另用安装器卸载。

## 数据结构

- `providers.json`：每个厂商含 `env_key`、`api_base`、`gateway_provider`、两个模型（`alias`、`label`、`upstream_model`、`gateway_model`/`gateway_model_1m`、`supports1m`、`prefer1m`、`maxEffort`、`behavesAs` 或 `anthropicFamilyTier`、`autoCompactWindow`、`model_info`、`pricing`）。
- `known_good.json`：Claude Desktop 版本、MSIX URL/大小/SHA-256、汉化项目 tag/压缩包/关键文件哈希、LiteLLM/Python 基线。
- 网关 `config.yaml` 只含环境变量引用；`gateway.manifest.json` 记录选择；`providers.env` 只在本机。
- 3P 导入配置：在已有配置基础上合并本 Skill 拥有的模型/价格；保留未知字段；包含 `inferenceProvider`、`inferenceGatewayBaseUrl`、`inferenceGatewayApiKey`、`inferenceModels`、`inferenceModelPricing` 等。

## 关键决策记录

- **Qwen 用 `anthropic/` + 钩子，不用 `dashscope/`**：官方联网搜索需要 system 标记；DashScope 适配层会剥离它并关闭原生搜索。
- **DeepSeek 用 `deepseek/claude-*`**：走官方 Claude 前缀映射，保留选择器兼容性，同时支持 1M/五档。
- **Kimi 用 `anthropic/` + `model_info`**：否则 LiteLLM 可能丢失 adaptive thinking/effort。
- **固定基线**：汉化补丁版本兼容性是主要风险；自动模式宁可停在已验证版本，也不静默降级/追最新。
- **3P 配置走官方导入**：不建议脚本直接改 `configLibrary`；官方文档明确本地配置中的 Key 可能按 OS 用户加密，跨设备/账户复制会导致无法读取密钥。
- **首版不自动打 Auto 标签前端补丁**：它是额外的非官方二进制修改，功能不是必需；只文档说明。
- **默认 WebFetch 出站放宽并关闭自动更新**：与已验证的完整体验一致；同时公开披露并提供限制/关闭参数。

## 测试策略

- Python 单元测试：不依赖真实 Key/网络，覆盖清单、钩子、配置生成、合并、备份/恢复、证据、报告、模拟探测器、预检不泄密。
- PowerShell 检查：语法、dry-run、临时目录沙箱生成（不触碰真实网关/Claude 安装）。
- Bundle 检查：Node 自检覆盖清单、patch、Skill Provider、资源基准、展示元数据与 `npm pack` 内容；PowerShell 检查调用 Node 测试。插件安装路径通过与 `plugin_manager` 的真实安装、卸载与加载验证（见 `docs/verification.md`）。
- 手动/全新环境验收：v0.1 在开发机完成读取/验证路径，并实测了已有 3P 配置下的官方应用内导入 → 应用更改 → 重启 → 菜单与短消息验证；无既有 3P 配置生成的 fresh JSON 也通过了应用内导入校验。干净 VM 上的完整自动安装链路（含从登录界面开始的首次导入、应用/重启）仍需外部验证（见 README 已知限制与 `docs/verification.md`）。

## 未决/后续

- 全新 Windows 环境自动安装/汉化/导入/回退的重复验证与截图。
- 豆包、WorkBuddy 包装与宿主测试。
- GLM、MiniMax 等厂商适配。
- 可选 Auto 标签增强补丁（受控、版本校验、手动开启）。
