"""Tests for the CLI interface."""

import sys
from io import StringIO
from unittest.mock import patch

import pytest

from clipstack.cli import main, build_parser


@pytest.fixture
def store(tmp_path):
    from clipstack.store import ClipStore
    db_path = str(tmp_path / "test.db")
    return ClipStore(db_path=db_path)


class TestParser:
    def test_push_content(self):
        parser = build_parser()
        args = parser.parse_args(["push", "hello", "world"])
        assert args.command == "push"
        assert args.content == ["hello", "world"]

    def test_push_with_tag(self):
        parser = build_parser()
        args = parser.parse_args(["push", "text", "-t", "nginx", "-t", "docker"])
        assert args.tag == ["nginx", "docker"]

    def test_search_query(self):
        parser = build_parser()
        args = parser.parse_args(["search", "api", "key"])
        assert args.query == ["api", "key"]

    def test_get_id(self):
        parser = build_parser()
        args = parser.parse_args(["get", "42"])
        assert args.id == 42

    def test_delete_alias(self):
        parser = build_parser()
        args = parser.parse_args(["rm", "5"])
        assert args.command == "rm"
        assert args.id == 5

    def test_list_defaults(self):
        parser = build_parser()
        args = parser.parse_args(["list"])
        assert args.limit == 20
        assert args.pinned is False

    def test_version(self):
        parser = build_parser()
        with pytest.raises(SystemExit) as exc_info:
            parser.parse_args(["--version"])
        assert exc_info.value.code == 0


class TestCLIIntegration:
    def test_push_and_pop(self, store, tmp_path, monkeypatch):
        monkeypatch.setattr("clipstack.cli.ClipStore", lambda db_path=None: store)
        with patch("sys.argv", ["cs", "push", "hello"]):
            main()
        # Pop
        with patch("sys.argv", ["cs", "pop"]), patch("sys.stdout", new_callable=StringIO) as out:
            main()
        assert out.getvalue().strip() == "hello"

    def test_push_empty_args(self, store, monkeypatch):
        monkeypatch.setattr("clipstack.cli.ClipStore", lambda db_path=None: store)
        with patch("sys.argv", ["cs", "push"]), \
             patch("sys.stdin") as mock_stdin, \
             pytest.raises(SystemExit):
            mock_stdin.isatty.return_value = True
            main()

    def test_list_empty(self, store, monkeypatch, capsys):
        monkeypatch.setattr("clipstack.cli.ClipStore", lambda db_path=None: store)
        with patch("sys.argv", ["cs", "list"]):
            main()
        output = capsys.readouterr().out
        assert "No entries" in output

    def test_stats(self, store, monkeypatch, capsys):
        monkeypatch.setattr("clipstack.cli.ClipStore", lambda db_path=None: store)
        store.push("test")
        with patch("sys.argv", ["cs", "stats"]):
            main()
        output = capsys.readouterr().out
        assert "Total entries" in output
