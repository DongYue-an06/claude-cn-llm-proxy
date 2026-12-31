from __future__ import annotations

import asyncio
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_report  # noqa: E402
import common  # noqa: E402
import configure_user_settings  # noqa: E402
import generate_desktop_config  # noqa: E402
import preflight  # noqa: E402
import probe_gateway  # noqa: E402
import setup_gateway  # noqa: E402
import state as state_mod  # noqa: E402
import verify_evidence  # noqa: E402


def quiet_call(func, argv):
    out, err = io.StringIO(), io.StringIO()
    code = None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = func(argv)
        except SystemExit as exc:
            code = int(exc.code) if isinstance(exc.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class ManifestTests(unittest.TestCase):
    def test_manifest_and_aliases(self):
        manifest = common.load_provider_manifest()
        self.assertEqual(list(manifest["providers"].keys()), ["deepseek", "kimi", "qwen"])
        aliases = []
        for pid, provider in manifest["providers"].items():
            self.assertEqual(len(provider["models"]), 2, pid)
            self.assertIn("env_key", provider)
            for model in provider["models"]:
                aliases.append(model["alias"])
                for key in ("label", "upstream_model", "gateway_model", "gateway_model_1m", "autoCompactWindow", "pricing"):
                    self.assertIn(key, model)
                self.assertTrue(model["supports1m"])
                self.assertEqual(model["maxEffort"], "max")
        self.assertEqual(len(set(aliases)), 6)
        self.assertIn("claude-q1", aliases)
        self.assertIn("claude-q2", aliases)

    def test_parse_providers(self):
        manifest = common.load_provider_manifest()
        self.assertEqual(common.parse_providers("DeepSeek, 千问", manifest), ["deepseek", "qwen"])
        self.assertEqual(common.parse_providers("all", manifest), ["deepseek", "kimi", "qwen"])
        with self.assertRaises(ValueError):
            common.parse_providers("unknown-provider", manifest)


class QwenHookTests(unittest.TestCase):
    def test_hook_marker_injection(self):
        class StubCustomLogger:
            pass

        saved = {}
        for name in ("litellm", "litellm.integrations", "litellm.integrations.custom_logger"):
            saved[name] = sys.modules.get(name)
        litellm = type(sys)("litellm")
        integrations = type(sys)("litellm.integrations")
        custom_logger = type(sys)("litellm.integrations.custom_logger")
        custom_logger.CustomLogger = StubCustomLogger
        litellm.integrations = integrations
        integrations.custom_logger = custom_logger
        sys.modules["litellm"] = litellm
        sys.modules["litellm.integrations"] = integrations
        sys.modules["litellm.integrations.custom_logger"] = custom_logger
        try:
            hook_path = SCRIPTS / "templates" / "qwen_compat_hook.py"
            spec = importlib.util.spec_from_file_location("qwen_hook_under_test", hook_path)
            mod = importlib.util.module_from_spec(spec)
            assert spec and spec.loader
            spec.loader.exec_module(mod)
            hook = mod.QwenCompatHook()
            marker = mod.MARKER

            async def call(data):
                return await hook.async_pre_call_hook(None, None, data, None)

            none_data = {"model": "claude-q1[1m]", "messages": [{"role": "user", "content": "hi"}]}
            out = asyncio.run(call(none_data))
            self.assertEqual(out["system"][0]["text"], marker)
            self.assertIn("messages", out)
            self.assertEqual(len(out["system"]), 1)
            out2 = asyncio.run(call(out))
            self.assertEqual(len(out2["system"]), 1)  # idempotent

            str_data = {"model": "claude-q2", "system": "existing", "tools": [{"name": "x"}]}
            out3 = asyncio.run(call(str_data))
            self.assertEqual(len(out3["system"]), 2)
            self.assertEqual(out3["system"][1]["text"], "existing")
            self.assertEqual(out3["tools"], [{"name": "x"}])

            list_data = {"model": "claude-q1", "system": [{"type": "text", "text": "old"}]}
            out4 = asyncio.run(call(list_data))
            self.assertEqual(len(out4["system"]), 2)
            self.assertEqual(out4["system"][1]["text"], "old")

            other = {"model": "claude-k1", "system": "unchanged"}
            out5 = asyncio.run(call(other))
            self.assertEqual(out5, {"model": "claude-k1", "system": "unchanged"})
        finally:
            for name, value in saved.items():
                if value is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = value


class GatewayGenerationTests(unittest.TestCase):
    def test_generate_gateway_files(self):
        with tempfile.TemporaryDirectory() as td:
            gw = Path(td) / "gw"
            code, out, _ = quiet_call(setup_gateway.main, ["--providers", "deepseek,kimi", "--gateway-dir", str(gw), "--json"])
            self.assertEqual(code, 0)
            config = (gw / "config.yaml").read_text(encoding="utf-8")
            self.assertIn('model_name: "claude-sonnet-5-6"', config)
            self.assertIn('model_name: "claude-sonnet-5-6[1m]"', config)
            self.assertIn('model: "deepseek/claude-sonnet-5-6"', config)
            self.assertIn("anthropic/kimi-k3.1-pro", config)
            self.assertNotIn("qwen", config.lower())
            self.assertNotIn("callbacks:", config)
            self.assertFalse((gw / "qwen_compat_hook.py").exists())
            start = (gw / "start-gateway.ps1").read_text(encoding="utf-8")
            self.assertIn("'LITELLM_MASTER_KEY', 'DEEPSEEK_API_KEY', 'KIMI_API_KEY'", start)
            self.assertNotIn("QWEN_API_KEY", start)
            # Add qwen while preserving existing providers.
            code, _, _ = quiet_call(setup_gateway.main, ["--providers", "deepseek,kimi,qwen", "--gateway-dir", str(gw), "--json"])
            self.assertEqual(code, 0)
            config = (gw / "config.yaml").read_text(encoding="utf-8")
            self.assertIn("qwen_compat_hook.proxy_handler_instance", config)
            self.assertTrue((gw / "qwen_compat_hook.py").exists())
            # Refuse to silently drop existing providers.
            code, _, _ = quiet_call(setup_gateway.main, ["--providers", "deepseek", "--gateway-dir", str(gw), "--json"])
            self.assertEqual(code, 2)
            code, _, _ = quiet_call(setup_gateway.main, ["--providers", "deepseek", "--gateway-dir", str(gw), "--replace-existing", "--json"])
            self.assertEqual(code, 0)
            config = (gw / "config.yaml").read_text(encoding="utf-8")
            self.assertNotIn("kimi", config.lower())
            self.assertNotIn("callbacks:", config)
            # No secret-looking values should be generated.
            for p in gw.iterdir():
                if p.is_file():
                    self.assertNotRegex(p.read_text(encoding="utf-8", errors="ignore"), r"sk-[A-Za-z0-9_\-]{12,}")

    def test_gateway_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            gw = Path(td) / "gw"
            code, out, _ = quiet_call(setup_gateway.main, ["--providers", "qwen", "--gateway-dir", str(gw), "--dry-run", "--json"])
            self.assertEqual(code, 0)
            self.assertFalse(gw.exists())
            self.assertIn("dry_run", out)


class DesktopConfigTests(unittest.TestCase):
    def test_generate_import_config(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gw = root / "gw"
            gw.mkdir()
            master = "test-master-key-0123456789abcdef"
            (gw / "providers.env").write_text(f"LITELLM_MASTER_KEY={master}\nDEEPSEEK_API_KEY=dummy\nKIMI_API_KEY=dummy\n", encoding="utf-8")
            existing = {
                "inferenceModels": [
                    {"name": "claude-sonnet-5-6", "labelOverride": "old deepseek"},
                    {"name": "custom-model", "labelOverride": "Custom"},
                ],
                "inferenceModelPricing": [
                    {"name": "claude-sonnet-5-6", "inputPerMtok": 9, "outputPerMtok": 9, "cacheReadPerMtok": 9, "cacheWritePerMtok": 9},
                    {"name": "custom-model", "inputPerMtok": 1, "outputPerMtok": 2, "cacheReadPerMtok": 0.1, "cacheWritePerMtok": 1},
                ],
                "disableEssentialTelemetry": True,
                "inferenceGatewayOidc": {"clientId": "old"},
                "customTopLevel": "keep-me",
            }
            existing_path = root / "existing.json"
            existing_path.write_text(json.dumps(existing), encoding="utf-8")
            out_dir = root / "import"
            code, out, _ = quiet_call(
                generate_desktop_config.main,
                ["--providers", "deepseek,kimi", "--gateway-dir", str(gw), "--claude3p-dir", str(root / "Claude-3p"),
                 "--out-dir", str(out_dir), "--existing-config-file", str(existing_path), "--json"],
            )
            self.assertEqual(code, 0)
            self.assertNotIn(master, out)
            cfg = json.loads((out_dir / "export-config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["inferenceProvider"], "gateway")
            self.assertEqual(cfg["inferenceGatewayBaseUrl"], "http://127.0.0.1:4000")
            self.assertEqual(cfg["inferenceGatewayApiKey"], master)
            self.assertEqual(cfg["deploymentMode"], "3p")
            self.assertTrue(cfg["disableAutoUpdates"])
            self.assertTrue(cfg["autoModeEnabled"])
            self.assertFalse(cfg["modelDiscoveryEnabled"])
            self.assertEqual(cfg["defaultModelEffort"], "high")
            self.assertEqual(cfg["coworkEgressAllowedHosts"], ["*"])
            self.assertTrue(cfg["skipWebFetchPreflight"])
            self.assertEqual(cfg["customTopLevel"], "keep-me")
            self.assertTrue(cfg["disableEssentialTelemetry"])  # preserved existing
            self.assertNotIn("inferenceGatewayOidc", cfg)
            names = [m["name"] for m in cfg["inferenceModels"]]
            self.assertEqual(names, ["claude-sonnet-5-6", "claude-opus-5-6", "claude-k1", "claude-k2", "custom-model"])
            pricing_names = [p["name"] for p in cfg["inferenceModelPricing"]]
            for expected in ("claude-sonnet-5-6", "claude-sonnet-5-6[1m]", "claude-opus-5-6", "claude-opus-5-6[1m]", "claude-k1[1m]", "claude-k2[1m]", "custom-model"):
                self.assertIn(expected, pricing_names)
            self.assertNotIn("claude-q1", names)
            redacted = json.loads((out_dir / "export-config.redacted.json").read_text(encoding="utf-8"))
            self.assertNotEqual(redacted["inferenceGatewayApiKey"], master)
            self.assertNotIn(master, (out_dir / "export-config.redacted.json").read_text(encoding="utf-8"))
            # Restricted egress must omit the wildcard keys on a fresh config.
            out_dir2 = root / "import2"
            fresh_existing = root / "fresh-existing.json"
            fresh_existing.write_text("{}", encoding="utf-8")
            code, _, _ = quiet_call(
                generate_desktop_config.main,
                ["--providers", "qwen", "--gateway-dir", str(gw), "--out-dir", str(out_dir2), "--restrict-egress",
                 "--existing-config-file", str(fresh_existing), "--json"],
            )
            self.assertEqual(code, 0)
            cfg2 = json.loads((out_dir2 / "export-config.json").read_text(encoding="utf-8"))
            self.assertNotIn("coworkEgressAllowedHosts", cfg2)
            self.assertNotIn("skipWebFetchPreflight", cfg2)
            self.assertEqual([m["name"] for m in cfg2["inferenceModels"]], ["claude-q1", "claude-q2"])


class UserSettingsTests(unittest.TestCase):
    def test_merge_user_and_managed_settings(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            settings_path = root / "settings.json"
            managed_path = root / "managed-settings.json"
            backup_dir = root / "backup"
            settings_path.write_text(json.dumps({
                "enabledPlugins": {"p": True},
                "language": "english",
                "modelSettings": {"claude-q1": {"autoCompactWindow": 123}, "other-model": {"autoCompactWindow": 42}},
            }), encoding="utf-8")
            managed_path.write_text(json.dumps({
                "modelPricing": {"overrides": {"claude-q1": {"input": 9}, "other": {"input": 1}}},
                "otherTop": True,
            }), encoding="utf-8")
            code, out, _ = quiet_call(
                configure_user_settings.main,
                ["--providers", "deepseek,kimi", "--settings-path", str(settings_path), "--managed-settings-path", str(managed_path),
                 "--backup-dir", str(backup_dir), "--apply-feature-defaults", "--json"],
            )
            self.assertEqual(code, 0)
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertEqual(settings["enabledPlugins"], {"p": True})
            self.assertEqual(settings["language"], "chinese")
            self.assertTrue(settings["enableWorkflows"])
            self.assertFalse(settings["idleCompaction"])
            self.assertNotIn("claude-q1", settings["modelSettings"])
            self.assertIn("other-model", settings["modelSettings"])
            self.assertEqual(settings["modelSettings"]["claude-sonnet-5-6"]["autoCompactWindow"], 1000000)
            self.assertEqual(settings["modelSettings"]["claude-k1"]["autoCompactWindow"], 1000000)
            managed = json.loads(managed_path.read_text(encoding="utf-8"))
            self.assertTrue(managed["otherTop"])
            overrides = managed["modelPricing"]["overrides"]
            self.assertIn("other", overrides)
            self.assertNotIn("claude-q1", overrides)
            self.assertIn("claude-sonnet-5-6", overrides)
            self.assertIn("claude-sonnet-5-6[1m]", overrides)
            self.assertIn("claude-k2[1m]", overrides)
            self.assertTrue((backup_dir / "settings.json").exists())
            self.assertTrue((backup_dir / "managed-settings.json").exists())


class StateTests(unittest.TestCase):
    def test_backup_and_restore(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gw = root / "gateway"
            gw.mkdir()
            (gw / "config.yaml").write_text("old-config\n", encoding="utf-8")
            (gw / "providers.env").write_text("LITELLM_MASTER_KEY=FAKE_SECRET_VALUE_1234567890\n", encoding="utf-8")
            (gw / "qwen_compat_hook.py").write_text("# hook\n", encoding="utf-8")
            c3p = root / "Claude-3p"
            (c3p / "configLibrary").mkdir(parents=True)
            (c3p / "configLibrary" / "abc.json").write_text('{"x":1}\n', encoding="utf-8")
            settings = root / "settings.json"
            settings.write_text('{"a":1}\n', encoding="utf-8")
            managed = root / "managed.json"
            managed.write_text('{"b":2}\n', encoding="utf-8")
            rc = root / "Roaming" / "Claude"
            rc.mkdir(parents=True)
            (rc / "config.json").write_text('{"locale":"zh-Hans"}\n', encoding="utf-8")
            rc3 = root / "Roaming" / "Claude-3p"
            rc3.mkdir(parents=True)
            (rc3 / "config.json").write_text('{"locale":"zh-Hans"}\n', encoding="utf-8")
            out_root = root / "backups"
            args = ["backup", "--label", "unit-test", "--out-root", str(out_root), "--gateway-dir", str(gw),
                    "--claude3p-dir", str(c3p), "--settings-path", str(settings), "--managed-settings-path", str(managed),
                    "--claude-roaming", str(rc), "--claude3p-roaming", str(rc3), "--json"]
            code, out, _ = quiet_call(state_mod.main, args)
            self.assertEqual(code, 0, out)
            data = json.loads(out)
            self.assertTrue(Path(data["backup_dir"]).exists())
            manifest = json.loads((Path(data["backup_dir"]) / "manifest.json").read_text(encoding="utf-8"))
            manifest_text = json.dumps(manifest)
            self.assertNotIn("FAKE_SECRET_VALUE_1234567890", manifest_text)
            self.assertGreaterEqual(data["file_count"], 6)
            # Mutate originals, then restore.
            (gw / "config.yaml").write_text("changed\n", encoding="utf-8")
            (gw / "providers.env").write_text("changed\n", encoding="utf-8")
            (c3p / "configLibrary" / "abc.json").write_text("changed\n", encoding="utf-8")
            settings.write_text("changed\n", encoding="utf-8")
            code, out, _ = quiet_call(state_mod.main, ["restore", "--backup", data["backup_dir"], "--gateway-dir", str(gw),
                                                       "--claude3p-dir", str(c3p), "--settings-path", str(settings),
                                                       "--managed-settings-path", str(managed), "--claude-roaming", str(rc),
                                                       "--claude3p-roaming", str(rc3), "--json"])
            self.assertEqual(code, 0, out)
            self.assertEqual((gw / "config.yaml").read_text(encoding="utf-8"), "old-config\n")
            self.assertIn("LITELLM_MASTER_KEY=FAKE_SECRET_VALUE_1234567890", (gw / "providers.env").read_text(encoding="utf-8"))
            self.assertEqual((c3p / "configLibrary" / "abc.json").read_text(encoding="utf-8"), '{"x":1}\n')
            self.assertEqual(settings.read_text(encoding="utf-8"), '{"a":1}\n')


class EvidenceAndReportTests(unittest.TestCase):
    def _evidence_file(self, root: Path) -> Path:
        p = root / "session.jsonl"
        rows = []
        for effort in ("low", "medium", "high", "xhigh", "max"):
            rows.append({"type": "api-request", "params": {"model": "claude-k1", "output_config": {"effort": effort}}})
        rows.append({"message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "t1", "name": "WebSearch", "input": {"query": "x"}},
            {"type": "text", "text": "done"},
        ], "usage": {"input_tokens": 10, "output_tokens": 2, "cache_read_input_tokens": 5, "cache_creation_input_tokens": 0}}})
        rows.append({"message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t1", "is_error": False, "content": 'Links: [{"url":"https://www.python.org/downloads/release/python-3140/"}]'},
            {"type": "image", "source": {"data": "x"}},
        ]}})
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return p

    def test_evidence_summary(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._evidence_file(Path(td))
            code, out, _ = quiet_call(verify_evidence.main, [str(p), "--require-five-efforts", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            s = data["sessions"][0]
            self.assertEqual(s["models"], ["claude-k1"])
            self.assertEqual(set(s["efforts"]), {"low", "medium", "high", "xhigh", "max"})
            self.assertEqual(s["tools"], {"WebSearch": 1})
            self.assertEqual(s["websearch_real_link_results"], 1)
            self.assertEqual(s["image_blocks"], 1)
            self.assertGreaterEqual(s["usage"]["cache_read_input_tokens"], 5)
            code, _, _ = quiet_call(verify_evidence.main, [str(p), "--require-five-efforts", "--json"])
            self.assertEqual(code, 0)

    def test_report_generation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            z = self._evidence_file(root)
            pf = {"environment": {"os": "Windows", "python": "3.14", "admin": True, "uv": True, "free_gb_localappdata": 50},
                  "claude_desktop": {"version": "20.3155.2.0", "known_good_version": "20.3155.2.0", "version_matches_known_good": True},
                  "localization": {"zh_cn_resource_present": True, "zh_cn_backups_count": 1, "auto_chip_state": "unknown_hash", "locale": {"claude": "zh-Hans", "claude3p": "zh-Hans"}},
                  "gateway": {"dir": "C:/Users/someone/AppData/Local/ClaudeLauncher/gateway", "config_exists": True, "health_ok": True, "port_listening": True, "providers": ["deepseek"], "required_keys": {"DEEPSEEK_API_KEY": True}, "master_key_present": True, "litellm_version": "1.116.0", "scheduled_task": {"State": 3}},
                  "desktop_3p": {"inferenceProvider": "gateway", "inferenceGatewayBaseUrl": "http://127.0.0.1:4000", "key_state": "sealed", "autoModeEnabled": True, "disableAutoUpdates": True, "models": [{"name": "claude-sonnet-5-6", "label": "DeepSeek Flash"}]},
                  "user_settings": {"owned_model_settings": {"claude-sonnet-5-6": {"autoCompactWindow": 1000000}}, "enableWorkflows": True, "language": "chinese"},
                  "recommendations": []}
            probe = {"ok": True, "providers": ["deepseek"], "checks": {"health": {"ok": True, "status": 200}, "models": {"ok": True, "found_count": 2, "missing": []}}}
            pf_path, pr_path, ev_path = root / "pf.json", root / "pr.json", root / "ev.json"
            pf_path.write_text(json.dumps(pf), encoding="utf-8")
            pr_path.write_text(json.dumps(probe), encoding="utf-8")
            code, out, _ = quiet_call(verify_evidence.main, [str(z), "--json"])
            self.assertEqual(code, 0)
            ev_path.write_text(out, encoding="utf-8")
            report_path = root / "report.md"
            code, out, _ = quiet_call(build_report.main, ["--preflight", str(pf_path), "--probe", str(pr_path), "--evidence", str(ev_path), "--providers", "deepseek", "--mode", "deep", "--out", str(report_path), "--json"])
            self.assertEqual(code, 0)
            text = report_path.read_text(encoding="utf-8")
            self.assertIn("克劳德接入国模", text)
            self.assertIn("DeepSeek Flash", text)
            self.assertIn("五档齐全=True", text)
            self.assertIn("未验证边界", text)


class ProbeTests(unittest.TestCase):
    def test_basic_probe_against_local_mock(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith("/health/liveliness"):
                    body = b'I am alive!'
                    self.send_response(200)
                elif self.path.startswith("/v1/models"):
                    ids = ["claude-sonnet-5-6", "claude-sonnet-5-6[1m]", "claude-opus-5-6", "claude-opus-5-6[1m]"]
                    body = json.dumps({"data": [{"id": i} for i in ids]}).encode()
                    self.send_response(200)
                else:
                    body = b"not found"
                    self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as td:
                gw = Path(td)
                (gw / "providers.env").write_text("LITELLM_MASTER_KEY=" + "a" * 32 + "\nDEEPSEEK_API_KEY=dummy\n", encoding="utf-8")
                code, out, _ = quiet_call(probe_gateway.main, ["--providers", "deepseek", "--gateway-dir", str(gw), "--port", str(server.server_address[1]), "--json"])
                self.assertEqual(code, 0, out)
                data = json.loads(out)
                self.assertTrue(data["ok"])
                self.assertTrue(data["checks"]["health"]["ok"])
                self.assertTrue(data["checks"]["models"]["ok"])
                self.assertEqual(data["checks"]["models"]["missing"], [])
        finally:
            server.shutdown()
            server.server_close()


class PreflightSecurityTests(unittest.TestCase):
    def test_preflight_json_and_no_secret_values(self):
        code, out, err = quiet_call(preflight.main, ["--providers", "deepseek,kimi,qwen", "--json", "--no-hash"])
        self.assertEqual(code, 0, err[:400])
        data = json.loads(out)
        self.assertIn("claude_desktop", data)
        self.assertIn("gateway", data)
        env_file = common.default_paths()["gateway"] / "providers.env"
        if env_file.exists():
            values = [v for v in common.parse_env_file(env_file).values() if len(v) >= 8]
            leaked = [v for v in values if v in out]
            self.assertFalse(leaked, "preflight output unexpectedly contained a secret value")


if __name__ == "__main__":
    unittest.main()
