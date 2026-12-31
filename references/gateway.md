# 本地 LiteLLM 网关

## 1. 架构

```text
Claude Desktop (Code / Claude 标签页)
        │  Anthropic Messages API, Authorization: Bearer <local master key>
        ▼
本地 LiteLLM Proxy  127.0.0.1:4000
        ├─ DeepSeek  → https://api.deepseek.com/anthropic
        ├─ Kimi      → https://api.moonshot.cn/anthropic
        └─ Qwen      → https://cn-beijing.maas.qianwenaiapi.com/apps/anthropic
                        └─ qwen_compat_hook.py 给 system 注入客户端标记
```

- Claude Desktop 只认识一个本地网关和一个本地 Key；真实厂商 API Key 只存在于本机 `providers.env`，由 LiteLLM 通过 `os.environ/<KEY>` 读取。
- 网关只监听 `127.0.0.1`。不要改成 `0.0.0.0` 或暴露到公网。
- 默认目录：`%LOCALAPPDATA%\ClaudeLauncher\gateway`（可用 `-GatewayDir` 或环境变量 `CLAUDE_CN_GATEWAY_DIR` 覆盖）。
- 成功状态：`GET http://127.0.0.1:4000/health/liveliness` 返回 200；`GET /v1/models` 带本地主 Key 返回所选模型的 base 与 `[1m]` 路由。

## 2. 依赖

- Windows PowerShell 5.1 或 PowerShell 7。
- Python 3.12（推荐，经 `uv` 管理）或本机已有可用 `.venv`。
- `uv`（推荐；没有时脚本会尝试 `py -3.12 -m venv`）。安装 uv 的示例（需要用户同意）：
  `winget install --id=astral-sh.uv -e`
- LiteLLM Proxy：默认固定 `litellm[proxy]==1.116.0`（`scripts/providers.json` 的 `gateway.litellm_version`）。版本会影响 adaptive thinking/effort、原生 web_search 与服务端工具透传；升级 LiteLLM 后必须重新跑验收，不能假定兼容。

## 3. 文件与密钥

网关目录包含：

| 文件 | 内容 |
| --- | --- |
| `config.yaml` | 路由、provider、`api_base`、`api_key: "os.environ/<ENV>"`；**不含真实 Key** |
| `providers.env` | 真实厂商 Key 与本机主 Key `LITELLM_MASTER_KEY`；只保存本机、限制 ACL |
| `start-gateway.ps1` / `stop-gateway.ps1` | 启停脚本；只要求所选厂商的 Key 存在 |
| `qwen_compat_hook.py` | 仅当选择 Qwen 时生成；给 Qwen 的 system 加客户端标记 |
| `gateway.manifest.json` | 所选厂商、模型、端点、必需 Key 名；无密钥值 |
| `.venv/` | LiteLLM 虚拟环境（首次安装可能几分钟） |
| `logs/gateway-*.out.log` / `.err.log`、`gateway.logs` | 运行日志；不要把这些内容直接贴到公开报告里 |

### 3.1 填写密钥

**永远不要在聊天消息里索要 Key，也不要在命令行参数里传 Key 值。** 让用户在自己的可见终端中运行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\setup-secrets.ps1" -Providers "deepseek,kimi,qwen"
```

脚本行为：

- 对所选厂商逐个用 `Read-Host -AsSecureString` 隐藏输入；已有 Key 默认保留，只有 `-Force` 才重新输入。
- 缺失或轮换时生成 64 位十六进制 `LITELLM_MASTER_KEY`；不打印该值。
- 写入 `providers.env`（UTF-8 无 BOM）；尝试用 `icacls /inheritance:r` 只允许当前用户与 `SYSTEM` 完全控制。也可用 `-NoAcl` 跳过（不推荐）。
- 不打印任何 Key 值。日志/报告只记录“有/缺”与长度/生成状态。
- `-FromEnv` 只用于受控测试/自动化：从同名环境变量读取；普通用户不要用它替代隐藏输入。

注意：

- `providers.env` 中不要放包含 `=`、`#` 或换行的 Key；标准厂商 Key 不含这些字符。
- 若更换了 `LITELLM_MASTER_KEY`，Claude Desktop 之前密封保存的旧主 Key 将失效；必须重新生成 `export-config.json` 并在应用内重新导入配置，或恢复旧主 Key。
- Qwen 的默认 Key 是北京按量端点；`sk-sp-` 通常是 Token Plan Key，会与默认端点不匹配。Token Plan/其它地域必须同时更换 `api_base`，见第 5 节。

