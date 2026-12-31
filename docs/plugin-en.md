# Claude Desktop with Chinese LLMs

This DSH Bundle adds the `claude-cn-llm-proxy` skill to DeepSeek Harness (DSH). It ships no standalone tools or settings page and makes no network request when it loads. The Host plugin only reads the packaged Skill and registers it with the DSH skill registry.

## What the skill helps with

On Windows, the skill guides an agent through installing and localizing Claude Desktop, then connecting it to DeepSeek, Kimi, or Qwen through a local LiteLLM gateway. It covers 1M routes, five effort levels, Auto mode, Ultracode, automatic compaction, estimated pricing, staged verification, and rollback. The agent is instructed to run a read-only preflight first and wait for confirmation before making changes.

## Requirements

- DSH 0.4.x, tested with `0.4.0-rc.2`.
- A DSH agent preset that exposes skills, such as Standard. The Minimal preset does not load skills.
- Windows 10 build 19041+ or Windows 11 x64 for the skill's setup workflow.
- For an actual setup: your own DeepSeek/Kimi/Qwen API keys, administrator approval (UAC) for Claude Desktop and the third-party Chinese patch, and a small paid request if you accept live verification.

## Install

1. Open **Plugins** in DSH → **Add plugin**. Enter the absolute local path of the cloned repository or of the prebuilt `dsh-claude-cn-llm-proxy-0.2.0.tgz` from the v0.2.0 GitHub Release. Once the npm package is published, `dsh-claude-cn-llm-proxy` is the simplest target to enter there.
2. Keep the bundle row `claude-cn-llm-proxy-skill` enabled. A restart is normally unnecessary.
3. Use one installation method. If you already installed this Skill manually under `%USERPROFILE%\.dsh\skills\claude-cn-llm-proxy`, that user-level copy takes precedence over the bundled copy. Remove it or move it outside the skills directory before relying on this bundle.

## Use

Open a new session and type `/claude-cn-llm-proxy`, or ask in natural language, for example:

> 帮我安装克劳德桌面版然后接入 deepseek

The first turn runs the Skill's read-only preflight and shows a plan. Nothing is installed or changed until you confirm. Never put an API key in the chat; the Skill asks you to enter it in a visible terminal with hidden input.

## Verify

- `/claude-cn-llm-proxy` loads and the Skill's base directory points inside the installed plugin package.
- The skill's `docs/verification.md` explains read-only preflight, gateway probes, the optional live check, and the limits of v0.2.0 verification. A clean Windows VM run of the complete automatic installation is still outstanding.

## Update and uninstall

Update the bundle from DSH's plugin page. Removing it unregisters the bundled Skill provider. It does not uninstall Claude Desktop, stop the local gateway, or revert Claude Desktop configuration; use the Skill's backup and rollback steps first if you want to undo those changes.

## Security notes

- The bundle entry `index.js` reads the packaged `SKILL.md` and registers one read-only skill provider. It contains no credentials or network code, has no install scripts, and declares no runtime dependencies.
- The skill can later run local PowerShell and Python scripts, install software, and call model APIs, with your approval. Its scripts never print API keys. Keys live in a local `providers.env` file with restricted ACL.
- Plugin installations run third-party code inside DSH. Install only from the official repository or the package name above. Being listed in a market is not a security audit.

## Scope

This is an unofficial project, not affiliated with Anthropic. The bundled Skill is Windows-only. macOS, Linux, Claude Code standalone installation, other DSH hosts, and GLM/MiniMax providers are outside v0.2.0.
