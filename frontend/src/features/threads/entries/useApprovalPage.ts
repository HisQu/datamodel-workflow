import { useCallback } from "react";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { connectorPageLink } from "../../connectors/connectorLinks";

const NO_CONNECTORS: readonly ListedConnector[] = [];

/** Where the host approves a tool version: the PC whose connector hosts the Thread. */
export interface ApprovalTarget {
  /** The PC's name, as its connector reports it. */
  readonly pc: string;
  /**
   * The DMW Connector app's approvals, only when no other PC's app can answer it: the viewer
   * has no other connector. Whichever PC's browser opens the link, that PC's app answers
   * (OW-06), so with several PCs the host is told to open it on this one instead.
   */
  readonly link: string | null;
}

/**
 * The approval target for the Thread's connector (connector.md TA-4, plan CI-4.8), when that
 * connector is the viewer's own, so the viewer hosts it, online and serving its page. Pure.
 */
export function approvalTargetOf(ownConnectors: readonly ListedConnector[], connectorId: string | null): ApprovalTarget | null {
  const connector = ownConnectors.find((candidate) => candidate.connectorId === connectorId && candidate.status.online);
  if (connector === undefined || connector.status.approvalPageUrl === null) return null;
  const others = ownConnectors.filter((candidate) => candidate.state === "active" && !candidate.hostedByServer && candidate.connectorId !== connectorId);
  return { pc: connector.device.label, link: others.length === 0 ? connectorPageLink("approvals") : null };
}

/**
 * The approval target to offer for the Thread's connector, or `null` (also while loading).
 * The link carries no token; the page itself asks the connector for a sign-in link.
 */
export function useApprovalTarget(connectorId: string | null): ApprovalTarget | null {
  const load = useCallback(
    (signal: AbortSignal) => (connectorId === null ? Promise.resolve(NO_CONNECTORS) : listConnectors(signal)),
    [connectorId],
  );
  const { state } = useLoad(load);
  return state.status === "loaded" ? approvalTargetOf(state.value, connectorId) : null;
}
