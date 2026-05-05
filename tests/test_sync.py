"""Tests for the sync module (match code generation, message protocol)."""

import json
import time

import pytest

from clipstack.sync import generate_match_code, SyncMessage


class TestMatchCode:
    """Tests for match code generation."""

    def test_format(self):
        """Match code should be uppercase with dashes."""
        code = generate_match_code()
        assert "-" in code
        parts = code.split("-")
        for part in parts:
            assert part.isalnum()
            assert part.isupper() or part.isdigit()

    def test_no_ambiguous_chars(self):
        """Match code should not contain O, 0, I, L."""
        for _ in range(100):
            code = generate_match_code()
            for ch in "O0IL":
                assert ch not in code

    def test_length(self):
        """Match code length should match specified length."""
        code = generate_match_code(length=12)
        chars_only = code.replace("-", "")
        assert len(chars_only) == 12

    def test_separator(self):
        """Dashes should appear every N characters."""
        code = generate_match_code(length=8, separator=4)
        parts = code.split("-")
        assert len(parts[0]) == 4

    def test_uniqueness(self):
        """Generated codes should be unique."""
        codes = {generate_match_code() for _ in range(50)}
        assert len(codes) == 50


class TestSyncMessage:
    """Tests for the sync message protocol."""

    def test_encode_push(self):
        msg = SyncMessage.encode(SyncMessage.PUSH, content="hello")
        data = json.loads(msg)
        assert data["type"] == "push"
        assert data["content"] == "hello"
        assert "ts" in data

    def test_encode_join(self):
        msg = SyncMessage.encode(SyncMessage.JOIN, code="AX7K-M2PQ")
        data = json.loads(msg)
        assert data["type"] == "join"
        assert data["code"] == "AX7K-M2PQ"

    def test_decode_valid(self):
        raw = json.dumps({"type": "push", "ts": time.time(), "content": "test"})
        msg = SyncMessage.decode(raw)
        assert msg["type"] == "push"
        assert msg["content"] == "test"

    def test_decode_invalid_json(self):
        msg = SyncMessage.decode("not json{{{")
        assert msg["type"] == "error"
        assert msg["reason"] == "invalid_json"

    def test_encode_pong(self):
        msg = SyncMessage.encode(SyncMessage.PONG)
        data = json.loads(msg)
        assert data["type"] == "pong"

    def test_roundtrip(self):
        """Encode then decode should preserve data."""
        original = SyncMessage.encode(SyncMessage.PUSH, content="世界", tags=["a", "b"])
        decoded = SyncMessage.decode(original)
        assert decoded["type"] == SyncMessage.PUSH
        assert decoded["content"] == "世界"
        assert decoded["tags"] == ["a", "b"]
