"""Shared helpers for claude-cn-llm-proxy scripts (Windows first).

This module deliberately contains no secrets. Provider API keys are only read
from the user's environment file or environment variables when needed and are
never printed.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
TEMPLATES_DIR = SCRIPTS_DIR / "templates"


def _env_path(name: str, fallback: Path) -> Path:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else fallback


def default_paths() -> dict[str, Path]:
    local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    roaming = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    launcher = local / "ClaudeLauncher"
    return {
        "launcher": launcher,
        "gateway": _env_path("CLAUDE_CN_GATEWAY_DIR", launcher / "gateway"),
        "backup_root": _env_path("CLAUDE_CN_BACKUP_ROOT", launcher / "backups"),
        "import_dir": _env_path("CLAUDE_CN_IMPORT_DIR", launcher / "import"),
        "verification": _env_path("CLAUDE_CN_VERIFICATION_DIR", launcher / "verification"),
        "claude3p": _env_path("CLAUDE_CN_CLAUDE3P_DIR", local / "Claude-3p"),
        "claude_roaming": _env_path("CLAUDE_CN_CLAUDE_ROAMING_DIR", roaming / "Claude"),
        "claude3p_roaming": _env_path("CLAUDE_CN_CLAUDE3P_ROAMING_DIR", roaming / "Claude-3p"),
        "user_settings": _env_path("CLAUDE_CN_USER_SETTINGS", Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".claude" / "settings.json"),
        "managed_settings": _env_path("CLAUDE_CN_MANAGED_SETTINGS", Path(r"C:\Program Files\ClaudeCode\managed-settings.json")),
        "state_file": _env_path("CLAUDE_CN_STATE_FILE", launcher / "skill-state.json"),
        "cache": _env_path("CLAUDE_CN_CACHE_DIR", launcher / "cache"),
    }


def utc_stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S", time.gmtime())


def local_stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S", time.localtime())


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime())


def load_json(path: str | os.PathLike[str], default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    with p.open("r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def save_json(path: str | os.PathLike[str], data: Any, restrict_acl: bool = False) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
    if restrict_acl:
        restrict_file_acl(p)


def load_provider_manifest() -> dict[str, Any]:
    data = load_json(SCRIPTS_DIR / "providers.json")
    if not isinstance(data, dict) or not isinstance(data.get("providers"), dict):
        raise RuntimeError("providers.json is missing or invalid")
    return data


def load_known_good() -> dict[str, Any]:
    data = load_json(SCRIPTS_DIR / "known_good.json")
    if not isinstance(data, dict):
        raise RuntimeError("known_good.json is missing or invalid")
    return data


def normalize_provider_token(token: str, manifest: dict[str, Any] | None = None) -> str:
    manifest = manifest or load_provider_manifest()
    raw = str(token or "").strip().lower()
    if not raw:
        return ""
    for pid, provider in manifest["providers"].items():
        names = {pid.lower(), provider.get("display_name", "").lower()}
        names.update(str(x).lower() for x in provider.get("trigger_aliases", []))
        if raw in names:
            return pid
    return raw


def parse_providers(value: str | Iterable[str] | None, manifest: dict[str, Any] | None = None) -> list[str]:
    manifest = manifest or load_provider_manifest()
    if value is None:
        return []
    if isinstance(value, str):
        tokens = [t.strip() for t in value.replace("，", ",").replace("、", ",").split(",") if t.strip()]
    else:
        tokens = [str(t).strip() for t in value if str(t).strip()]
    result: list[str] = []
    for token in tokens:
        norm = normalize_provider_token(token, manifest)
        if norm in ("all", "*"):
            return list(manifest["providers"].keys())
        if norm not in manifest["providers"]:
            raise ValueError(f"Unknown provider: {token!r}. Supported: {', '.join(manifest['providers'])}")
        if norm not in result:
            result.append(norm)
    return result


def provider_models(manifest: dict[str, Any], providers: list[str]) -> list[dict[str, Any]]:
    models: list[dict[str, Any]] = []
    for pid in providers:
        for model in manifest["providers"][pid]["models"]:
            models.append({**model, "_provider_id": pid})
    return models


def parse_env_file(path: str | os.PathLike[str]) -> dict[str, str]:
    """Read KEY=VALUE pairs, without ever logging values."""
    p = Path(path)
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, value = s.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        out[key] = value
    return out


def key_presence(env: dict[str, str], name: str) -> bool:
    return bool(env.get(name))


def mask_secret(value: str) -> str:
    if not value:
        return ""
    return "[REDACTED]"


def sha256_file(path: str | os.PathLike[str]) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def restrict_file_acl(path: str | os.PathLike[str]) -> bool:
    """Best-effort Windows ACL restriction to current user + SYSTEM."""
    p = Path(path)
    if os.name != "nt" or not p.exists():
        return False
    user = os.environ.get("USERNAME", "")
    domain = os.environ.get("USERDOMAIN", "")
    principal = f"{domain}\\{user}" if domain and user else user
    try:
        subprocess.run(
            ["icacls", str(p), "/inheritance:r", "/grant:r", f"{principal}:(F)", "SYSTEM:(F)"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def restrict_dir_acl(path: str | os.PathLike[str]) -> bool:
    p = Path(path)
    if os.name != "nt" or not p.exists():
        return False
    user = os.environ.get("USERNAME", "")
    domain = os.environ.get("USERDOMAIN", "")
    principal = f"{domain}\\{user}" if domain and user else user
    try:
        subprocess.run(
            ["icacls", str(p), "/inheritance:r", "/grant:r", f"{principal}:(OI)(CI)F", "SYSTEM:(OI)(CI)F"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def is_admin() -> bool:
    if os.name != "nt":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_ps(command: str, timeout: int = 30) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except Exception as exc:  # pragma: no cover - defensive
        return 1, "", f"{type(exc).__name__}: {exc}"


def get_appx_package_info() -> dict[str, Any] | None:
    code, out, _ = run_ps(
        "Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue | "
        "Select-Object Name,PackageFullName,Version,Status,InstallLocation | ConvertTo-Json -Compress"
    )
    if code != 0 or not out:
        return None
    try:
        data = json.loads(out)
        if isinstance(data, list):
            data = data[0] if data else None
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def get_scheduled_task_info(task_name: str = "ClaudeLocalModelGateway") -> dict[str, Any] | None:
    code, out, _ = run_ps(
        f"Get-ScheduledTask -TaskName '{task_name}' -ErrorAction SilentlyContinue | "
        "Select-Object TaskName,State | ConvertTo-Json -Compress"
    )
    if code != 0 or not out:
        return None
    try:
        data = json.loads(out)
        if isinstance(data, list):
            data = data[0] if data else None
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def redacted_provider_summary(providers: list[str], manifest: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    manifest = manifest or load_provider_manifest()
    out: list[dict[str, Any]] = []
    for pid in providers:
        provider = manifest["providers"][pid]
        out.append(
            {
                "id": pid,
                "display_name": provider["display_name"],
                "env_key": provider["env_key"],
                "api_base": provider["api_base"],
                "models": [
                    {"alias": m["alias"], "label": m["label"], "upstream": m.get("upstream_model"), "context": m.get("autoCompactWindow")}
                    for m in provider["models"]
                ],
            }
        )
    return out


def redact_paths_for_public(text: str) -> str:
    """Replace the current user's home folder in generated reports for safer sharing."""
    home = os.environ.get("USERPROFILE") or str(Path.home())
    return text.replace(home, "%USERPROFILE%")


if __name__ == "__main__":
    print(json.dumps({"paths": {k: str(v) for k, v in default_paths().items()}}, ensure_ascii=False, indent=2))
    sys.exit(0)
