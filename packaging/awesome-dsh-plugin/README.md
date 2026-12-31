# awesome-dsh-plugin 收录材料

本目录保存向 [awesome-dsh-plugin](https://github.com/awesome-dsh-plugin/awesome-dsh-plugin) 提交收录用的条目与 PR 正文。

## 当前状态

- 条目文件：`DongYue-an06__claude-cn-llm-proxy.yml`（复制到上游的 `data/plugins/`）。
- PR 正文：`PR_BODY.md`。
- 仓库 topic：`dsh-plugin` 已添加。
- 上游要求：仓库声明 `dsh.bundle` manifest、真实可用、创建满 1 天、向 `data/plugins/` 提 PR 并经过维护者审核。
- 仓库创建时间：`2026-12-31T16:10:44Z`；最早满足“满 1 天”条件：`2027-01-01T16:10:44Z`（Asia/Shanghai 为 `2027-01-02 00:10:44`）。
- **尚未提交 PR**：在满足仓库年龄条件后，将上面的 YAML 加入上游 `data/plugins/` 并提交 PR。收录取决于维护者审核；提交不等于一定通过。
- Fork 与分支已就绪：`DongYue-an06/awesome-dsh-plugin` 的 `add/dongyue-an06-claude-cn-llm-proxy`（commit `7e23f681`）只新增上述 YAML，与 fork 的 `main` 相比 ahead 1；可在满足条件后直接用该分支向上游开 PR。
- 当前 npm 包尚未发布（npm 网站登录/注册访问受限），条目通过 GitHub Release 的预构建 tarball 提供安装；npm 发布后可继续使用同一 URL/名称映射。

## 提交步骤（满 1 天后）

1. 确认 v0.2.0 Release 附件 `dsh-claude-cn-llm-proxy-0.2.0.tgz` 可下载，且 `package.json` 声明 `dsh.bundle.patch`、`dsh-plugin` topic 存在。
2. 使用已准备好的 fork 分支 `DongYue-an06:add/dongyue-an06-claude-cn-llm-proxy`（或重新在 `data/plugins/` 新增本目录的 YAML，文件名必须为 `DongYue-an06__claude-cn-llm-proxy.yml`）。
3. 用 `PR_BODY.md` 作为 PR 正文提交 PR；等待 CI 与维护者审核。
4. 合并后站点、dshmarket 与索引会自动更新（通常一天内）；之后在 DSH 里通过 dshmarket 或添加索引源 `https://cdn.jsdelivr.net/npm/dsh-plugin-catalog/index.json` 搜索。

注：DSH 自带 Discover 的该社区索引主要覆盖 npm 上已发布的版本；GitHub-only 条目在 dshmarket 的展示与安装依赖其读取 GitHub 清单或 Release 预构建包，本仓库尚未实际被收录，该路径也未验证；npm 发布前不保证出现在自带 Discover 的索引结果里。
