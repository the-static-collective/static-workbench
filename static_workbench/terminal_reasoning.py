
"""Loopback-only Human Terminal -> original JAR-VIS/MOTIF host adapter."""
from __future__ import annotations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

MAX_REQUEST = 32 * 1024 * 1024


class TerminalReasoningError(ValueError):
    pass


def run_terminal_reasoning(payload: dict) -> dict:
    # Checkout and executable selection come only from the host, never JSON.
    root = os.environ.get("STATIC_WORKBENCH_JARVIS_ROOT")
    node = shutil.which("node")
    if not root or not node:
        raise TerminalReasoningError("Configure a local pinned JAR-VIS checkout and Node to use reasoning.")
    raw = json.dumps(payload, ensure_ascii=True)
    if len(raw) > MAX_REQUEST:
        raise TerminalReasoningError("Receipt request exceeds 32 MiB.")
    script = Path(__file__).resolve().parents[1] / "scripts" / "human-terminal-reason.cjs"
    try:
        result = subprocess.run(
            [node, str(script), str(Path(root).expanduser().resolve(strict=True))],
            input=raw, text=True, encoding="utf-8", capture_output=True,
            timeout=15, check=False, shell=False,
            env={"PATH": os.environ.get("PATH", ""), "JARVIS_PYTHON": sys.executable,
                 **({"SystemRoot": os.environ["SystemRoot"]} if "SystemRoot" in os.environ else {})},
        )
        if result.returncode or len(result.stdout.encode("utf-8")) > 128 * 1024:
            raise TerminalReasoningError("Local reasoning unavailable or receipt/source validation failed.")
        value = json.loads(result.stdout)
        if value.get("schema") != "static.human-terminal-reasoning/v1" or value.get("status") != "complete" or value.get("externalEffects") is not False:
            raise TerminalReasoningError("Invalid local reasoning response.")
        return value
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, AttributeError) as exc:
        raise TerminalReasoningError("Local reasoning runtime unavailable; comparison remains usable.") from exc
