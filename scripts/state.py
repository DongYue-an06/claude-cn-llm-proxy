#!/usr/bin/env python3
"""Back up and restore configuration touched by claude-cn-llm-proxy.

Backups contain providers.env and Claude 3P config (including encrypted or
plaintext credentials) and are therefore created with a restrictive Windows ACL
(last-resort: only the current user and SYSTEM). No secret values are printed
or written to the manifest. Restore verifies SHA-256 before copying files back.
Users should fully quit Claude Desktop and stop the gateway before restoring.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from common import (
    default_paths,
    load_json,
    local_stamp,
    restrict_dir_acl,
    restrict_file_acl,
    save_json,
    sha256_file,
)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATEWAY_SKIP_NAMES = {
    "gateway.pid",
    "gateway.logs",
    "install-litellm.log",
}
GATEWAY_SKIP_PREFIXES = (".bak-",)
GATEWAY_SKIP_DIRS = {".venv", "logs", "__pycache__"}


def copy_file(src: Path, dst: Path, manifest: list[dict[str, Any]], category: str, backup_root: Path, restrict: bool = False) -> None:
    if not src.exists() or not src.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    rel = dst.relative_to(backup_root).as_posix()
    manifest.append(
        {
            "category": category,
            "relative": rel,
            "size": dst.stat().st_size,
            "sha256": sha256_file(dst),
            "original_name": src.name,
        }
    )
    if restrict:
        restrict_file_acl(dst)


def backup_gateway(gateway_dir: Path, backup_root: Path, manifest: list[dict[str, Any]]) -> None:
    if not gateway_dir.exists():
        return
    for item in sorted(gateway_dir.iterdir()):
        if item.is_dir():
            continue
        name = item.name
        if name in GATEWAY_SKIP_NAMES or name.startswith(GATEWAY_SKIP_PREFIXES):
            continue
        if name.endswith(".tmp") or name.endswith(".log"):
            continue
        copy_file(item, backup_root / "gateway" / name, manifest, "gateway", backup_root, restrict=True)


def backup_tree(src: Path, dst: Path, backup_root: Path, manifest: list[dict[str, Any]], category: str, restrict: bool = False) -> None:
    if not src.exists():
        return
    if src.is_file():
        copy_file(src, dst, manifest, category, backup_root, restrict=restrict)
        return
    for item in sorted(src.rglob("*")):
        if item.is_file():
            rel = item.relative_to(src)
            copy_file(item, dst / rel, manifest, category, backup_root, restrict=restrict)


def cmd_backup(args: argparse.Namespace) -> int:
    paths = default_paths()
    gateway_dir = Path(args.gateway_dir) if args.gateway_dir else paths["gateway"]
    claude3p_dir = Path(args.claude3p_dir) if args.claude3p_dir else paths["claude3p"]
    settings_path = Path(args.settings_path) if args.settings_path else paths["user_settings"]
    managed_path = Path(args.managed_settings_path) if args.managed_settings_path else paths["managed_settings"]
    claude_roaming = Path(args.claude_roaming) if args.claude_roaming else paths["claude_roaming"]
    claude3p_roaming = Path(args.claude3p_roaming) if args.claude3p_roaming else paths["claude3p_roaming"]
    out_root = Path(args.out_root) if args.out_root else paths["backup_root"]
    out_root.mkdir(parents=True, exist_ok=True)
    label = "".join(c if c.isalnum() or c in "-_" else "-" for c in (args.label or "manual"))[:40] or "manual"
    stamp = local_stamp()
    backup_root = out_root / f"skill-{label}-{stamp}"
    counter = 1
    while backup_root.exists():
        counter += 1
        backup_root = out_root / f"skill-{label}-{stamp}-{counter}"
    backup_root.mkdir(parents=True, exist_ok=False)
    restrict_dir_acl(backup_root)

    manifest: list[dict[str, Any]] = []
    backup_gateway(gateway_dir, backup_root, manifest)
    backup_tree(claude3p_dir / "configLibrary", backup_root / "desktop3p", backup_root, manifest, "desktop3p", restrict=True)
    copy_file(settings_path, backup_root / "settings" / settings_path.name, manifest, "settings", backup_root)
    copy_file(managed_path, backup_root / "managed" / managed_path.name, manifest, "managed", backup_root)
    copy_file(claude_roaming / "config.json", backup_root / "roaming" / "claude_config.json", manifest, "roaming", backup_root)
    copy_file(claude3p_roaming / "config.json", backup_root / "roaming" / "claude3p_config.json", manifest, "roaming", backup_root)

    data = {
        "schema_version": 1,
        "created_at": stamp,
        "label": args.label or "manual",
        "categories": sorted({m["category"] for m in manifest}),
        "files": manifest,
        "note": "This backup may contain providers.env and Claude 3P config with credentials. Keep it private and do not commit it.",
    }
    save_json(backup_root / "manifest.json", data, restrict_acl=True)
    result = {
        "ok": True,
        "backup_dir": str(backup_root),
        "file_count": len(manifest),
        "categories": data["categories"],
        "warning": data["note"],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else
          f"Backup created: {backup_root}\nFiles: {len(manifest)}; categories: {', '.join(data['categories'])}\n"
          f"Contains secrets (providers.env / 3P config). Keep private.")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    paths = default_paths()
    gateway_dir = Path(args.gateway_dir) if args.gateway_dir else paths["gateway"]
    claude3p_dir = Path(args.claude3p_dir) if args.claude3p_dir else paths["claude3p"]
    settings_path = Path(args.settings_path) if args.settings_path else paths["user_settings"]
    managed_path = Path(args.managed_settings_path) if args.managed_settings_path else paths["managed_settings"]
    claude_roaming = Path(args.claude_roaming) if args.claude_roaming else paths["claude_roaming"]
    claude3p_roaming = Path(args.claude3p_roaming) if args.claude3p_roaming else paths["claude3p_roaming"]
    backup_root = Path(args.backup)
    meta = load_json(backup_root / "manifest.json")
    if not isinstance(meta, dict) or not isinstance(meta.get("files"), list):
        print(f"Invalid backup manifest: {backup_root / 'manifest.json'}", file=sys.stderr)
        return 2
    categories = {c.strip() for c in args.categories.split(",") if c.strip()} if args.categories else None
    files = [f for f in meta["files"] if isinstance(f, dict)]
    restored = 0
    skipped = 0
    errors: list[str] = []
    for entry in files:
        category = str(entry.get("category"))
        rel = str(entry.get("relative"))
        if categories is not None and category not in categories:
            continue
        src = (backup_root / rel).resolve()
        try:
            src.relative_to(backup_root.resolve())
        except ValueError:
            errors.append(f"Rejected path outside backup: {rel}")
            continue
        if not src.is_file():
            errors.append(f"Missing backup file: {rel}")
            continue
        expected = entry.get("sha256")
        if expected and sha256_file(src) != expected:
            errors.append(f"Hash mismatch, not restoring: {rel}")
            continue
        rel_inside = Path(rel).relative_to(Path(rel).parts[0]) if len(Path(rel).parts) > 1 else Path(rel).name
        if category == "gateway":
            target = gateway_dir / rel_inside.name
        elif category == "desktop3p":
            rest = Path(*Path(rel).parts[1:]) if len(Path(rel).parts) > 1 else Path(src.name)
            if len(Path(rel).parts) > 1 and Path(rel).parts[0] == "desktop3p":
                rest = Path(*Path(rel).parts[1:])
            target = claude3p_dir / "configLibrary" / rest
        elif category == "settings":
            target = settings_path
        elif category == "managed":
            target = managed_path
        elif category == "roaming":
            name = src.name
            target = (claude_roaming if name == "claude_config.json" else claude3p_roaming) / "config.json"
        else:
            errors.append(f"Unknown category {category!r} for {rel}")
            continue
        if args.dry_run:
            restored += 1
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
            if category in ("gateway", "desktop3p"):
                restrict_file_acl(target)
            restored += 1
        except PermissionError as exc:
            errors.append(f"Permission denied restoring {target.name}: {exc}")
            skipped += 1
        except OSError as exc:
            errors.append(f"Failed restoring {target.name}: {exc}")
            skipped += 1
    result = {
        "ok": not errors,
        "dry_run": bool(args.dry_run),
        "backup_dir": str(backup_root),
        "restored_files": restored,
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else
          f"Restore {'DRY-RUN' if args.dry_run else 'complete'} from: {backup_root}\n"
          f"Files restored: {restored}\n" + ("\n".join("ERROR: " + e for e in errors) if errors else "No errors."))
    return 0 if not errors else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--label", default="manual")
    b.add_argument("--out-root", default=None)
    b.add_argument("--gateway-dir", default=None)
    b.add_argument("--claude3p-dir", default=None)
    b.add_argument("--settings-path", default=None)
    b.add_argument("--managed-settings-path", default=None)
    b.add_argument("--claude-roaming", default=None)
    b.add_argument("--claude3p-roaming", default=None)
    b.add_argument("--json", action="store_true")
    b.set_defaults(func=cmd_backup)
    r = sub.add_parser("restore")
    r.add_argument("--backup", required=True)
    r.add_argument("--categories", default=None)
    r.add_argument("--gateway-dir", default=None)
    r.add_argument("--claude3p-dir", default=None)
    r.add_argument("--settings-path", default=None)
    r.add_argument("--managed-settings-path", default=None)
    r.add_argument("--claude-roaming", default=None)
    r.add_argument("--claude3p-roaming", default=None)
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--json", action="store_true")
    r.set_defaults(func=cmd_restore)
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
