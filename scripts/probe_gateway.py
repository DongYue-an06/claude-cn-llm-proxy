#!/usr/bin/env python3
"""Probe the local gateway: health, model list, and optional tiny live requests.

Basic mode performs only read-only checks (/health/liveliness and /v1/models)
and costs nothing. --live sends a tiny /v1/messages request to each selected
model route (small paid usage); --qwen-search additionally verifies Qwen's
server-side web_search hook (one search, paid usage).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from common import (
    default_paths,
    load_json,
    load_provider_manifest,
    parse_env_file,
    parse_providers,
    provider_models,
)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SECRET_RE = re.compile(r"sk-[A-Za-z0-9_\-]{6,}|Bearer\s+[A-Za-z0-9_\-\.]{8,}|[a-f0-9]{48,}")


def safe_text(value: Any, limit: int = 300) -> str:
    return SECRET_RE.sub("[REDACTED]", str(value))[:limit]


def http_json(method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None, timeout: int) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            elapsed = round(time.time() - start, 2)
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = None
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "elapsed_s": elapsed, "json": parsed, "text": raw}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        elapsed = round(time.time() - start, 2)
        return {"ok": False, "status": exc.code, "elapsed_s": elapsed, "json": None, "text": raw}
    except Exception as exc:
        return {"ok": False, "status": None, "elapsed_s": round(time.time() - start, 2), "json": None, "text": f"{type(exc).__name__}: {exc}"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--providers", default=None, help="Selected providers; default: gateway.manifest.json or all")
    ap.add_argument("--gateway-dir", default=None)
    ap.add_argument("--port", type=int, default=None, help="Gateway port override (default: manifest, normally 4000)")
    ap.add_argument("--live", action="store_true", help="Send tiny paid /v1/messages requests to each selected model")
    ap.add_argument("--all-models", action="store_true", help="With --live, probe every selected model (default is also every selected model; kept for clarity)")
    ap.add_argument("--qwen-search", action="store_true", help="With --live, also verify Qwen web_search server tool marker hook (paid search)")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    manifest = load_provider_manifest()
    paths = default_paths()
    gateway_dir = Path(args.gateway_dir) if args.gateway_dir else paths["gateway"]
    gw_manifest = load_json(gateway_dir / "gateway.manifest.json", {}) or {}
    if args.providers:
        selected = parse_providers(args.providers, manifest)
    elif isinstance(gw_manifest.get("providers"), list) and gw_manifest["providers"]:
        selected = parse_providers(gw_manifest["providers"], manifest)
    else:
        selected = list(manifest["providers"].keys())
    env = parse_env_file(gateway_dir / "providers.env")
    master = env.get("LITELLM_MASTER_KEY", "")
    port = int(args.port or manifest["gateway"].get("port", 4000))
    base = f"http://127.0.0.1:{port}"
    result: dict[str, Any] = {
        "ok": True,
        "gateway_dir": str(gateway_dir),
        "providers": selected,
        "base_url": base,
        "checks": {},
        "warnings": [],
    }
    if not master:
        result["ok"] = False
        result["checks"]["master_key"] = {"ok": False, "detail": "LITELLM_MASTER_KEY missing in providers.env"}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else "LITELLM_MASTER_KEY is missing in providers.env")
        return 2

    health = http_json("GET", base + "/health/liveliness", {}, None, 5)
    result["checks"]["health"] = {"ok": health["ok"], "status": health["status"], "elapsed_s": health["elapsed_s"], "detail": safe_text(health["text"], 120)}
    headers = {"Authorization": "Bearer " + master, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
    models = http_json("GET", base + "/v1/models", headers, None, 15)
    model_ids: list[str] = []
    if models.get("json") and isinstance(models["json"].get("data"), list):
        model_ids = [str(x.get("id")) for x in models["json"]["data"] if isinstance(x, dict) and x.get("id")]
    expected = []
    for model in provider_models(manifest, selected):
        expected += [model["alias"], model["alias"] + "[1m]"]
    missing = [m for m in expected if m not in model_ids]
    result["checks"]["models"] = {
        "ok": bool(models["ok"] and not missing),
        "status": models["status"],
        "expected": expected,
        "found_count": len(model_ids),
        "missing": missing,
        "detail": safe_text(models["text"], 160) if not models["ok"] else "",
    }
    if not health["ok"] or not result["checks"]["models"]["ok"]:
        result["ok"] = False
        if not health["ok"]:
            result["warnings"].append("Health endpoint did not return HTTP 200.")
        if not result["checks"]["models"]["ok"]:
            result["warnings"].append("Model list check failed or expected model routes are missing.")

    if args.live:
        live: list[dict[str, Any]] = []
        for model in provider_models(manifest, selected):
            alias = model["alias"]
            body = {
                "model": alias,
                "max_tokens": 64,
                "messages": [{"role": "user", "content": "只回复：OK"}],
            }
            r = http_json("POST", base + "/v1/messages", headers, body, args.timeout)
            types: list[str] = []
            text_parts: list[str] = []
            usage = None
            if isinstance(r.get("json"), dict):
                usage = r["json"].get("usage")
                for block in r["json"].get("content", []) or []:
                    if isinstance(block, dict):
                        types.append(str(block.get("type")))
                        if block.get("type") == "text":
                            text_parts.append(str(block.get("text", "")))
            item = {
                "model": alias,
                "label": model["label"],
                "ok": r["ok"],
                "status": r["status"],
                "elapsed_s": r["elapsed_s"],
                "content_types": types,
                "reply_preview": safe_text(" ".join(text_parts), 80),
                "usage": usage,
            }
            if not r["ok"]:
                item["error_preview"] = safe_text(r["text"], 280)
            live.append(item)
        result["checks"]["live"] = live
        if not all(item["ok"] for item in live):
            result["ok"] = False
            result["warnings"].append("One or more live model probes failed; see checks.live.")

        if args.qwen_search and "qwen" in selected:
            qwen_models = manifest["providers"]["qwen"]["models"]
            alias = qwen_models[0]["alias"]
            body = {
                "model": alias,
                "max_tokens": 512,
                "messages": [{"role": "user", "content": "请使用联网搜索查一下 Python 3.14.0 正式发布日期，只回复一句结论和官方来源。"}],
                "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 1}],
            }
            r = http_json("POST", base + "/v1/messages", headers, body, 180)
            types = []
            urls: list[str] = []
            usage = None
            if isinstance(r.get("json"), dict):
                usage = r["json"].get("usage")
                for block in r["json"].get("content", []) or []:
                    if not isinstance(block, dict):
                        continue
                    types.append(str(block.get("type")))
                    if block.get("type") == "web_search_tool_result" and isinstance(block.get("content"), list):
                        urls += [str(x.get("url")) for x in block["content"] if isinstance(x, dict) and x.get("url")][:5]
            search_ok = bool(r["ok"] and "server_tool_use" in types and "web_search_tool_result" in types and urls)
            result["checks"]["qwen_server_search"] = {
                "model": alias,
                "ok": search_ok,
                "status": r["status"],
                "elapsed_s": r["elapsed_s"],
                "content_types": types,
                "urls": urls,
                "usage": usage,
                "error_preview": "" if r["ok"] else safe_text(r["text"], 280),
            }
            if not search_ok:
                result["ok"] = False
                result["warnings"].append("Qwen server-side web_search did not return server_tool_use + web_search_tool_result with URLs; check qwen_compat_hook.py and callbacks.")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("Gateway probe: " + ("OK" if result["ok"] else "FAILED"))
        print(f"Base URL: {base}")
        h = result["checks"]["health"]
        print(f"Health: ok={h['ok']} status={h['status']} ({h['elapsed_s']}s)")
        mo = result["checks"]["models"]
        print(f"Models: ok={mo['ok']} status={mo['status']} found={mo['found_count']} missing={','.join(mo['missing']) or 'none'}")
        if args.live:
            for item in result["checks"]["live"]:
                print(f"  live {item['model']}: ok={item['ok']} status={item['status']} {item['elapsed_s']}s types={','.join(item['content_types'])}")
            q = result["checks"].get("qwen_server_search")
            if q:
                print(f"  qwen server search: ok={q['ok']} status={q['status']} urls={len(q['urls'])}")
        for w in result["warnings"]:
            print("WARNING: " + w)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
