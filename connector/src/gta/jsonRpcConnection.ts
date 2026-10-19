import readline from "node:readline";
import type { Readable, Writable } from "node:stream";

import type { GtaErrorData } from "./gtaContract.js";

/** A JSON-RPC error answer. `data` is GTA's `ErrorData`: a stable code and non-secret facts only. */
export class JsonRpcError extends Error {
  constructor(
    readonly code: number,
    message: string,
    readonly data: GtaErrorData | null,
  ) {
    super(message);
  }

  get gtaCode(): string | null {
    return this.data?.gta_code ?? null;
  }
}

/** The other side went away before it answered. */
class JsonRpcClosedError extends Error {}

interface PendingRequest {
  readonly resolve: (result: unknown) => void;
  readonly reject: (error: Error) => void;
}

type NotificationListener = (params: unknown) => void;

/**
 * JSON-RPC 2.0 over newline-delimited JSON, one message per line, as GTA and ACP frame it.
 * The connector only sends requests; the other side answers them and sends notifications.
 */
export class JsonRpcConnection {
  private nextId = 1;
  private closed: Error | null = null;
  private readonly pending = new Map<number, PendingRequest>();
  private readonly listeners = new Map<string, NotificationListener>();

  constructor(
    private readonly output: Writable,
    input: Readable,
  ) {
    const lines = readline.createInterface({ input, crlfDelay: Infinity });
    lines.on("line", (line) => { this.receive(line); });
    lines.on("close", () => { this.close(new JsonRpcClosedError("The connection closed.")); });
  }

  /** Sends a request; `id` is known at once, so a caller can name it in a cancellation. */
  request(method: string, params: object): { readonly id: number; readonly result: Promise<unknown> } {
    const id = this.nextId++;
    const result = new Promise<unknown>((resolve, reject) => {
      if (this.closed !== null) {
        reject(this.closed);
        return;
      }
      this.pending.set(id, { resolve, reject });
      this.output.write(`${JSON.stringify({ jsonrpc: "2.0", id, method, params })}\n`);
    });
    return { id, result };
  }

  onNotification(method: string, listener: NotificationListener): void {
    this.listeners.set(method, listener);
  }

  /** Every request still waiting fails with `error`. */
  close(error: Error): void {
    if (this.closed !== null) return;
    this.closed = error;
    for (const request of this.pending.values()) request.reject(error);
    this.pending.clear();
  }

  private receive(line: string): void {
    if (line.trim() === "") return;
    let message: Record<string, unknown>;
    try {
      message = JSON.parse(line) as Record<string, unknown>;
    } catch {
      return;
    }
    const id = message["id"];
    if (typeof id === "number" && this.pending.has(id)) {
      const request = this.pending.get(id);
      this.pending.delete(id);
      const error = message["error"] as { code?: unknown; message?: unknown; data?: unknown } | null | undefined;
      if (error !== undefined && error !== null) {
        const text = typeof error.message === "string" ? error.message : "error";
        request?.reject(new JsonRpcError(Number(error.code), text, (error.data ?? null) as GtaErrorData | null));
      } else {
        request?.resolve(message["result"]);
      }
      return;
    }
    if (typeof message["method"] === "string" && id === undefined) this.listeners.get(message["method"])?.(message["params"]);
  }
}
