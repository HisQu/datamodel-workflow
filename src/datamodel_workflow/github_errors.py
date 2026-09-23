"""Typed GitHub read errors shared by transport, services, and HTTP adapters."""

from requests import RequestException


class MovedReleaseTagError(RequestException):
    """A release tag moved; callers must select its recorded immutable commit."""
