"""Export authorization precedes destination use and each graph transfer."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from datamodel_workflow.export.models import ExportCommand
from datamodel_workflow.export.service import ExportService
from datamodel_workflow.projects.administration import ProjectAccessDenied
from tests.support.export import accepted, reference


@pytest.mark.asyncio
@pytest.mark.parametrize("revoke_after", [0, 2])
async def test_revoked_export_permission_prevents_further_store_writes(revoke_after):
    record = accepted()
    command = ExportCommand(
        project_id=record.release.project_id,
        owner_id=record.release.owner_id,
        operation_id="export",
        selection=reference(record),
        destination_id="installed-store",
    )
    calls = 0

    async def authorize(scope):
        nonlocal calls
        assert scope.project_id == command.project_id
        assert scope.owner_id == command.owner_id
        calls += 1
        if calls > revoke_after:
            raise ProjectAccessDenied("Export permission was withdrawn")

    sink = SimpleNamespace(
        configuration_sha256="6" * 64,
        replace=AsyncMock(),
        check_cq=AsyncMock(),
        close=Mock(),
    )
    destination = Mock(return_value=sink)
    loader = AsyncMock(return_value=record)
    journal = SimpleNamespace(
        prepare=AsyncMock(
            return_value=SimpleNamespace(state="running", completed_graphs=())
        ),
        graph_completed=AsyncMock(),
    )
    service = ExportService(
        journal,
        load_accepted=loader,
        destination=destination,
        bounded_executor=lambda function, arguments, **kwargs: function(*arguments),
        authorize_write=authorize,
    )
    with pytest.raises(ProjectAccessDenied) as denied:
        await service.export(command)
    assert denied.value.code == "project.access_denied"
    if revoke_after == 0:
        destination.assert_not_called()
        loader.assert_not_called()
    else:
        sink.replace.assert_awaited_once()
        journal.graph_completed.assert_awaited_once()
        sink.check_cq.assert_not_awaited()
        sink.close.assert_called_once()
