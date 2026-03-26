"""Tests for local token TTL rotation in haier_agent.server.security."""

import time
from unittest.mock import patch, MagicMock

import pytest
from fastapi import HTTPException

import haier_agent.server.security as security_module
from haier_agent.server.security import (
    generate_local_token,
    verify_local_token,
    verify_local_token_ignore_expiry,
    _TOKEN_TTL,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_request(token: str) -> MagicMock:
    """Build a minimal mock Request with an Authorization header."""
    req = MagicMock()
    req.headers = {"Authorization": f"Bearer {token}"}
    return req


def _make_request_no_auth() -> MagicMock:
    req = MagicMock()
    req.headers = {}
    return req


# ---------------------------------------------------------------------------
# Basic token behaviour
# ---------------------------------------------------------------------------

class TestGenerateLocalToken:
    def test_returns_non_empty_string(self):
        token = generate_local_token()
        assert isinstance(token, str) and len(token) > 0

    def test_each_call_produces_unique_token(self):
        t1 = generate_local_token()
        t2 = generate_local_token()
        assert t1 != t2

    def test_created_timestamp_updated(self):
        before = time.time()
        generate_local_token()
        after = time.time()
        assert before <= security_module._token_created <= after


# ---------------------------------------------------------------------------
# TTL – within expiry window
# ---------------------------------------------------------------------------

class TestVerifyLocalTokenWithinTTL:
    def test_valid_token_accepted(self):
        token = generate_local_token()
        settings = MagicMock()
        settings.dev = False
        with patch("haier_agent.server.security.get_settings", return_value=settings):
            # Should not raise
            verify_local_token(_make_request(token))

    def test_wrong_token_rejected(self):
        generate_local_token()
        settings = MagicMock()
        settings.dev = False
        with patch("haier_agent.server.security.get_settings", return_value=settings):
            with pytest.raises(HTTPException) as exc_info:
                verify_local_token(_make_request("wrong-token"))
        assert exc_info.value.status_code == 401

    def test_missing_auth_header_rejected(self):
        generate_local_token()
        settings = MagicMock()
        settings.dev = False
        with patch("haier_agent.server.security.get_settings", return_value=settings):
            with pytest.raises(HTTPException) as exc_info:
                verify_local_token(_make_request_no_auth())
        assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# TTL – expired token
# ---------------------------------------------------------------------------

class TestVerifyLocalTokenExpired:
    def test_token_expired_after_ttl(self):
        token = generate_local_token()
        settings = MagicMock()
        settings.dev = False
        future_time = time.time() + _TOKEN_TTL + 1
        with patch("haier_agent.server.security.get_settings", return_value=settings), \
             patch("haier_agent.server.security.time") as mock_time:
            mock_time.time.return_value = future_time
            with pytest.raises(HTTPException) as exc_info:
                verify_local_token(_make_request(token))
        assert exc_info.value.status_code == 401
        assert "expired" in exc_info.value.detail.lower()


# ---------------------------------------------------------------------------
# Dev mode bypass
# ---------------------------------------------------------------------------

class TestDevModeBypass:
    def test_dev_mode_skips_auth(self):
        generate_local_token()
        settings = MagicMock()
        settings.dev = True
        with patch("haier_agent.server.security.get_settings", return_value=settings):
            # No exception even with a completely wrong token
            verify_local_token(_make_request("totally-wrong"))

    def test_dev_mode_skips_auth_ignore_expiry_variant(self):
        generate_local_token()
        settings = MagicMock()
        settings.dev = True
        with patch("haier_agent.server.security.get_settings", return_value=settings):
            verify_local_token_ignore_expiry(_make_request("totally-wrong"))


# ---------------------------------------------------------------------------
# verify_local_token_ignore_expiry — expired token still accepted
# ---------------------------------------------------------------------------

class TestVerifyIgnoreExpiry:
    def test_expired_token_still_accepted(self):
        token = generate_local_token()
        settings = MagicMock()
        settings.dev = False
        future_time = time.time() + _TOKEN_TTL + 1
        with patch("haier_agent.server.security.get_settings", return_value=settings), \
             patch("haier_agent.server.security.time") as mock_time:
            mock_time.time.return_value = future_time
            # Should NOT raise even though token is expired
            verify_local_token_ignore_expiry(_make_request(token))

    def test_wrong_token_rejected_even_in_ignore_expiry(self):
        generate_local_token()
        settings = MagicMock()
        settings.dev = False
        with patch("haier_agent.server.security.get_settings", return_value=settings):
            with pytest.raises(HTTPException) as exc_info:
                verify_local_token_ignore_expiry(_make_request("bad-token"))
        assert exc_info.value.status_code == 401
