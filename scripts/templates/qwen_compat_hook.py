"""Local compatibility shim for Qwen Anthropic Messages requests.

Qwen's Anthropic-compatible server-side web search requires this client marker
inside the request's system prompt. Claude Code adds its own attribution
metadata when used directly, but not the Qwen-specific marker when routed
through a local gateway. Only the marker is added; messages, tools and
credentials are left untouched. No request content is logged.
"""

from typing import Any

from litellm.integrations.custom_logger import CustomLogger

MARKER = "x-anthropic-billing-header: cc_entrypoint=cli;"
_QWEN_ALIASES = {
    "claude-q1",
    "claude-q1[1m]",
    "claude-q2",
    "claude-q2[1m]",
}


def _has_marker(system: Any) -> bool:
    if isinstance(system, str):
        return MARKER in system
    if isinstance(system, list):
        for block in system:
            if isinstance(block, dict):
                if block.get("type") == "text" and MARKER in str(block.get("text", "")):
                    return True
            elif isinstance(block, str) and MARKER in block:
                return True
    return False


def _marker_block() -> dict[str, str]:
    return {"type": "text", "text": MARKER}


class QwenCompatHook(CustomLogger):
    async def async_pre_call_hook(
        self,
        user_api_key_dict: Any,
        cache: Any,
        data: dict[str, Any],
        call_type: Any,
    ) -> dict[str, Any]:
        if not isinstance(data, dict):
            return data
        model = str(data.get("model", ""))
        if model not in _QWEN_ALIASES:
            return data
        system = data.get("system")
        if _has_marker(system):
            return data
        if system is None:
            data["system"] = [_marker_block()]
        elif isinstance(system, str):
            data["system"] = [_marker_block(), {"type": "text", "text": system}]
        elif isinstance(system, list):
            data["system"] = [_marker_block(), *system]
        return data


proxy_handler_instance = QwenCompatHook()
