"""Tests for the cross-platform clipboard module."""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest

from clipstack.clipboard import (
    copy_to_clipboard,
    paste_from_clipboard,
    _is_windows,
    _is_macos,
    _is_linux,
    _find_command,
)


class TestPlatformDetection:
    """Tests for platform detection helpers."""

    def test_is_windows_consistency(self):
        result = _is_windows()
        assert result == (os.name == "nt")

    def test_is_macos_consistency(self):
        result = _is_macos()
        import platform
        assert result == (platform.system() == "Darwin")

    def test_is_linux_consistency(self):
        result = _is_linux()
        import platform
        assert result == (platform.system() == "Linux")


class TestFindCommand:
    """Tests for _find_command."""

    def test_find_python(self):
        """Python should be findable on any system."""
        result = _find_command("python3" if not _is_windows() else "python")
        # May or may not exist, just check it doesn't crash
        assert result is None or isinstance(result, str)

    def test_find_nonexistent(self):
        result = _find_command("definitely_not_a_real_command_xyz_123")
        assert result is None


class TestCopyToClipboard:
    """Tests for copy_to_clipboard (mocked since no display)."""

    def test_empty_content_returns_false(self):
        assert copy_to_clipboard("") is False

    def test_none_content_returns_false(self):
        assert copy_to_clipboard(None) is False

    @patch("clipstack.clipboard._is_windows", return_value=True)
    @patch("subprocess.run")
    def test_windows_copy_success(self, mock_run, mock_win):
        mock_run.return_value = MagicMock(returncode=0)
        result = copy_to_clipboard("hello")
        assert result is True

    @patch("clipstack.clipboard._is_macos", return_value=True)
    @patch("subprocess.run")
    def test_macos_copy_success(self, mock_run, mock_mac):
        mock_run.return_value = MagicMock(returncode=0)
        result = copy_to_clipboard("hello")
        assert result is True


class TestPasteFromClipboard:
    """Tests for paste_from_clipboard (mocked)."""

    @patch("clipstack.clipboard._is_windows", return_value=True)
    @patch("subprocess.run")
    def test_windows_paste_success(self, mock_run, mock_win):
        mock_run.return_value = MagicMock(returncode=0, stdout="pasted text")
        result = paste_from_clipboard()
        assert result == "pasted text"

    @patch("clipstack.clipboard._is_windows", return_value=True)
    @patch("subprocess.run")
    def test_windows_paste_empty(self, mock_run, mock_win):
        mock_run.return_value = MagicMock(returncode=0, stdout="\n")
        result = paste_from_clipboard()
        # Should return None for empty clipboard
        assert result is None

    @patch("clipstack.clipboard._is_macos", return_value=True)
    @patch("subprocess.run")
    def test_macos_paste_success(self, mock_run, mock_mac):
        mock_run.return_value = MagicMock(returncode=0, stdout="mac content")
        result = paste_from_clipboard()
        assert result == "mac content"
