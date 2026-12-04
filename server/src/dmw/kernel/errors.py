"""The one error model of DMW (NFR-5, architecture §7).

Every failure is a `DmwError` with a stable code from `ErrorCode`, a human message,
structured details and an optional cause. Every surface (HTTP now; WebSocket and MCP
later) returns it in the same shape: RFC 9457 problem details (`ProblemDetails`).

Rules:
- Raise `DmwError`, never a bare `ValueError` or `Exception`, for failures DMW knows about.
- The message and details are shown to API clients. Never put secrets, prompt bodies or
  personal data in them. Internal facts belong in the cause, which is only logged.
- An exception DMW does not know about becomes `ErrorCode.INTERNAL_ERROR` through
  `to_dmw_error`. It keeps the original as its cause, so the traceback is logged.
"""

from __future__ import annotations

from enum import Enum, unique
from http import HTTPStatus
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, override

from dmw.kernel import problem_causes
from dmw.kernel.problem_causes import AgentFailedCause, ErrorCodeSpecification, retryable

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue


PROBLEM_TYPE_URI_PREFIX: Final = "urn:dmw:error:"
"""Problem `type` URIs are `urn:dmw:error:<code>`. A URN, because DMW has no fixed public
host to serve problem documentation from yet."""

INTERNAL_ERROR_MESSAGE: Final = (
    "An unexpected error occurred. Quote the request ID when reporting it."
)


