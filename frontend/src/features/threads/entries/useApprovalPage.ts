import { useCallback } from "react";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";

const NO_CONNECTORS: readonly ListedConnector[] = [];

/**
 * The PC where the host approves a tool version: the one whose connector hosts the Thread,
 * when that connector is the viewer's own (so the viewer hosts it), online and serving its
 * approval page (connector.md TA-4). Pure. No link is offered: whichever PC's browser opens a
 * `dmw-connector://` link, that PC's app answers, and the web app cannot tell which PC it
 * runs on (OW-06), so the host is told where to approve.
 */
export function approvalPcOf(ownConnectors: readonly ListedConnector[], connectorId: string | null): string | null {
  const connector = ownConnectors.find((candidate) => candidate.connectorId === connectorId && candidate.status.online);
  return connector === undefined || connector.status.approvalPageUrl === null ? null : connector.device.label;
}

/** The hosting PC's name to approve on, or `null` (also while loading). */
export function useApprovalPc(connectorId: string | null): string | null {
  const load = useCallback(
    (signal: AbortSignal) => (connectorId === null ? Promise.resolve(NO_CONNECTORS) : listConnectors(signal)),
    [connectorId],
  );
  const { state } = useLoad(load);
  return state.status === "loaded" ? approvalPcOf(state.value, connectorId) : null;
}
