import type { BrowserToServerMessage } from "../../../api/threads/liveMessages";

/** One socket the live client opened: what it sent, and the browser's events, which the test fires by hand. */
export interface FakeSocket {
  readyState: number;
  readonly sent: BrowserToServerMessage[];
  readonly fire: (type: "open" | "close" | "message", init?: { code?: number; data?: string }) => void;
}

/** The sockets the live client opens, in order; `answer` is called with each message sent over one. */
export function fakeSockets(answer?: (socket: FakeSocket, message: BrowserToServerMessage) => void) {
  const made: FakeSocket[] = [];
  const createSocket = (): WebSocket => {
    const listeners = new Map<string, ((event: unknown) => void)[]>();
    const socket: FakeSocket & Pick<WebSocket, "addEventListener" | "close" | "send"> = {
      readyState: 0,
      sent: [],
      addEventListener: ((type: string, listener: (event: unknown) => void) => {
        listeners.set(type, [...(listeners.get(type) ?? []), listener]);
      }) as WebSocket["addEventListener"],
      close: () => {
        socket.readyState = 3;
      },
      send: (data) => {
        const message = JSON.parse(data as string) as BrowserToServerMessage;
        socket.sent.push(message);
        // As over a network: never before the client's `send` has returned.
        queueMicrotask(() => answer?.(socket, message));
      },
      fire: (type, init) => {
        if (type !== "message") socket.readyState = type === "open" ? 1 : 3;
        const event = type === "close" ? { code: init?.code ?? 1006 } : type === "message" ? { data: init?.data } : {};
        for (const listener of listeners.get(type) ?? []) listener(event);
      },
    };
    made.push(socket);
    const opened: Pick<WebSocket, "addEventListener" | "close" | "send"> = socket;
    return opened as WebSocket;
  };
  return { made, createSocket };
}

/** The server's error message about one subscription, a project's or a Run's. */
export function liveError(
  subscription: { readonly project_id: string } | { readonly thread_id: string },
  code: string,
  status: number,
): string {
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
  return JSON.stringify({ type: "error", thread_id: null, project_id: null, ...subscription, problem });
}
