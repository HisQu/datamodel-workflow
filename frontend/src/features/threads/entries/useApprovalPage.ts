import { useCallback } from "react";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";

const NO_CONNECTORS: readonly ListedConnector[] = [];

/**
 * The tool approval page of the Thread's connector (connector.md TA-4): only when that
 * connector is among the viewer's own (so the viewer hosts it) and online. Pure.
 */
export function approvalPageOf(ownConnectors: readonly ListedConnector[], connectorId: string | null): string | null {
  const connector = ownConnectors.find((candidate) => candidate.connectorId === connectorId && candidate.status.online);
  return connector?.status.approvalPageUrl ?? null;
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
