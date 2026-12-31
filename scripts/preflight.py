#!/usr/bin/env python3
"""Read-only preflight / doctor for claude-cn-llm-proxy.

Checks the machine, Claude Desktop, localization patch heuristics, gateway,
third-party inference config, user settings, and optional pricing overrides.
Never prints API key values. No files are modified.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from common import (
    default_paths,
    get_appx_package_info,
    get_scheduled_task_info,
    is_admin,
    key_presence,
    load_json,
    load_known_good,
    load_provider_manifest,
    parse_env_file,
    parse_providers,
    provider_models,
    run_ps,
    sha256_file,
)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Known hashes for the pinned Claude Desktop 20.3155.2 build after the localization
# installer alone and after the optional Auto-mode chip enhancement (recorded by
# the original author's local verification, not provided by Anthropic).
KNOWN_AUTO_CHIP_HASHES = {
    "patched_20.3155.2": "fa01c669e74193b806e0a9df3e77d9c4bef211760cc2af609301b4e40b325049",
    "pre_chip_zh_20.3155.2": "8a933437c2d6842cb6a7ba5074d241044c5bab50c46485cab24087e432b43636",
}


def detect_providers_from_config(path: Path, manifest: dict[str, Any]) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    alias_to_provider: dict[str, str] = {}
    for pid, provider in manifest["providers"].items():
        for m in provider["models"]:
            alias_to_provider[m["alias"]] = pid
            alias_to_provider[m["alias"] + "[1m]"] = pid
    found: list[str] = []
    for match in re.finditer(r'^\s*-\s*model_name:\s*"?([^"\n]+)"?\s*$', text, re.MULTILINE):
        pid = alias_to_provider.get(match.group(1).strip())
        if pid and pid not in found:
            found.append(pid)
    return found


def path_exists_str(p: Path) -> bool:
    try:
        return p.exists()
    except OSError:
        return False


def read_user_settings(path: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    data = load_json(path, {}) if path_exists_str(path) else {}
    if not isinstance(data, dict):
        return {"path": str(path), "exists": True, "parse_error": True}
    ms = data.get("modelSettings") if isinstance(data.get("modelSettings"), dict) else {}
    aliases = {m["alias"] for p in manifest["providers"].values() for m in p["models"]}
    owned_ms = {k: v for k, v in ms.items() if k in aliases}
    return {
        "path": str(path),
        "exists": path_exists_str(path),
        "owned_model_settings": owned_ms,
        "enableWorkflows": data.get("enableWorkflows"),
        "language": data.get("language"),
        "idleCompaction": data.get("idleCompaction"),
        "plugin_count": len(data.get("enabledPlugins", {})) if isinstance(data.get("enabledPlugins"), dict) else 0,
    }


def read_managed(path: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    if not path_exists_str(path):
        return {"path": str(path), "exists": False, "readable": False}
    try:
        data = load_json(path, {})
        readable = isinstance(data, dict)
        overrides = (data.get("modelPricing") or {}).get("overrides") if readable else {}
        overrides = overrides if isinstance(overrides, dict) else {}
        aliases = {m["alias"] for p in manifest["providers"].values() for m in p["models"]}
        owned = {k: overrides[k] for k in overrides if k in aliases or k in {a + "[1m]" for a in aliases}}
        return {
            "path": str(path),
            "exists": True,
            "readable": readable,
            "owned_overrides": owned,
            "total_override_count": len(overrides),
        }
    except Exception as exc:
        return {"path": str(path), "exists": True, "readable": False, "error": type(exc).__name__}


def read_3p(claude3p_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    lib = claude3p_dir / "configLibrary"
    result: dict[str, Any] = {
        "dir": str(claude3p_dir),
        "configLibrary_exists": path_exists_str(lib),
        "applied_id": None,
        "config_file": None,
        "config_exists": False,
        "models": [],
        "key_state": "missing",
    }
    meta = load_json(lib / "_meta.json", {}) if path_exists_str(lib / "_meta.json") else {}
    if isinstance(meta, dict):
        result["applied_id"] = meta.get("appliedId")
        result["entry_count"] = len(meta.get("entries", [])) if isinstance(meta.get("entries"), list) else 0
    applied = result.get("applied_id")
    cfg_path = lib / f"{applied}.json" if applied else None
    if cfg_path and path_exists_str(cfg_path):
        result["config_file"] = str(cfg_path)
        result["config_exists"] = True
        cfg = load_json(cfg_path, {})
        if isinstance(cfg, dict):
            key = cfg.get("inferenceGatewayApiKey")
            if isinstance(key, str) and key.startswith("__sealed__"):
                result["key_state"] = "sealed"
            elif isinstance(key, str) and key:
                result["key_state"] = "plaintext"
            result["inferenceProvider"] = cfg.get("inferenceProvider")
            result["inferenceGatewayBaseUrl"] = cfg.get("inferenceGatewayBaseUrl")
            result["inferenceGatewayAuthScheme"] = cfg.get("inferenceGatewayAuthScheme")
            result["deploymentMode"] = cfg.get("deploymentMode")
            result["autoModeEnabled"] = cfg.get("autoModeEnabled")
            result["disableAutoUpdates"] = cfg.get("disableAutoUpdates")
            result["modelDiscoveryEnabled"] = cfg.get("modelDiscoveryEnabled")
            result["modelPrefer1mContext"] = cfg.get("modelPrefer1mContext")
            result["defaultModelEffort"] = cfg.get("defaultModelEffort")
            result["inferenceModelPricingEnabled"] = cfg.get("inferenceModelPricingEnabled")
            result["open_egress"] = cfg.get("coworkEgressAllowedHosts") == ["*"] or cfg.get("allowedEgressHosts") == ["*"]
            models = cfg.get("inferenceModels") if isinstance(cfg.get("inferenceModels"), list) else []
            result["models"] = [
                {"name": m.get("name"), "label": m.get("labelOverride"), "maxEffort": m.get("maxEffort")}
                for m in models
                if isinstance(m, dict)
            ]
            pricing = cfg.get("inferenceModelPricing") if isinstance(cfg.get("inferenceModelPricing"), list) else []
            result["pricing_entry_count"] = len(pricing)
    return result


def read_gateway(gateway_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    gw: dict[str, Any] = {
        "dir": str(gateway_dir),
        "exists": path_exists_str(gateway_dir),
        "config_exists": path_exists_str(gateway_dir / "config.yaml"),
        "providers": [],
        "required_keys": {},
        "master_key_present": False,
        "env_file_exists": path_exists_str(gateway_dir / "providers.env"),
        "qwen_hook_exists": path_exists_str(gateway_dir / "qwen_compat_hook.py"),
        "litellm_version": None,
        "scheduled_task": None,
    }
    if gw["config_exists"]:
        gw["providers"] = detect_providers_from_config(gateway_dir / "config.yaml", manifest)
        text = (gateway_dir / "config.yaml").read_text(encoding="utf-8", errors="replace")
        gw["qwen_callback_configured"] = "qwen_compat_hook.proxy_handler_instance" in text
    env = parse_env_file(gateway_dir / "providers.env")
    gw["master_key_present"] = key_presence(env, "LITELLM_MASTER_KEY")
    for pid, provider in manifest["providers"].items():
        gw["required_keys"][provider["env_key"]] = key_presence(env, provider["env_key"])
    dist = gateway_dir / ".venv" / "Lib" / "site-packages"
    if path_exists_str(dist):
        matches = sorted(p.name for p in dist.glob("litellm-*.dist-info"))
        if matches:
            m = re.match(r"litellm-(.+)\.dist-info", matches[0])
            gw["litellm_version"] = m.group(1) if m else matches[0]
    gw["scheduled_task"] = get_scheduled_task_info()
    port = int(manifest["gateway"].get("port", 4000))
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.8)
    try:
        gw["port_listening"] = sock.connect_ex(("127.0.0.1", port)) == 0
    except OSError:
        gw["port_listening"] = False
    finally:
        sock.close()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health/liveliness", timeout=2) as r:
            gw["health_http"] = r.status
            gw["health_ok"] = 200 <= r.status < 300
    except Exception as exc:
        gw["health_ok"] = False
        gw["health_error"] = type(exc).__name__
    return gw


def locale_from_config(path: Path) -> str | None:
    data = load_json(path, {}) if path_exists_str(path) else {}
    if isinstance(data, dict):
        value = data.get("locale")
        return str(value) if value is not None else None
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--providers", default=None, help="Optional selected providers for recommendations")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-hash", action="store_true", help="Skip hashing ion-dist.asar")
    args = ap.parse_args(argv)

    manifest = load_provider_manifest()
    known = load_known_good()
    paths = default_paths()
    selected = parse_providers(args.providers, manifest) if args.providers else []
    port = int(manifest["gateway"].get("port", 4000))

    pkg = get_appx_package_info()
    install_dir = Path(pkg["InstallLocation"]) if pkg and pkg.get("InstallLocation") else None
    app_dir = install_dir / "app" if install_dir else None
    resources = app_dir / "resources" if app_dir else None
    zh_json = resources / "zh-CN.json" if resources else None
    zh_backups = resources / ".zh-cn-backups" if resources else None
    backup_count = 0
    if zh_backups and path_exists_str(zh_backups):
        try:
            backup_count = sum(1 for _ in zh_backups.iterdir())
        except OSError:
            backup_count = 0
    auto_chip_state = "not_checked"
    if not args.no_hash and resources:
        ion = resources / "ion-dist.asar"
        if path_exists_str(ion):
            try:
                digest = sha256_file(ion)
                if digest == KNOWN_AUTO_CHIP_HASHES["patched_20.3155.2"]:
                    auto_chip_state = "patched_20.3155.2"
                elif digest == KNOWN_AUTO_CHIP_HASHES["pre_chip_zh_20.3155.2"]:
                    auto_chip_state = "pre_chip_zh_20.3155.2"
                else:
                    auto_chip_state = "unknown_hash"
            except OSError:
                auto_chip_state = "hash_error"
    claude_info = {
        "package": pkg,
        "version": str(pkg.get("Version")) if pkg else None,
        "known_good_version": known["claude_desktop"]["version"],
        "version_matches_known_good": bool(pkg and str(pkg.get("Version")) == known["claude_desktop"]["version"]),
        "legacy_exe_dir_exists": path_exists_str(Path(os.environ.get("LOCALAPPDATA", "")) / "AnthropicClaude"),
        "zh_cn_resource_present": bool(zh_json and path_exists_str(zh_json)),
        "zh_cn_backups_count": backup_count,
        "auto_chip_state": auto_chip_state,
        "running_processes": None,
        "roaming_locale": locale_from_config(paths["claude_roaming"] / "config.json"),
        "claude3p_roaming_locale": locale_from_config(paths["claude3p_roaming"] / "config.json"),
    }
    code, out, _ = run_ps("(Get-Process -Name Claude -ErrorAction SilentlyContinue | Measure-Object).Count")
    if code == 0 and out.strip().isdigit():
        claude_info["running_processes"] = int(out.strip())

    gw = read_gateway(paths["gateway"], manifest)
    desktop = read_3p(paths["claude3p"], manifest)
    user_settings = read_user_settings(paths["user_settings"], manifest)
    managed = read_managed(paths["managed_settings"], manifest)
    try:
        free_gb = round(shutil.disk_usage(str(Path(os.environ.get("LOCALAPPDATA", ".")))).free / (1024 ** 3), 1)
    except OSError:
        free_gb = None
    env = {
        "os": platform.platform(),
        "windows_build": platform.version(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "admin": is_admin(),
        "uv": bool(shutil.which("uv")),
        "pwsh": bool(shutil.which("pwsh")),
        "powershell": bool(shutil.which("powershell.exe") or shutil.which("powershell")),
        "winget": bool(shutil.which("winget")),
        "free_gb_localappdata": free_gb,
    }
    backups = []
    if path_exists_str(paths["backup_root"]):
        try:
            backups = sorted((str(p) for p in paths["backup_root"].iterdir() if p.is_dir()), reverse=True)[:3]
        except OSError:
            backups = []

    selected_models = provider_models(manifest, selected) if selected else []
    selected_aliases = {m["alias"] for m in selected_models}
    recommendations: list[str] = []
    if not pkg:
        recommendations.append("Claude Desktop 未安装：按用户选择自动（推荐）或手动安装。")
    elif not claude_info["version_matches_known_good"]:
        recommendations.append(
            f"Claude Desktop 版本 {claude_info['version']} 与已验证基线 {claude_info['known_good_version']} 不同：自动模式不会静默降级/覆盖；请先手动确认汉化兼容性。"
        )
    if claude_info["legacy_exe_dir_exists"]:
        recommendations.append("发现旧版 EXE 安装目录（AnthropicClaude）：建议先按官方文档移除旧版，避免与 MSIX 混用。")
    if not claude_info["zh_cn_resource_present"]:
        recommendations.append("未检测到简体中文资源：需要安装汉化补丁。")
    if not gw["config_exists"]:
        recommendations.append("本地网关尚未配置：按所选厂商生成 config.yaml 并安装 LiteLLM。")
    else:
        if selected:
            missing_from_gw = [p for p in selected if p not in gw["providers"]]
            if missing_from_gw:
                recommendations.append("本地网关尚未配置所选厂商：" + ", ".join(missing_from_gw))
        required_for_gw = gw["providers"] or selected
        for pid in required_for_gw:
            ekey = manifest["providers"][pid]["env_key"]
            if not gw["required_keys"].get(ekey):
                recommendations.append(f"providers.env 缺少 {ekey}（实际值不会被显示）。")
        if not gw["master_key_present"]:
            recommendations.append("providers.env 缺少 LITELLM_MASTER_KEY。")
        if not gw["health_ok"]:
            recommendations.append("本地网关当前未通过健康检查：检查配置后启动/重启。")
        if "qwen" in required_for_gw and not (gw["qwen_hook_exists"] and gw.get("qwen_callback_configured")):
            recommendations.append("Qwen 已配置但缺少 qwen_compat_hook.py 或 callbacks：联网搜索将不可用。")
    if not desktop["config_exists"]:
        recommendations.append("尚未应用第三方推理配置：需要用官方应用内配置窗口导入生成的 export-config.json。")
    else:
        if desktop.get("key_state") != "sealed":
            recommendations.append("第三方配置中的网关 Key 尚未密封或缺失：应用官方导入流程并重启 Claude Desktop。")
        if selected:
            current_aliases = {m.get("name") for m in desktop.get("models", [])}
            missing_models = sorted(selected_aliases - current_aliases)
            if missing_models:
                recommendations.append("第三方配置缺少模型路由：" + ", ".join(missing_models))
        if desktop.get("inferenceProvider") != "gateway" or desktop.get("inferenceGatewayBaseUrl") != f"http://127.0.0.1:{port}":
            recommendations.append("第三方配置尚未指向本地网关：导入新的 export-config.json。")
        if desktop.get("autoModeEnabled") is not True:
            recommendations.append("第三方配置未启用 autoModeEnabled=true。")
    if selected:
        missing_ms = sorted(a for a in selected_aliases if a not in user_settings.get("owned_model_settings", {}))
        if missing_ms:
            recommendations.append("Claude Code 用户设置缺少 autoCompactWindow：" + ", ".join(missing_ms))
        missing_managed = sorted(a for a in selected_aliases if a not in managed.get("owned_overrides", {}))
        if managed.get("exists") and managed.get("readable") and missing_managed:
            recommendations.append("managed-settings.json 缺少价格覆盖（可选）：" + ", ".join(missing_managed))

    report = {
        "skill": {"name": known.get("skill_name"), "version": known.get("skill_version")},
        "generated_at": time_now(),
        "environment": env,
        "selected_providers": selected,
        "claude_desktop": claude_info,
        "localization": {
            "zh_cn_resource_present": claude_info["zh_cn_resource_present"],
            "zh_cn_backups_count": backup_count,
            "auto_chip_state": auto_chip_state,
            "locale": {
                "claude": claude_info["roaming_locale"],
                "claude3p": claude_info["claude3p_roaming_locale"],
            },
        },
        "gateway": gw,
        "desktop_3p": desktop,
        "user_settings": user_settings,
        "managed_settings": managed,
        "recent_backups": backups,
        "recommendations": recommendations,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    def line(label: str, value: Any) -> str:
        return f"[{label}] {value}"

    print("== 克劳德接入国模 / claude-cn-llm-proxy · 只读预检 ==")
    print(f"时间: {report['generated_at']}  Skill 版本: {known.get('skill_version')}")
    print(line("系统", f"{env['os']} | Python {env['python']} | admin={env['admin']} | uv={env['uv']} | winget={env['winget']} | 磁盘可用 {env['free_gb_localappdata']} GB"))
    if pkg:
        print(line("Claude Desktop", f"{claude_info['version']} ({pkg.get('PackageFullName')}) | Status={pkg.get('Status')} | 运行进程={claude_info['running_processes']} | 与已验证基线一致={claude_info['version_matches_known_good']}"))
    else:
        print(line("Claude Desktop", "未检测到 MSIX 包；legacy_exe_dir_exists=" + str(claude_info["legacy_exe_dir_exists"])))
    print(line("汉化", f"zh-CN 资源={claude_info['zh_cn_resource_present']} | 备份数={backup_count} | locale(Claude/3p)={claude_info['roaming_locale']}/{claude_info['claude3p_roaming_locale']} | 后两者以实际界面为准"))
    if auto_chip_state != "not_checked":
        chip_text = {
            "patched_20.3155.2": "检测到已验收的 Auto 标签增强 hash（20.3155.2）",
            "pre_chip_zh_20.3155.2": "检测到汉化但未打 Auto 标签增强补丁（20.3155.2）",
            "unknown_hash": "ion-dist.asar 与已知基线不同（可能是其他版本或自定义补丁）",
            "hash_error": "无法读取 ion-dist.asar 进行 hash 检查",
        }.get(auto_chip_state, auto_chip_state)
        print(line("Auto 标签增强", chip_text + "（这是可选的外观增强，不是 Auto 模式本身）"))
    print(line("网关", f"目录={gw['dir']} | config={gw['config_exists']} | providers={','.join(gw['providers']) or '—'} | health={gw['health_ok']} | port={gw['port_listening']} | LiteLLM={gw['litellm_version']} | 计划任务={(gw['scheduled_task'] or {}).get('State', '无')}"))
    print(line("网关密钥", f"providers.env={gw['env_file_exists']} | master={'有' if gw['master_key_present'] else '缺失'} | " + " ".join(f"{k}={'有' if v else '缺'}" for k, v in gw["required_keys"].items()) + "（不显示值）"))
    if desktop["config_exists"]:
        print(line("第三方配置", f"appliedId={desktop.get('applied_id')} | provider={desktop.get('inferenceProvider')} | url={desktop.get('inferenceGatewayBaseUrl')} | key={desktop.get('key_state')} | models={','.join(m.get('label') or m.get('name') or '?' for m in desktop.get('models', []))} | autoMode={desktop.get('autoModeEnabled')} | autoUpdateDisabled={desktop.get('disableAutoUpdates')}"))
    else:
        print(line("第三方配置", "未找到已应用的配置（configLibrary）"))
    print(line("用户设置", f"modelSettings={','.join(user_settings.get('owned_model_settings', {}).keys()) or '无相关项'} | enableWorkflows={user_settings.get('enableWorkflows')} | language={user_settings.get('language')} | idleCompaction={user_settings.get('idleCompaction')}"))
    print(line("机器级价格", f"exists={managed.get('exists')} readable={managed.get('readable')} 相关覆盖={','.join(managed.get('owned_overrides', {}).keys()) or '无'}"))
    print(line("最近备份", "；".join(Path(p).name for p in backups) or "无"))
    print("\n== 建议 ==")
    if recommendations:
        for item in recommendations:
            print("- " + item)
    else:
        print("- 未发现明显待办；可进入混合验收。")
    if selected:
        print("\n已选择厂商：" + ", ".join(manifest["providers"][p]["display_name"] for p in selected))
    return 0


def time_now() -> str:
    import time

    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime())


if __name__ == "__main__":
    raise SystemExit(main())
