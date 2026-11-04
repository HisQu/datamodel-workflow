import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ThreadLiveClient } from "./threadLiveClient";

// Spec: F164 item 3 (decided 4 Nov 14:30): "the Run page tells an open tab that a newer version is deployed and offers
// to reload"; the brief: notice it through the live socket's reconnect. A deploy restarts the server, so the socket that
// was open drops and the client opens a new one: that moment is reported once. The first open, and a socket closed on
// purpose because nothing is watched any more, are no reconnect.

interface FakeSocket {
  readyState: number;
  readonly fire: (type: "open" | "close", init?: { code: number }) => void;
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
      close: () => { socket.readyState = 3; },
      send: () => undefined,
      fire: (type, init) => {
        socket.readyState = type === "open" ? 1 : 3;
        for (const listener of listeners.get(type) ?? []) listener(type === "close" ? { code: init?.code ?? 1006 } : {});
      },
    };
    made.push(socket);
    return socket as unknown as WebSocket;
  };
  return { made, createSocket };
}

function client(createSocket: (url: string) => WebSocket, onReopened: () => void): ThreadLiveClient {
  return new ThreadLiveClient({
    socketUrl: "ws://dmw.example.invalid/live",
    readEntries: () => Promise.resolve({ entries: [], lastEntryNumber: 0 }),
    onSessionEnded: () => undefined,
    onReopened,
    createSocket,
  });
}

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); });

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
