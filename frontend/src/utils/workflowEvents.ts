export type WorkflowEventStatus = "started" | "complete" | "error";

export interface WorkflowTerminalEvent<T = any> {
  event_id: string;
  session_id: string;
  kind: string;
  status: WorkflowEventStatus;
  payload: T;
  created_at?: string | null;
}

interface WaitWorkflowTerminalEventOptions {
  apiBase: string;
  sessionId: string;
  kind: string;
  timeoutMs?: number;
}

function buildStreamUrl(apiBase: string, sessionId: string, kind: string): string {
  const params = new URLSearchParams({
    session_id: sessionId,
    kind,
  });
  return `${apiBase}/api/workflow/events/stream?${params.toString()}`;
}

export function waitForWorkflowTerminalEvent<T = any>({
  apiBase,
  sessionId,
  kind,
  timeoutMs = 20 * 60 * 1000,
}: WaitWorkflowTerminalEventOptions): Promise<WorkflowTerminalEvent<T>> {
  return new Promise((resolve, reject) => {
    const streamUrl = buildStreamUrl(apiBase, sessionId, kind);
    const source = new EventSource(streamUrl, { withCredentials: true });

    const timeoutHandle = window.setTimeout(() => {
      source.close();
      reject(new Error("Timed out while waiting for workflow terminal event."));
    }, timeoutMs);

    const finalize = (handler: () => void) => {
      window.clearTimeout(timeoutHandle);
      source.close();
      handler();
    };

    const handleIncoming = (event: MessageEvent<string>) => {
      let parsed: WorkflowTerminalEvent<T>;
      try {
        parsed = JSON.parse(event.data) as WorkflowTerminalEvent<T>;
      } catch (error) {
        return;
      }

      if (!parsed || parsed.session_id !== sessionId || parsed.kind !== kind) {
        return;
      }

      if (parsed.status === "complete" || parsed.status === "error") {
        finalize(() => resolve(parsed));
      }
    };

    source.onmessage = handleIncoming;
    source.addEventListener("workflow", handleIncoming as EventListener);

    source.onerror = () => {
      if (source.readyState !== EventSource.CLOSED) {
        return;
      }
      finalize(() =>
        reject(new Error("Workflow event stream disconnected before completion."))
      );
    };
  });
}
