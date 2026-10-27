import { useCallback } from "react";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { connectorPageLink } from "../../connectors/connectorLinks";

const NO_CONNECTORS: readonly ListedConnector[] = [];

/**
 * The link to the tool approvals on the host's PC (connector.md TA-4, plan CI-4.8): only when
 * the Thread's connector is among the viewer's own (so the viewer hosts it), online and serving
 * its page. The DMW Connector app on that PC opens it, signed in. Pure.
 */
export function approvalPageOf(ownConnectors: readonly ListedConnector[], connectorId: string | null): string | null {
  const connector = ownConnectors.find((candidate) => candidate.connectorId === connectorId && candidate.status.online);
  return connector === undefined || connector.status.approvalPageUrl === null ? null : connectorPageLink("approvals");
}

/**
 * The approval page to offer for the Thread's connector, or `null` (also while loading).
 * The address carries no token; the page itself asks the connector for a sign-in link.
 */
export function useApprovalPage(connectorId: string | null): string | null {
  const load = useCallback(
    (signal: AbortSignal) => (connectorId === null ? Promise.resolve(NO_CONNECTORS) : listConnectors(signal)),
    [connectorId],
  );
  const { state } = useLoad(load);
  return state.status === "loaded" ? approvalPageOf(state.value, connectorId) : null;
}
