#!/usr/bin/env python3
"""Summarize Claude Desktop session JSONL evidence without dumping message content.

This is a helper for the optional deep verification mode. It counts real tool
results, models, requested effort values, image blocks, and cache usage so a
report can cite objective facts rather than the assistant's claims.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

URL_RE = re.compile(r"https?://[^\s\"'<>\\)]+")


def new_session(path: Path) -> dict[str, Any]:
    return {
        "file": str(path),
        "name": path.name,
        "modified_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(path.stat().st_mtime)),
        "models": [],
        "efforts": [],
        "api_requests": 0,
        "assistant_turns": 0,
        "image_blocks": 0,
        "tools": Counter(),
        "tool_errors": 0,
        "websearch_results": 0,
        "websearch_real_link_results": 0,
        "websearch_urls_sample": [],
        "webfetch_results": 0,
        "webfetch_errors": 0,
        "webfetch_lengths": [],
        "usage": {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0,
            "cache_read_nonzero_turns": 0,
        },
        "seen_usage": set(),
    }


def summarize_session(path: Path) -> dict[str, Any]:
    s = new_session(path)
    uses: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return {**{k: v for k, v in s.items() if k != "seen_usage"}, "error": str(exc)}
    for line in lines:
        try:
            o = json.loads(line)
        except Exception:
            continue
        if not isinstance(o, dict):
            continue
        if o.get("type") == "api-request":
            s["api_requests"] += 1
            params = o.get("params") if isinstance(o.get("params"), dict) else {}
            model = params.get("model")
            if model and model not in s["models"]:
                s["models"].append(str(model))
            effort = (params.get("output_config") or {}).get("effort") if isinstance(params.get("output_config"), dict) else None
            if effort and effort not in s["efforts"]:
                s["efforts"].append(str(effort))
        msg = o.get("message") if isinstance(o.get("message"), dict) else {}
        content = msg.get("content") if msg else None
        if not isinstance(content, list):
            continue
        role = msg.get("role")
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "image":
                s["image_blocks"] += 1
            if btype == "tool_use":
                name = str(block.get("name"))
                s["tools"][name] += 1
                uses[str(block.get("id"))] = name
            elif btype == "tool_result":
                name = uses.get(str(block.get("tool_use_id")), "?")
                text = block.get("content")
                if isinstance(text, list):
                    text = " ".join(str(x.get("text", "")) for x in text if isinstance(x, dict))
                text = str(text or "")
                if block.get("is_error"):
                    s["tool_errors"] += 1
                if name == "WebSearch":
                    s["websearch_results"] += 1
                    urls = URL_RE.findall(text)
                    if urls:
                        s["websearch_real_link_results"] += 1
                        for u in urls:
                            if u not in s["websearch_urls_sample"] and len(s["websearch_urls_sample"]) < 5:
                                s["websearch_urls_sample"].append(u)
                elif name == "WebFetch":
                    s["webfetch_results"] += 1
                    s["webfetch_lengths"].append(len(text))
                    if block.get("is_error"):
                        s["webfetch_errors"] += 1
        if role == "assistant":
            text_present = any(isinstance(b, dict) and b.get("type") == "text" and str(b.get("text", "")).strip() for b in content)
            if text_present:
                s["assistant_turns"] += 1
            usage = msg.get("usage")
            if isinstance(usage, dict):
                key = (
                    o.get("timestamp"),
                    usage.get("input_tokens"),
                    usage.get("output_tokens"),
                    usage.get("cache_read_input_tokens"),
                    usage.get("cache_creation_input_tokens"),
                )
                if key not in s["seen_usage"]:
                    s["seen_usage"].add(key)
                    s["usage"]["input_tokens"] += int(usage.get("input_tokens") or 0)
                    s["usage"]["output_tokens"] += int(usage.get("output_tokens") or 0)
                    cr = int(usage.get("cache_read_input_tokens") or 0)
                    s["usage"]["cache_read_input_tokens"] += cr
                    if cr:
                        s["usage"]["cache_read_nonzero_turns"] += 1
                    s["usage"]["cache_creation_input_tokens"] += int(usage.get("cache_creation_input_tokens") or 0)
    result = {k: v for k, v in s.items() if k != "seen_usage"}
    result["tools"] = dict(s["tools"])
    return result


def find_latest_session(projects_dir: Path) -> Path | None:
    candidates: list[Path] = []
    if not projects_dir.exists():
        return None
    for p in projects_dir.glob("**/api*.jsonl"):
        candidates.append(p)
    for p in projects_dir.glob("*/*.jsonl"):
        candidates.append(p)
    if not candidates:
        return None
    return max(set(candidates), key=lambda p: p.stat().st_mtime)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sessions", nargs="*", help="Claude session JSONL files")
    ap.add_argument("--latest", action="store_true", help="Summarize the newest session under the Claude projects dir")
    ap.add_argument("--projects-dir", default=None, help="Default: %%USERPROFILE%%\\.claude\\projects")
    ap.add_argument("--require-five-efforts", action="store_true", help="Fail unless low/medium/high/xhigh/max are all observed")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    projects_dir = Path(args.projects_dir) if args.projects_dir else Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".claude" / "projects"
    paths = [Path(p) for p in args.sessions]
    if args.latest and not paths:
        latest = find_latest_session(projects_dir)
        if latest:
            paths = [latest]
    if not paths:
        print("No session file provided and no --latest session was found. Pass a session JSONL path explicitly.", file=sys.stderr)
        return 2
    summaries = []
    for p in paths:
        if not p.exists():
            print(f"Session file not found: {p}", file=sys.stderr)
            return 2
        summaries.append(summarize_session(p))
    expected = {"low", "medium", "high", "xhigh", "max"}
    observed: set[str] = set()
    for s in summaries:
        observed.update(s.get("efforts", []))
    all_real_search = any(s.get("websearch_real_link_results", 0) > 0 for s in summaries)
    result = {
        "ok": True,
        "sessions": summaries,
        "aggregate": {
            "efforts_observed": sorted(observed),
            "five_efforts_observed": expected.issubset(observed),
            "any_real_websearch_links": all_real_search,
        },
    }
    if args.require_five_efforts and not expected.issubset(observed):
        result["ok"] = False
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("Evidence summary" + (" OK" if result["ok"] else " FAILED"))
        for s in summaries:
            print(f"- {s.get('name')} | {s.get('modified_at')} | models={','.join(s.get('models', [])) or '-'} | efforts={','.join(s.get('efforts', [])) or '-'}")
            print(f"  turns={s.get('assistant_turns')} images={s.get('image_blocks')} tools={s.get('tools')} tool_errors={s.get('tool_errors')} websearch={s.get('websearch_results')} (real links: {s.get('websearch_real_link_results')}) webfetch={s.get('webfetch_results')}")
            u = s.get("usage", {})
            print(f"  usage: input={u.get('input_tokens')} output={u.get('output_tokens')} cache_read={u.get('cache_read_input_tokens')} cache_create={u.get('cache_creation_input_tokens')}")
        print(f"Efforts observed: {', '.join(sorted(observed)) or 'none'} | five-level complete: {expected.issubset(observed)}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
