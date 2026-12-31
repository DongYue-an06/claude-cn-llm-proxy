# 厂商能力与 Claude Desktop 边界

> 核实日期：2026-12-31（Asia/Shanghai）。能力以官方文档为准；官方能力与“Claude Desktop 实际能用到什么”要分开看。本 Skill v0.1 固定 DeepSeek、Kimi、Qwen 三家；GLM、MiniMax 等按第 8 节模板扩展。

## 1. 路由总表

| 选择器标签 | 网关别名 | 上游模型 | 网关 provider 前缀 | 上下文/自动压缩 |
| --- | --- | --- | --- | --- |
| DeepSeek Flash | `claude-sonnet-5-6` / `[1m]` | `deepseek-flash`（DeepSeek-V4.1-Flash-1214） | `deepseek/` | 1M / 1,000,000 |
| DeepSeek Pro | `claude-opus-5-6` / `[1m]` | `deepseek-v4-pro`（DeepSeek-V4-Pro-0813） | `deepseek/` | 1M / 1,000,000 |
| Kimi K3.1 Pro | `claude-k1` / `[1m]` | `kimi-k3.1-pro` | `anthropic/` | 1M / 1,000,000 |
| Kimi K3.2 Flash | `claude-k2` / `[1m]` | `kimi-k3.2-flash` | `anthropic/` | 1M / 1,000,000 |
| Qwen4-Max | `claude-q1` / `[1m]` | `qwen4-max` | `anthropic/` | 1M；思考模式最大输入 983,616，故 autoCompactWindow=983616 |
| Qwen3.8-Flash | `claude-q2` / `[1m]` | `qwen3.8-flash` | `anthropic/` | 1M；思考模式最大输入 983,616，故 autoCompactWindow=983616 |

DeepSeek 使用 `claude-*` 别名以配合官方 `claude-sonnet*→Flash`、`claude-opus*→Pro` 映射；Kimi/Qwen 使用 `anthropic/` 通用透传并设置 `supports_adaptive_thinking`/`supports_reasoning`/`supports_output_config`，否则 LiteLLM 可能丢弃 `thinking.type=adaptive` 与 `output_config.effort`。

## 2. 官方能力对照

### DeepSeek

- 当前 API 模型：`deepseek-flash`（实际由 DeepSeek-V4.1-Flash-1214 服务）、`deepseek-v4-pro`（DeepSeek-V4-Pro-0813）。
- 上下文 1M（输入+输出）；单次最大输出 384K / 393,216 tokens，含思考 tokens；未找到独立思维链上限/参数；`budget_tokens` 被忽略。
- 输入模态：**Flash 文本 + 图像**；**Pro 仅文本**（Anthropic 兼容端点会把图片替换为 `[Unsupported Image]`）。两者不直接接收视频/音频。
- 思考：默认开启，默认 effort=high；实际档位 low / high / max。Anthropic `output_config.effort` 支持 `none/minimal/low/medium/high/xhigh/ultra/max`，但官方归一化表为 `minimal→low`、`low→low`、`medium→high`、`high→high`、`xhigh→high`、`max→max`、`ultra→max`。`adaptive` 按 `enabled` 处理。
- 工具与并行工具、流式：支持。Anthropic `tool_use`/`tool_result` 支持；思考模式下建议原样回传 `thinking` 块。
- 联网：官方联网工具 `deepseek_web_search`、`deepseek_read_url` 指定 Flash；Responses API 的 `web_search` 明确支持 Pro、在 Flash 上忽略；Anthropic 风格 `web_search_20250305` 官方示例使用 Pro，但文档未明确 Pro-only。
- 结构化输出：Chat JSON mode 可用；JSON Schema 仅 Responses API `text.format`；Anthropic `output_config.format` 被忽略。
- 缓存：自动硬盘前缀缓存，默认所有用户启用；best-effort，无固定可配置 TTL；`cache_creation_input_tokens` 恒为 0。官方说明缓存构建可能需要数秒、长期不用自动清除（数小时到数天）。
- MCP/代码解释器：服务端不支持（`mcp_servers` 忽略、`mcp_tool_use/result` 不支持）；Computer Use 仅 Flash-1214+ 在模型层面支持，Pro 不推荐；FIM 仅非思考模式。
- 官方价格（低谷/高峰，USD/百万 tokens）：Flash 0.15/0.30 输入、0.60/1.20 输出、0.003/0.006 缓存读；Pro 0.66/1.32、1.98/3.96、0.022/0.044；无独立缓存写入费。官方北京时间工作日 09:00–12:00、14:00–18:00 为高峰，其余低谷。

