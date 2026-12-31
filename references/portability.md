# 多宿主适配（DSH 首发，后续豆包 / WorkBuddy 等）

## 1. 当前版本

v0.2 支持两种 DSH 安装形态：**用户级 Skill**（`%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy\`）与 **DSH Bundle 插件包**（npm 包 `dsh-claude-cn-llm-proxy`，由 Host 插件向 `ctx.skills` 注册随包 Skill）。已验证 DSH 的：
- 自然语言加载（目录描述包含“帮我安装 Claude/克劳德桌面版并接入 xxx”等口令）；
- 显式 `/claude-cn-llm-proxy` 调用；
- 只读 `plan` 流程与脚本执行路径；
- 在 DSH `0.4.0-rc.2` 上通过 `plugin_manager` 安装/卸载 Bundle，以及 Bundle 内 Skill 的加载。

“先确保 DSH 可行，再做豆包 / WorkBuddy；Claude Code 暂不做”是明确的范围决定。DSH 上两种安装形态已经可用；其它宿主仍按本文件后续步骤适配，未适配前不要宣称可用。

## 2. 可复用核心

以下资产宿主无关，可直接复制给其它 Agent 平台：

- `scripts/providers.json`、`known_good.json`：厂商路由、模型、价格、基线版本。
- 全部 Python 脚本：只用标准库 + Windows 标准库；不需要 DSH 专有 API。
- PowerShell 脚本：Windows PowerShell 5.1+；不依赖 DSH 工具。需要用户交互的只有 `setup-secrets.ps1`（隐藏输入）与 UAC 提示。
- `references/`：安装、网关、厂商能力、验收、排障知识。
- 测试：`tests/test_core.py`；PowerShell 侧可在仓库根用 `tests/run_checks.ps1` 做语法、单元测试与 dry-run/沙箱检查。
- DSH Bundle 包装：`package.json`（`dsh.bundle.patch`）、`cordis.patch.yml`、`index.js`、`locale/`、`icon.svg` 与 `tests/test_bundle.mjs`。Host 插件只负责注册 Skill，不改变核心脚本；Host 代码不依赖核心 Python/PowerShell 资产。

只有以下部分需要按宿主适配：

1. **Skill 发现与触发格式**：各平台的 frontmatter/目录/触发机制不同。核心内容尽量原样复用，只改包装文件与调用说明。
2. **桌面操作工具**：DSH 使用 `cua_run_code`（computer-use）；豆包/WorkBuddy 若有自己的 GUI 自动化或人工确认流程，应在宿主适配层说明。没有桌面工具时回退为清单让用户手动操作/确认。
3. **终端与密钥输入**：必须有可见终端/窗口让用户亲自输入 Key；若宿主无法打开可见终端，则让用户自行打开 PowerShell 运行 `setup-secrets.ps1`，Agent 只等待结果。
4. **文件读写/命令执行工具名称**：SKILL 中以通用“运行命令/读写文件”描述；不必绑定 DSH 工具名。
5. **安装位置**：DSH 用户级为 `~/.dsh/skills/claude-cn-llm-proxy/`；其它宿主按各自的用户级 Skill/插件目录放置，不要直接复制到 `.claude/skills` 并假定 DSH 会读取——DSH 默认扫描 `.dsh/skills`、`.agents/skills`、`~/.dsh/skills`、`~/.agents/skills` 等根，不扫描 `.claude/skills`。
6. **DSH 插件形态**：若宿主支持类似的插件/Bundle 机制，可按本仓库 `index.js` 的方式注册一个提供器；本仓库当前只实现了 DSH 的 Bundle 包装，不把它宣称为其它宿主可用的插件。

## 3. 新宿主适配清单（未来工作）

在 DSH 版稳定后，针对豆包、WorkBuddy 等逐一：

1. 阅读该宿主的 Skill/插件规范与目录位置；写最小包装（名称/描述/触发口令），不要把整个 SKILL 复制成多份导致知识分叉。
2. 确认其脚本执行能力（PowerShell、Python）、是否允许打开可见终端/运行 UAC、是否有桌面自动化；为不可用能力设计手动回退。
3. 在参考文档的“UI 导入配置”步骤旁补充该宿主可用的桌面操作说明；通用命令（`preflight.py`、`install_gateway.ps1` 等）不变。
4. 用一台干净或独立测试 Windows 环境完成：自动/手动安装、密钥输入（人工）、网关启动、官方导入、混合验收、回退；保存验收报告。
5. 只有在该宿主上验证通过后，才更新 README 的支持矩阵；不要因为“指令一样”就宣称兼容。

## 4. 非目标

- v0.2 不做 Claude Code 独立安装，也不为其它宿主提供插件打包。
- 不做 macOS/Linux 安装。
- 不把第三方汉化补丁、Claude Desktop 二进制或用户密钥打包进 Skill 发行物。
- 不实现无人工参与的密钥读取或静默安装（安全边界与 UAC 属于用户）。
