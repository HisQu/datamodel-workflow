import { useCallback } from "react";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import type { TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import { allows } from "../page/viewerActions";
import { offeredOn } from "./llmOptions";
import { useLlmChoices } from "./useLlmChoices";

/** How often a Run's LLMs are read again while none of its host's PCs offers its LLM: the hosting line's idle pace. */
const RECHECK_MILLISECONDS = 15_000;

/**
 * What a Run's "Runs with" row chooses from, judged as its default (`stepKey` `null`) or as an
 * agent step's own: the server's route options on the PC it runs on, or, while it runs nowhere,
 * on every PC of the host's that is online, so a saved Run's host may choose ahead (Sol R1 S3).
 * Only the host may choose (module C's `change_settings`, W-22 slice 4), and only the host's PCs
 * answer: for anyone else nothing is read. While no PC offers `route` (a PC went away, #234), and
 * while `keepReading` (a failed step: its PC may have come back meanwhile with other LLMs, or a
 * read failed), it reads again, so what a PC offers once it is back shows without a reload.
 */
export function useRunLlmChoices(stepKey: string | null, route: TurnRoute | null, keepReading = false) {
  const { threadId, overview } = useThreadContext();
  const choosing = allows(overview.viewer, "change_settings");
  const connectorId = overview.state === "live" ? overview.attachedConnector : null;
  const optionsOf = useCallback((id: string, signal: AbortSignal) => listRouteOptions(threadId, id, signal, stepKey), [threadId, stepKey]);
  const handle = useLlmChoices(!choosing ? [] : connectorId === null ? "online" : [connectorId], optionsOf);
  const choices = handle.state.status === "loaded" ? handle.state.value : [];
  const offeredBy = route === null ? undefined : choices.find((choice) => offeredOn(route, choice));
  const waiting = choosing && (keepReading || (handle.state.status === "loaded" && (route === null ? choices.length === 0 : offeredBy === undefined)));
  useRefreshWhileVisible(handle.refresh, waiting ? RECHECK_MILLISECONDS : null);
  // Saved, the route is judged on a PC that offers it, never on whichever PC came first (Sol R1 S3).
  const shownOn = connectorId ?? offeredBy?.connector.connectorId ?? choices[0]?.connector.connectorId ?? null;
  return { ...handle, choosing, choices, shownOn };
}
