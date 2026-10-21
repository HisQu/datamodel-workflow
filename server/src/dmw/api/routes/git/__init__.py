"""DMW's Git host over smart HTTP, at `/git/<collection id>.git` (ADR-0022)."""

from dmw.api.routes.git.smart_http import git_router

__all__ = ["git_router"]
