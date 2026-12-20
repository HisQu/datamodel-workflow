import type { ReactNode } from "react";
import { listConnectors } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";

/**
 * The name of a PC where it is one of the reader's own, online or not, as the Thread's hosting
 * line names it; `null` for another person's PC, which stays unnamed (TA-4). A notice that names a
 * PC reads it through this part (errors/noticeParts.ts); only such a notice reads the connectors.
 */
export default function OwnPcName({
  connectorId,
  children,
}: {
  connectorId: string;
  children: (name: string | null) => ReactNode;
}): ReactNode {
  const { state } = useLoad(readOwnConnectors);
  const own =
    state.status === "loaded" ? state.value.find((connector) => connector.connectorId === connectorId) : undefined;
  return children(own?.name ?? null);
}

const readOwnConnectors = (signal: AbortSignal) => listConnectors(signal);
