"""One run may select an exact team-visible personal prompt revision."""

from __future__ import annotations

import pytest
from datamodel_workflow.core.errors import InvalidRequest

from datamodel_workflow.generation.prompts import (
    PersonalPromptChoice,
    bundled_annotation_prompt,
)
from tests.support.annotation_runtime import configure_annotation_runtime
import datamodel_workflow.runtime.generation as runtime


@pytest.mark.asyncio
async def test_runtime_selects_other_team_members_exact_personal_revision(
    tmp_path, monkeypatch
):
    settings, body, scope, _, _ = configure_annotation_runtime(tmp_path, monkeypatch)
    selected = PersonalPromptChoice(
        owner_id="colleague", set_id="rg_annotation_v1", commit_sha="e" * 40
    )
    body = body.model_copy(update={"personal_prompt": selected})
    sources = []

    def read(source):
        sources.append(source)
        return bundled_annotation_prompt()

    monkeypatch.setattr(runtime, "read_pinned_prompt", read)
    result = await runtime.prepare_request(body, scope, settings)
    assert result.prompt_source.scope == "personal"
    assert result.prompt_source.owner_id == "colleague"
    assert (
        result.prompt_source.path == "prompts/personal/colleague/rg_annotation_v1.yaml"
    )
    assert result.prompt_source.commit_sha == "e" * 40
    assert sources == [result.prompt_source]


@pytest.mark.asyncio
async def test_personal_selection_rejects_yaml_id_different_from_selected_file(
    tmp_path, monkeypatch
):
    settings, body, scope, _, _ = configure_annotation_runtime(tmp_path, monkeypatch)
    body = body.model_copy(
        update={
            "personal_prompt": PersonalPromptChoice(
                owner_id="colleague", set_id="another_set", commit_sha="e" * 40
            )
        }
    )
    frozen_state = body.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        await runtime.prepare_request(body, scope, settings)
    assert failure.value.code == "prompt.personal_path_mismatch"
    assert body.model_dump_json() == frozen_state
