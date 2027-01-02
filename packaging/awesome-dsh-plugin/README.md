# awesome-dsh-plugin 收录材料

本目录保存向 [awesome-dsh-plugin](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin) 提交收录用的条目与 PR 正文。

## 当前状态

- 条目文件：`DongYue-an06__claude-cn-llm-proxy.yml`（复制到上游的 `data/plugins/`）。
- PR 正文：`PR_BODY.md`。
- 仓库 topic：`dsh-plugin` 已添加。
- 上游要求：仓库声明 `dsh.bundle` manifest、真实可用、创建满 1 天、向 `data/plugins/` 提 PR 并经过维护者审核。
- 仓库创建时间：`2026-12-31T16:10:44Z`；最早满足“满 1 天”条件：`2027-01-01T16:10:44Z`（Asia/Shanghai 为 `2027-01-02 00:10:44`）。
- **已合并收录**：[awesome-dsh-plugin#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692) 于 2027-01-02 03:41（Asia/Shanghai）由维护者 fkysly 合并（合并提交 `e0c6fab4`）；条目已进入上游 `data/plugins/`，并出现在 `dsh-plugin-catalog@2027.102.45115` 中，版本 `0.2.0`。[市场页](https://awesome-dsh-plugin.com/p/DongYue-an06/claude-cn-llm-proxy/)
- Fork 与分支：`DongYue-an06/awesome-dsh-plugin` 的 `add/dongyue-an06-claude-cn-llm-proxy` 已推送。
- npm 包 `dsh-claude-cn-llm-proxy@0.2.0` 已发布，并在 DSH `0.4.0-rc.2` 中验证了从 registry 安装与 Skill 加载；条目以 npm 为正式安装源（v0.2.0 Release 附件仍可手动安装）。

## 提交与跟进步骤

1. 已确认 v0.2.0 Release 附件 `dsh-claude-cn-llm-proxy-0.2.0.tgz` 可下载，`package.json` 声明 `dsh.bundle.patch`，`dsh-plugin` topic 存在。
2. 已通过 fork 分支 `DongYue-an06:add/dongyue-an06-claude-cn-llm-proxy` 提交 PR [#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692)。
3. PR 已合并并进入目录。后续变更（例如更新描述/条目）按新增 PR 或维护者约定处理；不要重复提交已合并的 PR 或绕过检查。
4. 合并后站点、dshmarket 与索引会自动更新（通常一天内）；之后在 DSH 里通过 dshmarket 或添加索引源 `https://cdn.jsdelivr.net/npm/dsh-plugin-catalog/index.json` 搜索。

注：已收录；条目中的可选 `tarball` 字段已移除，npm 包 `dsh-claude-cn-llm-proxy@0.2.0` 为正式安装源，v0.2.0 Release 附件仍可用于手动安装。若 dshmarket 本地缓存未刷新，可刷新市场或稍候重试。
