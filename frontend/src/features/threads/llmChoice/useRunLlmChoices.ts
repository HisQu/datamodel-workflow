import { useCallback } from "react";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import type { LoadState } from "../../../shared/loading/useLoad";
import type { TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import { allows } from "../page/viewerActions";
import { offeredOn, type ConnectorOptions } from "./llmOptions";
import { useLlmChoices } from "./useLlmChoices";

/** How often a Run's LLMs are read again while none of its host's PCs offers its LLM: the hosting line's idle pace. */
const RECHECK_MILLISECONDS = 15_000;

/** What a Run's "Runs with" row chooses from, and whether it may (`choosing`). */
export interface RunLlmChoices {
  readonly state: LoadState<readonly ConnectorOptions[]>;
  readonly refresh: () => void;
  readonly reload: () => void;
  readonly choosing: boolean;
  readonly choices: readonly ConnectorOptions[];
  /** The Run's PC, while it runs on one: where a retry runs; `null` while it runs nowhere. */
  readonly runsOn: string | null;
  /** The PC the route is judged on: the Run's, else one that offers it, else the first. */
  readonly shownOn: string | null;
}

/**
 * What a Run's "Runs with" row chooses from, judged as its default (`stepKey` `null`) or as an
 * agent step's own: the server's route options on the PC it runs on, or, while it runs nowhere,
 * on every PC of the host's that is online, so a saved Run's host may choose ahead (Sol R1 S3).
 * Only the host may choose (module C's `change_settings`, W-22 slice 4), and only the host's PCs
 * answer: for anyone else nothing is read, and nothing for a Run that needs no LLM (review
 * R2-07). Until a PC offers `route` (a PC went away, #234), or while the read failed, it reads
 * again; an answer that offers it ends that.
 */
export function useRunLlmChoices(stepKey: string | null, route: TurnRoute | null): RunLlmChoices {
  const { threadId, overview } = useThreadContext();
  const choosing = allows(overview.viewer, "change_settings") && overview.needs.llm;
  const connectorId = overview.state === "live" ? overview.attachedConnector : null;
  const optionsOf = useCallback(
    (id: string, signal: AbortSignal) => listRouteOptions(threadId, id, signal, stepKey),
    [threadId, stepKey],
  );
  const { state, refresh, reload } = useLlmChoices(
    !choosing ? [] : connectorId === null ? "online" : [connectorId],
    optionsOf,
  );
  const choices = state.status === "loaded" ? state.value : [];
  const offeredBy = route === null ? undefined : choices.find((choice) => offeredOn(route, choice));
  const settled =
    state.status === "loading" ||
    (state.status === "loaded" && (route === null ? choices.length > 0 : offeredBy !== undefined));
  useRefreshWhileVisible(refresh, choosing && !settled ? RECHECK_MILLISECONDS : null);
  // Saved, the route is judged on a PC that offers it, never on whichever PC came first (Sol R1 S3).
  const shownOn = connectorId ?? offeredBy?.connector.connectorId ?? choices[0]?.connector.connectorId ?? null;
  return { state, refresh, reload, choosing, choices, runsOn: connectorId, shownOn };
}