### 3.2 备份与恢复

- `scripts/state.py backup --label <label>` 会把网关配置文件（含 `providers.env`，ACL 限制）与 Claude 3P 配置、用户设置等一起快照到 `%LOCALAPPDATA%\ClaudeLauncher\backups\skill-...`。清单记录相对路径、大小、SHA-256，不记录 Key 值。
- 回退配置：`scripts/rollback.ps1 -BackupDir <dir> -StopProcesses -RestartGateway`（需要用户确认；脚本会停止 Claude 与网关、复制回配置，再按需启动网关）。恢复后手动重启 Claude Desktop。
- 备份目录可能包含密钥材料；不要上传、提交或放入公开分享的压缩包。

## 4. 生成与启动

### 4.1 一键阶段命令

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\install_gateway.ps1" -Providers "deepseek,kimi,qwen"
```

- 先生成配置，再检查所选 Key 是否在 `providers.env` 中存在（只显示名称），创建/复用 `.venv`，安装 LiteLLM，启动网关并等待 health 200，注册当前用户的登录自启任务 `ClaudeLocalModelGateway`，最后执行只读基础 probe。
- 可选参数：`-GatewayDir <dir>`、`-SkipVenv`、`-SkipTask`、`-NoStart`、`-SkipProbe`、`-DryRun`。
- 如果缺少 uv/Python、Key、下载依赖失败，脚本会停止并给出原因；不要用 `--replace-existing` 或手改配置来掩盖错误。

### 4.2 仅生成或预览配置

```powershell
python "<skill>\scripts\setup_gateway.py" --providers "deepseek,kimi" --json
python "<skill>\scripts\setup_gateway.py" --providers "deepseek,kimi" --dry-run --json
```

- 默认读取现有 `config.yaml` 中检测到的厂商；如果新的厂商集合会移除已有厂商，脚本拒绝，除非显式 `--replace-existing`（只在用户明确要求移除/替换时使用）。
- 写入前会为旧配置生成 `.bak-<时间戳>` 副本；集中回退仍建议用 `state.py`。
- 新模型或厂商从 `scripts/providers.json` 生成，不要手工在 `config.yaml` 里加真实 Key。

### 4.3 启动 / 停止 / 自启

- 启动：`powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "<gateway>\start-gateway.ps1"`
- 停止：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<gateway>\stop-gateway.ps1"`
- 计划任务：`ClaudeLocalModelGateway`，当前用户登录后延迟约 10 秒启动；`install_gateway.ps1` 可自动注册/更新，`-SkipTask` 可跳过。
- 首次启动约需数秒到十几秒；`/health/liveliness` 为 200 后再使用 Claude。若刚登录 Windows 就立即打开 Claude，可能短暂遇到网关未就绪，等待或重启 Claude 即可。
- 应用重启后网关不必跟着重启；登录自启任务会拉起它。

## 5. 端点覆盖与账户类型

厂商默认端点写在 `scripts/providers.json`；可在网关目录创建 `api_bases.json`（不进入版本库）覆盖，不需要改脚本：

```json
{
  "qwen": "https://<your-region-or-workspace>/apps/anthropic",
  "kimi": "https://api.moonshot.cn/anthropic"
}
```

键名使用小写 provider id。也可以设置环境变量：`CLAUDE_CN_QWEN_API_BASE`、`CLAUDE_CN_KIMI_API_BASE`、`CLAUDE_CN_DEEPSEEK_API_BASE`。环境变量优先于 `api_bases.json`。生成配置后重新运行 `install_gateway.ps1` 生效。

端点/账户注意：

- **Qwen**：默认使用北京按量端点 `https://cn-beijing.maas.qianwenaiapi.com/apps/anthropic`。Token Plan 需要专用 `sk-sp-` Key 和对应 `token-plan...` 域名；不要让按量 Key 配 Token Plan 域名，反之亦然。该端点不提供 `/v1/models`，本地网关负责提供模型列表。
- **Kimi**：默认使用国内站 `https://api.moonshot.cn/anthropic`。若使用 `.com` 站点的 Key，请覆盖为对应端点。
- **DeepSeek**：默认 `https://api.deepseek.com/anthropic`；Claude 风格模型名映射到官方模型（见 `providers.md`）。
- 端点必须是 Anthropic Messages 兼容端点，能处理 `/v1/messages`（流式、工具调用）；不要指向 OpenAI 兼容端点。

## 6. Qwen 联网兼容钩子（关键）

Qwen 的 Anthropic 兼容服务端 `web_search` 要求请求的 **system** 中包含：

