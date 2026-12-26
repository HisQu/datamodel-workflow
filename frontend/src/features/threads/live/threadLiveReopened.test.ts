import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ThreadLiveClient } from "./threadLiveClient";

// Spec: F164 item 3 (decided 4 Nov 14:30): "the Run page tells an open tab that a newer version is deployed and offers
// to reload"; the brief: notice it through the live socket's reconnect. A deploy restarts the server, so the socket that
// was open drops and the client opens a new one: that moment is reported once. The first open, and a socket closed on
// purpose because nothing is watched any more, are no reconnect.

interface FakeSocket {
  readyState: number;
  readonly fire: (type: "open" | "close" | "message", init?: { code?: number; data?: string }) => void;
}

function sockets() {
  const made: FakeSocket[] = [];
  const createSocket = () => {
    const listeners = new Map<string, ((event: unknown) => void)[]>();
    const socket: FakeSocket & Pick<WebSocket, "addEventListener" | "close" | "send"> = {
      readyState: 0,
      addEventListener: ((type: string, listener: (event: unknown) => void) => {
        listeners.set(type, [...(listeners.get(type) ?? []), listener]);
      }) as WebSocket["addEventListener"],
      close: () => {
        socket.readyState = 3;
      },
      send: () => undefined,
      fire: (type, init) => {
        if (type !== "message") socket.readyState = type === "open" ? 1 : 3;
        const event = type === "close" ? { code: init?.code ?? 1006 } : type === "message" ? { data: init?.data } : {};
        for (const listener of listeners.get(type) ?? []) listener(event);
      },
    };
    made.push(socket);
    return socket as unknown as WebSocket;
  };
  return { made, createSocket };
}

function client(
  createSocket: (url: string) => WebSocket,
  onReopened: () => void,
  onUnreadableMessage?: () => void,
): ThreadLiveClient {
  return new ThreadLiveClient({
    socketUrl: () => "ws://dmw.example.invalid/live",
    readEntries: () => Promise.resolve({ entries: [], lastEntryNumber: 0 }),
    onSessionEnded: () => undefined,
    onReopened,
    onUnreadableMessage,
    createSocket,
  });
}

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

it("reports once when the socket opens again after the open one dropped, as after a server restart", () => {
  const { made, createSocket } = sockets();
  const onReopened = vi.fn();
  const live = client(createSocket, onReopened);
  live.watch("run-1", 0);
  made[0]?.fire("open");
  expect(onReopened).not.toHaveBeenCalled();

  made[0]?.fire("close", { code: 1012 });
  vi.advanceTimersByTime(60_000);
  expect(made).toHaveLength(2);
  made[1]?.fire("open");
  expect(onReopened).toHaveBeenCalledTimes(1);
  live.dispose();
});

it("reports no reconnect for a socket closed on purpose and opened again when a Run is watched again", () => {
  const { made, createSocket } = sockets();
  const onReopened = vi.fn();
  const live = client(createSocket, onReopened);
  const unwatch = live.watch("run-1", 0);
  made[0]?.fire("open");
  unwatch();
  live.watch("run-1", 0);
  made.at(-1)?.fire("open");
  expect(made.length).toBeGreaterThan(1);
  expect(onReopened).not.toHaveBeenCalled();
  live.dispose();
});

// Spec: F89: a tab left open across a deploy offers a reload instead of failing on answers it can no longer read.
// Sol's round of 17 Nov, P2: the live socket dropped a message its build's schema rejects (a newer server's extra field)
// without that look. A message this build cannot read asks for a newer build; it is still ignored.
it("looks for a newer build when a live message breaks this build's schema", () => {
  const { made, createSocket } = sockets();
  const onUnreadableMessage = vi.fn();
  const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined);
  const live = client(createSocket, () => undefined, onUnreadableMessage);
  live.watch("run-1", 0);
  made[0]?.fire("open");
  made[0]?.fire("message", {
    data: JSON.stringify({ type: "thread_state", thread_id: "run-1", field_of_a_newer_build: true }),
  });
  expect(onUnreadableMessage).toHaveBeenCalledTimes(1);
  live.dispose();
  quiet.mockRestore();
});

// Spec: what the person may no longer see never stays, so the list of a project the server refuses is told apart from
// one it could not follow for another reason, such as too many subscriptions on the connection.
it.each([
  { code: "resource_not_found", status: 404, delivery: "refused" },
  { code: "content_limit_exceeded", status: 413, delivery: "failed" },
])("says that following a project's Runs is $delivery on $code", ({ code, status, delivery }) => {
  const { made, createSocket } = sockets();
  const live = client(createSocket, () => undefined);
  live.watchProject("project", 50);
  made[0]?.fire("open");
  const problem = {
    type: `urn:dmw:error:${code}`,
    title: "Fictional",
    status,
    detail: "",
    instance: "",
    code,
    request_id: "",
    details: {},
  };
  made[0]?.fire("message", {
    data: JSON.stringify({ type: "error", thread_id: null, project_id: "project", problem }),
  });
  expect(live.project("project")?.delivery).toBe(delivery);
  live.dispose();
});
