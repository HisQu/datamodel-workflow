// The one place that knows the WebSocket API (Node's built-in client, NFR-12).

export interface HubSocketHandlers {
  onText(text: string): void;
  onBinary(): void;
  onClose(code: number): void;
}

/** One open connection to the server's connector hub. */
export interface HubSocket {
  send(text: string): void;
  close(code: number, reason: string): void;
}

export type HubSocketFactory = (url: string, subprotocol: string, handlers: HubSocketHandlers) => Promise<HubSocket>;

/** Opens a WebSocket with the protocol's subprotocol; resolves once it is open. */
export const openWebSocket: HubSocketFactory = (url, subprotocol, handlers) =>
  new Promise((resolve, reject) => {
    const socket = new WebSocket(url, subprotocol);
    let opened = false;
    socket.addEventListener("open", () => {
      if (socket.protocol !== subprotocol) {
        socket.close(1002, "subprotocol not agreed");
        reject(new Error("The server did not agree to the connector subprotocol."));
        return;
      }
      opened = true;
      resolve({
        send: (text) => { socket.send(text); },
        close: (code, reason) => { socket.close(code, reason); },
      });
    });
    socket.addEventListener("message", (event: MessageEvent) => {
      if (typeof event.data === "string") handlers.onText(event.data);
      else handlers.onBinary();
    });
    socket.addEventListener("close", (event: CloseEvent) => {
      if (!opened) reject(new Error(`The connection closed before it opened (${event.code}).`));
      else handlers.onClose(event.code);
    });
    socket.addEventListener("error", () => {
      if (!opened) reject(new Error("The connection could not be opened."));
    });
  });
