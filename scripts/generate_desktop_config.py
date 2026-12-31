#!/usr/bin/env python3
"""Generate a Claude Desktop 3P import JSON for the local gateway.

The generated export-config.json contains the local gateway key in plaintext
because Claude Desktop's official "Import configuration..." flow expects it;
the desktop app encrypts it when saving. Keep that file private and delete it
after the import. A redacted copy is written for review and reports.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

from common import (
    default_paths,
    load_json,
    load_provider_manifest,
    parse_env_file,
    parse_providers,
    restrict_file_acl,
    save_json,
)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def find_existing_config(claude3p_dir: Path) -> dict[str, Any]:
    lib = claude3p_dir / "configLibrary"
    meta = load_json(lib / "_meta.json", {}) or {}
    applied = meta.get("appliedId") if isinstance(meta, dict) else None
    if applied:
        cfg = load_json(lib / f"{applied}.json")
        if isinstance(cfg, dict):
            return cfg
    return {}


def build_config(
    manifest: dict[str, Any],
    selected: list[str],
    existing: dict[str, Any],
    gateway_dir: Path,
    master_key: str,
    port: int,
    restrict_egress: bool,
    disable_telemetry: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    all_models = [m for p in manifest["providers"].values() for m in p["models"]]
    owned_aliases = {m["alias"] for m in all_models}
    owned_pricing_names = set(owned_aliases) | {a + "[1m]" for a in owned_aliases}

    existing_models = cfg.get("inferenceModels") if isinstance(cfg.get("inferenceModels"), list) else []
    kept_models = [m for m in existing_models if not (isinstance(m, dict) and m.get("name") in owned_aliases)]
    new_models: list[dict[str, Any]] = []
    for pid in selected:
        for model in manifest["providers"][pid]["models"]:
            entry: dict[str, Any] = {
                "name": model["alias"],
                "labelOverride": model["label"],
                "supports1m": bool(model.get("supports1m", True)),
                "prefer1m": bool(model.get("prefer1m", True)),
            }
            if model.get("behavesAs"):
                entry["behavesAs"] = model["behavesAs"]
            elif model.get("anthropicFamilyTier"):
                entry["anthropicFamilyTier"] = model["anthropicFamilyTier"]
            entry["maxEffort"] = model.get("maxEffort", "max")
            new_models.append(entry)

    existing_pricing = cfg.get("inferenceModelPricing") if isinstance(cfg.get("inferenceModelPricing"), list) else []
    kept_pricing = [p for p in existing_pricing if not (isinstance(p, dict) and p.get("name") in owned_pricing_names)]
    new_pricing: list[dict[str, Any]] = []
    for pid in selected:
        for model in manifest["providers"][pid]["models"]:
            price = model["pricing"]
            for alias in (model["alias"], model["alias"] + "[1m]"):
                new_pricing.append(
                    {
                        "name": alias,
                        "inputPerMtok": price["inputPerMtok"],
                        "outputPerMtok": price["outputPerMtok"],
                        "cacheReadPerMtok": price["cacheReadPerMtok"],
                        "cacheWritePerMtok": price["cacheWritePerMtok"],
                    }
                )

    # Switch to the locally managed static-key gateway; drop incompatible auth data.
    for key in (
        "inferenceGatewayOidc",
        "inferenceGatewayOidcAuthFlow",
        "inferenceIdpOidc",
        "inferenceIdpAuthFlow",
        "inferenceCredentialHelper",
        "inferenceCredentialHelperWindows",
        "inferenceCredentialHelperArgs",
        "inferenceCredentialHelperTtlSec",
        "inferenceCredentialHelperTimeoutSec",
        "inferenceCredentialHelperSilentRefreshEnabled",
    ):
        cfg.pop(key, None)

    cfg["inferenceProvider"] = "gateway"
    cfg["inferenceGatewayBaseUrl"] = f"http://127.0.0.1:{port}"
    cfg["inferenceGatewayAuthScheme"] = "bearer"
    cfg["inferenceCredentialKind"] = "static"
    cfg["inferenceGatewayApiKey"] = master_key
    cfg["deploymentMode"] = "3p"
    cfg["disableAutoUpdates"] = True
    cfg["modelDiscoveryEnabled"] = False
    cfg["modelPrefer1mContext"] = True
    cfg["defaultModelEffort"] = "high"
    cfg["autoModeEnabled"] = True
    cfg["inferenceModelPricingEnabled"] = True
    cfg["inferenceModelPricingMultiplier"] = 1
    cfg["inferenceModelPricing"] = new_pricing + kept_pricing
    cfg["inferenceModels"] = new_models + kept_models

    # For the tested 20.3155.x schema, coworkEgressAllowedHosts is the working key.
    if not restrict_egress:
        cfg["coworkEgressAllowedHosts"] = ["*"]
        cfg["skipWebFetchPreflight"] = True
    else:
        cfg.pop("coworkEgressAllowedHosts", None)
        cfg.pop("skipWebFetchPreflight", None)
        if isinstance(cfg.get("allowedEgressHosts"), list):
            cfg.pop("allowedEgressHosts", None)
    if disable_telemetry:
        cfg["disableEssentialTelemetry"] = True
        cfg["disableNonessentialTelemetry"] = True

    summary = {
        "providers": selected,
        "model_aliases": [m["name"] for m in new_models],
        "labels": [m["labelOverride"] for m in new_models],
        "kept_custom_models": [m.get("name") for m in kept_models if isinstance(m, dict)],
        "pricing_entries": len(new_pricing),
        "gateway_url": cfg["inferenceGatewayBaseUrl"],
        "open_egress": not restrict_egress,
        "auto_updates_disabled": True,
        "model_discovery_enabled": False,
        "auto_mode_enabled": True,
    }
    return cfg, summary


def redacted_copy(cfg: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(cfg)
    out["inferenceGatewayApiKey"] = "__LOCAL_GATEWAY_KEY_PLACEHOLDER__"
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--providers", required=True, help="Comma-separated provider ids: deepseek,kimi,qwen or all")
    ap.add_argument("--gateway-dir", default=None)
    ap.add_argument("--claude3p-dir", default=None, help="Claude-3p data dir (default: %%LOCALAPPDATA%%\\Claude-3p)")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--restrict-egress", action="store_true", help="Do not set wildcard WebFetch egress or skip WebFetch preflight")
    ap.add_argument("--disable-telemetry", action="store_true", help="Opt in to disabling essential and nonessential telemetry")
    ap.add_argument("--existing-config-file", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    manifest = load_provider_manifest()
    selected = parse_providers(args.providers, manifest)
    paths = default_paths()
    gateway_dir = Path(args.gateway_dir) if args.gateway_dir else paths["gateway"]
    claude3p_dir = Path(args.claude3p_dir) if args.claude3p_dir else paths["claude3p"]
    out_dir = Path(args.out_dir) if args.out_dir else paths["import_dir"]
    port = args.port or int(manifest["gateway"].get("port", 4000))

    env = parse_env_file(gateway_dir / "providers.env")
    master_key = env.get("LITELLM_MASTER_KEY", "")
    if not master_key:
        print("Missing LITELLM_MASTER_KEY in providers.env. Run scripts/setup-secrets.ps1 first.", file=sys.stderr)
        return 2
    if len(master_key) < 20 or "\n" in master_key:
        print("LITELLM_MASTER_KEY looks invalid (too short or contains newline).", file=sys.stderr)
        return 2

    if args.existing_config_file:
        existing = load_json(args.existing_config_file, {})
    else:
        existing = find_existing_config(claude3p_dir)
    cfg, summary = build_config(
        manifest,
        selected,
        existing if isinstance(existing, dict) else {},
        gateway_dir,
        master_key,
        port,
        args.restrict_egress,
        args.disable_telemetry,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    export_path = out_dir / "export-config.json"
    redacted_path = out_dir / "export-config.redacted.json"
    summary_path = out_dir / "desktop-config-summary.json"
    if not args.dry_run:
        save_json(export_path, cfg, restrict_acl=True)
        save_json(redacted_path, redacted_copy(cfg), restrict_acl=True)
        save_json(summary_path, summary, restrict_acl=True)
    result = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "export_config": str(export_path),
        "redacted_config": str(redacted_path),
        "summary_file": str(summary_path),
        "summary": summary,
        "warning": "export-config.json contains the local gateway key in plaintext for Claude Desktop's official import dialog. Keep it private, do not commit it, and delete it after import.",
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(("DRY-RUN: " if args.dry_run else "") + f"Desktop 3P config prepared for: {', '.join(selected)}")
        print(f"Models: {', '.join(summary['labels'])}")
        print(f"Gateway URL: {summary['gateway_url']}")
        print(f"Open WebFetch egress: {summary['open_egress']}; auto updates disabled; auto mode enabled; model discovery off")
        if not args.dry_run:
            print(f"Import file (contains local gateway key, keep private): {export_path}")
            print(f"Redacted review copy: {redacted_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
