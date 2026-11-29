# SPDX-License-Identifier: MIT
"""Format interpreter-specific package installation commands for CLI recovery."""

from __future__ import annotations

import shlex
import sys

from structural_lib.core.version import get_runtime_version


def format_install_command(
    interpreter: str,
    version: str,
    *,
    powershell: bool,
    extra: str | None = None,
) -> str:
    package = (
        "structural-lib-is456" if extra is None else f"structural-lib-is456[{extra}]"
    )
    argv = [interpreter, "-m", "pip", "install", "--upgrade", f"{package}==={version}"]
    if powershell:
        return "& " + " ".join("'" + arg.replace("'", "''") + "'" for arg in argv)
    return shlex.join(argv)


def xlsx_install_command() -> str:
    return format_install_command(
        sys.executable,
        get_runtime_version(),
        powershell=sys.platform == "win32",
        extra="xlsx",
    )
