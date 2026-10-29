import fs from "node:fs";
import path from "node:path";

import { redactValue } from "./redaction.js";

export type LogLevel = "debug" | "info" | "warn" | "error";

/**
 * Structured fields of one log line. Only facts allowed by connector.md CN-13 go here:
 * message types, IDs, durations, sizes, statuses, error codes, agent and model names.
 * Never keys, tokens, prompts, agent output, tool arguments or local paths.
 */
export type LogFields = Readonly<Record<string, string | number | boolean | null | undefined>>;

export interface Logger {
  log(level: LogLevel, event: string, fields?: LogFields): void;
  child(fields: LogFields): Logger;
}

export interface LogSink {
  write(line: string): void;
}

export class StructuredLogger implements Logger {
  constructor(
    private readonly sink: LogSink,
    private readonly baseFields: LogFields = {},
    private readonly now: () => Date = () => new Date(),
  ) {}

  log(level: LogLevel, event: string, fields: LogFields = {}): void {
    const record = redactValue({ at: this.now().toISOString(), level, event, ...this.baseFields, ...fields });
    this.sink.write(`${JSON.stringify(record)}\n`);
  }

  child(fields: LogFields): Logger {
    return new StructuredLogger(this.sink, { ...this.baseFields, ...fields }, this.now);
  }
}

/** Rotating JSON-lines file in the connector's data folder. */
export class RotatingFileSink implements LogSink {
  private currentBytes: number;

  constructor(
    private readonly filePath: string,
    private readonly maximumFileBytes: number,
    private readonly filesKept: number,
  ) {
    fs.mkdirSync(path.dirname(filePath), { recursive: true });
    this.currentBytes = fs.existsSync(filePath) ? fs.statSync(filePath).size : 0;
  }

  write(line: string): void {
    const lineBytes = Buffer.byteLength(line, "utf8");
    if (this.currentBytes + lineBytes > this.maximumFileBytes) this.rotate();
    fs.appendFileSync(this.filePath, line, "utf8");
    this.currentBytes += lineBytes;
  }

  private rotate(): void {
    for (let index = this.filesKept - 1; index >= 1; index -= 1) {
      const older = `${this.filePath}.${index}`;
      if (!fs.existsSync(older)) continue;
      if (index + 1 >= this.filesKept) fs.rmSync(older, { force: true });
      else fs.renameSync(older, `${this.filePath}.${index + 1}`);
    }
    if (fs.existsSync(this.filePath)) {
      if (this.filesKept > 1) fs.renameSync(this.filePath, `${this.filePath}.1`);
      else fs.rmSync(this.filePath, { force: true });
    }
    this.currentBytes = 0;
  }
}

export const silentLogger: Logger = {
  log: () => undefined,
  child: () => silentLogger,
};

/** The last stop for this server, until it paired again. Reads the existing lifecycle log;
 * no second pairing state is stored. Newest file and newest line first, including rotation. */
export function lastConnectorStop(logDirectory: string, filesKept: number, origin: string, connectorId: string | null): string | null {
  for (let index = 0; index < filesKept; index += 1) {
    const file = path.join(logDirectory, index === 0 ? "connector.jsonl" : `connector.jsonl.${String(index)}`);
    if (!fs.existsSync(file)) continue;
    for (const line of fs.readFileSync(file, "utf8").split("\n").reverse()) {
      let value: unknown;
      try {
        value = JSON.parse(line) as unknown;
      } catch {
        // A process may have stopped while writing its last line.
        continue;
      }
      if (value === null || typeof value !== "object") continue;
      const record = value as Record<string, unknown>;
      if (record["event"] === "paired" && connectorId !== null && record["connector_id"] === connectorId) return null;
      if (record["server"] !== origin) continue;
      if (record["event"] === "pairing_forgotten" || (record["event"] === "paired" && connectorId === null)) return null;
      if (record["event"] === "connector_stopping" && typeof record["reason"] === "string") {
        if (connectorId !== null && typeof record["connector_id"] === "string" && record["connector_id"] !== connectorId) continue;
        return record["reason"];
      }
    }
  }
  return null;
}
