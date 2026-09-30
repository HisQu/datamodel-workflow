from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fastapi import Request

DEFAULT_LOCALE = "de"
SUPPORTED_LOCALES = {"en", "de"}

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FRONTEND_LOCALES_DIR = _REPO_ROOT / "frontend" / "src" / "i18n" / "locales"


def resolve_locale(accept_language: str | None) -> str:
    if not accept_language:
        return DEFAULT_LOCALE
    raw_items = [part.strip() for part in accept_language.split(",") if part.strip()]
    for raw in raw_items:
        lang_code = raw.split(";", maxsplit=1)[0].strip().lower()
        if not lang_code:
            continue
        primary = lang_code.split("-", maxsplit=1)[0]
        if primary in SUPPORTED_LOCALES:
            return primary
    return DEFAULT_LOCALE


def request_locale(request: Request | None) -> str:
    if request is None:
        return DEFAULT_LOCALE
    return resolve_locale(request.headers.get("accept-language"))


@lru_cache(maxsize=4)
def _load_common_locale(locale: str) -> dict[str, object]:
    path = _FRONTEND_LOCALES_DIR / locale / "common.json"
    try:
        payload: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
        return payload
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def _lookup_nested(payload: dict[str, object], key: str) -> str | None:
    current: object = payload
    for part in key.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current if isinstance(current, str) else None


def _lookup_backend_map(payload: dict[str, object], key: str) -> str | None:
    backend_messages = payload.get("backendMessages")
    if not isinstance(backend_messages, dict):
        return None
    value = backend_messages.get(key)
    return value if isinstance(value, str) else None


def _resolve_template(locale: str, key: str) -> str:
    localized_payload = _load_common_locale(locale)
    template = _lookup_backend_map(localized_payload, key) or _lookup_nested(
        localized_payload, key
    )
    if template:
        return template

    fallback_payload = _load_common_locale(DEFAULT_LOCALE)
    fallback_template = _lookup_backend_map(fallback_payload, key) or _lookup_nested(
        fallback_payload, key
    )
    return fallback_template or key


def t(key: str, locale: str = DEFAULT_LOCALE, **kwargs: object) -> str:
    resolved_locale = locale if locale in SUPPORTED_LOCALES else DEFAULT_LOCALE
    template = _resolve_template(resolved_locale, key)
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError, AttributeError, ValueError, TypeError):
        return template


def tr(request: Request | None, key: str, **kwargs: object) -> str:
    return t(key, locale=request_locale(request), **kwargs)
