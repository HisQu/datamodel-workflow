"""The base of every settings section, and the check of a provider's address."""

from __future__ import annotations

from typing import Final
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict

_LOOPBACK_HOSTS: Final = ("127.0.0.1", "localhost", "[::1]")


class SettingsSection(BaseModel):
    """Base of every section: immutable, and unknown keys are errors, not ignored."""

    model_config = ConfigDict(frozen=True, extra="forbid")


def https_or_loopback(url: str) -> str:
    """A provider's address: `https://`, or plain `http://` on this machine (a test's fake)."""
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.hostname:
        return url
    if parts.scheme == "http" and parts.netloc.rsplit(":", 1)[0] in _LOOPBACK_HOSTS:
        return url
    message = "must be an https:// address (http:// only on loopback)"
    raise ValueError(message)
