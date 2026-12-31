# awesome-dsh-plugin 收录材料

本目录保存向 [awesome-dsh-plugin](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin) 提交收录用的条目与 PR 正文。

## 当前状态

- 条目文件：`DongYue-an06__claude-cn-llm-proxy.yml`（复制到上游的 `data/plugins/`）。
- PR 正文：`PR_BODY.md`。
- 仓库 topic：`dsh-plugin` 已添加。
- 上游要求：仓库声明 `dsh.bundle` manifest、真实可用、创建满 1 天、向 `data/plugins/` 提 PR 并经过维护者审核。
- 仓库创建时间：`2026-12-31T16:10:44Z`；最早满足“满 1 天”条件：`2027-01-01T16:10:44Z`（Asia/Shanghai 为 `2027-01-02 00:10:44`）。
- **已提交 PR**：[awesome-dsh-plugin#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692)，来自 fork 分支 `DongYue-an06:add/dongyue-an06-claude-cn-llm-proxy`（commit `7e23f681`，只新增上述 YAML）。基础 `PR check` 通过；`Submission gate` 当时仅因仓库未满 1 天失败，上游说明会自动重跑，无需重提或 push。尚未合并，最终收录由维护者审核决定。
- Fork 与分支：`DongYue-an06/awesome-dsh-plugin` 的 `add/dongyue-an06-claude-cn-llm-proxy` 已推送。
- 当前 npm 包尚未发布（npm 网站登录/注册访问受限），条目通过 GitHub Release 的预构建 tarball 提供安装；npm 发布后可继续使用同一 URL/名称映射。

## 提交与跟进步骤

1. 已确认 v0.2.0 Release 附件 `dsh-claude-cn-llm-proxy-0.2.0.tgz` 可下载，`package.json` 声明 `dsh.bundle.patch`，`dsh-plugin` topic 存在。
2. 已通过 fork 分支 `DongYue-an06:add/dongyue-an06-claude-cn-llm-proxy` 提交 PR [#28692](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin/pull/28692)。
3. 等待年龄条件满足后由上游自动重跑 `Submission gate`，并按需回应维护者审核意见；不要重复提交、强推空提交或绕过检查。
4. 合并后站点、dshmarket 与索引会自动更新（通常一天内）；之后在 DSH 里通过 dshmarket 或添加索引源 `https://cdn.jsdelivr.net/npm/dsh-plugin-catalog/index.json` 搜索。

注：DSH 自带 Discover 的该社区索引主要覆盖 npm 上已发布的版本；GitHub-only 条目在 dshmarket 的展示与安装依赖其读取 GitHub 清单或 Release 预构建包，本仓库尚未实际被收录，该路径也未验证；npm 发布前不保证出现在自带 Discover 的索引结果里。
