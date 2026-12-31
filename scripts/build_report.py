#!/usr/bin/env python3
"""Build a redacted Markdown setup/verification report from collected JSON."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from common import default_paths, load_json, load_known_good, redact_paths_for_public

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def table_row(*cells: Any) -> str:
    return "| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--preflight", default=None, help="JSON output of preflight.py --json")
    ap.add_argument("--probe", default=None, help="JSON output of probe_gateway.py --json")
    ap.add_argument("--evidence", default=None, help="JSON output of verify_evidence.py --json (optional deep verification)")
    ap.add_argument("--providers", default=None)
    ap.add_argument("--mode", choices=["basic", "standard", "deep"], default="basic")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    known = load_known_good()
    pf = load_json(args.preflight, {}) if args.preflight else {}
    pr = load_json(args.probe, {}) if args.probe else {}
    ev = load_json(args.evidence, {}) if args.evidence else {}
    if not isinstance(pf, dict):
        pf = {}
    if not isinstance(pr, dict):
        pr = {}
    if not isinstance(ev, dict):
        ev = {}
    paths = default_paths()
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime())
    out = Path(args.out) if args.out else paths["verification"] / f"setup-report-{stamp}.md"
    out.parent.mkdir(parents=True, exist_ok=True)

    env = pf.get("environment", {}) if isinstance(pf.get("environment"), dict) else {}
    cd = pf.get("claude_desktop", {}) if isinstance(pf.get("claude_desktop"), dict) else {}
    loc = pf.get("localization", {}) if isinstance(pf.get("localization"), dict) else {}
    gw = pf.get("gateway", {}) if isinstance(pf.get("gateway"), dict) else {}
    d3p = pf.get("desktop_3p", {}) if isinstance(pf.get("desktop_3p"), dict) else {}
    us = pf.get("user_settings", {}) if isinstance(pf.get("user_settings"), dict) else {}
    recs = pf.get("recommendations", []) if isinstance(pf.get("recommendations"), list) else []
    providers = args.providers or ",".join(pr.get("providers", []) if isinstance(pr.get("providers"), list) else pf.get("selected_providers", []) or [])

    probe_ok = pr.get("ok")
    live_rows = []
    checks = pr.get("checks", {}) if isinstance(pr.get("checks"), dict) else {}
    for item in checks.get("live", []) if isinstance(checks.get("live"), list) else []:
        if isinstance(item, dict):
            live_rows.append((item.get("model"), item.get("ok"), item.get("status"), item.get("elapsed_s"), ",".join(item.get("content_types", [])), item.get("reply_preview", "")))
    qs = checks.get("qwen_server_search") if isinstance(checks.get("qwen_server_search"), dict) else None

    lines: list[str] = []
    lines.append("# 克劳德接入国模（claude-cn-llm-proxy）验收报告")
    lines.append("")
    lines.append(f"- 生成时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())}")
    lines.append(f"- Skill 版本：{known.get('skill_version', '?')}；验证模式：{args.mode}")
    lines.append(f"- 选择厂商：{providers or '（未指定）'}")
    lines.append("- 说明：这是本机环境的事实记录，不等于厂商账单或所有上层功能的完整证明。未验证项见文末。")
    lines.append("")
    lines.append("## 1. 环境摘要")
    lines.append("")
    lines.append(table_row("项目", "结果"))
    lines.append(table_row("---", "---"))
    lines.append(table_row("系统", env.get("os", "?")))
    lines.append(table_row("Python / 管理员 / uv", f"{env.get('python', '?')} / {env.get('admin', '?')} / {env.get('uv', '?')}"))
    lines.append(table_row("磁盘可用", f"{env.get('free_gb_localappdata', '?')} GB"))
    lines.append(table_row("Claude Desktop", f"{cd.get('version', '未安装')}（已验证基线 {cd.get('known_good_version', '?')}，匹配={cd.get('version_matches_known_good')}）"))
    lines.append(table_row("简体中文资源", f"zh-CN.json={loc.get('zh_cn_resource_present')}；备份数={loc.get('zh_cn_backups_count')}；locale={loc.get('locale', {})}"))
    lines.append(table_row("Auto 标签增强（可选外观）", loc.get("auto_chip_state", "not_checked")))
    lines.append("")
    lines.append("## 2. 网关与配置")
    lines.append("")
    lines.append(table_row("项目", "结果"))
    lines.append(table_row("---", "---"))
    lines.append(table_row("网关目录", gw.get("dir", "?")))
    lines.append(table_row("配置 / 健康 / 端口", f"config={gw.get('config_exists')} / health={gw.get('health_ok')} / port={gw.get('port_listening')}"))
    lines.append(table_row("已配置厂商", ", ".join(gw.get("providers", []) or []) or "无"))
    lines.append(table_row("LiteLLM 版本", gw.get("litellm_version") or "未安装"))
    lines.append(table_row("登录自启任务", (gw.get("scheduled_task") or {}).get("State", "无")))
    key_state = "；".join(f"{k}={'有' if v else '缺'}" for k, v in (gw.get("required_keys") or {}).items())
    lines.append(table_row("密钥存在性（不显示值）", f"LITELLM_MASTER_KEY={'有' if gw.get('master_key_present') else '缺'}；{key_state}"))
    lines.append(table_row("3P 配置", f"provider={d3p.get('inferenceProvider')}；url={d3p.get('inferenceGatewayBaseUrl')}；key={d3p.get('key_state')}；autoMode={d3p.get('autoModeEnabled')}；autoUpdateDisabled={d3p.get('disableAutoUpdates')}"))
    lines.append(table_row("3P 模型", "、".join(f"{m.get('label') or m.get('name')}" for m in d3p.get("models", []) if isinstance(m, dict)) or "无"))
    lines.append(table_row("用户设置", f"autoCompact 相关={','.join((us.get('owned_model_settings') or {}).keys()) or '无'}；enableWorkflows={us.get('enableWorkflows')}；language={us.get('language')}"))
    lines.append("")
    lines.append("## 3. 网关连通性探测")
    lines.append("")
    if pr:
        h = checks.get("health", {})
        m = checks.get("models", {})
        lines.append(f"- 基本探测：{'通过' if probe_ok else '未通过'}；health={h.get('ok')} status={h.get('status')}；models={m.get('ok')}（发现 {m.get('found_count')} 条，缺失：{', '.join(m.get('missing', []) or []) or '无'}）")
        if live_rows:
            lines.append("")
            lines.append(table_row("模型", "成功", "HTTP", "耗时s", "响应块", "回复预览"))
            lines.append(table_row("---", "---", "---", "---", "---", "---"))
            for row in live_rows:
                lines.append(table_row(*row))
        if qs:
            lines.append("")
            lines.append(f"- Qwen 服务端 web_search 标记钩子：{'通过' if qs.get('ok') else '未通过'}；content types={','.join(qs.get('content_types', []))}；URL 数={len(qs.get('urls', []))}")
    else:
        lines.append("- 未提供 probe JSON；未做网关探测。")
    lines.append("")
    lines.append("## 4. 深度证据摘要")
    lines.append("")
    if ev and isinstance(ev.get("sessions"), list):
        for s in ev["sessions"]:
            if not isinstance(s, dict):
                continue
            lines.append(f"- 会话 {s.get('name')}：models={','.join(s.get('models', [])) or '-'}；efforts={','.join(s.get('efforts', [])) or '-'}；turns={s.get('assistant_turns')}；images={s.get('image_blocks')}；tools={s.get('tools')}；tool_errors={s.get('tool_errors')}；websearch={s.get('websearch_results')}（真实链接结果 {s.get('websearch_real_link_results')}）；webfetch={s.get('webfetch_results')}")
        agg = ev.get("aggregate", {}) if isinstance(ev.get("aggregate"), dict) else {}
        lines.append(f"- 汇总：efforts_observed={','.join(agg.get('efforts_observed', []))}；五档齐全={agg.get('five_efforts_observed')}；真实搜索链接={agg.get('any_real_websearch_links')}")
    else:
        lines.append("- 未提供深度证据摘要（基础模式可以省略）。")
    lines.append("")
    lines.append("## 5. 待办与建议")
    lines.append("")
    if recs:
        for r in recs:
            lines.append("- " + str(r))
    else:
        lines.append("- 预检未发现明显待办。")
    lines.append("")
    lines.append("## 6. 未验证边界")
    lines.append("")
    lines.append("- 基础模式只验证安装、配置、网关健康/模型列表与可选的真实调用；深层 UI 功能需另行按验收清单执行。")
    lines.append("- 接近 1M 长上下文压力、严格 JSON Schema、并行工具调用、MCP、Ultracode 大型工作流不在基础验收范围内。")
    lines.append("- DeepSeek Pro 为纯文本，图片显示为 [Unsupported Image]；Kimi Messages 仅支持图片块；Claude Desktop 对 PDF/视频仅传文件引用，需工具间接处理。")
    lines.append("- Auto 标签增强是可选的本机前端外观补丁，不是 Auto 权限模式本身；本 Skill 首版不自动应用它。")
    lines.append("- 费用为 Claude Desktop 估算，不是厂商账单。")
    lines.append("")
    lines.append("## 7. 参考文件")
    lines.append("")
    for label, path in [("预检 JSON", args.preflight), ("网关探测 JSON", args.probe), ("深度证据 JSON", args.evidence)]:
        if path:
            lines.append(f"- {label}：{path}")
    lines.append("")
    text = redact_paths_for_public("\n".join(lines))
    out.write_text(text, encoding="utf-8", newline="\n")
    result = {"ok": True, "out": str(out), "mode": args.mode, "providers": providers}
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"Report written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
