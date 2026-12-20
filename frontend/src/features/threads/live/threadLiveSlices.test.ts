import { expect, it } from "vitest";
import type { TurnProgressMessage } from "../../../api/threads/liveMessages";
import { ThreadLiveClient } from "./threadLiveClient";

// Spec: M4 P3 (the orchestrator's design, 3 Dec; design note §1: "Progress never reaches the view"). A Run's live state
// comes in three slices that change apart: a turn's progress leaves the entries and the run facts as they were, and
// another turn's progress as it was, so their readers on the Run page are not rendered for it.

const RUN = "0192f0c6-3333-7000-8000-000000000001";
const TURN = "0192f0c6-2222-7000-8000-000000000001";
const OTHER_TURN = "0192f0c6-2222-7000-8000-000000000002";

function openClient() {
  const listeners = new Map<string, ((event: unknown) => void)[]>();
  const socket = {
    readyState: 0,
    addEventListener: (type: string, listener: (event: unknown) => void) => {
      listeners.set(type, [...(listeners.get(type) ?? []), listener]);
    },
    close: () => undefined,
    send: () => undefined,
  };
  const fire = (type: "open" | "message", data?: string) => {
    if (type === "open") socket.readyState = 1;
    for (const listener of listeners.get(type) ?? []) listener({ data });
  };
  const client = new ThreadLiveClient({
    socketUrl: () => "ws://dmw.example.invalid/live",
    readEntries: () => Promise.resolve({ entries: [], lastEntryNumber: 0 }),
    onSessionEnded: () => undefined,
    createSocket: () => socket as unknown as WebSocket,
  });
  client.watch(RUN, 0);
  fire("open");
  return {
    client,
    receive: (message: TurnProgressMessage) => {
      fire("message", JSON.stringify(message));
    },
  };
}

const work = (turnId: string, sequence: number, done: number): TurnProgressMessage => ({
  type: "turn_progress",
  thread_id: RUN,
  turn_id: turnId,
  progress_sequence: sequence,
  events: [{ kind: "work_progress", done, total: 70 }],
});

it("keeps the entries and the run facts when a turn's progress moves", () => {
  const { client, receive } = openClient();
  const entries = client.thread(RUN)?.entries;
  const facts = client.thread(RUN)?.state;

  receive(work(TURN, 1, 3));

  expect(client.thread(RUN)?.progress.get(TURN)?.work).toEqual({ done: 3, total: 70 });
  expect(client.thread(RUN)?.entries).toBe(entries);
  expect(client.thread(RUN)?.state).toBe(facts);
});

it("keeps one turn's progress when another turn's moves", () => {
  const { client, receive } = openClient();
  receive(work(TURN, 1, 3));
  const first = client.thread(RUN)?.progress.get(TURN);

  receive(work(OTHER_TURN, 1, 9));

  expect(client.thread(RUN)?.progress.get(OTHER_TURN)?.work).toEqual({ done: 9, total: 70 });
  expect(client.thread(RUN)?.progress.get(TURN)).toBe(first);
});
