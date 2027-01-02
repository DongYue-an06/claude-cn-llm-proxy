# 克劳德接入国模（claude-cn-llm-proxy）

**一句口令，把完全体汉化的 Claude Desktop 接上 DeepSeek / Kimi / Qwen。**

这是一个面向智能体（首发 DSH，后续适配豆包、WorkBuddy 等）的可复用 Skill，同时以 **DSH Bundle 插件包** 发布。用户只要说“帮我安装克劳德桌面版然后接入 DeepSeek 和 Kimi”，Agent 就会先做只读预检，用一屏计划确认安装方式与厂商，然后分阶段完成 Claude Desktop 安装、汉化、本地 LiteLLM 多厂商网关、最高可用功能配置、官方应用内配置导入、混合验收与回退准备。

> 非官方项目，与 Anthropic 无关联。Claude Desktop 来自 Anthropic 官方安装包；简体中文补丁来自社区项目 [javaht/claude-desktop-zh-cn](https://github.com/javaht/claude-desktop-zh-cn)。请遵守各厂商服务条款，只使用你自己的 API Key，并自行承担 API 用量费用。

## 两种 DSH 安装形态

| 形态 | 适合 | 安装方式 | 同名优先级 |
| --- | --- | --- | --- |
| **DSH Bundle 插件**（v0.2.0+，推荐给插件用户） | 想在 DSH 插件页/插件市场安装、更新、启停 | DSH 插件页安装 npm 包 `dsh-claude-cn-llm-proxy`，或用“添加插件”选择本地包目录 / `.tgz` | Bundle 内置 Skill，rank 600 |
| **用户级 Skill**（v0.1 起支持） | 不想装插件，直接使用 Skill | 克隆/复制仓库到 `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy` | 用户级 Skill，rank 400，优先于 Bundle |

**两种形态二选一。** 两者同时存在时，用户级 Skill 会覆盖 Bundle 内置的 Skill；否则 `/claude-cn-llm-proxy` 看起来仍正常，但很难判断实际加载的是哪一份。

## 当前状态

| 项目 | 状态 |
| --- | --- |
| 首发宿主 | **DSH**：用户级 Skill + Bundle 插件 |
| DSH Bundle | `dsh-claude-cn-llm-proxy@0.2.0`（Host-only，注册内置 Skill；无运行时依赖、无安装脚本） |
| DSH 兼容范围 | `engines.dsh: ^0.4.0-rc.2`；实测于 DSH `0.4.0-rc.2` |
| 平台 | Windows 10 build 19041+ / Windows 11 x64 |
| 已验证基线（2026-12-31） | Claude Desktop `20.3155.2.0`、中文补丁 `1.4.39`、LiteLLM `1.116.0`、Python 3.12 |
| 厂商 | DeepSeek（Flash / Pro）、Kimi（K3.1 Pro / K3.2 Flash）、Qwen（Qwen4-Max / Qwen3.8-Flash），用户可选接入哪些 |
| 触发 | 自然语言口令（“帮我安装 Claude/克劳德桌面版然后接入 xxx”）或 `/claude-cn-llm-proxy` |
| Claude 安装方式 | 自动（推荐）/ 手动；只作用于 Claude Desktop 与汉化补丁的下载安装 |
| 验收 | 混合模式：预检、网关探测、每模型极短真实调用、界面冒烟；可选深度验收 |
| npm 与插件市场 | npm 包 `dsh-claude-cn-llm-proxy@0.2.0` 已发布到公共 npm；同时提供 [v0.2.0 Release](https://github.com/DongYue-an06/claude-cn-llm-proxy/releases/tag/v0.2.0) 的预构建 `.tgz`。**已收录到 awesome-dsh-plugin**：PR [#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692) 已于 2027-01-02 合并，`dsh-plugin-catalog@2027.102.45115` 已包含本条目（版本 `0.2.0`），可在 dshmarket / 添加社区索引后的 Discover 中搜索安装。[市场页](https://awesome-dsh-plugin.com/p/DongYue-an06/claude-cn-llm-proxy/) |
| 其它宿主 | 豆包、WorkBuddy 计划后续适配；Claude Code 暂不做 |
| 其它厂商 | GLM、MiniMax 等后续通过适配模板扩展 |

## 快速开始（DSH）

### 方式 A：作为 DSH 插件安装（v0.2.0+）

1. 在 DSH 打开 **插件** → **添加插件**（Add plugin），填写包名 `dsh-claude-cn-llm-proxy@0.2.0`（或省略版本号）。也可从插件市场/Discover 索引收录后搜索。
2. 备选安装源：下载 [v0.2.0 Release](https://github.com/DongYue-an06/claude-cn-llm-proxy/releases/tag/v0.2.0) 的 `dsh-claude-cn-llm-proxy-0.2.0.tgz` 并在“添加插件”中填写其本地绝对路径；或克隆本仓库后填写仓库目录的绝对路径。DSH 的安装对话框也接受 Git 地址，但本仓库的 Git 安装路径未单独实测。
3. 保持插件行 `claude-cn-llm-proxy-skill` 启用。安装成功后通常无需重启；Skill 会出现在可用技能目录中。
4. 新开一个会话，输入 `/claude-cn-llm-proxy` 或自然语言口令。

插件包内只包含一个只读 Skill 提供器：它读取随包的 `SKILL.md`，向 DSH 的 `ctx.skills` 注册 `claude-cn-llm-proxy`（`bundled`、rank 600）。加载 Bundle 本身不会运行安装脚本、联网或读取任何密钥。

> 收录状态：PR [#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692) 已合并，条目已进入 `dsh-plugin-catalog` 目录，可在 [市场页](https://awesome-dsh-plugin.com/p/DongYue-an06/claude-cn-llm-proxy/) 查看。dshmarket 如仍搜不到，刷新市场或重启 DSH 后再试；DSH 自带 Discover 需在索引源中添加 `https://cdn.jsdelivr.net/npm/dsh-plugin-catalog/index.json`。当然，任何时候都可以直接按 npm 包名安装。

### 方式 B：作为用户级 Skill 安装（仍支持）

1. 将本仓库放到用户级 Skill 目录（目录名必须是 `claude-cn-llm-proxy`）：

   ```powershell
   git clone https://github.com/DongYue-an06/claude-cn-llm-proxy.git "$env:USERPROFILE\.dsh\skills\claude-cn-llm-proxy"
   ```

   也可以直接把本目录复制到 `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy`。DSH 会扫描 `~/.dsh/skills/<名称>/SKILL.md`，新目录通常无需重启即可被发现。若希望只在某个项目生效，可放在 `<project>\.dsh\skills\claude-cn-llm-proxy`。

2. 在 DSH 会话里自然语言说一句：

   - “帮我安装 claude 桌面版然后接入 deepseek”
   - “帮我安装克劳德桌面版，接入 kimi 和千问”
   - “给现在这个 Claude 加一个 Qwen”
   - “验证一下 Claude 接的 DeepSeek 是否正常”

   也可以输入 `/claude-cn-llm-proxy` 显式调用。

### 预期的接入体验（两种方式相同）

- **第一轮：只读预检 + 一屏计划**，不修改系统。计划包含当前状态、将安装的版本、所选厂商/模型、自动或手动安装、默认验收与费用提示。
- 你回复“确认”后，Agent 才开始变更。
- 自动模式会请求 UAC 安装 Claude Desktop 与汉化；API Key 需要你在可见终端里亲自输入（隐藏输入），不要发到聊天里。
- 之后 Agent 会生成官方可导入的 3P 配置，并通过 Claude Desktop 的配置窗口（Import configuration…）完成导入；若当前宿主没有桌面操作工具，会给你几步手动操作清单。
- 最后做标准混合验收并生成报告，告诉你哪些已验证、哪些不支持或未验证。
- 若需要**手动安装 Claude Desktop/汉化**：在计划阶段回复“手动安装”，或直接说“手动安装”。手动模式只影响 Claude Desktop 和汉化插件的下载安装；之后网关、配置生成与验收仍由脚本辅助完成。

## 它实际做什么

1. **只读预检**：系统、管理员权限、磁盘、Claude Desktop/汉化状态、网关与配置、密钥“有/缺”（不显示值）。
2. **备份**：网关、3P 配置、用户设置、机器级价格覆盖快照；可能含密钥，ACL 保护。
3. **安装 Claude Desktop**：官方 MSIX 固定版本，校验 SHA-256 与 Authenticode，支持升级与幂等。
4. **安装汉化**：固定版本社区补丁，校验压缩包与关键文件哈希，调用官方汉化安装器；记录回退。
5. **密钥**：隐藏输入并用 ACL 保护 `providers.env`；随机生成本地网关主 Key；不打印 Key。
6. **LiteLLM 网关**：Python 3.12 venv + 固定版本 LiteLLM；按所选厂商生成 12 条以内的路由（基础与 `[1m]`）；Qwen 专用兼容钩子；启动、健康检查、登录自启任务。
7. **最高可用配置**：1M 与自动压缩窗口、五档思考、`maxEffort=max`、Ultracode/工作流、自动模式、价格估算、关闭自动更新；保留用户既有插件与设置。
8. **Claude Desktop 3P 配置**：按官方文档生成 `export-config.json`，通过应用内配置窗口导入并校验 Key 已密封、模型列表与 `ConfigHealth`。
9. **混合验收**：health/models、可控的真实小请求、界面冒烟；可选深度测试（五档、缓存、多模态边界、工具、真实联网链接）。
10. **报告、清理、回退**：脱敏 Markdown 报告；删除含明文主 Key 的导出文件；提供回退脚本与汉化卸载命令。

## 支持的功能与边界

已验证（截至 2026-12-31，Claude Desktop 20.3155.2.0）：

- 文本/流式/最高档、五档思考菜单与真实请求参数；
- 上下文缓存（Kimi 97–99%、DeepSeek 同档后续轮 100%、Qwen 显式/隐式缓存）；
- **图片输入**：DeepSeek Flash、Kimi、Qwen 可直接理解；DeepSeek Pro 官方纯文本，图片显示为 `[Unsupported Image]`；
- 文本文件：内容注入，六个模型都可用；
- 代理工具 Read/Bash/Write：六个模型均通过；
- 联网搜索 + WebFetch：Kimi、DeepSeek、Qwen 都返回真实链接；Qwen 需本 Skill 的兼容钩子；
- 1M 路由、自动压缩窗口、自动模式、Ultracode 开关、价格估算；
- 官方应用内 3P 配置导入（已有 3P 配置场景）：实测导入 → 应用更改 → 重启 → 6 个模型/五档/Ultracode/Auto 显示正常且短消息收到回复；
- DSH Bundle 打包与安装（v0.2.0）：`node tests/test_bundle.mjs` 通过；在 DSH `0.4.0-rc.2` 上通过 `plugin_manager` 完成本地目录与 tarball 安装/卸载（`application: applied`、无 warnings），并用独立包名的等价 tarball 验证了 Skill 从 profile 的 `node_modules` 加载。

详情见 [`docs/verification.md`](docs/verification.md)。

**不是原生多模态、或需注意的边界**：

- Claude Desktop 当前只把图片作为原生多模态块；PDF/视频只是文件引用，需 Read/ffmpeg 等工具间接处理；
- Qwen 官方 Messages 支持 video/document 块，Kimi 官方 Messages 只有 image 块，但 Desktop 当前都不原生透传 PDF/视频；
- 接近 1M 的真实长输入压力测试未做；严格 JSON Schema、并行工具、MCP、Ultracode 大型多智能体工作流未逐项验证；
- Auto 模式下个别首次工具调用仍可能弹出“Needs your answer”，这是 Claude 的正常权限交互，不是接入故障；
- 底栏 Auto 标签在部分 20.3155.x 版本会被隐藏；Auto 功能仍可用。底栏标签的本机前端修复属于额外可选增强，**本 Skill 不自动应用**；
- 同名用户级 Skill 优先于 Bundle 内置副本；请选择一种安装方式。

详细能力、实测矩阵与限制见 [`references/providers.md`](references/providers.md) 与 [`references/verification.md`](references/verification.md)。

## 安全与隐私

- **API Key 永不进聊天/仓库/报告**；`providers.env` 仅保存在本机并尝试限制为当前用户 + SYSTEM。用户需在可见终端里隐藏输入 Key。
- `export-config.json` 按 Claude Desktop 官方导入流程需要本地网关主 Key 明文；它是私有文件，导入成功后由流程删除；请勿提交或分享。
- 备份目录含密钥/配置副本，必须保留在本机；不要上传到公开仓库。
- 自动下载的 Claude Desktop MSIX 与汉化压缩包都有 SHA-256 与签名/关键文件校验；下载源来自官方与上游 GitHub 仓库。发现版本不匹配/校验失败会自动停止；不静默安装未知版本、不静默降级。
- 汉化补丁是第三方本地修改，会使 Claude.exe 的 Authenticode 签名失效，安装器可能要求管理员权限/接管 WindowsApps 目录所有权；需用户同意。系统商店版（Microsoft Store）不能直接打补丁。
- 默认生成的 3P 配置会开放 WebFetch 出站（`coworkEgressAllowedHosts: ["*"]`、`skipWebFetchPreflight: true`），并关闭自动更新以保护汉化与本地修改；遥测默认保持官方行为，只有显式 `--disable-telemetry` 才关闭。若不希望放宽 Code 沙箱出站，用 `--restrict-egress` 生成配置。
- 网关只监听 `127.0.0.1`；不要把端口暴露到公网。
- **Bundle 安全**：`index.js` 只读取随包 `SKILL.md` 并注册一个只读 Skill 提供器；无依赖、无安装脚本、无网络代码、无凭据。npm 包采用显式文件白名单，打包测试会拒绝 Python 缓存、`.env`、日志、压缩包等文件。安装插件仍等于在 DSH 进程中运行第三方 Host 代码；请只从官方仓库或 npm 包安装。

更多见 [SECURITY.md](SECURITY.md) 与插件说明 [`docs/plugin-zh.md`](docs/plugin-zh.md) / [`docs/plugin-en.md`](docs/plugin-en.md)。

## 仓库结构

```text
SKILL.md                     # Skill 入口（自然语言/显式调用）
package.json                 # DSH Bundle 清单与 npm 包元数据
cordis.patch.yml             # Bundle 注册的插件行
index.js                     # Host 插件：只读 Skill Provider
icon.svg, locale/            # 插件图标与中英文展示元数据
docs/
  plugin-zh.md, plugin-en.md # 插件使用说明
  design.md, verification.md # 设计与验证记录
scripts/
  providers.json             # 厂商路由、模型、价格、别名与能力元数据
  known_good.json            # 已验证 Claude Desktop / 汉化补丁 / LiteLLM 基线
  common.py                  # 共享工具（路径、脱敏、ACL 等）
  preflight.py               # 只读预检
  setup_secrets.ps1          # 隐藏输入 Key，写 providers.env
  install_claude.ps1         # 自动安装/校验 Claude Desktop MSIX
  install_zh_patch.ps1       # 自动安装/卸载中文补丁
  setup_gateway.py           # 按所选厂商生成 config.yaml/启动模板
  install_gateway.ps1        # venv + LiteLLM + 启动 + 任务 + 探测
  generate_desktop_config.py # 生成官方可导入 3P JSON
  configure_user_settings.py # 自动压缩/功能默认值/价格覆盖
  probe_gateway.py           # 健康、模型、live 探测、Qwen 搜索
  verify_evidence.py         # 会话 JSONL 证据统计
  build_report.py            # 脱敏验收报告
  state.py                   # 备份/恢复
  rollback.ps1               # 停止进程 + 回退配置
  templates/                 # 启动/停止模板与 Qwen 钩子
references/                  # install/gateway/providers/verification/troubleshooting/portability
tests/                       # test_core.py、test_bundle.mjs、run_checks.ps1
assets/, examples/           # 测试素材说明与使用示例
```

## 验证与开发

```powershell
# Python 核心单元测试（不需要 API Key）
python -m unittest discover -s tests -p "test_*.py" -v

# Bundle 清单、Provider 与 npm 打包内容检查（需要 Node.js >= 20 和 npm）
node tests\test_bundle.mjs

# 一次跑完 Python、Node Bundle、PowerShell 语法/dry-run/沙箱检查
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests\run_checks.ps1
```

本仓库的 Python 测试覆盖：厂商清单、Qwen 钩子幂等注入、网关配置生成与厂商保留、3P 导入配置与脱敏、用户/机器设置合并、备份恢复、证据解析、报告生成、模拟网关探测、预检不泄露 Key。Node 测试覆盖 Bundle 清单与 patch、Skill 与插件描述一致性、frontmatter 剥离、资源基准、双语展示元数据、图标结构，以及 `npm pack` 内容白名单。PowerShell 检查不安装/不修改本机 Claude 与网关。GitHub Actions 的 windows-checks（Windows + Python 3.12 + Node 22）已通过：[运行 53001641695](https://github.com/DongYue-an06/claude-cn-llm-proxy/actions/runs/53001641695)。

开发机上的实际验证记录见 [`docs/verification.md`](docs/verification.md)（v0.1 导入/应用/重启/短消息；v0.2 Bundle 安装/卸载/加载、npm 打包与验证边界）。

已知限制（v0.2）：

- 官方 3P 导入已在开发机（Windows 11、Claude Desktop 20.3155.2.0 中文界面、已有 3P 配置）实际完成导入 → 应用更改 → 重启 → 模型/菜单/短消息验证；无既有配置生成的 17 字段 fresh JSON 也已通过应用内导入校验（未在全新环境应用/重启/发消息）。**首次自动安装 Claude Desktop 与汉化、以及从全新机器登录界面开始的完整自动端到端流程，尚未在全新 Windows 虚拟机或另一台干净机器上重复验证**。
- Bundle 在 DSH `0.4.0-rc.2` 上验证：本地目录、tarball、Release 下载件与 npm registry 安装均返回 `application: applied` 且无 warnings；从 npm registry 安装 `dsh-claude-cn-llm-proxy@0.2.0` 后，独立新会话加载的 Skill 资源基准位于 profile 的 `node_modules`。插件页图标/长描述的实际渲染尚未做截图级验证。`awesome-dsh-plugin` 收录已完成：PR [#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692) 已合并，条目已进入 `dsh-plugin-catalog`。
- npm 包 `dsh-claude-cn-llm-proxy@0.2.0` 已发布。发布前本机 npm 网站登录/注册曾返回 HTTP 403，账号恢复访问后由维护者完成发布；发布记录与验证边界见 `docs/verification.md`。
- 本机把 GitHub Release 的 HTTPS URL 直接作为 DSH 安装目标时，pnpm/Node 报 `UNABLE_TO_VERIFY_LEAF_SIGNATURE`（本机 TLS 证书链验证失败），安装未开始；先下载 Release 的 `.tgz` 再填本地绝对路径安装已实测通过，下载件 SHA-256 与发布资产一致。正常网络上的远端 URL/Git 安装和插件页图标渲染未在本机验证。
- 仅支持 Windows x64；不处理 macOS/Linux、旧版 EXE 安装的自动迁移、Claude Code 独立安装。
- 后续厂商（GLM、MiniMax 等）尚无自动化支持；按 `references/providers.md` 第 8 节扩展并重新验收。
- HTTP 代理/企业 TLS 检查、离线安装、非默认端口等情况未作为 v0.2 默认路径；如环境需要，请在计划阶段说明。

## 路线图

- 持续维护 npm 包与 `awesome-dsh-plugin` 收录条目。
- 豆包、WorkBuddy 等更多宿主的轻量包装（复用核心脚本与参考资料）。
- GLM、MiniMax 等国产厂商适配与验收矩阵。
- 可选的底栏 Auto 标签增强补丁（仅限已核实版本，默认不自动应用）。
- 全新环境自动化端到端测试与截图/演示素材。
- English README 与国际化（当前主要文档为简体中文）。

## 贡献与许可

欢迎提交 Issue/PR，但涉及安装、二进制修改、密钥或计费的改动必须有可复现的验证说明，并遵守 `SECURITY.md`。许可：[MIT](LICENSE)。