```text
x-anthropic-billing-header: cc_entrypoint=cli;
```

否则模型会回答“当前无法联网检索”或生成看似搜索的摘要，而不是真实结果。仅把该标记放在 HTTP 请求头中无效。

LiteLLM 的 `dashscope/`（DashScope Anthropic）provider 会剥离 billing metadata，`handles_web_search_natively=False`；因此本 Skill 使用：

- `model: "anthropic/qwen4-max"` 或 `"anthropic/qwen3.8-flash"`
- 保留 Qwen 的 `api_base`
- `litellm_settings.callbacks: ["qwen_compat_hook.proxy_handler_instance"]`
- `qwen_compat_hook.py` 仅对 `claude-q1`、`claude-q1[1m]`、`claude-q2`、`claude-q2[1m]` 幂等前置一个 system 文本块；不改 messages/tools，不记录内容。

验收时不要只看界面“已搜索 1 次”，要检查：

- 会话 JSONL 的 WebSearch 工具结果是否含真实链接列表；
- 或 `probe_gateway.py --live --qwen-search` 是否返回 `server_tool_use` + `web_search_tool_result` 与 URL。

如果真实调用失败：先确认 `/v1/models` 有两款 Qwen 路由，再看 `config.yaml` 是否包含 `callbacks`、`qwen_compat_hook.py` 是否存在、模型路由是否仍为 `anthropic/`；不要在 `dashscope/` 上反复调参。

## 7. 模型路由约定

- DeepSeek：`claude-sonnet-5-6`（Flash）/`claude-opus-5-6`（Pro），LiteLLM `model` 分别为 `deepseek/claude-sonnet-5-6` 与 `deepseek/claude-opus-5-6`（及 `[1m]` 路由），依靠 DeepSeek 官方 Claude 前缀映射；不要改成未经核对的其它前缀。
- Kimi：`claude-k1`（K3.1 Pro）、`claude-k2`（K3.2 Flash），LiteLLM `model` 为 `anthropic/kimi-k3.1-pro` / `anthropic/kimi-k3.2-flash`，并设置 `model_info` 以保留 adaptive thinking/effort。
- Qwen：`claude-q1`（Qwen4-Max）、`claude-q2`（Qwen3.8-Flash），`model` 为 `anthropic/qwen4-max` / `anthropic/qwen3.8-flash`，带同样 `model_info` 与钩子。
- 所有模型都有 base 与 `[1m]` 两条路由；Claude Desktop 的 `inferenceModels` 只列 base 名称，并设置 `supports1m: true`、`prefer1m: true`、`maxEffort: "max"`，应用会自动用 `[1m]`。
- 详细能力与限制见 `providers.md`。

## 8. 探测与故障定位

```powershell
python "<skill>\scripts\probe_gateway.py" --providers "deepseek,kimi,qwen" --json
python "<skill>\scripts\probe_gateway.py" --providers "deepseek,kimi,qwen" --live --json
```

- 基础探测只访问 `/health/liveliness` 与 `/v1/models`，不产生模型 token 费用。
- `--live` 给每个所选模型发送一条极短消息（少量付费）；`--all-models` 目前与默认一致（每个所选基础别名都探测，不重复探测 `[1m]`）；`--qwen-search` 额外做一次 Qwen 服务端联网搜索验证（更多费用）。
- 日志目录：`<gateway>\logs\`；最新路径在 `gateway\gateway.logs`。常见非阻断信息：`trusted_proxy_ranges is not set`、`gc.freeze pinned ...`、远程 beta headers 配置拉取失败后回退本地副本。
- 常见失败：端口 4000 已占用（先确认是否是本网关实例；`stop-gateway.ps1` 只停止属于本网关目录的进程）；缺少 Key（回阶段 1）；LiteLLM 未安装/版本不对（`install-litellm.log`）；`/v1/models` 缺路由（重新运行 `install_gateway.ps1` 并检查 `config.yaml` 与 `gateway.manifest.json`）。

## 9. 移除网关（可选、需用户确认）

1. 停止网关：`stop-gateway.ps1`。
2. 注销任务：`Unregister-ScheduledTask -TaskName ClaudeLocalModelGateway -Confirm:$false`（仅当你希望撤销登录自启）。
3. 备份后删除 `%LOCALAPPDATA%\ClaudeLauncher\gateway` 目录会删除 Key 与虚拟环境；这不是回退 Claude 配置的必需步骤。先确认用户不再需要本地网关。
4. 若不希望删除密钥文件，可只停止任务并关闭自启，保留目录供以后重启用。
