"""Named runtime settings preserve bootstrap precedence and secret ownership."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsError

from datamodel_workflow.runtime.connection_secrets import load_connection_keyring_secret
from datamodel_workflow.runtime.settings.deployment import (
    AuthPolicySettings,
    DatabaseSettings,
    GitHubSettings,
    HttpSettings,
    InstallationProviderSettings,
    MailSettings,
    load_auth_policy_settings,
    load_cli_password,
    load_corpus_source_uri,
    load_database_settings,
    load_bearer_token,
    load_github_settings,
    load_http_settings,
    load_installation_provider_settings,
    load_mail_settings,
)
from datamodel_workflow.runtime.settings.application import (
    capture_application_environment,
    load_application_settings,
)
from datamodel_workflow.corpus.imports.config import MongoConnection
from datamodel_workflow.corpus.imports.inputs import ImportLimits, ImportRecipe
from datamodel_workflow.export.config import ExportTarget, GraphStoreConfig


@pytest.mark.parametrize(
    "loader,model",
    [
        (load_database_settings, DatabaseSettings),
        (load_auth_policy_settings, AuthPolicySettings),
        (load_http_settings, HttpSettings),
        (load_mail_settings, MailSettings),
        (load_github_settings, GitHubSettings),
        (load_installation_provider_settings, InstallationProviderSettings),
    ],
)
def test_empty_explicit_runtime_sources_have_immutable_defaults(loader, model):
    configured = loader(environ={})
    assert configured == model()
    assert configured.model_fields_set == set()
    with pytest.raises(ValidationError) as failure:
        configured.__setattr__(next(iter(model.model_fields)), None)
    assert failure.value.errors()[0]["type"] == "frozen_instance"


def test_foundation_source_stays_private_and_stable_across_runtime_bootstrap(
    monkeypatch,
):
    from datamodel_workflow.runtime.settings import bootstrap as env

    monkeypatch.setenv("DMW_PROJECT__CORPUS_ID", "approved-process")
    monkeypatch.setenv("MONGO_DB", "before-bootstrap")
    monkeypatch.setenv("DMW_PASSWORD", "private-cli-fixture")
    monkeypatch.setenv("DMW_CONNECTION_KEYRING", "private-keyring-fixture")
    captured = capture_application_environment()
    assert "DMW_PASSWORD" not in captured and "DMW_CONNECTION_KEYRING" not in captured
    assert "MONGO_DB" not in captured

    def dotenv(path: Path, *, override: bool):
        if override:
            monkeypatch.setenv("DMW_PROJECT__CORPUS_ID", "legacy-file")
            monkeypatch.setenv("MONGO_DB", "actual-deployment")
        return True

    monkeypatch.setattr(env, "load_dotenv", dotenv)
    application = env.load_application_runtime(environ=captured)
    assert application.project.corpus_id == "approved-process"
    assert application.current().project.corpus_id == "approved-process"
    assert load_database_settings().name == "actual-deployment"
    assert "configuration_source" not in application.model_dump()
    assert (
        "private-cli-fixture" not in repr(application) + application.model_dump_json()
    )
    captured["DMW_PROJECT__CORPUS_ID"] = "mutated"
    assert application.current().project.corpus_id == "approved-process"


def test_configured_path_remains_absolute_for_current_policy_rechecks(
    monkeypatch, tmp_path
):
    selected = tmp_path / "project.yml"
    selected.write_text("project:\n  corpus_id: approved\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    application = load_application_settings(
        environ={"DMW_PROJECT_CONFIG": "project.yml"}
    )
    monkeypatch.chdir(tmp_path.parent)
    assert application.current().project.corpus_id == "approved"


def test_runtime_secret_fields_are_excluded_from_dumps_and_repr():
    secret = "private-settings-fixture-only"
    groups = (
        load_database_settings(environ={"MONGO_URI": secret}),
        load_mail_settings(environ={"RESEND_API_KEY": secret}),
        load_github_settings(
            environ={
                "GITHUB_READ_TOKEN": secret,
                "GITHUB_APP_PRIVATE_KEY": secret,
                "GITHUB_WEBHOOK_SECRET": secret,
            }
        ),
        load_installation_provider_settings(environ={"OPENAI_API_KEY": secret}),
    )
    for group in groups:
        assert secret not in repr(group) + group.model_dump_json() + str(
            group.model_dump()
        )
    assert groups[0].uri.get_secret_value() == secret
    assert groups[-1].openai.api_key.get_secret_value() == secret
    assert secret not in groups[-1].openai.model_dump_json()
    foundation = load_application_settings(
        environ={"DMW_PASSWORD": secret, "DMW_CONNECTION_KEYRING": secret}
    )
    assert foundation.model_dump() == load_application_settings(environ={}).model_dump()
    assert foundation.current().model_dump() == foundation.model_dump()


@pytest.mark.parametrize(
    "loader,environment,field",
    [
        (
            load_auth_policy_settings,
            {"ACCESS_TTL_SECONDS": "private-invalid-fixture"},
            "access_ttl_seconds",
        ),
        (
            load_auth_policy_settings,
            {"COOKIE_SAMESITE": "private-invalid-fixture"},
            "cookie_samesite",
        ),
        (
            load_http_settings,
            {"UVICORN_WORKERS": "private-invalid-fixture"},
            "uvicorn_workers",
        ),
    ],
)
def test_runtime_validation_names_fields_without_echoing_values(
    loader, environment, field
):
    with pytest.raises(SettingsError) as failure:
        loader(environ=environment)
    assert field in str(failure.value)
    assert "private-invalid-fixture" not in str(failure.value)
    assert failure.value.__suppress_context__


def test_existing_boolean_whitespace_and_integer_fallback_rules_are_preserved():
    assert load_github_settings(environ={"GITHUB_PUBLIC_READS": " true "}).public_reads
    assert not load_auth_policy_settings(
        environ={"COOKIE_SECURE": " true "}
    ).cookie_secure
    assert not load_mail_settings(environ={"SEND_EMAILS": " true "}).send_emails
    assert (
        load_http_settings(
            environ={"REQUEST_LOG_MAX_BODY_CHARS": "invalid"}
        ).request_log_max_body_chars
        == 1000
    )
    assert (
        load_http_settings(
            environ={"REQUEST_LOG_MAX_BODY_CHARS": "-4"}
        ).request_log_max_body_chars
        == 0
    )
    assert load_http_settings(environ={"UVICORN_WORKERS": "-4"}).uvicorn_workers == 1
    assert load_http_settings(environ={"ALLOWED_ORIGINS": "a, b"}).allowed_origins == (
        "a",
        " b",
    )


def test_provider_aliases_preserve_priority_exact_keys_and_capture_identity(
    monkeypatch,
):
    source = {
        "KISSKI_API_KEY": " first-key ",
        "OPENAI_API_KEY_KISSKI": "second-key",
        "GOOGLE_API_KEY": " ",
        "GEMINI_API_KEY": "alias-key",
        "KISSKI_BASE_URL": "https://first.test",
        "OPENAI_BASE_URL_KISSKI": "https://second.test",
    }
    configured = load_installation_provider_settings(environ=source)
    assert configured.kisski.api_key.get_secret_value() == " first-key "
    assert configured.google.api_key.get_secret_value() == "alias-key"
    assert configured.kisski.base_url == "https://first.test"
    source["KISSKI_API_KEY"] = "later-key"
    assert configured.kisski.api_key.get_secret_value() == " first-key "
    assert (
        load_installation_provider_settings(
            environ=source
        ).kisski.api_key.get_secret_value()
        == "later-key"
    )


def test_named_dynamic_secrets_resolve_per_use_and_preserve_owner_validation():
    connection = MongoConnection(
        source_id="rg",
        database="source",
        collection="records",
        recipe=ImportRecipe(
            version=1, format="json", id_field="id", text_fields=("text",)
        ),
        limits=ImportLimits(max_bytes=1000, max_records=1),
        max_time_ms=1000,
        label="Installed",
        uri_env="CORPUS_SOURCE_RG_URI",
    )
    target = ExportTarget(
        destination_id="store",
        transport=GraphStoreConfig(
            "deployment", "http://127.0.0.1/data", "http://127.0.0.1/query"
        ),
        bearer_token_env="STORE_TOKEN",
    )
    source = {
        "CORPUS_SOURCE_RG_URI": "mongodb://first.test",
        "STORE_TOKEN": "first-token",
        "DMW_CONNECTION_KEYRING": "first-keyring",
        "DMW_PASSWORD": "first-password",
        "DATAMODEL_PASSWORD": "fallback-password",
    }
    assert (
        load_corpus_source_uri(connection, environ=source).get_secret_value()
        == "mongodb://first.test"
    )
    assert (
        load_bearer_token(target.bearer_token_env, environ=source).get_secret_value()
        == "first-token"
    )
    assert (
        load_connection_keyring_secret(environ=source).get_secret_value()
        == "first-keyring"
    )
    assert load_cli_password(environ=source).get_secret_value() == "first-password"
    source.update(
        CORPUS_SOURCE_RG_URI="mongodb://rotated.test",
        STORE_TOKEN="rotated-token",
        DMW_CONNECTION_KEYRING="rotated-keyring",
        DMW_PASSWORD="",
    )
    assert (
        load_corpus_source_uri(connection, environ=source).get_secret_value()
        == "mongodb://rotated.test"
    )
    assert (
        load_bearer_token(target.bearer_token_env, environ=source).get_secret_value()
        == "rotated-token"
    )
    assert (
        load_connection_keyring_secret(environ=source).get_secret_value()
        == "rotated-keyring"
    )
    assert load_cli_password(environ=source).get_secret_value() == "fallback-password"
    source["STORE_TOKEN"] = "invalid\r\ntoken"
    assert load_bearer_token(target.bearer_token_env, environ=source) is None
    assert load_corpus_source_uri(connection, environ={}) is None


def test_sandbox_policy_has_approved_foundation_environment_configuration():
    application = load_application_settings(
        environ={"DMW_SANDBOX__WORKERS": "3", "DMW_SANDBOX__MAX_TASKS_PER_WORKER": "25"}
    )
    assert application.sandbox.workers == 3
    assert application.sandbox.max_tasks_per_worker == 25
    with pytest.raises(ValidationError):
        application.sandbox.workers = 9
