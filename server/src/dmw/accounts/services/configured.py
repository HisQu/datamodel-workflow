"""Module A's throttles, connector policy and email sender, as the configuration sets them."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from dmw.accounts.adapters.recording_email_sender import RecordingEmailSender
from dmw.accounts.adapters.resend_email_sender import ResendEmailSender
from dmw.accounts.services.connector_policy import ConnectorPolicy
from dmw.accounts.services.login_throttle import LoginBackoff, LoginThrottle
from dmw.accounts.services.request_throttle import RequestThrottle
from dmw.kernel.config import EmailSenderKind

if TYPE_CHECKING:
    from dmw.accounts.ports import Clock, EmailSender
    from dmw.kernel.config import (
        ConnectorHubSettings,
        EmailSettings,
        LoginThrottlingSettings,
        MemberSuggestionSettings,
        RequestThrottlingSettings,
    )


def login_throttle(settings: LoginThrottlingSettings, clock: Clock) -> LoginThrottle:
    def backoff(free_failures: int) -> LoginBackoff:
        return LoginBackoff(
            free_failures=free_failures,
            initial=timedelta(seconds=settings.initial_backoff_seconds),
            maximum=timedelta(seconds=settings.maximum_backoff_seconds),
        )

    return LoginThrottle(
        clock=clock,
        window=timedelta(minutes=settings.window_minutes),
        per_email=backoff(settings.free_failures_per_email),
        per_address=backoff(settings.free_failures_per_client_address),
    )


def request_throttle(settings: RequestThrottlingSettings, clock: Clock) -> RequestThrottle:
    return RequestThrottle(
        clock=clock,
        window=timedelta(minutes=settings.window_minutes),
        per_subject=settings.requests_per_email,
        per_address=settings.requests_per_client_address,
    )


def suggestion_throttle(settings: MemberSuggestionSettings, clock: Clock) -> RequestThrottle:
    return RequestThrottle(
        clock=clock,
        window=timedelta(minutes=settings.window_minutes),
        per_subject=settings.requests_per_account,
        per_address=settings.requests_per_client_address,
    )


def configured_connector_policy(settings: ConnectorHubSettings) -> ConnectorPolicy:
    return ConnectorPolicy(
        server_origin=settings.public_origin,
        authorization_lifetime=timedelta(seconds=settings.device_authorization_lifetime_seconds),
        poll_interval=timedelta(seconds=settings.device_authorization_poll_interval_seconds),
        maximum_connectors_per_user=settings.maximum_connectors_per_user,
        challenge_lifetime=timedelta(seconds=settings.authentication_timeout_seconds),
    )


def configured_sender(settings: EmailSettings) -> EmailSender:
    if settings.sender is EmailSenderKind.RESEND:
        return ResendEmailSender(settings)
    return RecordingEmailSender()
