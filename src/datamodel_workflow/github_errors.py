"""Typed GitHub read errors shared by transport, services, and HTTP adapters."""


class SourceReadError(RuntimeError):
    """The repository source could not complete the requested read."""


class MovedReleaseTagError(SourceReadError):
    """A release tag moved; callers must select its recorded immutable commit."""


class GitHubFileNotFoundError(SourceReadError):
    """The requested historical file does not exist at its release tag."""


class GitHubPublicationConflictError(SourceReadError):
    """Publication would overwrite a changed branch or an existing release."""
