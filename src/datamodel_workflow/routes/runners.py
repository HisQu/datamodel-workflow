"""Owner pairing routes and the restricted outbound runner status socket."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any, Literal
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .provider_responses import (
    RunnerCredential,
    RunnerPage,
    RunnerPairing,
    RunnerPairingStatus,
)

from ..http_transport.auth_dependencies import get_authorized_user
from ..http_transport.errors import invalid_request
from ..core.errors import InvalidRequest
from datamodel_workflow.runtime.runner_dispatch import RunnerSessionBusy
from datamodel_workflow.runtime.runner_service import RunnerService


class ExchangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=128)
    label: str = Field(min_length=1, max_length=120)

    @field_validator("label")
    @classmethod
    def nonblank_label(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("runner label is required")
        return stripped


class RunnerAuth(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    type: Literal["authenticate"]
    credential: str = Field(min_length=30, max_length=128)


class PairingStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=32, max_length=32)
    credential: str = Field(min_length=30, max_length=128)


class PairingConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge: str = Field(min_length=30, max_length=128)


class ModelObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=160)
    label: str = Field(min_length=1, max_length=160)


class ProviderObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["openai", "google", "anthropic"]
    installed: bool = False
    auth_state: Literal["unknown", "signed_out", "signed_in"]
    auth_mode: Literal["unknown", "subscription", "api_key"] = "unknown"
    cli_version: str | None = Field(default=None, max_length=80)
    capability_state: Literal["unverified", "ready", "blocked"] = "unverified"
    reason_code: str = Field(default="capability_unverified", max_length=80)
    models: list[ModelObservation] = Field(default_factory=list, max_length=100)


class Heartbeat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    type: Literal["heartbeat"]
    connect_version: str | None = Field(default=None, min_length=1, max_length=80)
    reported_providers: list[ProviderObservation] = Field(max_length=3)


class ResultFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    type: Literal["result"]
    request_id: str = Field(min_length=32, max_length=32)
    response: dict[str, Any]


class FailureFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1]
    type: Literal["failure"]
    request_id: str = Field(min_length=32, max_length=32)
    error_code: Literal[
        "authentication_required",
        "capability_blocked",
        "provider_failed",
        "outcome_unknown",
    ]


async def _receive_frame(
    socket: WebSocket, *, timeout: float, max_bytes: int
) -> tuple[dict[str, Any], int]:
    raw = await asyncio.wait_for(socket.receive_text(), timeout)
    byte_count = len(raw.encode("utf-8"))
    if byte_count > max_bytes:
        raise ValueError("oversized runner frame")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("runner frame must be an object")
    return data, byte_count


async def _acknowledge_frame(
    socket: WebSocket,
    runners: RunnerService,
    frame: dict[str, Any],
    owner_id: str,
    device_id: str,
    session_id: str,
) -> bool:
    """Validate one inbound observation or outcome against its live session."""
    if frame.get("type") == "heartbeat":
        heartbeat = Heartbeat.model_validate(frame)
        providers = [item.model_dump() for item in heartbeat.reported_providers]
        if not await runners.dispatch.touch_session(
            owner_id,
            device_id,
            session_id,
            providers,
            connect_version=heartbeat.connect_version,
        ):
            return False
        await socket.send_json({"version": 1, "type": "heartbeat_ack"})
        return True
    if frame.get("type") == "result":
        result = ResultFrame.model_validate(frame)
        request_id = result.request_id
        accepted, duplicate = await runners.dispatch.accept_result(
            owner_id,
            device_id,
            session_id,
            request_id,
            result.response,
        )
    elif frame.get("type") == "failure":
        failure = FailureFrame.model_validate(frame)
        request_id = failure.request_id
        accepted, duplicate = await runners.dispatch.accept_failure(
            owner_id,
            device_id,
            session_id,
            request_id,
            failure.error_code,
        )
    else:
        raise ValueError("unsupported runner frame")
    await socket.send_json(
        {
            "version": 1,
            "type": "result_ack",
            "request_id": request_id,
            "accepted": accepted,
            "duplicate": duplicate,
        }
    )
    return True


async def _serve_session(
    socket: WebSocket,
    runners: RunnerService,
    owner_id: str,
    device_id: str,
    session_id: str,
) -> None:
    """Deliver work and observe outcomes while checking revocation between frames."""
    policy = runners.policy
    while True:
        if not await runners.dispatch.session_active(owner_id, device_id, session_id):
            await socket.close(code=1008)
            return
        cancelled = await runners.dispatch.next_cancel(device_id, session_id)
        if cancelled is not None:
            await socket.send_json(
                {"version": 1, "type": "cancel", "request_id": cancelled}
            )
        delivery = await runners.dispatch.next_delivery(owner_id, device_id, session_id)
        if delivery is not None:
            await socket.send_json(delivery)
        try:
            frame, _ = await _receive_frame(
                socket,
                timeout=policy.revocation_check_seconds,
                max_bytes=policy.max_completion_frame_bytes,
            )
        except TimeoutError:
            continue
        if not await _acknowledge_frame(
            socket, runners, frame, owner_id, device_id, session_id
        ):
            await socket.close(code=1008)
            return


def create_runners_router(
    service_factory: Callable[[], Awaitable[RunnerService]],
) -> APIRouter:
    router = APIRouter(prefix="/api/runners", tags=["personal runners"])

    @router.post(
        "/pairings",
        status_code=201,
        response_model=RunnerPairing,
        response_model_exclude_unset=True,
    )
    async def create_pairing(
        user: dict[str, Any] = Depends(get_authorized_user),
        runners: RunnerService = Depends(service_factory),
    ) -> RunnerPairing:
        return RunnerPairing.model_validate(
            await runners.create_pairing(str(user["_id"]))
        )

    @router.post(
        "/pairings/exchange",
        status_code=201,
        response_model=RunnerCredential,
        response_model_exclude_unset=True,
    )
    async def exchange_pairing(
        body: ExchangeRequest,
        runners: RunnerService = Depends(service_factory),
    ) -> RunnerCredential:
        result = await runners.exchange(body.code, body.label)
        if result is None:
            raise HTTPException(400, "Pairing code invalid or expired")
        return RunnerCredential.model_validate(result)

    @router.post("/pairings/status", response_model=RunnerPairingStatus)
    async def pairing_status(
        body: PairingStatusRequest,
        runners: RunnerService = Depends(service_factory),
    ) -> RunnerPairingStatus:
        result = await runners.pairing_status(body.credential)
        if result is None or result["device_id"] != body.device_id:
            result = {"device_id": body.device_id, "status": "revoked"}
        return RunnerPairingStatus.model_validate(result)

    @router.post("/pairings/{device_id}/confirm", response_model=RunnerPairingStatus)
    async def confirm_pairing(
        device_id: str,
        body: PairingConfirmation,
        user: dict[str, Any] = Depends(get_authorized_user),
        runners: RunnerService = Depends(service_factory),
    ) -> RunnerPairingStatus:
        if not await runners.confirm(str(user["_id"]), device_id, body.challenge):
            raise invalid_request(
                InvalidRequest(
                    "Pairing confirmation invalid or expired",
                    code="runner.pairing.confirmation_invalid",
                )
            )
        return RunnerPairingStatus(device_id=device_id, status="active")

    @router.get("", response_model=RunnerPage, response_model_exclude_unset=True)
    async def list_runners(
        after: str | None = None,
        limit: int = Query(default=100, ge=1, le=100),
        user: dict[str, Any] = Depends(get_authorized_user),
        runners: RunnerService = Depends(service_factory),
    ) -> RunnerPage:
        items, next_cursor = await runners.list_page(
            str(user["_id"]), after=after, limit=limit
        )
        return RunnerPage.model_validate({"items": items, "next_cursor": next_cursor})

    @router.delete("/{device_id}", status_code=204)
    async def revoke_runner(
        device_id: str,
        user: dict[str, Any] = Depends(get_authorized_user),
        runners: RunnerService = Depends(service_factory),
    ) -> None:
        if not await runners.revoke(str(user["_id"]), device_id):
            raise HTTPException(404, "Runner not found")

    @router.websocket("/connect")
    async def connect(
        socket: WebSocket, runners: RunnerService = Depends(service_factory)
    ) -> None:
        await socket.accept()
        session_id = uuid4().hex
        owner_id: str | None = None
        device_id: str | None = None
        try:
            policy = runners.policy
            auth_data, _ = await _receive_frame(
                socket,
                timeout=policy.auth_timeout_seconds,
                max_bytes=policy.max_frame_chars,
            )
            auth = RunnerAuth.model_validate(auth_data)
            try:
                device = await runners.claim_session(auth.credential, session_id)
            except RunnerSessionBusy:
                await socket.close(code=1013)
                return
            if device is None:
                await socket.close(code=1008)
                return
            owner_id, device_id = device["owner_id"], device["_id"]
            await socket.send_json(
                {
                    "version": 1,
                    "type": "connected",
                    "device_id": device_id,
                    "heartbeat_interval_seconds": policy.heartbeat_interval_seconds,
                    "max_completion_frame_bytes": policy.max_completion_frame_bytes,
                }
            )
            await _serve_session(socket, runners, owner_id, device_id, session_id)
        except WebSocketDisconnect:
            return
        except (ValidationError, ValueError, json.JSONDecodeError, TimeoutError):
            await socket.close(code=1008)
        finally:
            if owner_id is not None and device_id is not None:
                await asyncio.shield(
                    runners.dispatch.release_session(
                        owner_id,
                        device_id,
                        session_id,
                    )
                )

    return router
