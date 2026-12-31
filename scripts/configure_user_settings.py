#!/usr/bin/env python3
"""Merge model auto-compaction settings, feature defaults, and optional pricing overrides.

Only the aliases owned by this skill's provider manifest are replaced. Unrelated
settings, plugins, and pricing overrides are preserved. Files are backed up
before any write. The managed pricing file is optional: if missing or not
writable, the script reports it and still succeeds (Claude Desktop's own
inferenceModelPricing remains effective).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from common import (
    default_paths,
    load_json,
    load_provider_manifest,
    local_stamp,
    parse_providers,
    save_json,
)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def backup_file(path: Path, backup_dir: Path) -> str | None:
    if not path.exists():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / path.name
    if not target.exists():
        shutil.copy2(path, target)
    return str(target)


def pricing_override(model: dict[str, Any]) -> dict[str, float]:
    p = model["pricing"]
    return {
        "input": p["inputPerMtok"],
        "output": p["outputPerMtok"],
        "cacheRead": p["cacheReadPerMtok"],
        "cacheWrite5m": p["cacheWritePerMtok"],
        "cacheWrite1h": p.get("cacheWrite1h", p["cacheWritePerMtok"]),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--providers", required=True)
    ap.add_argument("--settings-path", default=None)
    ap.add_argument("--managed-settings-path", default=None)
    ap.add_argument("--backup-dir", default=None)
    ap.add_argument("--skip-managed", action="store_true")
    ap.add_argument("--apply-feature-defaults", action="store_true",
                    help="Set enableWorkflows=true, language=chinese, idleCompaction=false")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    manifest = load_provider_manifest()
    selected = parse_providers(args.providers, manifest)
    paths = default_paths()
    settings_path = Path(args.settings_path) if args.settings_path else paths["user_settings"]
    managed_path = Path(args.managed_settings_path) if args.managed_settings_path else paths["managed_settings"]
    backup_dir = Path(args.backup_dir) if args.backup_dir else (paths["backup_root"] / f"unified-settings-{local_stamp()}")

    all_models = [m for p in manifest["providers"].values() for m in p["models"]]
    owned_aliases = {m["alias"] for m in all_models}
    owned_pricing_names = set(owned_aliases) | {a + "[1m]" for a in owned_aliases}
    selected_models = [m for pid in selected for m in manifest["providers"][pid]["models"]]

    settings = load_json(settings_path, {}) if settings_path.exists() else {}
    if not isinstance(settings, dict):
        print(f"Refusing to edit {settings_path}: root is not a JSON object", file=sys.stderr)
        return 2
    original_settings = copy.deepcopy(settings)
    model_settings = settings.get("modelSettings")
    if not isinstance(model_settings, dict):
        model_settings = {}
    for alias in list(model_settings.keys()):
        if alias in owned_aliases:
            del model_settings[alias]
    for model in selected_models:
        model_settings[model["alias"]] = {"autoCompactWindow": model["autoCompactWindow"]}
    settings["modelSettings"] = model_settings
    if args.apply_feature_defaults:
        settings["enableWorkflows"] = True
        settings["language"] = "chinese"
        settings["idleCompaction"] = False

    managed_changes: dict[str, Any] = {}
    managed_result: dict[str, Any] = {"path": str(managed_path), "applied": False, "reason": ""}
    if not args.skip_managed:
        if not managed_path.exists():
            managed_result["reason"] = "managed settings file does not exist"
        else:
            managed = load_json(managed_path, {})
            if not isinstance(managed, dict):
                managed_result["reason"] = "managed settings root is not a JSON object"
            else:
                managed_changes = copy.deepcopy(managed)
                model_pricing = managed_changes.get("modelPricing")
                if not isinstance(model_pricing, dict):
                    model_pricing = {}
                overrides = model_pricing.get("overrides")
                if not isinstance(overrides, dict):
                    overrides = {}
                for alias in list(overrides.keys()):
                    if alias in owned_pricing_names:
                        del overrides[alias]
                for model in selected_models:
                    value = pricing_override(model)
                    overrides[model["alias"]] = value
                    overrides[model["alias"] + "[1m]"] = value
                model_pricing["overrides"] = overrides
                managed_changes["modelPricing"] = model_pricing
                managed_result["reason"] = "will be updated"
    else:
        managed_result["reason"] = "skipped by --skip-managed"

    settings_changed = settings != original_settings
    if not args.dry_run and settings_changed:
        backup_file(settings_path, backup_dir)
        save_json(settings_path, settings)
    if not args.dry_run and not args.skip_managed and managed_changes:
        try:
            backup_file(managed_path, backup_dir)
            save_json(managed_path, managed_changes)
            managed_result["applied"] = True
            managed_result["reason"] = "updated"
        except (PermissionError, OSError) as exc:
            managed_result["reason"] = f"not writable: {type(exc).__name__}: {exc}"

    result = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "settings_path": str(settings_path),
        "settings_changed": settings_changed,
        "model_aliases": [m["alias"] for m in selected_models],
        "feature_defaults_applied": bool(args.apply_feature_defaults),
        "managed_pricing": managed_result,
        "backup_dir": str(backup_dir) if (settings_changed or managed_result["applied"]) else None,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(("DRY-RUN: " if args.dry_run else "") + f"User settings: {settings_path} (changed={settings_changed})")
        print(f"Added autoCompactWindow for: {', '.join(m['alias'] + '=' + str(m['autoCompactWindow']) for m in selected_models)}")
        if args.apply_feature_defaults:
            print("Feature defaults: enableWorkflows=true, language=chinese, idleCompaction=false")
        print(f"Managed pricing: applied={managed_result['applied']} ({managed_result['reason']})")
        if result["backup_dir"]:
            print(f"Backup: {result['backup_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
