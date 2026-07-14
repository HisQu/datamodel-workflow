import { useCallback } from "react";
import { FetchJSON } from "../api/client";
import { API_BASE, apiUrl } from "../config/api";
import { pollProgressUntilComplete, ProgressResponse } from "../utils/progressPolling";
import { waitForWorkflowTerminalEvent } from "../utils/workflowEvents";

interface RunWorkflowWithEventsOptions<TProgressResult> {
  kind: "ner" | "ontology";
  sessionId: string;
  accessToken?: string | null;
  fetchJSON: FetchJSON;
  fetchProgress: () => Promise<ProgressResponse<TProgressResult>>;
  waitLiveStepLabel: string;
  processingStepLabel: string;
  onProgress: (step: string, percent0to100: number) => void;
  maxUnchangedRetries?: number;
  timeoutMs?: number;
}

interface WorkflowRunner {
  runWorkflowWithEvents<TProgressResult>(
    options: RunWorkflowWithEventsOptions<TProgressResult>
  ): Promise<TProgressResult | null>;
}

export function useWorkflowRunner(): WorkflowRunner {
  const runWorkflowWithEvents = useCallback(
    async <TProgressResult>({
      kind,
      sessionId,
      accessToken,
      fetchJSON,
      fetchProgress,
      waitLiveStepLabel,
      processingStepLabel,
      onProgress,
      maxUnchangedRetries = 120,
      timeoutMs,
    }: RunWorkflowWithEventsOptions<TProgressResult>): Promise<TProgressResult | null> => {
      onProgress(waitLiveStepLabel || processingStepLabel, 0);

      const liveController = new AbortController();
      const pollingPromise = pollProgressUntilComplete<TProgressResult>({
        fetchProgress,
        onProgress: (step, percent) => onProgress(step, percent * 100),
        maxUnchangedRetries,
      });

      const livePromise = (async (): Promise<TProgressResult | null> => {
        try {
          const terminalEvent = await waitForWorkflowTerminalEvent<TProgressResult>({
            apiBase: API_BASE,
            sessionId,
            kind,
            accessToken,
            timeoutMs,
            signal: liveController.signal,
          });

          if (terminalEvent.event_id) {
            try {
              await fetchJSON(apiUrl("/api/workflow/events/ack"), {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ event_id: terminalEvent.event_id }),
              });
            } catch (ackError) {
              console.warn(`Failed to ack ${kind} workflow event:`, ackError);
            }
          }

          return terminalEvent.payload ?? null;
        } catch (liveError) {
          if (liveController.signal.aborted) {
            return null;
          }
          console.warn(
            `${kind} live completion stream unavailable, continuing with polling:`,
            liveError
          );
          return null;
        }
      })();

      const firstCompleted = await Promise.race([
        pollingPromise.then((result) => ({ channel: "polling" as const, result })),
        livePromise.then((result) => ({ channel: "live" as const, result })),
      ]);

      if (firstCompleted.channel === "polling") {
        liveController.abort();
        return firstCompleted.result ?? null;
      }

      if (firstCompleted.result !== null) {
        // If live event arrives first, do not block completion on polling.
        // Keep polling in background and swallow potential late rejection.
        void pollingPromise.catch(() => undefined);
        return firstCompleted.result;
      }

      return (await pollingPromise) ?? null;
    },
    []
  );

  return {
    runWorkflowWithEvents,
  };
}

