"""Self-registration, email verification and password reset (Q-36, as in v1).

The request routes answer 202 whether or not the email has an account, so they reveal
nothing; they are throttled per email and client address (`rate_limited`). The links in
the mails carry one-time tokens that the confirmation routes take.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Final, Literal

from fastapi import APIRouter, Request
from pydantic import Field, SecretStr

from dmw.accounts import (
    AccountState,
    EmailAddress,
    MessageLocale,
    Registration,
    RegistrationClosure,
)
from dmw.api.problem_responses import problem_response_documentation, storage_low_documentation
from dmw.api.routes.accounts.dependencies import Accounts, client_address
from dmw.api.routes.accounts.requests import RequestBody, display_name_of, password_of, token_of
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.config import SelfRegistration

registration_router = APIRouter(prefix="/accounts", tags=["accounts"])

_REQUEST_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    422: problem_response_documentation("`request_validation_failed` or `invalid_value`."),
    429: problem_response_documentation("`rate_limited`: wait and try again."),
}
_CONFIRMATION_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    400: problem_response_documentation(
        "`email_link_invalid`: unknown, used, replaced by a newer link, expired, or "
        "issued before the account's credential changed."
    ),
    409: problem_response_documentation(
        "`email_link_conflict`: the account changed while the link was used; the link is "
        "unused, so try it again. `account_limit_reached`: the proven account would pass "
        "the installation's limit; the link is unused."
    ),
    422: problem_response_documentation("`request_validation_failed` or `invalid_value`."),
}


class RegistrationStatusBody(ResponseBody):
    self_registration: SelfRegistration
    email_delivery: bool = Field(
        description=(
            "False when the server sends no mail: an administrator then approves accounts "
            "whose email is not verified, and a forgotten password needs an administrator."
        )
    )
    closed_because: RegistrationClosure | None = Field(
        description=(
            "Set while a mode other than `off` takes no one: `account_limit` (the "
            "installation holds as many accounts as it allows) or `storage_low` (its disk "
            "is below the floor it keeps free)."
        )
    )


class RequestAcceptedBody(ResponseBody):
    status: Literal["accepted"]


class EmailVerifiedBody(ResponseBody):
    account_state: AccountState
    """`pending_approval` (an administrator decides next) or `active`."""


class RegistrationBody(RequestBody):
    email: str
    password: SecretStr
    display_name: str
    locale: MessageLocale
    """The language of the mails the account gets."""


class EmailRequestBody(RequestBody):
    email: str


class EmailLinkConfirmationBody(RequestBody):
    token: SecretStr


class PasswordResetConfirmationBody(RequestBody):
    token: SecretStr
    new_password: SecretStr


_ACCEPTED: Final = RequestAcceptedBody(status="accepted")


@registration_router.get("/registration", summary="Whether people may create their own account")
async def report_registration(accounts: Accounts) -> RegistrationStatusBody:
    status = await accounts.registration.status()
    return RegistrationStatusBody(
        self_registration=status.self_registration,
        email_delivery=status.email_delivery,
        closed_because=status.closed_because,
    )


@registration_router.post(
    "/registrations",
    summary="Create an account that waits for email verification (and approval)",
    status_code=HTTPStatus.ACCEPTED,
    responses={
        **_REQUEST_RESPONSES,
        403: problem_response_documentation("`self_registration_closed`."),
        409: problem_response_documentation(
            "`account_limit_reached`: the installation holds as many accounts as it allows."
        ),
        507: storage_low_documentation(),
    },
)
async def register(
    body: RegistrationBody, request: Request, accounts: Accounts
) -> RequestAcceptedBody:
    await accounts.registration.register(
        Registration(
            email=EmailAddress.parse(body.email),
            password=password_of(body.password),
            display_name=display_name_of(body.display_name),
            locale=body.locale,
        ),
        client_address(request),
    )
    return _ACCEPTED


@registration_router.post(
    "/email-verifications",
    summary="Send a new verification link, if the email has an unverified account",
    status_code=HTTPStatus.ACCEPTED,
    responses=_REQUEST_RESPONSES,
)
async def request_email_verification(
    body: EmailRequestBody, request: Request, accounts: Accounts
) -> RequestAcceptedBody:
    await accounts.registration.request_verification(
        EmailAddress.parse(body.email), client_address(request)
    )
    return _ACCEPTED


@registration_router.post(
    "/email-verifications/confirmation",
    summary="Confirm an email address with the link from the mail, once",
    responses=_CONFIRMATION_RESPONSES,
)
async def confirm_email_verification(
    body: EmailLinkConfirmationBody, accounts: Accounts
) -> EmailVerifiedBody:
    user = await accounts.registration.confirm_verification(token_of(body.token))
    return EmailVerifiedBody(account_state=user.state)


@registration_router.post(
    "/password-resets",
    summary="Send a password reset link, if the email has an account",
    status_code=HTTPStatus.ACCEPTED,
    responses=_REQUEST_RESPONSES,
)
async def request_password_reset(
    body: EmailRequestBody, request: Request, accounts: Accounts
) -> RequestAcceptedBody:
    await accounts.password_resets.request(EmailAddress.parse(body.email), client_address(request))
    return _ACCEPTED


@registration_router.post(
    "/password-resets/confirmation",
    summary="Choose a new password with the link from the mail, once; ends every session",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_CONFIRMATION_RESPONSES,
)
async def confirm_password_reset(body: PasswordResetConfirmationBody, accounts: Accounts) -> None:
    await accounts.password_resets.confirm(token_of(body.token), password_of(body.new_password))
