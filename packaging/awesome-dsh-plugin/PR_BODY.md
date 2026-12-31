## Summary

Adds `DongYue-an06/claude-cn-llm-proxy`: a Windows-focused skill bundle that guides an agent through installing/localizing Claude Desktop and connecting it to DeepSeek, Kimi, and Qwen through a local LiteLLM gateway.

## Bundle facts

- The repository declares a `dsh.bundle` manifest (`cordis.patch.yml`) and targets DSH `^0.4.0-rc.2` (tested with `0.4.0-rc.2`).
- The Host plugin is zero-dependency ESM. On load it only reads the packaged `SKILL.md` and registers the `claude-cn-llm-proxy` skill provider; it has no lifecycle scripts, credentials, or network code.
- Version `0.2.0` is available as a prebuilt tarball from the v0.2.0 GitHub Release: `https://github.com/DongYue-an06/claude-cn-llm-proxy/releases/download/v0.2.0/dsh-claude-cn-llm-proxy-0.2.0.tgz`.
- `plugin_manager.install_bundle` with the prebuilt tarball was verified on DSH `0.4.0-rc.2`: `application: applied`, no warnings. A same-code tarball under an independent package name confirmed the skill resources load from the installed package directory.
- Repository topic `dsh-plugin` is set. The repository was created on 2026-12-31T16:10:44Z. This PR was opened shortly before the one-day mark, relying on the documented automatic gate recheck; at submission the only gate failure was repository age, and the check message states that no resubmission or push is required.

## Notes

- npm publication is pending because npm's website registration/login was temporarily unavailable from the author's network. This entry uses the GitHub Release tarball as the prebuilt package for now; the same bundle can be mapped to npm later.
- The skill is Windows-only and drives explicit, staged local setup with user confirmation, UAC for Claude Desktop/localization, and local API keys; no API keys or vendor binaries are included in the npm package or repository.

Thanks for maintaining the list!
