/**
 * Self-checks for the DSH bundle packaging and its packaged skill provider.
 * Runs with Node.js >= 20 and npm; no network access or API keys are required.
 */

import assert from 'node:assert/strict'
import { execSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const fromRoot = (...parts) => path.join(root, ...parts)
const readText = async (...parts) => (await readFile(fromRoot(...parts), 'utf8')).replace(/^\uFEFF/, '')
const readJson = async (...parts) => JSON.parse(await readText(...parts))

function parseFrontmatter(markdown) {
  const block = markdown.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/)
  assert.ok(block, 'SKILL.md must start with YAML frontmatter')
  const text = block[1]
  const name = text.match(/^name:\s*([^\r\n]+)\s*$/m)?.[1]?.trim()
  const rawDescription = text.match(/^description:\s*(.+?)\s*$/m)?.[1]
  const rawUser = text.match(/^user-invocable:\s*([^\r\n]+)\s*$/m)?.[1]?.trim()
  const rawModel = text.match(/^disable-model-invocation:\s*([^\r\n]+)\s*$/m)?.[1]?.trim()
  assert.ok(name, 'SKILL.md must declare name')
  assert.ok(rawDescription, 'SKILL.md must declare description')
  const description = rawDescription.startsWith('"') ? JSON.parse(rawDescription) : rawDescription
  const toBool = (value) => !/^(false|no|off|0)$/i.test(value)
  return {
    name,
    description,
    invocation: {
      modelInvocable: rawModel === undefined ? true : !toBool(rawModel),
      userInvocable: rawUser === undefined ? true : toBool(rawUser),
    },
  }
}

console.log('[bundle-test] manifest and patch')
const pkg = await readJson('package.json')
assert.equal(pkg.name, 'dsh-claude-cn-llm-proxy')
assert.match(pkg.version, /^\d+\.\d+\.\d+$/)
assert.equal(pkg.dsh?.bundle?.patch, './cordis.patch.yml')
assert.equal(pkg.exports?.['.'], './index.js')
assert.equal(pkg.exports?.['./package.json'], './package.json')
assert.equal(pkg.exports?.['./cordis.patch.yml'], './cordis.patch.yml')
assert.equal(pkg.exports?.['./locale/*.json'], './locale/*.json')
assert.equal(pkg.exports?.['./icon'], './icon.svg')
assert.equal(pkg.icon, './icon.svg')
assert.equal(typeof pkg.engines?.dsh, 'string')
assert.match(pkg.engines.dsh, /^(\^|~|>=)/)
assert.equal(pkg.engines?.node, '>=20')
assert.equal(pkg.dependencies, undefined, 'the bundle must not add runtime dependencies')
for (const hook of ['preinstall', 'install', 'postinstall', 'prepare', 'prepack']) {
  assert.equal(pkg.scripts?.[hook], undefined, `unexpected lifecycle script: ${hook}`)
}
const patch = await readFile(fromRoot('cordis.patch.yml'), 'utf8')
assert.match(patch, /^- insert:/m)
assert.match(patch, /^\s+- id: claude-cn-llm-proxy-skill\s*$/m)
assert.match(patch, /^\s+name: dsh-claude-cn-llm-proxy\s*$/m)

const skillFiles = [
  'SKILL.md',
  'README.md',
  'CHANGELOG.md',
  'LICENSE',
  'SECURITY.md',
  'scripts/preflight.py',
  'scripts/install_gateway.ps1',
  'scripts/providers.json',
  'scripts/known_good.json',
  'references/install.md',
  'references/providers.md',
  'references/troubleshooting.md',
  'assets/fixtures/README.md',
  'examples/quickstart.md',
]
for (const file of skillFiles) {
  assert.ok(existsSync(fromRoot(file)), `missing packaged file: ${file}`)
}

console.log('[bundle-test] packaged skill provider')
const markdown = await readFile(fromRoot('SKILL.md'), 'utf8')
const frontmatter = parseFrontmatter(markdown)
assert.equal(frontmatter.name, 'claude-cn-llm-proxy')
assert.ok(frontmatter.description.length > 80)
assert.deepEqual(frontmatter.invocation, { modelInvocable: true, userInvocable: true })

const plugin = await import(`${pathToFileURL(fromRoot('index.js')).href}?bundle-test=${Date.now()}`)
assert.equal(plugin.name, 'claude-cn-llm-proxy-skill')
assert.deepEqual(plugin.inject, ['skills'])
let registeredProvider
plugin.apply({
  skills: {
    registerProvider(factory) {
      registeredProvider = factory({
        invalidate() {},
        signal: new AbortController().signal,
      })
    },
  },
})
assert.ok(registeredProvider, 'apply() must register a skill provider')
assert.equal(registeredProvider.name, 'claude-cn-llm-proxy')

