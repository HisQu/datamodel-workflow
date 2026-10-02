from __future__ import annotations

from typing import Any

import requests
from pydantic import ValidationError

from .http_transport.authentication import TokenResponse
from datamodel_workflow.runtime.settings.deployment import load_cli_password


class WorkflowHTTPError(RuntimeError):
    def __init__(self, status_code: int, body: Any) -> None:
        self.status_code = status_code
        self.body = body
        super().__init__(f"Workflow request failed ({status_code}): {body}")


class WorkflowHTTPClient:
    """Authenticated transport for the existing thread and batch HTTP contracts."""

    def __init__(
        self, *, base_url: str, login: str, password: str, timeout_seconds: float = 30.0
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.login = login
        self.password = password
        self.timeout_seconds = timeout_seconds
        self._token: str | None = None

    def _authenticate(self) -> str:
        response = requests.post(
            f"{self.base_url}/auth/login",
            json={"login": self.login, "password": self.password},
            timeout=self.timeout_seconds,
            allow_redirects=False,
        )
        body = self._body(response)
        if response.status_code != 200:
            raise WorkflowHTTPError(response.status_code, body)
        try:
            token = TokenResponse.model_validate(body)
        except ValidationError:
            raise WorkflowHTTPError(
                502, {"detail": "Authentication response lacks access_token"}
            ) from None
        self._token = token.access_token
        return self._token

    @staticmethod
    def _body(response: requests.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return {"detail": response.text}

    def request(
        self, method: str, path: str, *, body: dict[str, Any] | None = None
    ) -> Any:
        for attempt in range(2):
            token = self._token or self._authenticate()
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                json=body,
                headers={"Authorization": f"Bearer {token}"},
                timeout=self.timeout_seconds,
                allow_redirects=False,
            )
            if response.status_code == 401 and attempt == 0:
                self._token = None
                continue
            result = self._body(response)
            if not 200 <= response.status_code < 300:
                raise WorkflowHTTPError(response.status_code, result)
            return result
        raise AssertionError("unreachable authentication retry")


def workflow_client_from_cli(
    *, base_url: str, login: str, timeout_seconds: float
) -> WorkflowHTTPClient:
    """Use only the current process credential or an interactive prompt."""
    import getpass

    secret = load_cli_password()
    password = (
        secret.get_secret_value()
        if secret is not None
        else getpass.getpass("DMW password: ")
    )
    return WorkflowHTTPClient(
        base_url=base_url,
        login=login,
        password=password,
        timeout_seconds=timeout_seconds,
    )


def workflow_outcome(result: Any) -> str:
    """Interpret persisted thread/batch state without granting review authority."""
    if not isinstance(result, dict):
        return "unknown"
    if "items" in result:
        states = [workflow_outcome(item) for item in result["items"]]
        if not states:
            return "unknown"
        for priority in ("failed", "review_needed", "running"):
            if priority in states:
                return priority
        return states[0] if len(set(states)) == 1 else "mixed_terminal"
    if result.get("pending_stage_review") is not None:
        return "review_needed"
    status = result.get("status")
    if status in {"needs_review", "needs_input"}:
        return "review_needed"
    if status in {"queued", "running"}:
        return "running"
    if status in {"accepted", "discarded", "cancelled", "failed"}:
        return str(status)
    return "unknown"