### Kimi

- 模型：`kimi-k3.1-pro`、`kimi-k3.2-flash`；均 1M 上下文。
- 输入模态：文本、图片、视频（模型），输出文本（含思考）。**Messages API 仅支持 image blocks**（JPEG/PNG/GIF/WebP，base64 或 `ms://` URL，不支持公网 URL），不支持 video/document 块。
- 思考：K3.1 Pro 官方三档（低/高/最高）；K3.2 Flash 原生五档（low/medium/high/xhigh/max）。桌面 UI 对两者都显示五档，API 接受五个 effort 值；内部如何折叠未单独观测。
- 工具/并行工具、流式、JSON Schema 严格/JSON mode：支持。
- 服务端搜索：Kimi Messages 没有服务端 `web_search`；联网由宿主/Responses 提供。**但 Claude Desktop 的 WebSearch/WebFetch 宿主工具可用**，实测能返回真实链接并抓取官方页面。
- 缓存：自动 5 分钟/1 小时缓存；Messages 顶层支持 `cache_control`。
- MCP：官方 MCP 在宿主/Responses 侧，Messages 不直接承载。
- 参考价格（USD/百万 tokens）：K3.1 Pro 输入 2 / 输出 10 / 缓存读 0.20 / 缓存写 5m 2 / 1h 4；K3.2 Flash 0.30 / 1.20 / 0.006 / 0.30 / 0.60。

### Qwen（千问AI平台）

- 模型：`qwen4-max`、`qwen3.8-flash`；均 1M 上下文。Qwen4-Max 思考模式最大输入约 983,616（非思考约 991,808）；Qwen3.8-Flash 同量级限制。Qwen4-Max 输出上限 131,072/262,144（含思考）；Qwen3.8-Flash 输出 131,072、最大 CoT 262,144（以官方最新文档为准）。
- 输入模态：文本、图片、视频、PDF（官方 Messages 支持 `image`、`video`、`document` 块）；无音频；默认思考开启。
- 思考档位：原生五档并定义到三档映射；`Qwen3.8-Flash` 默认思考与档位由官方控制。
- 工具/并行工具、JSON Schema、显式/隐式缓存：支持。
- 服务端联网：支持 `web_search`（Qwen4-Max 还有 `web_fetch`、代码解释器、图像搜索等）；**通过 Anthropic 兼容接口调用时必须在 system 中传 `x-anthropic-billing-header: cc_entrypoint=cli;`**。这是本 Skill 使用 `qwen_compat_hook.py` 的原因。
- 默认端点为北京按量：`https://cn-beijing.maas.qianwenaiapi.com/apps/anthropic`。不提供 `/v1/models`，由本地网关提供模型列表；Token Plan 需专用 `sk-sp-` Key 与不同域名。
- 参考价格（北京按量人民币→USD 展示，汇率 7.1，仅估算）：Qwen4-Max 输入 10 元、输出 30 元、缓存命中 0.5 元、5 分钟创建 12.5 元、1 小时创建 20 元；Qwen3.8-Flash 输入 0.8 元、输出 2.7 元、缓存命中 0.1 元、5 分钟创建 1.25 元。实际按人民币账单计费。

## 3. Claude Desktop 实际传递与多模态边界（关键）

多次实测（Claude Desktop 20.3155.2.0 + 本机网关）确认：

