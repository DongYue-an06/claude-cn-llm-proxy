# Changelog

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
