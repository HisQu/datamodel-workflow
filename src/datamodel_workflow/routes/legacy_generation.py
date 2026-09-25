"""Admission for retained HTTP generation on projects using owned threads."""

from fastapi import HTTPException

from ..application_settings import ApplicationSettings


def require_legacy_generation(settings: ApplicationSettings, *providers: str) -> None:
    """Mock stages remain usable; provider work belongs to owned connections."""
    if settings.snapshot_catalog is not None and any(
        provider != "test" for provider in providers
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "This project uses owned thread generation. Select an owned "
                "connection and start the work through /api/threads; legacy "
                "HTTP generation cannot use installation provider credentials."
            ),
        )
