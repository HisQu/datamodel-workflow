import { useCallback } from "react";
import { listConnectors } from "../../../api/connectorsApi";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { useLoad } from "../../../shared/loading/useLoad";
import type { ConnectorOptions } from "./llmOptions";

/**
 * What the LLM picker and the form or card around it choose from (F106): each PC's latest
 * report and the server's route options for it, read together, so Refresh renews both and
 * the picker and its owner judge an LLM by the same answer. `stepKey`: an agent step's own
 * route, matched with its requirements alone; `null` for the Thread's default route.
 */
export function useLlmChoices(threadId: string, connectorIds: readonly string[], stepKey: string | null) {
  const ids = connectorIds.join(",");
  const load = useCallback(
    async (signal: AbortSignal): Promise<readonly ConnectorOptions[]> => {
      const wanted = ids === "" ? [] : ids.split(",");
      const [connectors, ...listings] = await Promise.all([listConnectors(signal), ...wanted.map((id) => listRouteOptions(threadId, id, signal, stepKey))]);
      return wanted.flatMap((id, index) => {
        const connector = connectors.find((candidate) => candidate.connectorId === id);
        const listing = listings[index];
        return connector === undefined || listing === undefined ? [] : [{ connector, listing }];
      });
    },
    [threadId, ids, stepKey],
  );
  return useLoad(load);
}
