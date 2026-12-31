# 混合验收与证据

## 1. 验收分级

| 级别 | 做什么 | 付费 | 何时使用 |
| --- | --- | --- | --- |
| 基础 `basic` | 只读预检、网关 health、`/v1/models` | 否 | 只想确认配置已生成 |
| 标准混合 `standard` | 预检 + 网关基础探测 + 每模型极短真实请求（`probe_gateway.py --live`）+ 关键界面冒烟 + 报告 | 极少量 | 用户说“安装/接入”后的默认验收 |
| 深度 `deep` | 逐档五档、缓存、多模态边界、代理工具、联网真实链接、可选 Qwen 服务端搜索、证据汇总 | 有 | 用户明确要求“全功能/全面验证”或维护者发布前 |

**基础/标准通过 ≠ 所有上层功能已验证。** 报告中必须单列未验证边界。

## 2. 标准混合验收

### 2.1 非界面检查

```powershell
python "<skill>\scripts\preflight.py" --providers "<selected>" --json | Out-File -Encoding utf8 "<run>\preflight.json"
python "<skill>\scripts\probe_gateway.py" --providers "<selected>" --live --json | Out-File -Encoding utf8 "<run>\probe.json"
```

- 不要用 `>` 在 Windows PowerShell 5.1 中直接写 UTF-8；可用 `Out-File -Encoding utf8` 或让脚本输出到文件。若宿主/Python 环境支持，也可重定向后检查编码。
- `--live` 对每个所选模型的基础别名发送一条 `max_tokens=64` 的极短消息（少量付费）；用户如拒绝付费测试，去掉 `--live`，报告写明“未做真实模型调用”。
- 结果需满足：health 200；预期模型 base 与 `[1m]` 全部出现；每个 live 请求 HTTP 200。任何失败都先排查，不要继续宣布成功。

### 2.2 关键界面冒烟

使用当前宿主的桌面自动化工具（DSH 中是 computer-use），或让用户按以下清单检查并确认：

1. Claude Desktop 启动正常，界面为中文；若在登录页，不要在普通 Claude 账号流程中迷失（目标配置为 3P 模式）。
2. 模型选择器列出所选厂商的模型（标签为 DeepSeek Flash/DeepSeek Pro、Kimi K3.1 Pro/Kimi K3.2 Flash、Qwen4-Max/Qwen3.8-Flash 中已选的条目）。
3. 打开任一模型的“思考深度”：看到五档（低/中/高/额外/最高）与 Ultracode 开关（不同模型/版本菜单文案可能略有差异，但应具备五档与开关）。
4. 关闭菜单，在 Code 标签页选一个模型发送极短消息“只回复：收到”；应收到“收到”；底栏显示模型标签与“自动”（若该版本隐藏 Auto 标签，检查 `+ → 权限模式` 中存在“自动”；详见 troubleshooting）。
5. 记录结果。如某项失败，保留错误截图/状态并确定是安装、网关、3P 配置还是汉化问题；不要用界面假象掩盖后端错误。

### 2.3 生成报告

```powershell
python "<skill>\scripts\build_report.py" --preflight "<run>\preflight.json" --probe "<run>\probe.json" --providers "<selected>" --mode standard --out "<run>\setup-report.md"
```

- 报告生成器会把 `%USERPROFILE%` 脱敏；仍应在分享前人工检查，确保无 Key、个人聊天内容、无用户名路径。
- 报告路径与备份路径写进最终回复。用户后续可凭报告和 `preflight.py` 复查。

## 3. 深度验收（可选，按需加载）

深度验收应按所选厂商执行；下列是 2026-12-31 在 Claude Desktop 20.3155.2.0 实测通过/确认边界的矩阵。新版本、新模型、新宿主必须重新验证，不能直接照抄“已通过”。

### 3.1 实测矩阵（2026-12-31）

