# Changelog

## v0.2.0 - 2027-01-01

### Added

- **DSH Bundle 插件包**：新增 `package.json`、`cordis.patch.yml`、零运行时依赖的 ESM Host 插件 `index.js`、双语 `locale/`、原创 `icon.svg` 与两份插件说明文档。插件只读取随包 `SKILL.md`，并向 DSH 注册 `claude-cn-llm-proxy` Skill（`bundled`、rank 600、资源基准为安装包根目录）。
- Bundle 自检（`tests/test_bundle.mjs`）：校验清单与 patch、Skill 与插件描述一致性、frontmatter 剥离、资源基准、双语展示元数据、图标结构，以及 `npm pack` 的内容白名单（不含 Python 缓存、本地密钥或运行产物）。
- 发布流程支持：npm 包 `dsh-claude-cn-llm-proxy`、GitHub topic `dsh-plugin`、`awesome-dsh-plugin` 收录条目与双语插件介绍；npm 包采用显式文件清单，无安装脚本、无依赖。
- 上架完成：`awesome-dsh-plugin` PR `#28692` 于 2027-01-02 合并，条目已进入 `dsh-plugin-catalog@2027.102.45115`。
- `docs/plugin-en.md`、`docs/plugin-zh.md` 与 `docs/verification.md` 的 Bundle 验证记录。

### Changed

- `known_good.json` 的 Skill 版本与仓库版本升至 `0.2.0`；README 新增“作为 DSH 插件安装”路径，保留用户级 Skill 安装方式。
- 同名 Skill 的优先级：用户级 `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy`（rank 400）优先于 Bundle 内置副本（rank 600）；两种方式二选一。
- CI 增加 Node 22 与 Bundle/npm 打包检查。

### Known limitations

- 仅在 DSH `0.4.0-rc.2` 上验证；`engines.dsh` 声明为 `^0.4.0-rc.2`。
- 本地目录、tarball、Release 下载件与 npm registry 安装均已验证（`application: applied`、无 warnings）；从 npm registry 安装 `dsh-claude-cn-llm-proxy@0.2.0` 后，独立新会话加载的 Skill 资源基准位于 profile 的 `node_modules`。插件页的实际图标/长描述渲染尚未做截图级验证，详见 `docs/verification.md`。
- 仓库刚创建，`awesome-dsh-plugin` 要求仓库创建满 1 天；上架状态与剩余步骤见 README 和 `docs/verification.md`。

## v0.1.0 - 2026-12-31

首个 DSH 用户级版本。

### Added

- `SKILL.md`：自然语言口令（安装/接入/新增厂商/验证/回退）与 `/claude-cn-llm-proxy` 显式触发；先只读预检、一次确认、分阶段执行。
- 安装流程：自动/手动安装 Claude Desktop 与简体中文补丁；固定已验证版本并校验哈希/签名；UAC 失败停止。
- 多厂商本地 LiteLLM 网关：DeepSeek Flash/Pro、Kimi K3.1 Pro/K3.2 Flash、Qwen4-Max/Qwen3.8-Flash；用户可选接入；端点覆盖与 `[1m]` 路由；登录自启任务。
- Qwen 联网兼容钩子：仅对 Qwen 别名在 system 中前置客户端标记，修复服务端 web_search 不生效问题。
- 官方可导入 3P 配置生成：模型列表、1M、最大 effort、自动模式、自动更新关闭、价格估算、自动压缩；保留已有非本 Skill 字段；默认可选披露 WebFetch 出站策略。
- 混合验收：预检、网关健康/模型探测、每模型极短真实调用、界面冒烟清单、可选深度验收与会话 JSONL 证据统计。
- 备份/恢复/回退脚本；密钥隐藏输入与 ACL 限制；脱敏报告；测试夹具与单元测试。
- 文档：安装、网关、厂商能力与边界、验收、排障、宿主适配说明。

### Known limitations

- 仅支持 Windows x64 与 DSH；豆包/WorkBuddy/Claude Code 与 macOS/Linux 不在 v0.1。
- 安装/汉化脚本在已安装基线的开发机上完成了 dry-run 与临时目录沙箱检查，未重新下载/安装应用；官方 3P 导入已在开发机完成导入 → 应用更改 → 重启 → 菜单/短消息验证，并以无既有配置生成的 fresh JSON 做了导入校验。尚未在全新干净机器上重复验证完整自动安装链路。
- 可选 Auto 标签前端增强补丁不自动应用；仅文档说明。
- 接近 1M 压测、严格 JSON Schema、并行工具调用、MCP、Ultracode 大型工作流未纳入默认验收。
- GLM、MiniMax 等其它厂商未适配。

### Security notes

- `providers.env`、备份、`export-config.json` 可能含敏感材料；均不应提交或公开。详见 `SECURITY.md`。