const candidates = await registeredProvider.list({})
assert.equal(candidates.length, 1)
const candidate = candidates[0]
assert.equal(candidate.name, frontmatter.name)
assert.equal(candidate.description, frontmatter.description)
assert.deepEqual(candidate.invocation, frontmatter.invocation)
assert.equal(candidate.provider, 'claude-cn-llm-proxy')
assert.equal(candidate.source, 'bundled')
assert.equal(candidate.rank, 600)
assert.equal(candidate.resourceBase?.kind, 'directory')
assert.equal(path.resolve(candidate.resourceBase.path), root)

const definition = await registeredProvider.get(candidate, {})
assert.equal(definition.name, candidate.name)
assert.equal(definition.description, candidate.description)
assert.deepEqual(definition.invocation, candidate.invocation)
assert.equal(path.resolve(definition.resourceBase.path), root)
assert.ok(!definition.content.startsWith('---'), 'loaded body must not contain YAML frontmatter')
assert.ok(definition.content.trimStart().startsWith('# 克劳德接入国模（claude-cn-llm-proxy）'))
assert.ok(definition.content.includes('## 1. 铁律'))
assert.ok(!definition.content.includes('description: "克劳德接入国模'), 'frontmatter leaked into body')
for (const file of ['scripts/preflight.py', 'scripts/generate_desktop_config.py', 'references/install.md']) {
  assert.ok(existsSync(path.join(definition.resourceBase.path, file)))
}

console.log('[bundle-test] display metadata and icon')
for (const language of ['en', 'zh']) {
  const locale = await readJson('locale', `${language}.json`)
  assert.ok(locale.meta?.title?.trim(), `missing meta.title for ${language}`)
  assert.ok(locale.meta?.description?.trim(), `missing meta.description for ${language}`)
  assert.ok(existsSync(fromRoot(locale.meta.detail)), `missing detail document for ${language}`)
}
const icon = await readFile(fromRoot('icon.svg'), 'utf8')
assert.match(icon, /<svg\b/)
assert.match(icon, /viewBox="0 0 256 256"/)
assert.ok(icon.length < 256 * 1024)
assert.ok(!/<(?:script|image|foreignObject)\b/i.test(icon))
assert.ok(!/\b(?:href|src)\s*=\s*["']https?:/i.test(icon))

console.log('[bundle-test] npm pack contents')
let packOutput
try {
  packOutput = execSync('npm pack --dry-run --json', {
    cwd: root,
    encoding: 'utf8',
    windowsHide: true,
    timeout: 120000,
    stdio: ['ignore', 'pipe', 'pipe'],
  })
} catch (error) {
  throw new Error(`npm pack --dry-run --json failed (npm is required for this check): ${error.message}`)
}
const packed = JSON.parse(packOutput)
const pack = Array.isArray(packed) ? packed[0] : packed
assert.ok(pack?.files?.length > 20, 'npm pack returned an unexpected file list')
const packedPaths = new Set(pack.files.map((entry) => entry.path.replace(/\\/g, '/')))
const requiredPacked = [
  'package.json',
  'index.js',
  'cordis.patch.yml',
  'icon.svg',
  'locale/en.json',
  'locale/zh.json',
  'docs/plugin-en.md',
  'docs/plugin-zh.md',
  'SKILL.md',
  'README.md',
  'LICENSE',
  'CHANGELOG.md',
  'SECURITY.md',
  'scripts/preflight.py',
  'scripts/install_gateway.ps1',
  'scripts/providers.json',
  'scripts/known_good.json',
  'references/install.md',
  'references/providers.md',
  'assets/fixtures/README.md',
  'examples/quickstart.md',
  'tests/test_bundle.mjs',
  'tests/test_core.py',
]
for (const file of requiredPacked) {
  assert.ok(packedPaths.has(file), `npm package is missing ${file}`)
}
for (const file of packedPaths) {
  assert.ok(!/^(?:\.git|\.github|\.env|providers\.env|export-config)/.test(file), `unexpected file in npm package: ${file}`)
  assert.ok(!/\.(?:env|log|msix|zip|tgz|private\..*)$/i.test(file), `sensitive or binary file in npm package: ${file}`)
  assert.ok(!/(^|\/)(?:__pycache__|\.pytest_cache)(\/|$)|\.py[co]$/i.test(file), `local Python cache in npm package: ${file}`)
}
assert.ok(pack.unpackedSize < 2 * 1024 * 1024, 'npm package is unexpectedly large')

console.log(`[bundle-test] OK: ${pack.files.length} files would be packed; provider metadata and content match SKILL.md.`)