- **只有图片是原生多模态输入**：Desktop 把图片作为 `image` 块发给模型；Flash/Kimi/Qwen 能直接看图；DeepSeek Pro 收到后替换为 `[Unsupported Image]`，模型会如实说明看不到。
- **文本文件是内容注入**：Desktop 将文本文件内容作为 Read 结果放进上下文，不是多模态块；默认四个模型都能读取。
- **PDF 不是原生 PDF 多模态**：Desktop 只把文件路径/大小作为引用传给模型。禁止读本地时模型只看到路径并拒绝作答；允许使用代理 Read 后：
  - Kimi K3.2 Flash / Qwen4-Max 的 Read 能返回 PDF 内容并答对；
  - DeepSeek Flash/Pro 的 Read 对 PDF 返回 `[Unsupported document type: application/pdf]`，模型会自行用 Bash 解析 PDF 文本流而答对；耗时与稳定性取决于模型写解析命令的过程。
  - Qwen 官方 Messages 虽支持 `document` 块，但 Desktop 没传；Desktop 当前也不走 DeepSeek Files API。
- **视频不是原生视频多模态**：Desktop 只传路径/大小，模型收不到帧。
  - Qwen 官方 Messages 支持 `video`，但 Desktop 未传；Kimi Messages 官方不支持 video 块。
  - 对具备视觉能力的模型，可让模型/代理用 `ffmpeg` 抽帧并用 Read 查看图片，从而间接理解（DeepSeek Flash/Qwen4-Max 实测可行；Kimi 未单独测试此方案，但其图像能力可用）；DeepSeek Pro 纯文本，不处理图片，不能靠该方案直接读画面。
- **JSON 文本 vs 结构化输出**：Qwen4-Max 按提示词能输出合法 JSON 文本，但不等同于严格 JSON Schema；DeepSeek 的 Anthropic 端点忽略 `output_config.format`。严格 JSON Schema 需使用对应厂商的 Responses API 等官方支持路径，不在 Desktop 当前能力内。
- **Auto 权限提示**：Auto 模式下首次使用 Bash/Write/WebSearch/WebFetch 等工具时，Claude Desktop 仍可能显示“Needs your answer”；这是宿主权限流程，不是模型/网关故障。按界面提示交互，不要尝试绕过。

## 4. 思考档位映射

Claude Desktop 的五个界面档位为：低 `low`、中 `medium`、高 `high`、额外 `xhigh`、最高 `max`。

- DeepSeek：五档请求实测都会发送；官方有效档位 low / high / max（中/高/额外均归并到 high）。
- Kimi：K3.1 Pro 官方三档（低/高/最高）；K3.2 Flash 原生五档；UI 五档均显示。
- Qwen：官方定义五档及映射；Qwen4-Max / Qwen3.8-Flash 在 UI 五档与最高档均已实测成功。

验收深度验证时，应逐档选择并检查会话 JSONL 的 `api-request.params.output_config.effort`，不要仅凭界面标签判断实际发送值。

## 5. 缓存

- DeepSeek：自动硬盘前缀缓存；`cache_creation_input_tokens` 恒为 0，只有 `cache_read_input_tokens`；同档位后续轮可有 100% 命中，换档位/冷启动时可能未命中，属 best-effort。
- Kimi：自动 5 分钟/1 小时缓存；Messages `cache_control` 可影响；实际命中以 usage 为准。
- Qwen：显式/隐式缓存；usage 字段与命中规则以 Qwen 文档为准。
- 在报告里使用“界面估算/usage 显示”，不要把它当作厂商账单；实际费用以各平台账单为准。

## 6. 联网搜索

- Claude Desktop 的 WebSearch/WebFetch 是宿主工具；`WebSearch` 返回真实链接列表才代表联网成功（要看工具的 `tool_result`，不能只看界面“已搜索 1 次”或模型自述）。
- Qwen 是否触发服务端搜索取决于 system 标记是否正确注入；详见 `gateway.md` 第 6 节。
- Kimi 的 Messages 无服务端 `web_search`，但桌面宿主 WebSearch/WebFetch 实测可用。
- DeepSeek 的桌面 WebSearch/WebFetch 实测可用；DeepSeek 官方 `deepseek_web_search`/`deepseek_read_url` 等 API 能力不由本 Skill 的桌面测试直接证明。
- 验收可让模型查询一个明确事实（如 Python 3.14.0 发布日期）并用 WebFetch 抓取 python.org 官方页，核对会话内部工具结果与最终来源链接。

## 7. 常见能力边界速查

