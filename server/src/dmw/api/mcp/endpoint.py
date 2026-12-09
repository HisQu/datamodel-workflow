"""The MCP endpoint: Streamable HTTP of MCP 2025-11-25, stateless (mcp-endpoint.md).

`POST <path>` takes one JSON-RPC message per request; requests are answered with
`application/json`, notifications and responses with 202. `GET` and `DELETE` are 405:
there is no server-initiated stream and no MCP session; every request carries its
Thread-scoped bearer token. Protocol problems are JSON-RPC errors; tool failures,
including arguments that do not match the tool's input schema, are results with
`isError` and the problem, so the agent can correct itself in the same turn.
Each tool call, a refused one too, is recorded in the Thread's log by module C.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from http import HTTPStatus
from importlib.metadata import version
from typing import TYPE_CHECKING, Final

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import JsonValue, ValidationError

from dmw.accounts import ProjectResource
from dmw.api.mcp.skill_folders import add_skill_folder_route
from dmw.api.mcp.tool_framework import ResultPart, ToolContext, ToolScope
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.api.mcp.tools.result_parts import READ_RESULT_PART, first_part, part_answer
from dmw.api.request_body import bounded_body
from dmw.api.resources import resources_of
from dmw.api.threads_ports import skills_are_files
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, RequestId, ThreadId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.problem_details import problem_details_for
from dmw.threads import ToolCallRecord

if TYPE_CHECKING:
    from dmw.accounts import ScopedTokenGrant
    from dmw.api.mcp.tool_framework import McpTool, McpToolSchema
    from dmw.api.resources import ApplicationResources
    from dmw.threads import ActiveTurn

SERVER_NAME: Final = "dmw"
JSON_RPC: Final = "2.0"
PARSE_ERROR: Final = -32700
INVALID_REQUEST: Final = -32600
METHOD_NOT_FOUND: Final = -32601
INVALID_PARAMS: Final = -32602
PROTOCOL_VERSION_HEADER: Final = "mcp-protocol-version"


def mcp_router(path: str) -> APIRouter:
    router = APIRouter(tags=["mcp"], include_in_schema=False)

    @router.post(path)
    async def mcp_post(request: Request) -> Response:
        return await _handle_post(request)

    @router.get(path)
    async def mcp_get() -> Response:
        return Response(status_code=HTTPStatus.METHOD_NOT_ALLOWED, headers={"Allow": "POST"})

    @router.delete(path)
    async def mcp_delete() -> Response:
        return Response(status_code=HTTPStatus.METHOD_NOT_ALLOWED, headers={"Allow": "POST"})

    add_skill_folder_route(router, path, _grant)
    return router


def _http_error(status: HTTPStatus, message: str, **headers: str) -> Response:
    return JSONResponse({"error": message}, status_code=status, headers=headers or None)


async def _handle_post(request: Request) -> Response:  # noqa: PLR0911 - one return per refusal
    resources = resources_of(request)
    settings = resources.threads.settings.mcp_endpoint
    origin = request.headers.get("origin")
    if origin is not None and origin not in settings.allowed_origins:
        return _http_error(HTTPStatus.FORBIDDEN, "Origin not allowed.")
    protocol = request.headers.get(PROTOCOL_VERSION_HEADER)
    if protocol is not None and protocol not in settings.supported_protocol_versions:
        return _http_error(HTTPStatus.BAD_REQUEST, "Unsupported MCP-Protocol-Version.")
    accept = request.headers.get("accept", "")
    if "application/json" not in accept and "*/*" not in accept:
        return _http_error(HTTPStatus.BAD_REQUEST, "Accept must include application/json.")
    # The token first, then a body read only up to the limit: an unauthenticated request
    # costs no memory (security review L-7).
    grant = await _grant(request, resources)
    if grant is None:
        return _http_error(
            HTTPStatus.UNAUTHORIZED,
            "Invalid token.",
            **{"WWW-Authenticate": 'Bearer error="invalid_token"'},
        )
    body = await bounded_body(request, settings.maximum_request_bytes)
    if body is None:
        return _http_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request too large.")
    try:
        message: object = json.loads(body)
    except json.JSONDecodeError:
        return _rpc_error(None, PARSE_ERROR, "Parse error.")
    if isinstance(message, list):
        return _http_error(HTTPStatus.BAD_REQUEST, "JSON-RPC batches are not supported.")
    if not isinstance(message, dict) or message.get("jsonrpc") != JSON_RPC:
        return _rpc_error(None, INVALID_REQUEST, "Invalid request.")
    request_id = message.get("id")
    method = message.get("method")
    if request_id is None or not isinstance(method, str):
        return Response(status_code=HTTPStatus.ACCEPTED)
    params = message.get("params")
    return await _dispatch(
        resources, grant, request_id, method, params if isinstance(params, dict) else {}
    )


async def _grant(request: Request, resources: ApplicationResources) -> ScopedTokenGrant | None:
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    try:
        await resources.accounts.ensure_storage_ready()
        grant = await resources.session_tokens.authenticate(token.strip())
    except DmwError:
        return None
    if grant.scope.kind != "thread_agent_session":
        return None
    return grant


async def _dispatch(
    resources: ApplicationResources,
    grant: ScopedTokenGrant,
    request_id: object,
    method: str,
    params: dict[str, object],
) -> Response:
    settings = resources.threads.settings.mcp_endpoint
    try:
        thread_id = ThreadId.parse(grant.scope.attributes["thread_id"])
        session_key = AgentSessionKey.parse(grant.scope.attributes["session_key"])
    except (KeyError, DmwError):
        return _rpc_error(request_id, INVALID_REQUEST, "The token names no agent session.")
    if method == "initialize":
        requested = params.get("protocolVersion")
        chosen = (
            requested
            if isinstance(requested, str) and requested in settings.supported_protocol_versions
            else settings.supported_protocol_versions[0]
        )
        return _rpc_result(
            request_id,
            {
                "protocolVersion": chosen,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": version("dmw")},
                "instructions": settings.server_instructions,
            },
        )
    if method == "ping":
        return _rpc_result(request_id, {})
    if method == "tools/list":
        await resources.threads.ensure_storage_ready()
        session = await resources.threads.tool_support.session_tools(
            thread_id, session_key, skills_as_files=skills_are_files(grant)
        )
        scope = ToolScope(
            item_kinds=session.item_kinds,
            maximum_input_type_bytes=settings.maximum_tool_input_type_bytes,
        )
        tools: list[JsonValue] = [
            MCP_TOOLS[name].descriptor(scope) for name in session.tools if name in MCP_TOOLS
        ]
        return _rpc_result(request_id, {"tools": tools})
    if method == "tools/call":
        return await _call_tool(
            resources,
            grant,
            request_id=request_id,
            thread_id=thread_id,
            session_key=session_key,
            params=params,
        )
    return _rpc_error(request_id, METHOD_NOT_FOUND, "Method not found.")


async def _call_tool(  # noqa: PLR0913 - the facts of one call
    resources: ApplicationResources,
    grant: ScopedTokenGrant,
    *,
    request_id: object,
    thread_id: ThreadId,
    session_key: AgentSessionKey,
    params: dict[str, object],
) -> Response:
    name = params.get("name")
    tool = MCP_TOOLS.get(name) if isinstance(name, str) else None
    if tool is None:
        return _rpc_error(request_id, INVALID_PARAMS, "Unknown tool.")
    arguments = params.get("arguments") or {}
    threads = resources.threads
    await threads.ensure_storage_ready()
    started_at = datetime.now(UTC)
    clock = time.perf_counter()
    try:
        active = await threads.tool_support.active_turn(thread_id, session_key)
    except DmwError as error:
        return _tool_error(request_id, error)
    output: McpToolSchema | None = None
    outcome = "ok"
    recorded: dict[str, JsonValue] = {}
    summary: dict[str, JsonValue] = {}
    references: tuple[str, ...] = ()
    failure: DmwError | None = None
    try:
        await _admit(resources, grant, tool, active)
        _validate(tool, arguments)
        context = ToolContext(
            content=resources.content,
            threads=threads,
            loaded=await threads.runner.load(thread_id),
            active=active,
            principal=grant.principal,
            pins=resources.accounts.project_settings,
            merge_rules=resources.accounts.project_settings,
            settings=resources.threads.settings.mcp_endpoint,
        )
        result = await tool.call(context, arguments)
        output, recorded = result.output, result.recorded_arguments
        summary, references = result.result_summary, result.references_read
    except DmwError as error:
        failure, outcome = error, error.code.identifier
    except Exception as error:  # noqa: BLE001 - recorded as internal_error, then answered
        failure = DmwError(ErrorCode.INTERNAL_ERROR, "The tool failed unexpectedly.", cause=error)
        outcome = failure.code.identifier
    line = None if failure is not None else tool.summarize(recorded, summary)
    await threads.tool_support.record_tool_call(
        active,
        ToolCallRecord(
            tool=tool.name,
            arguments=recorded,
            outcome=outcome,
            result_summary=summary,
            references_read=references,
            started_at=started_at.isoformat(timespec="milliseconds"),
            duration_milliseconds=round((time.perf_counter() - clock) * 1000),
            problem=failure,
            summary=line,
        ),
    )
    if failure is not None or output is None:
        return _tool_error(request_id, failure or DmwError(ErrorCode.INTERNAL_ERROR, "No result."))
    return _answer(request_id, resources, active, tool.name, output)


def _answer(
    request_id: object,
    resources: ApplicationResources,
    active: ActiveTurn,
    tool: str,
    output: McpToolSchema,
) -> Response:
    """The result in one answer; over `maximum_inline_result_characters` its first part, the
    rest for `read_result_part` (mcp-endpoint.md, Results in parts); over
    `maximum_tool_result_characters` a tool error."""
    if isinstance(output, ResultPart):
        return _rpc_result(request_id, part_answer(output))
    structured = output.model_dump(mode="json")
    text = compact_json_text(structured)
    limits = resources.threads.settings.mcp_endpoint
    if len(text) > limits.maximum_tool_result_characters:
        return _tool_error(
            request_id,
            DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The result is too large; ask for less (a smaller page or slice).",
                details={"setting": "threads.mcp_endpoint.maximum_tool_result_characters"},
            ),
        )
    if (
        len(text) > limits.maximum_inline_result_characters
        and READ_RESULT_PART in active.request.tools.dmw
    ):
        part = first_part(
            resources.threads.tool_support.result_parts,
            active.turn.turn_id,
            tool,
            text,
            limit=limits.maximum_inline_result_characters,
        )
        return _rpc_result(request_id, part_answer(part))
    return _rpc_result(
        request_id,
        {
            "content": [{"type": "text", "text": text}],
            "structuredContent": structured,
            "isError": False,
        },
    )


def _validate(tool: McpTool, arguments: object) -> None:
    """Arguments that fail the tool's input schema are a tool error, not a protocol error:
    the agent reads each wrong field's path and corrects the call (MCP 2025-11-25, tools:
    input validation errors). The Thread records the code and the paths (NFR-5)."""
    try:
        tool.validate(arguments)
    except ValidationError as error:
        found = [
            (".".join(str(part) for part in item["loc"]) or "arguments", item["msg"])
            for item in error.errors(include_input=False, include_url=False, include_context=False)
        ]
        problems: list[JsonValue] = [
            {"location": location, "problem": problem} for location, problem in found
        ]
        readable = "; ".join(f"{location}: {problem}" for location, problem in found)
        raise DmwError(
            ErrorCode.REQUEST_VALIDATION_FAILED,
            f"The arguments do not match the input schema of {tool.name} ({readable}). "
            "Correct them and call the tool again.",
            details={"problems": problems},
            cause=error,
        ) from error


async def _admit(
    resources: ApplicationResources, grant: ScopedTokenGrant, tool: McpTool, active: ActiveTurn
) -> None:
    """The turn may call the tool, within its limits, with the host's rights."""
    await resources.threads.tool_support.check_tool(
        active, tool.name, str(grant.token_id), skills_as_files=skills_are_files(grant)
    )
    if tool.action is not None:
        await resources.accounts.access.require(
            grant.principal, tool.action, ProjectResource(grant.project_id)
        )


def _tool_error(request_id: object, error: DmwError) -> Response:
    problem = problem_details_for(
        error, request_id=RequestId.generate(), instance="urn:dmw:mcp:tools/call"
    ).model_dump(mode="json", by_alias=True)
    return _rpc_result(
        request_id,
        {
            "content": [{"type": "text", "text": compact_json_text({"problem": problem})}],
            "structuredContent": {"problem": problem},
            "isError": True,
        },
    )


def _rpc_result(request_id: object, result: dict[str, JsonValue]) -> Response:
    return JSONResponse({"jsonrpc": JSON_RPC, "id": request_id, "result": result})


def _rpc_error(
    request_id: object, code: int, message: str, data: JsonValue | None = None
) -> Response:
    error: dict[str, JsonValue] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return JSONResponse({"jsonrpc": JSON_RPC, "id": request_id, "error": error})
