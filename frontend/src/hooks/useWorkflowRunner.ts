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
}

interface WorkflowRunner {
  runWorkflowWithEvents<TProgressResult>(
    options: RunWorkflowWithEventsOptions<TProgressResult>
  ): Promise<TProgressResult | null>;
}

function normalizePercent(percent: number): number {
  if (!Number.isFinite(percent)) {
    return 0;
  }
  const scaled = percent > 1 ? percent / 100 : percent;
  if (scaled < 0) {
    return 0;
  }
  if (scaled > 1) {
    return 1;
  }
  return scaled;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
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
    }: RunWorkflowWithEventsOptions<TProgressResult>): Promise<TProgressResult | null> => {
      const progressMirrorController = new AbortController();

      const progressMirrorTask = (async () => {
        while (!progressMirrorController.signal.aborted) {
          try {
            const progressResponse = await fetchProgress();
            if (progressResponse?.success) {
              const rawPercent =
                typeof progressResponse.percent === "number"
                  ? progressResponse.percent
                  : 0;
              const normalizedPercent = normalizePercent(rawPercent);
              onProgress(
                progressResponse.step || processingStepLabel,
                normalizedPercent * 100
              );
            }
          } catch {
            // SSE remains the primary completion signal; mirror polling can be best-effort.
          }
          await sleep(1000);
        }
      })();

      let pipelineResult: TProgressResult | null = null;
      try {
        onProgress(waitLiveStepLabel, 0);

        try {
          const terminalEvent = await waitForWorkflowTerminalEvent<TProgressResult>({
            apiBase: API_BASE,
            sessionId,
            kind,
            accessToken,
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

          pipelineResult = terminalEvent.payload ?? null;
        } catch (liveError) {
          console.warn(
            `${kind} live completion stream unavailable, falling back to polling:`,
            liveError
          );
        }
      } finally {
        progressMirrorController.abort();
        await progressMirrorTask;
      }

      if (!pipelineResult) {
        pipelineResult = await pollProgressUntilComplete<TProgressResult>({
          fetchProgress,
          onProgress: (step, percent) => onProgress(step, percent * 100),
          maxUnchangedRetries,
        });
      }

      return pipelineResult;
    },
    []
  );

  return {
    runWorkflowWithEvents,
  };
}

