from __future__ import annotations

import asyncio
import logging

import opa.generation_methods as opa_generation_methods

from .thread_logging_resilience import resilient_add_message_to_thread

logger = logging.getLogger(__name__)

_ADD_MESSAGE_PATCH_FLAG = "_datamodel_add_message_to_thread_patched"


try:
    from pymongo.errors import (
        AutoReconnect,
        ConnectionFailure,
        NetworkTimeout,
        ServerSelectionTimeoutError,
    )

    TRANSIENT_MONGO_WRITE_ERRORS = (
        AutoReconnect,
        ConnectionFailure,
        NetworkTimeout,
        ServerSelectionTimeoutError,
    )
except Exception:  # pragma: no cover
    TRANSIENT_MONGO_WRITE_ERRORS = tuple()


def install_opa_thread_logging_resilience_patch() -> None:
    """
    OPA resilience:
    downgrade transient thread-message persistence failures to non-fatal status.
    """
    if getattr(opa_generation_methods, _ADD_MESSAGE_PATCH_FLAG, False):
        return

    original_add_message_to_thread = opa_generation_methods.add_message_to_thread

    async def _opa_add_message_to_thread_resilient(
        thread_id, message, user_id, agent
    ):
        return await resilient_add_message_to_thread(
            original_add_message=original_add_message_to_thread,
            thread_id=thread_id,
            message=message,
            user_id=user_id,
            agent=agent,
            transient_errors=TRANSIENT_MONGO_WRITE_ERRORS,
            logger=logger,
            sleep=asyncio.sleep,
        )

    opa_generation_methods.add_message_to_thread = _opa_add_message_to_thread_resilient
    setattr(opa_generation_methods, _ADD_MESSAGE_PATCH_FLAG, True)
    logger.info("Installed OPA thread logging resilience patch.")


def install_all_upstream_compat_patches() -> None:
    """
    Install runtime resilience adapters for upstream integration points.
    """
    install_opa_thread_logging_resilience_patch()
