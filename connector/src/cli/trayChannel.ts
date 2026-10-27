import readline from "node:readline";

import type { PageSection } from "../approvalPage/runningApprovalPage.js";
import type { RuntimeControls, TrayLink } from "../runtime/connectorRuntime.js";
import type { ConnectorStatus } from "../runtime/runtimeStatus.js";

/**
 * `run --tray` (plan CI-4.4): the tray starts the connector and is the only one on the other
 * end of its standard streams, so they are the status interface: no port, no token, and
 * nothing another program on the PC can reach.
 * - stdout: one JSON object per line, `{"kind":"status","status":…}` and
 *   `{"kind":"reply","request":…,"outcome":…}`. Nothing else is written there.
 * - stdin: one request per line: `{"request":"stop"}`, `{"request":"open_page","section":"agents"}`,
 *   `{"request":"check_agents"}`. Its end stops the connector too, so a tray that quits or
 *   crashes never leaves it running.
 */
export class TrayChannel implements TrayLink {
  private controls: RuntimeControls | null = null;

  constructor(private readonly stop: () => void) {
    const lines = readline.createInterface({ input: process.stdin });
    lines.on("line", (line) => { this.handle(line); });
    lines.on("close", () => { this.stop(); });
  }

  publish(status: ConnectorStatus): void {
    this.write({ kind: "status", status });
  }

  attach(controls: RuntimeControls): void {
    this.controls = controls;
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
      case "check_agents":
        this.controls?.checkAgents();
        this.write({ kind: "reply", request: request.request, outcome: this.controls === null ? "not_running" : "started" });
        return;
      case "open_page":
        this.write({ kind: "reply", request: request.request, outcome: this.controls?.openPage(request.section) ?? "not_running" });
        return;
    }
  }

  private write(message: object): void {
    process.stdout.write(`${JSON.stringify(message)}\n`);
  }
}

export type TrayRequest =
  | { readonly request: "stop" }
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
    case "check_agents":
      return { request: "check_agents" };
    case "open_page":
      return fields["section"] === "agents" || fields["section"] === "approvals" ? { request: "open_page", section: fields["section"] } : null;
    default:
      return null;
  }
}
