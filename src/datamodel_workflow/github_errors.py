"""Typed GitHub read errors shared by transport, services, and HTTP adapters."""

from requests import RequestException


class MovedReleaseTagError(RequestException):
    """A release tag moved; callers must select its recorded immutable commit."""


class GitHubFileNotFoundError(RequestException):
    """The requested historical file does not exist at its release tag."""


class GitHubPublicationConflictError(RequestException):
    """Publication would overwrite a changed branch or an existing release."""
