import { useCallback } from "react";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";

const NO_CONNECTORS: readonly ListedConnector[] = [];

/** Where the host approves a tool version: the PC whose connector hosts the Thread. */
export interface ApprovalTarget {
  readonly connectorId: string;
  /** The PC's name, as its connector reports it. */
  readonly pc: string;
}

/**
 * The approval target for the Thread's connector (connector.md TA-4), when that connector is
 * the viewer's own, so the viewer hosts it, online and serving its page: the server asks it to
 * open the page there (F85). Pure.
 */
export function approvalTargetOf(ownConnectors: readonly ListedConnector[], connectorId: string | null): ApprovalTarget | null {
  const connector = ownConnectors.find((candidate) => candidate.connectorId === connectorId && candidate.status.online);
  return connector === undefined || connector.status.approvalPageUrl === null ? null : { connectorId: connector.connectorId, pc: connector.device.label };
}

/** The approval target to offer for the Thread's connector, or `null` (also while loading). */
export function useApprovalTarget(connectorId: string | null): ApprovalTarget | null {
  const load = useCallback(
    (signal: AbortSignal) => (connectorId === null ? Promise.resolve(NO_CONNECTORS) : listConnectors(signal)),
    [connectorId],
  );
  const { state } = useLoad(load);
  return state.status === "loaded" ? approvalTargetOf(state.value, connectorId) : null;
}
