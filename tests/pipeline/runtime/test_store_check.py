"""Optional store checks are selected at the run boundary, never inside a step."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.projects.config import ProjectConfig, StoreCheckConfig
from datamodel_workflow.runtime import pipeline, store_check
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import load_application_settings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import RunNeedsInput, StatusBody
from tests.pipeline.fixtures import Database, SCOPE, prepared


CONFIG = StoreCheckConfig(
    url="http://127.0.0.1:7878", profile="owl2-rl", bearer_token_env="STORE_CHECK_TOKEN"
)


def test_store_settings_load_by_name_and_default_is_offline():
    defaults = load_application_settings(environ={})
    assert defaults.project.store_check is None
    assert "store_check" not in defaults.project.model_dump()
    settings = load_application_settings(
        environ={
            "DMW_PROJECT__STORE_CHECK__URL": CONFIG.url,
            "DMW_PROJECT__STORE_CHECK__PROFILE": CONFIG.profile,
            "DMW_PROJECT__STORE_CHECK__REQUIRE_REASONING": "true",
            "DMW_PROJECT__STORE_CHECK__BEARER_TOKEN_ENV": CONFIG.bearer_token_env,
        }
    )
    assert settings.project.store_check == CONFIG.model_copy(
        update={"require_reasoning": True}
    )


@pytest.mark.parametrize(
    "change",
    [
        {"url": "https://user:secret@store.test"},
        {"url": "https://store.test?token=secret"},
        {"url": "https://store.test#secret"},
        {"url": "file:///store"},
        {"profile": " "},
        {"bearer_token_env": "literal-secret-value"},
    ],
)
def test_store_configuration_cannot_embed_credentials(change):
    with pytest.raises(ValidationError):
        StoreCheckConfig.model_validate({**CONFIG.model_dump(), **change})


def test_selection_resolves_only_the_configured_token(monkeypatch):
    calls = []
    selected = object()

    def select(url, scope, **options):
        calls.append((url, scope, options))
        return selected

    monkeypatch.setattr(store_check, "store_selection", select)
    assert (
        store_check.configured_store_selection(
            CONFIG,
            SCOPE,
            environ={"STORE_CHECK_TOKEN": "private-token", "OTHER": "ignored"},
        )
        is selected
    )
    assert calls == [
        (
            CONFIG.url,
            SCOPE,
            {
                "profile": CONFIG.profile,
                "require_reasoning": False,
                "token": "private-token",
            },
        )
    ]
    assert "private-token" not in CONFIG.model_dump_json()
    calls.clear()
    monkeypatch.setattr(
        store_check,
        "load_bearer_token",
        lambda *_args, **_kwargs: pytest.fail("offline must not read credentials"),
    )
    assert store_check.configured_store_selection(None, SCOPE) is None
    assert calls == []


@pytest.mark.parametrize("token", [None, "", "invalid\r\ntoken"])
def test_configured_missing_credentials_never_fall_back_to_offline(token):
    with pytest.raises(InvalidRequest) as failure:
        store_check.configured_store_selection(
            CONFIG,
            SCOPE,
            environ={"STORE_CHECK_TOKEN": token} if token is not None else {},
        )
    assert failure.value.code == "validation.store.credentials"


@pytest.mark.parametrize(
    "error,code",
    [
        (TimeoutError, "timeout"),
        (OSError, "unavailable"),
        (ValueError, "reply_invalid"),
    ],
)
def test_capability_failure_is_coded_and_does_not_expose_transport_details(
    monkeypatch, error, code
):
    def fail(*args, **kwargs):
        raise error("private-token in underlying client error")

    monkeypatch.setattr(store_check, "store_selection", fail)
    with pytest.raises(InvalidRequest) as failure:
        store_check.configured_store_selection(
            CONFIG, SCOPE, environ={"STORE_CHECK_TOKEN": "private-token"}
        )
    assert failure.value.code == "validation.store." + code
    assert "private-token" not in str(failure.value)
    assert failure.value.__suppress_context__


@pytest.mark.asyncio
@pytest.mark.parametrize("available", [False, True])
async def test_worker_builds_one_selection_before_any_provider_call(
    monkeypatch, available
):
    value = await prepared(
        REGISTRY,
        automation=AutomationPolicy(
            human_steps=("annotate", "plan", "turtle") if available else ()
        ),
    )
    store = PipelineStore(Database())
    thread = await store.enqueue(value, branch="main")
    thread = await store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim"},
    )
    calls = []
    selected = object()

    async def allow(*args):
        pass

    def select(config, scope):
        calls.append((config, scope))
        if not available:
            raise InvalidRequest("unavailable", code="validation.store.unavailable")
        return selected

    monkeypatch.setattr(pipeline, "configured_store_selection", select)
    executor = pipeline.PipelineExecutor(
        REGISTRY,
        project=ProjectConfig(store_check=CONFIG),
        connections=SimpleNamespace(),
        usage=SimpleNamespace(),
        access=SimpleNamespace(
            database=store.database, settings=None, require_frozen_sources=allow
        ),
    )
    if available:
        ports = await executor(value, thread, allow)
        assert ports.services.store_selection is selected
        assert "private-token" not in value.model_dump_json()
    else:
        with pytest.raises(RunNeedsInput) as failure:
            await executor(value, thread, allow)
        assert failure.value.reason == "validation.store.unavailable"
    assert calls == [(CONFIG, SCOPE)]
