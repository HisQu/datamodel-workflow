import { waitForWorkflowTerminalEvent } from "./workflowEvents";

class MockEventSource {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;
  static instances: MockEventSource[] = [];

  readyState = MockEventSource.OPEN;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  private listeners: Record<string, Array<(event: MessageEvent<string>) => void>> = {};

  constructor(_url: string, _init?: EventSourceInit) {
    MockEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: EventListenerOrEventListenerObject): void {
    if (!this.listeners[type]) {
      this.listeners[type] = [];
    }
    if (typeof listener === "function") {
      this.listeners[type].push(listener as (event: MessageEvent<string>) => void);
      return;
    }
    this.listeners[type].push((event) => listener.handleEvent(event));
  }

  close(): void {
    this.readyState = MockEventSource.CLOSED;
  }

  emit(type: string, payload: unknown): void {
    const event = { data: JSON.stringify(payload) } as MessageEvent<string>;
    if (type === "message" && this.onmessage) {
      this.onmessage(event);
    }
    (this.listeners[type] || []).forEach((listener) => listener(event));
  }
}

describe("waitForWorkflowTerminalEvent", () => {
  beforeEach(() => {
    MockEventSource.instances = [];
    (global as any).EventSource = MockEventSource;
  });

  it("resolves when a named workflow event reaches terminal status", async () => {
    const pending = waitForWorkflowTerminalEvent<{ success: boolean }>({
      apiBase: "",
      sessionId: "sess-1",
      kind: "ner",
      timeoutMs: 1000,
    });

    const source = MockEventSource.instances[0];
    source.emit("workflow", {
      event_id: "evt-1",
      session_id: "sess-1",
      kind: "ner",
      status: "complete",
      payload: { success: true },
    });

    await expect(pending).resolves.toMatchObject({
      event_id: "evt-1",
      session_id: "sess-1",
      kind: "ner",
      status: "complete",
      payload: { success: true },
    });
    expect(source.readyState).toBe(MockEventSource.CLOSED);
  });

  it("ignores non-matching events before resolving matching terminal event", async () => {
    const pending = waitForWorkflowTerminalEvent<{ success: boolean }>({
      apiBase: "",
      sessionId: "sess-2",
      kind: "ontology",
      timeoutMs: 1000,
    });

    const source = MockEventSource.instances[0];
    source.emit("workflow", {
      event_id: "evt-ignored",
      session_id: "sess-2",
      kind: "ner",
      status: "complete",
      payload: { success: true },
    });
    source.emit("workflow", {
      event_id: "evt-2",
      session_id: "sess-2",
      kind: "ontology",
      status: "error",
      payload: { success: false },
    });

    await expect(pending).resolves.toMatchObject({
      event_id: "evt-2",
      kind: "ontology",
      status: "error",
    });
  });
});

