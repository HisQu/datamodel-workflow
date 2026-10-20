import readline from "node:readline";
import type { Readable, Writable } from "node:stream";

import { silentLogger, type Logger } from "../logging/logger.js";
import { createJsonSchemaValidator } from "../validation/jsonSchemaValidator.js";
import { gtaResponseSchemas, gtaEventSchema, gtaErrorSchema } from "./generated/runtimeSchemas.js";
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

const responseValidators = new Map(Object.entries(gtaResponseSchemas).map(([method, schema]) => [method, createJsonSchemaValidator<unknown>(schema, { applyDefaults: false })]));
const eventValidator = createJsonSchemaValidator<unknown>(gtaEventSchema, { applyDefaults: false });
const errorValidator = createJsonSchemaValidator<GtaErrorData>(gtaErrorSchema, { applyDefaults: false });

/** Invalid input closes the connection without including any wire payload in diagnostics. */
export class JsonRpcProtocolError extends Error {}

/** The other side went away before it answered. */
class JsonRpcClosedError extends Error {}

interface PendingRequest {
  readonly method: string;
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
    private readonly logger: Logger = silentLogger,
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
      this.pending.set(id, { method, resolve, reject });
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
    if (this.closed !== null) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch {
      this.protocolFailure();
      return;
    }
    if (!isRecord(parsed) || parsed["jsonrpc"] !== "2.0") {
      this.protocolFailure();
      return;
    }
    const id = parsed["id"];
    if (id === undefined && typeof parsed["method"] === "string") {
      const params = parsed["params"];
      if ("result" in parsed || "error" in parsed ||
          (params !== undefined && !isRecord(params) && !Array.isArray(params)) ||
          (parsed["method"] === "completion.event" && !eventValidator.check(params).valid)) {
        this.protocolFailure();
        return;
      }
      this.listeners.get(parsed["method"])?.(params);
      return;
    }
    if (typeof id !== "number" || !Number.isSafeInteger(id) || "method" in parsed ||
        (("result" in parsed) === ("error" in parsed))) {
      this.protocolFailure();
      return;
    }
    const error = parsed["error"];
    if ("error" in parsed && (!isRecord(error) || !Number.isInteger(error["code"]) ||
        typeof error["message"] !== "string" ||
        (error["data"] !== undefined && error["data"] !== null && !errorValidator.check(error["data"]).valid))) {
      this.protocolFailure();
      return;
    }
    const request = this.pending.get(id);
    if (request === undefined) return; // A reply to an already retired request.
    if ("result" in parsed && responseValidators.get(request.method)?.check(parsed["result"]).valid === false) {
      this.protocolFailure();
      return;
    }
    this.pending.delete(id);
    if (isRecord(error)) {
      request.reject(new JsonRpcError(error["code"] as number, error["message"] as string, (error["data"] ?? null) as GtaErrorData | null));
    } else {
      request.resolve(parsed["result"]);
    }
  }

  private protocolFailure(): void {
    this.logger.log("warn", "gta_protocol_invalid", { code: "invalid_json_rpc" });
    this.close(new JsonRpcProtocolError("GTA sent an invalid protocol message."));
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
