"""Cross-platform system clipboard integration for ClipStack.

Supports:
    - Linux: xclip, xsel
    - macOS: pbcopy, pbpaste
    - Windows: powershell Get-Clipboard / Set-Clipboard (or ctypes fallback)
"""

import os
import platform
import subprocess
import sys
from typing import Optional


def _is_windows() -> bool:
    return os.name == "nt"


def _is_macos() -> bool:
    return platform.system() == "Darwin"


def _is_linux() -> bool:
    return platform.system() == "Linux"


def _find_command(name: str) -> Optional[str]:
    """Check if a command exists in PATH."""
    try:
        result = subprocess.run(
            ["which" if not _is_windows() else "where", name],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip().split("\n")[0]
    except Exception:
        pass
    return None


def copy_to_clipboard(content: str) -> bool:
    """Copy content to the system clipboard.

    Args:
        content: Text to copy.

    Returns:
        True if successful, False otherwise.
    """
    if not content:
        return False

    try:
        if _is_windows():
            return _windows_copy(content)
        elif _is_macos():
            return _macos_copy(content)
        else:
            return _linux_copy(content)
    except Exception as e:
        print(f"Warning: Failed to copy to clipboard: {e}", file=sys.stderr)
        return False


def paste_from_clipboard() -> Optional[str]:
    """Read content from the system clipboard.

    Returns:
        Clipboard text content, or None if unavailable.
    """
    try:
        if _is_windows():
            return _windows_paste()
        elif _is_macos():
            return _macos_paste()
        else:
            return _linux_paste()
    except Exception as e:
        print(f"Warning: Failed to read clipboard: {e}", file=sys.stderr)
        return None


# ─── Windows ───────────────────────────────────────────────────────

def _windows_copy(content: str) -> bool:
    """Copy to Windows clipboard via PowerShell."""
    # Escape single quotes for PowerShell
    escaped = content.replace("'", "''")
    cmd = f"Set-Clipboard -Value '{escaped}'"
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True,
        timeout=10,
    )
    return result.returncode == 0


def _windows_paste() -> Optional[str]:
    """Read from Windows clipboard via PowerShell."""
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode == 0:
        return result.stdout.rstrip("\n") or None
    return None


# ─── macOS ─────────────────────────────────────────────────────────

def _macos_copy(content: str) -> bool:
    """Copy to macOS clipboard via pbcopy."""
    result = subprocess.run(
        ["pbcopy"],
        input=content.encode(),
        timeout=10,
    )
    return result.returncode == 0


def _macos_paste() -> Optional[str]:
    """Read from macOS clipboard via pbpaste."""
    result = subprocess.run(
        ["pbpaste"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode == 0:
        return result.stdout or None
    return None


# ─── Linux ─────────────────────────────────────────────────────────

def _linux_copy(content: str) -> bool:
    """Copy to Linux clipboard via xclip or xsel."""
    # Try xclip first
    if _find_command("xclip"):
        result = subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=content.encode(),
            timeout=10,
        )
        return result.returncode == 0

    # Try xsel
    if _find_command("xsel"):
        result = subprocess.run(
            ["xsel", "--clipboard", "--input"],
            input=content.encode(),
            timeout=10,
        )
        return result.returncode == 0

    # Wayland: wl-copy
    if _find_command("wl-copy"):
        result = subprocess.run(
            ["wl-copy"],
            input=content.encode(),
            timeout=10,
        )
        return result.returncode == 0

    print("Error: No clipboard tool found. Install xclip, xsel, or wl-copy.", file=sys.stderr)
    return False


def _linux_paste() -> Optional[str]:
    """Read from Linux clipboard via xclip, xsel, or wl-paste."""
    if _find_command("xclip"):
        result = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return result.stdout or None

    if _find_command("xsel"):
        result = subprocess.run(
            ["xsel", "--clipboard", "--output"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return result.stdout or None

    if _find_command("wl-paste"):
        result = subprocess.run(
            ["wl-paste"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return result.stdout or None

    print("Error: No clipboard tool found. Install xclip, xsel, or wl-paste.", file=sys.stderr)
    return None