@unique
class ErrorCode(Enum):
    """The central registry of error codes. Identifiers are stable: clients may key on them.

    Add a member here before raising a new kind of error. Never rename an identifier.
    """

    _value_: ErrorCodeSpecification

    INTERNAL_ERROR = retryable("internal_error", HTTPStatus.INTERNAL_SERVER_ERROR, "Internal error")
    CONFIGURATION_INVALID = ErrorCodeSpecification(
        "configuration_invalid", HTTPStatus.INTERNAL_SERVER_ERROR, "Invalid configuration"
    )
    DEPENDENCY_UNAVAILABLE = retryable(
        "dependency_unavailable", HTTPStatus.SERVICE_UNAVAILABLE, "Dependency unavailable"
    )
    INVALID_IDENTIFIER = ErrorCodeSpecification(
        "invalid_identifier", HTTPStatus.BAD_REQUEST, "Invalid identifier"
    )
    INVALID_VERSION_REFERENCE = ErrorCodeSpecification(
        "invalid_version_reference", HTTPStatus.BAD_REQUEST, "Invalid version reference"
    )
    ILLEGAL_STATE_TRANSITION = ErrorCodeSpecification(
        "illegal_state_transition", HTTPStatus.CONFLICT, "Illegal state transition"
    )
    STATE_MACHINE_DEFINITION_INVALID = ErrorCodeSpecification(
        "state_machine_definition_invalid",
        HTTPStatus.INTERNAL_SERVER_ERROR,
        "Invalid state machine definition",
    )
    REQUEST_VALIDATION_FAILED = ErrorCodeSpecification(
        "request_validation_failed", HTTPStatus.UNPROCESSABLE_CONTENT, "Request validation failed"
    )
    MALFORMED_REQUEST = ErrorCodeSpecification(
        "malformed_request", HTTPStatus.BAD_REQUEST, "Malformed request"
    )
    ROUTE_NOT_FOUND = ErrorCodeSpecification(
        "route_not_found", HTTPStatus.NOT_FOUND, "Route not found"
    )
    METHOD_NOT_ALLOWED = ErrorCodeSpecification(
        "method_not_allowed", HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed"
    )
    # Records in general. `details.resource_kind` names the kind of record.
    RESOURCE_NOT_FOUND = ErrorCodeSpecification(
        "resource_not_found", HTTPStatus.NOT_FOUND, "Resource not found"
    )
    RESOURCE_ALREADY_EXISTS = ErrorCodeSpecification(
        "resource_already_exists", HTTPStatus.CONFLICT, "Resource already exists"
    )
    INVALID_VALUE = ErrorCodeSpecification(
        "invalid_value", HTTPStatus.UNPROCESSABLE_CONTENT, "Invalid value"
    )
    CAPTURE_CONFLICT = ErrorCodeSpecification(
        "capture_conflict", HTTPStatus.CONFLICT, "Capture conflict"
    )
    COMPANION_EDIT_UNSUPPORTED = ErrorCodeSpecification(
        "companion_edit_unsupported", HTTPStatus.UNPROCESSABLE_CONTENT, "Companion edit unsupported"
    )
    COMPANION_PUBLICATION_UNKNOWN = ErrorCodeSpecification(
        "companion_publication_unknown",
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "Companion publication unknown",
    )
    # Accounts and projects (module A).
    AUTHENTICATION_REQUIRED = ErrorCodeSpecification(
        "authentication_required", HTTPStatus.UNAUTHORIZED, "Authentication required"
    )
    INVALID_CREDENTIALS = ErrorCodeSpecification(
        "invalid_credentials", HTTPStatus.UNAUTHORIZED, "Invalid credentials"
    )
    ACCOUNT_DISABLED = ErrorCodeSpecification(
        "account_disabled", HTTPStatus.FORBIDDEN, "Account disabled"
    )
    PERMISSION_DENIED = ErrorCodeSpecification(
        "permission_denied", HTTPStatus.FORBIDDEN, "Permission denied"
    )
    CSRF_TOKEN_INVALID = ErrorCodeSpecification(
        "csrf_token_invalid", HTTPStatus.FORBIDDEN, "CSRF token missing or invalid"
    )
    LAST_PROJECT_ADMINISTRATOR = ErrorCodeSpecification(
        "last_project_administrator", HTTPStatus.CONFLICT, "Last project administrator"
    )
    LAST_ADMINISTRATOR = ErrorCodeSpecification(
        "last_administrator", HTTPStatus.CONFLICT, "Last active administrator"
    )
    GROUP_ORDER_CONFLICT = ErrorCodeSpecification(
        "group_order_conflict", HTTPStatus.CONFLICT, "Group order changed meanwhile"
    )
    FIRST_ADMINISTRATOR_SETUP_CLOSED = ErrorCodeSpecification(
        "first_administrator_setup_closed",
        HTTPStatus.CONFLICT,
        "First-administrator setup closed",
    )
    ACCOUNT_PENDING = ErrorCodeSpecification(
        "account_pending", HTTPStatus.FORBIDDEN, "Account not active yet"
    )
    SELF_REGISTRATION_CLOSED = ErrorCodeSpecification(
        "self_registration_closed", HTTPStatus.FORBIDDEN, "Self-registration closed"
    )
    EMAIL_LINK_INVALID = ErrorCodeSpecification(
        "email_link_invalid", HTTPStatus.BAD_REQUEST, "Email link invalid"
    )
    EMAIL_LINK_CONFLICT = ErrorCodeSpecification(
        "email_link_conflict", HTTPStatus.CONFLICT, "Email link conflict"
    )
    PROJECT_CREATION_NOT_ALLOWED = ErrorCodeSpecification(
        "project_creation_not_allowed", HTTPStatus.FORBIDDEN, "Project creation not allowed"
    )
    PROJECT_LIMIT_REACHED = ErrorCodeSpecification(
        "project_limit_reached", HTTPStatus.CONFLICT, "Project limit reached"
    )
    PROJECT_RESTORE_PERIOD_RUNNING = ErrorCodeSpecification(
        "project_restore_period_running", HTTPStatus.CONFLICT, "Restore period still running"
    )
    PROJECT_PURGE_UNAVAILABLE = ErrorCodeSpecification(
        "project_purge_unavailable", HTTPStatus.CONFLICT, "Purge not available yet"
    )
    # Project content (module B).
    CONTENT_VERSION_CONFLICT = ErrorCodeSpecification(
        "content_version_conflict", HTTPStatus.CONFLICT, "Content version conflict"
    )
    CHANGE_SET_MERGE_CONFLICT = ErrorCodeSpecification(
        "change_set_merge_conflict", HTTPStatus.CONFLICT, "Change set merge conflict"
    )
    CORPUS_IMPORT_INVALID = ErrorCodeSpecification(
        "corpus_import_invalid", HTTPStatus.UNPROCESSABLE_CONTENT, "Invalid corpus import"
    )
    SEGMENTATION_CONFIGURATION_INVALID = ErrorCodeSpecification(
        "segmentation_configuration_invalid",
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "Invalid segmentation configuration",
    )
    REPOSITORY_REFERENCE_UNREADABLE = ErrorCodeSpecification(
        "repository_reference_unreadable",
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "Repository link unreadable",
        cause=problem_causes.RepositoryReferenceUnreadableCause,
    )
    RDF_SYNTAX_INVALID = ErrorCodeSpecification(
        "rdf_syntax_invalid", HTTPStatus.UNPROCESSABLE_CONTENT, "Invalid RDF"
    )
    CONTENT_LIMIT_EXCEEDED = ErrorCodeSpecification(
        "content_limit_exceeded", HTTPStatus.CONTENT_TOO_LARGE, "Content limit exceeded"
    )
    STORED_CONTENT_INVALID = ErrorCodeSpecification(
        "stored_content_invalid", HTTPStatus.INTERNAL_SERVER_ERROR, "Stored content invalid"
    )
    CONTENT_STORE_FAILED = retryable(
        "content_store_failed", HTTPStatus.INTERNAL_SERVER_ERROR, "Content store failed"
    )
    # Reviews (module B, docs/components/reviews.md R-1 to R-3).
    REVIEW_DECISION_STALE = ErrorCodeSpecification(
        "review_decision_stale", HTTPStatus.CONFLICT, "Review decision stale"
    )
    REVIEW_APPROVALS_MISSING = ErrorCodeSpecification(
        "review_approvals_missing", HTTPStatus.CONFLICT, "Review approvals missing"
    )
    REVIEW_ACKNOWLEDGEMENT_REQUIRED = ErrorCodeSpecification(
        "review_acknowledgement_required", HTTPStatus.CONFLICT, "Review acknowledgement required"
    )
    MERGE_BLOCKED_BY_INCONSISTENCY = ErrorCodeSpecification(
        "merge_blocked_by_inconsistency", HTTPStatus.CONFLICT, "Merge blocked by inconsistency"
    )
    MERGE_BLOCKED_BY_SHAPE_VIOLATIONS = ErrorCodeSpecification(
        "merge_blocked_by_shape_violations",
        HTTPStatus.CONFLICT,
        "Merge blocked by shape violations",
    )
    MERGE_BLOCKED_BY_MAINTAINED_ITEMS = ErrorCodeSpecification(
        "merge_blocked_by_maintained_items",
        HTTPStatus.CONFLICT,
        "Merge blocked by maintained items",
    )
    MAINTAINED_ITEM_EDITED = ErrorCodeSpecification(
        "maintained_item_edited", HTTPStatus.CONFLICT, "Maintained item edited"
    )
    # Steps and Workflows (module B, docs/components/workflows.md W-12).
    DEFINITION_INVALID = ErrorCodeSpecification(
        "definition_invalid", HTTPStatus.UNPROCESSABLE_CONTENT, "Invalid definition"
    )
    # Connectors and scoped tokens (module A, ADR-0009).
    CONNECTOR_LIMIT_REACHED = ErrorCodeSpecification(
        "connector_limit_reached", HTTPStatus.CONFLICT, "Connector limit reached"
    )
    # Threads (module C, docs/components/threads.md).
    THREAD_LOG_CONFLICT = retryable(
        "thread_log_conflict", HTTPStatus.CONFLICT, "Thread log conflict"
    )
    IDEMPOTENCY_KEY_CONFLICT = ErrorCodeSpecification(
        "idempotency_key_conflict", HTTPStatus.CONFLICT, "Idempotency key conflict"
    )
    THREAD_NOT_LIVE = ErrorCodeSpecification(
        "thread_not_live", HTTPStatus.CONFLICT, "Thread not live"
    )
    THREAD_BUSY = ErrorCodeSpecification("thread_busy", HTTPStatus.CONFLICT, "Thread busy")
    INVALID_FORK_POINT = ErrorCodeSpecification(
        "invalid_fork_point", HTTPStatus.CONFLICT, "Invalid fork point"
    )
    CAPABILITY_MISMATCH = ErrorCodeSpecification(
        "capability_mismatch", HTTPStatus.UNPROCESSABLE_CONTENT, "Capability mismatch"
    )
    CONTEXT_LIMIT_EXCEEDED = ErrorCodeSpecification(
        "context_limit_exceeded", HTTPStatus.UNPROCESSABLE_CONTENT, "Context limit exceeded"
    )
    SECRET_DETECTED = ErrorCodeSpecification(
        "secret_detected", HTTPStatus.UNPROCESSABLE_CONTENT, "Secret detected"
    )
    OUTPUT_INVALID = ErrorCodeSpecification(
        "output_invalid", HTTPStatus.UNPROCESSABLE_CONTENT, "Invalid output"
    )
    OUTPUT_MISSING = ErrorCodeSpecification(
        "output_missing", HTTPStatus.UNPROCESSABLE_CONTENT, "Output missing"
    )
    PREDECESSOR_FAILED = ErrorCodeSpecification(
        "predecessor_failed", HTTPStatus.FAILED_DEPENDENCY, "Predecessor failed"
    )
    # A failure stored under a code DMW no longer has; `details.former_code` keeps that code.
    FAILURE_UNCLASSIFIED = ErrorCodeSpecification(
        "failure_unclassified", HTTPStatus.INTERNAL_SERVER_ERROR, "Earlier failure"
    )
    THREAD_LOG_INVALID = ErrorCodeSpecification(
        "thread_log_invalid", HTTPStatus.INTERNAL_SERVER_ERROR, "Invalid Thread log"
    )
    # Connector protocol (docs/components/connector-protocol.md, Errors).
    PROTOCOL_MESSAGE_INVALID = ErrorCodeSpecification(
        "protocol_message_invalid", HTTPStatus.BAD_REQUEST, "Invalid protocol message"
    )
    MESSAGE_TYPE_UNSUPPORTED = ErrorCodeSpecification(
        "message_type_unsupported", HTTPStatus.BAD_REQUEST, "Message type unsupported"
    )
    PROTOCOL_VERSION_UNSUPPORTED = ErrorCodeSpecification(
        "protocol_version_unsupported", HTTPStatus.UPGRADE_REQUIRED, "Protocol version unsupported"
    )
    CONNECTOR_REVOKED = ErrorCodeSpecification(
        "connector_revoked", HTTPStatus.FORBIDDEN, "Connector revoked"
    )
    CONNECTOR_OFFLINE = ErrorCodeSpecification(
        "connector_offline", HTTPStatus.CONFLICT, "Connector offline"
    )
    CONNECTOR_LOST = ErrorCodeSpecification(
        "connector_lost", HTTPStatus.SERVICE_UNAVAILABLE, "Connector lost"
    )
    CONNECTOR_BUSY = retryable("connector_busy", HTTPStatus.SERVICE_UNAVAILABLE, "Connector busy")
    AGENT_UNAVAILABLE = ErrorCodeSpecification(
        "agent_unavailable", HTTPStatus.SERVICE_UNAVAILABLE, "Agent unavailable"
    )
    MODEL_UNAVAILABLE = ErrorCodeSpecification(
        "model_unavailable", HTTPStatus.UNPROCESSABLE_CONTENT, "LLM unavailable"
    )
    PERMISSION_PROFILE_UNKNOWN = ErrorCodeSpecification(
        "permission_profile_unknown", HTTPStatus.UNPROCESSABLE_CONTENT, "Unknown permission profile"
    )
    SKILL_SERVER_UNAVAILABLE = retryable(
        "skill_server_unavailable", HTTPStatus.SERVICE_UNAVAILABLE, "Skill server unavailable"
    )
    AGENT_SESSION_UNAVAILABLE = ErrorCodeSpecification(
        "agent_session_unavailable", HTTPStatus.CONFLICT, "Agent session unavailable"
    )
    TURN_INPUT_DIGEST_MISMATCH = ErrorCodeSpecification(
        "turn_input_digest_mismatch", HTTPStatus.BAD_REQUEST, "Turn input digest mismatch"
    )
    AGENT_FAILED = ErrorCodeSpecification(
        "agent_failed", HTTPStatus.BAD_GATEWAY, "Agent failed", cause=AgentFailedCause
    )
    TURN_INTERRUPTED = ErrorCodeSpecification(
        "turn_interrupted", HTTPStatus.SERVICE_UNAVAILABLE, "Turn interrupted"
    )
    TURN_TIMED_OUT = ErrorCodeSpecification(
        "turn_timed_out", HTTPStatus.GATEWAY_TIMEOUT, "Turn timed out"
    )
    PERMISSION_ANSWER_IMPOSSIBLE = ErrorCodeSpecification(
        "permission_answer_impossible", HTTPStatus.BAD_GATEWAY, "Permission answer impossible"
    )
    PROVIDER_AUTHENTICATION_FAILED = ErrorCodeSpecification(
        "provider_authentication_failed",
        HTTPStatus.BAD_GATEWAY,
        "Provider authentication failed",
    )
    PROVIDER_RATE_LIMITED = retryable(
        "provider_rate_limited", HTTPStatus.TOO_MANY_REQUESTS, "Provider rate limited"
    )
    PROVIDER_INSUFFICIENT_CREDITS = ErrorCodeSpecification(
        "provider_insufficient_credits", HTTPStatus.PAYMENT_REQUIRED, "Provider credit exhausted"
    )
    PROVIDER_REQUEST_FAILED = ErrorCodeSpecification(
        "provider_request_failed", HTTPStatus.BAD_GATEWAY, "Provider request failed"
    )
    # The lifecycle of process items (docs/components/process-governance.md PG-6).
    ITEM_RETIRED = ErrorCodeSpecification(
        "item_retired", HTTPStatus.UNPROCESSABLE_CONTENT, "Item retired"
    )
    ITEM_WITHDRAWN = ErrorCodeSpecification(
        "item_withdrawn", HTTPStatus.UNPROCESSABLE_CONTENT, "Item withdrawn"
    )
    # Tool runs (docs/components/processes.md P-5, P-6).
    TOOL_NOT_REVIEWED = ErrorCodeSpecification(
        "tool_not_reviewed", HTTPStatus.UNPROCESSABLE_CONTENT, "Tool not reviewed"
    )
    TOOL_RUNTIME_UNAVAILABLE = ErrorCodeSpecification(
        "tool_runtime_unavailable", HTTPStatus.UNPROCESSABLE_CONTENT, "Tool runtime unavailable"
    )
    TOOL_TIMED_OUT = ErrorCodeSpecification(
        "tool_timed_out", HTTPStatus.GATEWAY_TIMEOUT, "Tool timed out"
    )
    TOOL_FAILED = ErrorCodeSpecification("tool_failed", HTTPStatus.BAD_GATEWAY, "Tool failed")
    TOOL_OUTPUT_TOO_LARGE = ErrorCodeSpecification(
        "tool_output_too_large", HTTPStatus.UNPROCESSABLE_CONTENT, "Tool output too large"
    )
    ITEM_TOOLS_DENIED = ErrorCodeSpecification(
        "item_tools_denied", HTTPStatus.FORBIDDEN, "Item tools denied"
    )
    TOOL_CONSENT_REQUIRED = ErrorCodeSpecification(
        "tool_consent_required", HTTPStatus.FORBIDDEN, "Approve this tool on the host's PC"
    )
    WORKSPACE_ACCESS_DENIED = ErrorCodeSpecification(
        "workspace_access_denied", HTTPStatus.FORBIDDEN, "Workspace access denied"
    )
    TOOL_INPUT_UNAVAILABLE = ErrorCodeSpecification(
        "tool_input_unavailable", HTTPStatus.UNPROCESSABLE_CONTENT, "Tool input unavailable"
    )
    TOOL_ENVIRONMENT_FAILED = ErrorCodeSpecification(
        "tool_environment_failed", HTTPStatus.BAD_GATEWAY, "Tool environment failed"
    )
    TOOL_MODEL_UNAVAILABLE = ErrorCodeSpecification(
        "tool_model_unavailable", HTTPStatus.BAD_GATEWAY, "Embedding model not on the PC yet"
    )
    TOOL_OUTPUT_UPLOAD_FAILED = retryable(
        "tool_output_upload_failed", HTTPStatus.BAD_GATEWAY, "Tool output upload failed"
    )
    # MCP endpoint (docs/components/mcp-endpoint.md, Errors).
    NO_ACTIVE_TURN = ErrorCodeSpecification("no_active_turn", HTTPStatus.CONFLICT, "No active turn")
    TOOL_NOT_ALLOWED = ErrorCodeSpecification(
        "tool_not_allowed", HTTPStatus.FORBIDDEN, "Tool not allowed"
    )
    TOOL_CALL_LIMIT_EXCEEDED = ErrorCodeSpecification(
        "tool_call_limit_exceeded", HTTPStatus.TOO_MANY_REQUESTS, "Tool call limit exceeded"
    )
    RATE_LIMITED = ErrorCodeSpecification(
        "rate_limited", HTTPStatus.TOO_MANY_REQUESTS, "Rate limited"
    )
    # Knowledge data (module D, docs/components/knowledge-data.md).
    ACCEPTANCE_BLOCKED_BY_CHECKS = ErrorCodeSpecification(
        "acceptance_blocked_by_checks", HTTPStatus.CONFLICT, "Acceptance blocked by checks"
    )
    DATASET_VERSION_CONFLICT = ErrorCodeSpecification(
        "dataset_version_conflict", HTTPStatus.CONFLICT, "Dataset version conflict"
    )
    DATASET_MEMBER_INVALID = ErrorCodeSpecification(
        "dataset_member_invalid", HTTPStatus.UNPROCESSABLE_CONTENT, "Invalid dataset member"
    )
    DATASET_CHECKS_FAILED = ErrorCodeSpecification(
        "dataset_checks_failed", HTTPStatus.UNPROCESSABLE_CONTENT, "Dataset checks failed"
    )
    ONTOLOGY_RELEASE_CHECKS_FAILED = ErrorCodeSpecification(
        "ontology_release_checks_failed",
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "Ontology release checks failed",
    )
    DATASET_VERSION_UNCHECKED = ErrorCodeSpecification(
        "dataset_version_unchecked", HTTPStatus.CONFLICT, "Dataset version unchecked"
    )
    EXPORT_TARGET_FAILED = ErrorCodeSpecification(
        "export_target_failed", HTTPStatus.BAD_GATEWAY, "Export target failed"
    )
    CORRECTION_BASE_STALE = ErrorCodeSpecification(
        "correction_base_stale", HTTPStatus.CONFLICT, "Correction base stale"
    )
    EXPORT_TARGET_CHANGED = ErrorCodeSpecification(
        "export_target_changed", HTTPStatus.CONFLICT, "Export target changed"
    )
    EXPORT_INTERRUPTED = ErrorCodeSpecification(
        "export_interrupted", HTTPStatus.INTERNAL_SERVER_ERROR, "Export interrupted"
    )
    STORED_DATA_INVALID = ErrorCodeSpecification(
        "stored_data_invalid", HTTPStatus.INTERNAL_SERVER_ERROR, "Stored data invalid"
    )
    RESEARCHSPACE_NOT_CONFIGURED = ErrorCodeSpecification(
        "researchspace_not_configured", HTTPStatus.CONFLICT, "No ResearchSpace configured"
    )
    RESEARCHSPACE_NOT_ENABLED = ErrorCodeSpecification(
        "researchspace_not_enabled",
        HTTPStatus.CONFLICT,
        "Project does not publish to ResearchSpace",
    )
    RESEARCHSPACE_PROJECTS_CONFLICT = ErrorCodeSpecification(
        "researchspace_projects_conflict", HTTPStatus.CONFLICT, "ResearchSpace pages conflict"
    )
    RESEARCHSPACE_CONFIGURATION_FAILED = ErrorCodeSpecification(
        "researchspace_configuration_failed",
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "ResearchSpace configuration failed",
    )
    RESEARCHSPACE_UNAVAILABLE = ErrorCodeSpecification(
        "researchspace_unavailable", HTTPStatus.BAD_GATEWAY, "ResearchSpace unavailable"
    )
    RESEARCHSPACE_INTERRUPTED = ErrorCodeSpecification(
        "researchspace_interrupted",
        HTTPStatus.INTERNAL_SERVER_ERROR,
        "ResearchSpace publication interrupted",
    )

    @property
    def identifier(self) -> str:
        return self.value.identifier

    @property
    def http_status(self) -> HTTPStatus:
        return self.value.http_status

    @property
    def title(self) -> str:
        return self.value.title

    @property
    def problem_type_uri(self) -> str:
        return f"{PROBLEM_TYPE_URI_PREFIX}{self.identifier}"

    @classmethod
    def of_identifier(cls, identifier: str) -> ErrorCode | None:
        """The code with this stable identifier, as a recorded or reported problem names
        it; `None` for an identifier this server does not know."""
        return _CODES_BY_IDENTIFIER.get(identifier)


_CODES_BY_IDENTIFIER: Final[Mapping[str, ErrorCode]] = MappingProxyType(
    {code.identifier: code for code in ErrorCode}
)


class DmwError(Exception):
    """The one DMW error type. Subclasses may add typed attributes but keep this shape."""

    code: Final[ErrorCode]
    message: Final[str]
    details: Final[Mapping[str, JsonValue]]

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        details: Mapping[str, JsonValue] | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = MappingProxyType(dict(details) if details is not None else {})
        if cause is not None:
            self.__cause__ = cause

    @property
    def cause(self) -> BaseException | None:
        return self.__cause__

    @override
    def __str__(self) -> str:
        return f"[{self.code.identifier}] {self.message}"


def to_dmw_error(error: BaseException) -> DmwError:
    """Return `error` itself if it is a `DmwError`; otherwise an internal error caused by it.

    The original exception is kept as the cause, never discarded.
    """
    if isinstance(error, DmwError):
        return error
    return DmwError(ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE, cause=error)