| 功能 | DeepSeek Flash | DeepSeek Pro | Kimi K3.1 Pro | Kimi K3.2 Flash | Qwen4-Max | Qwen3.8-Flash |
| --- | --- | --- | --- | --- | --- | --- |
| 文本/流式/最高档 | 通过 | 通过 | 通过 | 通过 | 通过 | 通过 |
| 五档界面选择与回复 | 通过 | 通过 | 通过 | 通过 | 通过 | 通过（最高档实测） |
| 多轮缓存 | 通过（同档后续 100%） | 通过（同档后续 100%） | 通过（49–98%） | 通过（97–99%） | 通过（33%→100%） | 通过（21%/84–88%） |
| 图片直接输入 | 通过 | **不支持/预期**：`[Unsupported Image]` | 通过（JPG） | 通过（PNG） | 通过（PNG） | 通过（PNG） |
| 文本文件 | 通过 | 通过 | 通过 | 通过 | 通过 | 通过 |
| PDF 直接附加 | 不通过（仅路径，Desktop 行为） | 不通过（仅路径） | 未单测 | 不通过，Read 后可读 | 不通过，Read 后可读 | 未单测 |
| PDF 工具读取 | 通过（Read 不支持 PDF 后 Bash 解析） | 通过（Bash 解析） | 未单测 | 通过（Read） | 通过（Read） | 未单测 |
| 视频直接附加 | 不通过（仅路径） | 不通过（仅路径） | 未单测 | 未单测 | 不通过（仅路径） | 未单测 |
| 视频 ffmpeg 抽帧 + Read | 通过 | 未运行（纯文本不处理图） | 未单测 | 未单测 | 通过 | 未单测 |
| 代理工具 Read/Bash/Write | 通过（`DS-FLASH-5820|697`） | 通过（`DS-PRO-7346|1247`） | 通过（`K1-INPUT-3141|391`） | 通过（TOOL-INPUT-9182|703） | 通过（Q1-INPUT-2718|901） | 通过（Q2-INPUT-1618|851） |
| 联网搜索真实链接 | 通过 | 通过 | 通过 | 通过 | 通过（修复后） | 通过（修复后） |
| WebFetch | 通过 | 通过 | 通过 | 通过 | 通过（修复后） | 未单测 |
| 提示词 JSON 输出 | 未单测 | 未单测 | 未单测 | 未单测 | 通过（提示词，非 Schema） | 未单测 |
| 接近 1M 真实输入压测 | 未做 | 未做 | 未做 | 未做 | 未做 | 未做 |
| 严格 JSON Schema/并行工具/MCP/Ultracode 大工作流 | 未逐项验证 | 未逐项验证 | 未逐项验证 | 未逐项验证 | 未逐项验证 | 未逐项验证 |

说明：

- Kimi K3.1 Pro / Qwen3.8-Flash / 部分模型组合的部分功能在当时由不同轮次的验收覆盖；发布前如有条件，按同一版本对全部所选模型重跑更完整。
- DeepSeek 五档请求实际发送 low/medium/high/xhigh/max，官方有效档位为 low/high/max；Kimi K3.1 Pro 官方三档、K3.2 Flash 原生五档；Qwen 五档到三档映射以官方为准。
- PDF/视频的直接附加表现由 Claude Desktop 当前版本决定，不是厂商模型能力全貌；DeepSeek Files API 的 PDF 文档解析、Qwen 官方 video/document 块没有被 Desktop 传递，不由本桌面验收覆盖。

### 3.2 五档与缓存证据

对每个所选模型：

1. 新会话中逐档打开“思考深度”选择低/中/高/额外/最高，每档发送一条极短消息（“只回复：收到”）。
2. 用 `scripts/verify_evidence.py` 检查实际 `output_config.effort`（应出现 low/medium/high/xhigh/max；可加 `--require-five-efforts`）。
3. 在同一最高档再发一条后续消息，检查 cache_read input tokens / 界面 cache hit；改变 effort 后可能冷缓存，不应当作故障。
4. 保存会话 JSONL 的路径（不要公开整段私人聊天内容；证据统计即可）。

