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
  accessToken?: string | null;
  timeoutMs?: number;
  signal?: AbortSignal | null;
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
  accessToken,
  timeoutMs = 20 * 60 * 1000,
  signal,
}: WaitWorkflowTerminalEventOptions): Promise<WorkflowTerminalEvent<T>> {
  const streamUrl = buildStreamUrl(apiBase, sessionId, kind);
  const controller = new AbortController();
  const headers = new Headers({ Accept: "text/event-stream" });
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const timeoutHandle = window.setTimeout(() => {
    controller.abort();
  }, timeoutMs);

  const externalAbortHandler = () => {
    controller.abort();
  };

  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", externalAbortHandler, { once: true });
    }
  }

  const parseTerminalEvent = (rawEvent: string): WorkflowTerminalEvent<T> | null => {
    const lines = rawEvent.split(/\r?\n/);
    let eventName = "message";
    const dataLines: string[] = [];

    for (const line of lines) {
      if (!line || line.startsWith(":")) {
        continue;
      }

      const separator = line.indexOf(":");
      const field = separator >= 0 ? line.slice(0, separator) : line;
      const rawValue = separator >= 0 ? line.slice(separator + 1) : "";
      const value = rawValue.startsWith(" ") ? rawValue.slice(1) : rawValue;

      if (field === "event") {
        eventName = value || "message";
      } else if (field === "data") {
        dataLines.push(value);
      }
    }

    if (!dataLines.length || (eventName !== "workflow" && eventName !== "message")) {
      return null;
    }

    let parsed: WorkflowTerminalEvent<T>;
    try {
      parsed = JSON.parse(dataLines.join("\n")) as WorkflowTerminalEvent<T>;
    } catch {
      return null;
    }

    if (!parsed || parsed.session_id !== sessionId || parsed.kind !== kind) {
      return null;
    }
    if (parsed.status !== "complete" && parsed.status !== "error") {
      return null;
    }

    return parsed;
  };

  return fetch(streamUrl, {
    method: "GET",
    headers,
    credentials: "include",
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        throw new Error(
          `Workflow event stream request failed with status ${response.status}.`
        );
      }
      if (!response.body) {
        throw new Error("Workflow event stream has no response body.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split(/\r?\n\r?\n/);
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const terminal = parseTerminalEvent(chunk);
          if (terminal) {
            await reader.cancel();
            return terminal;
          }
        }
      }

      if (buffer.trim()) {
        const terminal = parseTerminalEvent(buffer);
        if (terminal) {
          return terminal;
        }
      }

      throw new Error("Workflow event stream disconnected before completion.");
    })
    .catch((error: any) => {
      if (error?.name === "AbortError") {
        throw new Error("Timed out while waiting for workflow terminal event.");
      }
      throw error;
    })
    .finally(() => {
      if (signal) {
        signal.removeEventListener("abort", externalAbortHandler);
      }
      window.clearTimeout(timeoutHandle);
    });
}
