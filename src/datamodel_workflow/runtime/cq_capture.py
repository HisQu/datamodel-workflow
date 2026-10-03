"""Bounded CQ-Manager reads saved through the installed corpus revision authority."""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import os
import time
from typing import Any

import requests
from pydantic import SecretStr

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.corpus.cq_capture import (
    CQCaptureRequest,
    CQCaptureResult,
    CQManagerCaptureConfig,
    capture_document_id,
    capture_sections,
    captured_result,
    require_capture_access,
)
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.http_response import read_http_response


def load_cq_manager_token(
    *, environ: Mapping[str, str] | None = None
) -> SecretStr | None:
    source = os.environ if environ is None else environ
    token = source.get("CQ_MANAGER_ACCESS_TOKEN")
    return (
        SecretStr(token) if token and "\r" not in token and "\n" not in token else None
    )


class CQManagerCapture:
    def __init__(
        self,
        corpus: CorpusService[Any],
        *,
        config: Callable[[], CQManagerCaptureConfig],
        policy: Callable[[], Awaitable[CorpusPolicy]],
        token: Callable[[], SecretStr | None],
        session: requests.Session | None = None,
    ) -> None:
        self.corpus, self.config, self.policy, self.token = (
            corpus,
            config,
            policy,
            token,
        )
        self.session = session

    async def capture(
        self, request: CQCaptureRequest, scope: ThreadScope
    ) -> CQCaptureResult:
        config = self.config()
        require_capture_access(
            config, await self.policy(), scope, self.corpus.scope.project_id
        )
        document_id = capture_document_id(request, scope)
        previous = await self.corpus.repository.read_operation_revision(
            self.corpus.scope, document_id, request.operation_id
        )
        if previous is not None:
            saved = captured_result(previous)
            if (
                previous.author_id != scope.owner_id
                or previous.reason != request.reason
                or saved.evidence.question_id != request.question_id
                or saved.evidence.remote_project_id != config.remote_project_id
                or saved.evidence.endpoint != config.base_url
            ):
                raise InvalidRequest(
                    "Capture operation was already used",
                    code="cq.capture.operation_reuse",
                )
            return saved
        token = self.token()
        if token is None:
            raise InvalidRequest(
                "CQ-Manager credentials unavailable", code="cq.capture.credentials"
            )
        raw = await asyncio.to_thread(self._read_detail, request, config, token)
        sections = capture_sections(raw, request, config)
        # Policy may have changed while the remote response was being read.
        current = self.config()
        require_capture_access(
            current, await self.policy(), scope, self.corpus.scope.project_id
        )
        if (current.base_url, current.remote_project_id) != (
            config.base_url,
            config.remote_project_id,
        ):
            raise InvalidRequest(
                "CQ capture binding changed", code="cq.capture.binding_changed"
            )
        revision = await self.corpus.save(
            document_id,
            sections=sections,
            expected_revision=None,
            operation_id=request.operation_id,
            author_id=scope.owner_id,
            reason=request.reason,
        )
        return captured_result(revision)

    def _read_detail(
        self,
        request: CQCaptureRequest,
        config: CQManagerCaptureConfig,
        token: SecretStr,
    ) -> bytes:
        session = self.session or requests.Session()
        session.trust_env = False
        try:
            deadline = time.monotonic() + config.timeout_seconds
            with session.get(
                f"{config.base_url}/questions/{request.question_id}",
                headers={
                    "Authorization": token.get_secret_value(),
                    "Accept": "application/json",
                },
                timeout=config.timeout_seconds,
                allow_redirects=False,
                stream=True,
            ) as response:
                if response.status_code != 200:
                    raise InvalidRequest(
                        "CQ-Manager evidence unavailable", code="cq.capture.unavailable"
                    )
                _, _, raw = read_http_response(
                    response.raw,
                    deadline=deadline,
                    max_bytes=config.max_response_bytes,
                )
                return raw
        except (requests.RequestException, OSError, ValueError, TimeoutError):
            raise InvalidRequest(
                "CQ-Manager evidence unavailable", code="cq.capture.unavailable"
            ) from None
        finally:
            if self.session is None:
                session.close()
