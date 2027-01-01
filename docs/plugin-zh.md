# 克劳德接入国模

这个 DSH Bundle 为 DeepSeek Harness（DSH）添加 `claude-cn-llm-proxy` 技能。它不提供额外工具或设置页面，加载时也不发网络请求；Host 插件只读取随包附带的 Skill，并把它注册到 DSH 的技能目录。

## 它能帮你做什么

在 Windows 上，该技能引导 Agent 安装并汉化 Claude Desktop，再通过本地 LiteLLM 网关接入 DeepSeek、Kimi、Qwen。内容包括 1M 路由、五档思考、自动模式、Ultracode、自动压缩、费用估算、分阶段验收与回退。Agent 会先做只读预检并等待确认，然后才变更系统。

## 环境要求

- DSH 0.4.x（已在 `0.4.0-rc.2` 上验证）。
- 使用会加载 Skill 的 DSH Agent 预设，例如标准模式；极简预设不加载 Skill。
- 技能的实际安装流程面向 Windows 10 build 19041+ / Windows 11 x64。
- 真正接入模型时：需要你自己的 DeepSeek/Kimi/Qwen API Key、安装 Claude Desktop 与第三方汉化补丁时的管理员授权（UAC），以及接受 live 验收时的一次极小付费请求。

## 安装

1. 在 DSH 打开 **插件** → **添加插件**，填写 npm 包名 `dsh-claude-cn-llm-proxy@0.2.0`。备选：填写已克隆仓库的绝对本地路径，或 v0.2.0 GitHub Release 中预构建的 `dsh-claude-cn-llm-proxy-0.2.0.tgz` 本地绝对路径。
2. 保持插件行 `claude-cn-llm-proxy-skill` 启用；通常不需要重启。
3. 两种安装方式只选一种。若你此前已手工安装到 `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy`，用户级目录中的同名 Skill 会优先于 Bundle 内的副本；请把它删除或移出 skills 目录，再依赖插件提供的版本。

## 使用

新开会话，输入 `/claude-cn-llm-proxy`，或直接用自然语言说：

> 帮我安装克劳德桌面版然后接入 deepseek

首轮只做只读预检并给出计划；在你确认前不会安装或修改任何内容。不要把 API Key 发到聊天里：技能会要求你在可见终端中以隐藏输入填写。

## 验证

- `/claude-cn-llm-proxy` 能加载，且 Skill 的基准目录位于已安装的插件包内。
- 技能仓库的 `docs/verification.md` 记录了只读预检、网关探测、可选 live 检查以及 v0.2.0 的验证边界。全新 Windows 虚拟机上的完整自动安装链路仍待验证。

## 更新与卸载

可在 DSH 插件页更新本 Bundle。移除 Bundle 会注销随包 Skill 提供器，但不会卸载 Claude Desktop、停止本地网关或回退 Claude Desktop 的配置；如需撤销这些改动，先用技能提供的备份与回退步骤。

## 安全说明

- Bundle 入口 `index.js` 只读取随包 `SKILL.md` 并注册一个只读 Skill 提供器；不含凭据与网络代码，没有安装脚本，也没有运行时依赖。
- 随后技能会在你同意后运行本地 PowerShell/Python 脚本、安装软件并调用模型 API。脚本不会打印 API Key；Key 保存在仅本机可读、限制 ACL 的 `providers.env`。
- 安装插件等同于在 DSH 中运行第三方代码，请只从官方仓库或上述包名安装。被插件市场收录不等于安全审计。

## 范围

本项目非 Anthropic 官方项目。随包 Skill 只面向 Windows；macOS、Linux、Claude Code 独立安装、其它 DSH 宿主以及 GLM/MiniMax 等厂商不在 v0.2.0 范围内。
