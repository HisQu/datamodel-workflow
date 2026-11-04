import readline from "node:readline";

import type { PageSection } from "../protocol/messages.js";
import type { RuntimeControls, TrayLink } from "../runtime/connectorRuntime.js";
import type { ConnectorStatus } from "../runtime/runtimeStatus.js";

/**
 * `run --tray` (plan CI-4.4): the tray starts the connector and is the only one on the other
 * end of its standard streams, so they are the status interface: no port, no token, and
 * nothing another program on the PC can reach.
 * - stdout: one JSON object per line, `{"kind":"status","status":…}`,
 *   `{"kind":"reply","request":…,"outcome":…}` and `{"kind":"install_update"}` (the owner chose
 *   Update on the Connectors page, F159). Nothing else is written there.
 * - stdin: one request per line: `{"request":"stop"}`, `{"request":"stop_when_idle"}` (before an
 *   update: no turn is cancelled), `{"request":"open_page","section":"agents"}`,
 *   `{"request":"check_agents"}`. Its end stops the connector too, so a tray that quits or
 *   crashes never leaves it running.
 */
export class TrayChannel implements TrayLink {
  private controls: RuntimeControls | null = null;
  /** A page asked for before the connector could open it, such as the link that started the tray. */
  private pendingPage: PageSection | null = null;
  private readonly lines: readline.Interface;

  constructor(private readonly stop: () => void) {
    this.lines = readline.createInterface({ input: process.stdin });
    this.lines.on("line", (line) => { this.handle(line); });
    this.lines.on("close", () => { this.stop(); });
  }

  /** Stops reading stdin, so a connector that is done exits. */
  close(): void {
    this.lines.removeAllListeners("close");
    this.lines.close();
    process.stdin.unref();
  }

  publish(status: ConnectorStatus): void {
    this.write({ kind: "status", status });
  }

  installUpdate(): void {
    this.write({ kind: "install_update" });
  }

  attach(controls: RuntimeControls): void {
    this.controls = controls;
    if (this.pendingPage !== null) {
      const section = this.pendingPage;
      this.pendingPage = null;
      this.replyToOpenPage(controls, section);
    }
  }

  private handle(line: string): void {
    const request = parseTrayRequest(line);
    if (request === null) {
      this.write({ kind: "reply", request: "unknown", outcome: "refused" });
      return;
    }
    switch (request.request) {
      case "stop":
        this.stop();
        return;
      case "stop_when_idle":
        if (this.controls === null) this.stop();
        else this.controls.stopWhenIdle();
        return;
      case "check_agents":
        this.controls?.checkAgents();
        this.write({ kind: "reply", request: request.request, outcome: this.controls === null ? "not_running" : "started" });
        return;
      case "open_page":
        // Asked while the connector still starts: opened once it can.
        if (this.controls === null) this.pendingPage = request.section;
        else this.replyToOpenPage(this.controls, request.section);
        return;
    }
  }

  private replyToOpenPage(controls: RuntimeControls, section: PageSection): void {
    void controls.openPage(section).then((outcome) => { this.write({ kind: "reply", request: "open_page", outcome }); });
  }

  private write(message: object): void {
    process.stdout.write(`${JSON.stringify(message)}\n`);
  }
}

export type TrayRequest =
  | { readonly request: "stop" }
  | { readonly request: "stop_when_idle" }
  | { readonly request: "check_agents" }
  | { readonly request: "open_page"; readonly section: PageSection };

/** One line from the tray, or `null` for anything else. */
export function parseTrayRequest(line: string): TrayRequest | null {
  let value: unknown;
  try {
    value = JSON.parse(line);
  } catch {
    return null;
  }
  if (value === null || typeof value !== "object") return null;
  const fields = value as Record<string, unknown>;
  switch (fields["request"]) {
    case "stop":
      return { request: "stop" };
    case "stop_when_idle":
      return { request: "stop_when_idle" };
    case "check_agents":
      return { request: "check_agents" };
    case "open_page":
      return fields["section"] === "agents" || fields["section"] === "approvals" || fields["section"] === "keys" ? { request: "open_page", section: fields["section"] } : null;
    default:
      return null;
  }
}
