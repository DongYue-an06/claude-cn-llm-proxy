# Security Policy

## Supported versions

Only the current `main` branch (currently v0.2.x) receives security fixes.

## Reporting a vulnerability

Please do **not** open a public issue containing API keys, tokens, local configuration files, or personal session content. Report privately to the repository maintainers (for example via GitHub Security Advisories when the repository is published), with:

- affected script/file and version;
- reproduction steps on a sanitized environment;
- impact (e.g., secret leak, unintended file write, privilege issue).

## Security model and expectations

- **Secrets:** API keys are entered only in a visible terminal via masked input (`scripts/setup-secrets.ps1`) or pre-set environment variables. Scripts and reports never print key values. `providers.env`, config backups, and `export-config.json` can contain sensitive material and must stay local.
- **Privilege:** Claude Desktop MSIX installation and the third-party Chinese patch may require administrator/UAC approval. The patch may take ownership of the app directory when `-AllowTakeOwnership` is used. Do not run these scripts in unattended environments where UAC/ownership changes are unacceptable.
- **Supply chain:** Auto mode downloads a pinned official Claude Desktop MSIX and a pinned third-party Chinese patch archive from official/upstream sources and verifies hashes/signatures before use. Any version override (`-AllowUnverified`, `-AllowArchiveHashMismatch`, user-supplied MSIX/patch) is an explicit risk accepted by the user. This repository does not redistribute Claude Desktop or the localization patch binaries.
- **Network:** The gateway listens on `127.0.0.1` only. The generated 3P configuration opens WebFetch egress by default for full functionality and disables auto-updates to protect local patches; both are disclosed in the Skill plan. Use `--restrict-egress` to avoid opening wildcard egress.
- **Third-party localization patch:** This is a community project, not an Anthropic language pack. It modifies app resources and invalidates Authenticode signatures. Review its README and source before installing; run it only if you accept the modification.
- **DSH Bundle:** The npm package `dsh-claude-cn-llm-proxy` declares no runtime dependencies or lifecycle scripts; its Host entry only reads the packaged `SKILL.md` and registers a skill provider. Installing any DSH plugin executes third-party Host code in-process with the user's permissions. Verify the package name, version, and source; a plugin-market listing is not a security audit.
- **Dependencies:** LiteLLM is installed into a local `.venv` at a pinned version. Review upgrades; LiteLLM's provider behavior (e.g., metadata stripping) can change between versions and affect features such as Qwen server-side search.
- **No credentials in reports:** When sharing reports, screenshots, or logs, remove API keys, local usernames/paths, and private conversation content. The report generator redacts the current user profile path, but human review is still required.

## Out of scope

- Circumventing provider billing, authentication, rate limits, or terms of service.
- Redistributing proprietary Claude Desktop binaries or modified application files.
- Supporting environment configurations explicitly listed as unsupported in `README.md`.
