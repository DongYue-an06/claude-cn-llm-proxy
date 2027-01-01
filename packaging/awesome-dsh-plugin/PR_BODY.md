## Summary

Adds `DongYue-an06/claude-cn-llm-proxy`: a Windows-focused skill bundle that guides an agent through installing/localizing Claude Desktop and connecting it to DeepSeek, Kimi, and Qwen through a local LiteLLM gateway.

## Bundle facts

- The repository declares a `dsh.bundle` manifest (`cordis.patch.yml`) and targets DSH `^0.4.0-rc.2` (tested with `0.4.0-rc.2`).
- The Host plugin is zero-dependency ESM. On load it only reads the packaged `SKILL.md` and registers the `claude-cn-llm-proxy` skill provider; it has no lifecycle scripts, credentials, or network code.
- Version `0.2.0` is published on npm as `dsh-claude-cn-llm-proxy@0.2.0`; a prebuilt tarball is also available from the v0.2.0 GitHub Release.
- Installation on DSH `0.4.0-rc.2` was verified both from npm (`plugin_manager.install_bundle dsh-claude-cn-llm-proxy@0.2.0`: `application: applied`, no warnings; a fresh session loaded the skill resources from the installed package directory) and from the prebuilt tarball.
- Repository topic `dsh-plugin` is set. Both required checks (`check` and `Submission gate`) now pass: after the repository passed one day, a real entry update (removing the now-unnecessary optional `tarball` field) re-ran the checks and the gate passed.

## Notes

- The npm package `dsh-claude-cn-llm-proxy@0.2.0` is published on the public npm registry. The v0.2.0 GitHub Release also provides the same bundle as a prebuilt tarball.
- Installation from the npm registry was verified on DSH `0.4.0-rc.2`: installing `dsh-claude-cn-llm-proxy@0.2.0` through the plugin manager returned `application: applied` with no warnings, and a fresh session loaded the skill resources from the installed package directory.
- The skill is Windows-only and drives explicit, staged local setup with user confirmation, UAC for Claude Desktop/localization, and local API keys; no API keys or vendor binaries are included in the npm package or repository.

Thanks for maintaining the list!
