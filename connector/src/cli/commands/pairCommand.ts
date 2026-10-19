import { spawn } from "node:child_process";
import os from "node:os";

import { parseServerOrigin } from "../../config/serverOrigin.js";
import { serverDataDirectory } from "../../config/paths.js";
import { DeviceAuthorizationClient } from "../../pairing/deviceAuthorizationClient.js";
import { pairDevice } from "../../pairing/pairDevice.js";
import { connectorVersion } from "../../runtime/connectorVersion.js";
import { createCommandContext, UsageError, type CommonFlags } from "../commandContext.js";
import { printLine } from "../terminal.js";

/** `dmw-connector pair <server-url>` (connector.md CN-2). */
export async function pairCommand(serverUrl: string | undefined, flags: CommonFlags & { label?: string | undefined }): Promise<number> {
  if (serverUrl === undefined) throw new UsageError("Usage: dmw-connector pair <server-url> [--label <name>]");
  const context = createCommandContext(flags);
  const origin = parseServerOrigin(serverUrl);
  const outcome = await pairDevice({
    origin,
    client: new DeviceAuthorizationClient(origin, context.configuration.limits.http_request_timeout_seconds * 1000),
    deviceKeys: context.deviceKeys,
    serverDirectory: serverDataDirectory(context.paths.dataDirectory, origin),
    connectorVersion,
    label: flags.label ?? `${os.hostname()} connector`.slice(0, 80),
    interaction: {
      showUserCode: (authorization, keyFingerprint) => {
        printLine(`Approve this PC in the browser where you are logged in to ${origin}.`);
        printLine(`Code: ${authorization.user_code}`);
        printLine(`Key fingerprint: ${keyFingerprint} (the page shows the same)`);
        printLine(`Page: ${authorization.verification_uri_complete}`);
        printLine("Approve only a code you started yourself.");
        // Only a page of the server being paired is opened; anything else is just shown.
        if (sameOrigin(authorization.verification_uri_complete, origin)) openInBrowser(authorization.verification_uri_complete);
      },
    },
  });
  switch (outcome.kind) {
    case "paired":
      context.logger.log("info", "paired", { connector_id: outcome.record.connector_id });
      printLine(`Paired. Connector ID ${outcome.record.connector_id}.`);
      if (!context.configuration.servers.some((server) => parseServerOrigin(server.origin) === origin)) {
        printLine(`Add this to ${context.paths.configurationFile}:`);
        printLine(`[[servers]]\norigin = "${origin}"`);
      }
      return 0;
    case "denied":
      printLine("The pairing was denied in the browser.");
      return 1;
    case "expired":
      printLine("The code expired before it was approved. Run pair again.");
      return 1;
  }
}

function sameOrigin(url: string, origin: string): boolean {
  try {
    return new URL(url).origin.toLowerCase() === origin;
  } catch {
    return false;
  }
}

function openInBrowser(url: string): void {
  const [command, args] =
    process.platform === "win32"
      ? ["rundll32", ["url.dll,FileProtocolHandler", url]]
      : process.platform === "darwin"
        ? ["open", [url]]
        : ["xdg-open", [url]];
  const child = spawn(command, args, { stdio: "ignore", detached: true });
  child.on("error", () => undefined);
  child.unref();
}
