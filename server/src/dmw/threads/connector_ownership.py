"""One ownership boundary for connector reports, before any side effects."""

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId


def require_connector_owner(owner: ConnectorId | None, sender: ConnectorId) -> None:
    """Missing, server-owned and foreign resources cannot be reported by a connector."""
    if owner is None or owner != sender:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "The connector does not own the reported turn or session.",
        )
