"""Login and API key management using keyring for secure storage."""

from __future__ import annotations

from ..utils.logger import get_logger

logger = get_logger(__name__)

_SERVICE_NAME = "haier-agent"
_KEY_API_TOKEN = "api_token"
_KEY_REFRESH_TOKEN = "refresh_token"


def _get_keyring():
    """Lazy import keyring — gracefully degrade if not installed."""
    try:
        import keyring  # type: ignore[import-untyped]
        return keyring
    except ImportError:
        return None


def store_api_token(token: str) -> bool:
    """Store the cloud API token securely."""
    kr = _get_keyring()
    if kr is None:
        logger.warning("keyring_not_available")
        return False
    kr.set_password(_SERVICE_NAME, _KEY_API_TOKEN, token)
    logger.info("api_token_stored")
    return True


def get_api_token() -> str | None:
    """Retrieve the stored cloud API token."""
    kr = _get_keyring()
    if kr is None:
        return None
    return kr.get_password(_SERVICE_NAME, _KEY_API_TOKEN)


def delete_api_token() -> bool:
    """Remove the stored cloud API token."""
    kr = _get_keyring()
    if kr is None:
        return False
    try:
        kr.delete_password(_SERVICE_NAME, _KEY_API_TOKEN)
        return True
    except Exception:
        return False


def store_refresh_token(token: str) -> bool:
    """Store the refresh token securely."""
    kr = _get_keyring()
    if kr is None:
        return False
    kr.set_password(_SERVICE_NAME, _KEY_REFRESH_TOKEN, token)
    return True


def get_refresh_token() -> str | None:
    """Retrieve the stored refresh token."""
    kr = _get_keyring()
    if kr is None:
        return None
    return kr.get_password(_SERVICE_NAME, _KEY_REFRESH_TOKEN)


def is_authenticated() -> bool:
    """Check whether a valid API token is stored."""
    return get_api_token() is not None