| 现象 | 结论 |
| --- | --- |
| DeepSeek Pro 说看不到图片 / `[Unsupported Image]` | 官方纯文本模型行为，不是接入故障 |
| Kimi/Qwen/DeepSeek 直接附加 PDF 时拒绝 | Desktop 只传引用，非原生 PDF 输入；允许 Read/工具后通常可读 |
| 直接附加视频看不到画面 | Desktop 只传引用；需工具抽帧；Pro 不能看图 |
| Qwen 界面“已搜索”但答非所问 | 检查 system 标记钩子与真实链接；修好钩子前不要当作通过 |
| 没有“额外”档或 Ultracode | 检查模型路由是否支持五档（旧 4.x 路由可能只有四档）；使用当前 5.6 路由并配置 maxEffort=max |
| 底栏 Auto 标签不显示 | 20.3155.x 的显示行为；Auto 模式本身可用；可选前端外观补丁不自动应用，详见 troubleshooting |
| 模型选择器不显示新模型 | 检查是否通过官方导入对话框应用配置并重启；或在旧配置中被同名条目覆盖 |

## 8. 添加新厂商（后续迭代模板）

不要直接照搬 DeepSeek/Kimi/Qwen 的参数。新增厂商时逐项核对并记录到 `providers.json` 与本文件：

1. **官方模型 ID/版本/别名**，以及 Claude Desktop 可见的合法别名（应为 Claude 风格，并用 `labelOverride` 显示中文/厂商名）。
2. **API 协议与端点**：是否原生 Anthropic Messages、base URL 是否以 `/apps/anthropic` 或 `/anthropic` 结尾、鉴权头、Key 类型/地域/套餐。
3. **LiteLLM provider**：用通用 `anthropic/` 透传还是特殊 provider；应保留哪些 `model_info`（adaptive thinking、reasoning、output_config、vision 等）；是否有兼容层会剥离字段或关闭服务端工具。
4. **上下文/最大输出**：设置 `autoCompactWindow`、是否支持 `[1m]`、`supports1m`/`prefer1m`/`maxEffort`。
5. **模态与 Messages blocks**：文本/图片/视频/PDF/音频；Desktop 只传图片块的限制仍适用。
6. **thinking/effort**：官方档位、映射、默认值、是否接受 `adaptive`。
7. **工具/并行工具、服务端搜索、JSON/结构化输出、缓存与 usage 字段**。
8. **服务端特性是否在 Claude Desktop 上能触发**；不能触发时要说明是“官方能力但 Desktop 未接入”还是“需宿主工具间接”。
9. **价格**与币种/峰谷/汇率估算口径；更新 3P 配置价格与可选 managed-settings 覆盖。
10. **兼容钩子**（如确有需要）：只做最小、幂等、不记录内容的变换，并写离线单元测试（参考 `tests/test_core.py` 的 Qwen hook 测试）。
11. **接入流程**：更新 `providers.json`、`generate_desktop_config.py` 自动适配、`tests`，在真实桌面完成图片/文本/PDF/视频边界、五档、缓存、工具、搜索的混合验收后再宣称支持。

官方资料：

- DeepSeek：[Anthropic API 使用](https://api-docs.deepseek.com/zh-cn/guides/anthropic_api/)、[思考模式](https://api-docs.deepseek.com/zh-cn/guides/thinking_mode/)、[图像理解](https://api-docs.deepseek.com/guides/vision/)、[上下文缓存](https://api-docs.deepseek.com/guides/kv_cache/)、[模型与价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)
- Kimi：[K3.1 Pro 快速开始](https://platform.kimi.com/docs/guide/kimi-k3-1-pro-quickstart)、[K3.2 Flash 快速开始](https://platform.kimi.com/docs/guide/kimi-k3-2-flash-quickstart)、[Messages API](https://platform.kimi.com/docs/api/messages)
- Qwen：[Anthropic Messages API](https://platform.qianwenai.com/docs/api-reference/chat/anthropic)、[联网搜索](https://platform.qianwenai.com/docs/developer-guides/tool-calling/web-search)、[上下文缓存](https://platform.qianwenai.com/docs/developer-guides/run-and-scale/context-cache)、[模型价格](https://platform.qianwenai.com/docs/developer-guides/getting-started/model-prices)
