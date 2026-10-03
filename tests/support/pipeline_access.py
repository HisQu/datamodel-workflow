"""Small provider and corpus access fixtures for runtime pipeline tests."""

from gta.completion import Credentials


class Connections:
    def __init__(self):
        self.calls = []

    async def credentials(self, owner_id, connection_id, provider):
        self.calls.append((owner_id, connection_id, provider))
        if owner_id != "owner":
            from datamodel_workflow.connections.models import ConnectionUnavailable

            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )
        return Credentials(api_key="owner-key")


class Access:
    def __init__(self, database):
        self.database, self.settings = database, None
        self.checked = []

    async def require_frozen_sources(self, owner_id, references):
        self.checked.append(owner_id)
