/**
 * DSH Bundle entry that exposes the packaged claude-cn-llm-proxy skill.
 *
 * The bundle only reads its packaged SKILL.md and registers a skill provider.
 * It makes no network requests, reads no credentials, and installs no tools.
 */

import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const PROVIDER_NAME = 'claude-cn-llm-proxy'
const SKILL_NAME = 'claude-cn-llm-proxy'
const SKILL_RANK = 600
const SKILL_FILE_URL = new URL('./SKILL.md', import.meta.url)
const RESOURCE_BASE = {
  kind: 'directory',
  path: fileURLToPath(new URL('./', import.meta.url)),
}
const INVOCATION = { modelInvocable: true, userInvocable: true }
// Keep this text in sync with SKILL.md frontmatter; tests/test_bundle.mjs enforces it.
const DESCRIPTION = "克劳德接入国模：为 Windows 上的 Claude Desktop 安装/汉化，并按用户所选接入 DeepSeek、Kimi、Qwen（千问）等国产模型的本地 LiteLLM 网关，配置 1M、五档思考、自动模式、Ultracode、自动压缩与费用显示，并做分阶段验收与回退。适用于“帮我安装claude桌面版然后接入xxx”“帮我安装克劳德桌面版并接入 deepseek/kimi/qwen”“给 Claude 加一个国产模型”“验证/诊断/修复/回滚 Claude 接国产模型”等请求。先只读预检并确认，分阶段执行，不是一键静默安装。"
const FRONTMATTER = /^---\r?\n[\s\S]*?\r?\n---[ \t]*(?:\r?\n|$)/

const CANDIDATE = {
  name: SKILL_NAME,
  description: DESCRIPTION,
  invocation: INVOCATION,
  provider: PROVIDER_NAME,
  source: 'bundled',
  resourceBase: RESOURCE_BASE,
  rank: SKILL_RANK,
  locator: SKILL_FILE_URL,
}

const provider = {
  name: PROVIDER_NAME,
  list: () => Promise.resolve([CANDIDATE]),
  async get(_candidate, options = {}) {
    const markdown = await readFile(SKILL_FILE_URL, {
      encoding: 'utf8',
      signal: options && options.signal,
    })
    return {
      name: CANDIDATE.name,
      description: CANDIDATE.description,
      invocation: CANDIDATE.invocation,
      provider: CANDIDATE.provider,
      source: CANDIDATE.source,
      resourceBase: RESOURCE_BASE,
      content: markdown.replace(FRONTMATTER, ''),
    }
  },
}

/** Cordis plugin name. */
export const name = 'claude-cn-llm-proxy-skill'
/** Service required by the packaged skill provider. */
export const inject = ['skills']

/** Register the packaged skill provider on `ctx.skills`. */
export function apply(ctx) {
  ctx.skills.registerProvider(() => provider)
}
