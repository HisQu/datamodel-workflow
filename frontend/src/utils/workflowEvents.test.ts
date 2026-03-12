import { waitForWorkflowTerminalEvent } from "./workflowEvents";
import { TextDecoder } from "util";

function buildSseChunk(payload: unknown, eventName = "workflow"): string {
  return `event: ${eventName}\ndata: ${JSON.stringify(payload)}\n\n`;
}

function createReadableFromChunks(chunks: string[]) {
  let index = 0;

  return {
    getReader: () => ({
      read: async () => {
        if (index >= chunks.length) {
          return { done: true, value: undefined };
        }
        const value = new Uint8Array(Buffer.from(chunks[index], "utf-8"));
        index += 1;
        return { done: false, value };
      },
      cancel: async () => undefined,
    }),
  };
}

describe("waitForWorkflowTerminalEvent", () => {
  beforeEach(() => {
    (global as any).TextDecoder = TextDecoder;
    (global as any).fetch = jest.fn();
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  it("resolves when a workflow terminal event arrives", async () => {
    (global as any).fetch.mockResolvedValue({
      ok: true,
      status: 200,
      body: createReadableFromChunks([
        buildSseChunk({
          event_id: "evt-1",
          session_id: "sess-1",
          kind: "ner",
          status: "complete",
          payload: { success: true },
        }),
      ]),
    });

    await expect(
      waitForWorkflowTerminalEvent<{ success: boolean }>({
        apiBase: "",
        sessionId: "sess-1",
        kind: "ner",
        accessToken: "token-abc",
        timeoutMs: 1000,
      })
    ).resolves.toMatchObject({
      event_id: "evt-1",
      session_id: "sess-1",
      kind: "ner",
      status: "complete",
      payload: { success: true },
    });

    const call = (global as any).fetch.mock.calls[0];
    expect(call[0]).toContain("/api/workflow/events/stream?");
    expect(call[1].headers.get("Authorization")).toBe("Bearer token-abc");
  });

  it("ignores non-matching events before resolving the matching one", async () => {
    (global as any).fetch.mockResolvedValue({
      ok: true,
      status: 200,
      body: createReadableFromChunks([
        buildSseChunk({
          event_id: "evt-ignore",
          session_id: "sess-2",
          kind: "ner",
          status: "complete",
          payload: { success: true },
        }),
        buildSseChunk({
          event_id: "evt-2",
          session_id: "sess-2",
          kind: "ontology",
          status: "error",
          payload: { success: false },
        }),
      ]),
    });

    await expect(
      waitForWorkflowTerminalEvent<{ success: boolean }>({
        apiBase: "",
        sessionId: "sess-2",
        kind: "ontology",
        timeoutMs: 1000,
      })
    ).resolves.toMatchObject({
      event_id: "evt-2",
      session_id: "sess-2",
      kind: "ontology",
      status: "error",
      payload: { success: false },
    });
  });
});