### 3.3 多模态证据

- **图片**：附加一张文字/图形明确的 PNG 或 JPG，要求只根据附件回答并禁止读本地文件；模型应说出图中内容。会话中应出现真实 `image` 块。
- **文本文件**：附加含唯一测试码/TXT，要求只根据附件回答。
- **PDF**：先规定“只根据附件回答、不要读本地文件”——预期模型看不到正文并拒绝猜测；再明确允许 Read/工具，观察是否得到正确标题/代码/词汇。不要将“直接附加 PDF 可用”写成原生多模态能力。
- **视频**：直接附加 MP4，模型应告知只收到路径；如允许工具，对于有视觉能力的模型可按 `ffmpeg` 抽帧 → Read 图片测试；DeepSeek Pro 不适用于此。
- **模型差异**：DeepSeek Pro 图片返回 `[Unsupported Image]`；Kimi Messages 仅 image 块；Qwen 官方 Messages 支持 video/document 块但 Desktop 不传。
- 测试素材应使用自建、无隐私内容的小文件；不要用用户私人文档做默认验证。

### 3.4 代理工具与联网

- 工具任务：指定一个可写的测试目录，让模型读取 `tool-input.txt`、运行一个纯 Python 计算并写入结果、生成 `summary.txt`、读回并只回复测试码|结果；核对实际落盘文件。
- 联网：让模型用 WebSearch 查明确事实并尽量用 WebFetch 抓官方页（例如 Python 版本发布日期）；核对会话 `tool_result` 是否含真实链接/官方页面内容，以及最终来源链接。界面显示“搜索 1 次”不够，必须检查真实工具结果。
- 可选 Qwen 服务端搜索验证（付费）：

```powershell
python "<skill>\scripts\probe_gateway.py" --providers "qwen" --live --qwen-search --json
```

必须返回 `server_tool_use` 与 `web_search_tool_result` 且有 URL；否则检查 Qwen 钩子/路由。

### 3.5 证据汇总

```powershell
python "<skill>\scripts\verify_evidence.py" --latest --require-five-efforts --json
python "<skill>\scripts\verify_evidence.py" "<session.jsonl>" --json
```

- `--latest` 取 `%USERPROFILE%\.claude\projects` 下最近修改的会话；需要精确时直接传某个会话 JSONL 路径。
- 只输出统计/工具计数/URL 示例/用量，不输出完整对话文本；需要人工抽查时可自行查看本地会话，但不要复制到公开报告。
- 证据与其他输入一起送入 `build_report.py`（`--evidence`，`--mode deep`）。

## 4. 判定与未验证边界（报告必须包含）

- 通过需要：预检关键项通过 + 基础 probe `ok` + 所选模型 live 请求 200 + 3P 配置 key 已密封/模型齐全 + 界面中文 + 菜单含所选模型/五档/Ultracode + 至少一条界面消息成功。
- 未验证（不算失败，但不能宣称通过）：接近 1M 真实长输入压力；严格 JSON Schema（Claude Desktop 的 Anthropic 通路）；并行工具调用专项；MCP；Ultracode 大型多子智能体工作流；DeepSeek Files API；Qwen/DeepSeek 特定服务端工具在 Desktop 中的直接触发（除非按第 3.4 节实测 Qwen 搜索）；所有模型组合的每一模态（按实际执行记录）。
- 不支持（官网/实测结论，应明确告知用户）：DeepSeek Pro 图片；Desktop 原生 PDF/视频多模态；Kimi Messages 的视频/document 块；Anthropic 通路的 DeepSeek 严格 JSON Schema 等。
- 不把费用估算当账单；不把工具间接能力当原生多模态；不把“官方支持”与“Desktop 已透传”混为一谈。
