import os from "node:os";

import { applySetupChoices, setupChoicesOf } from "../../agentPrograms/programSetup.js";
import { openInBrowser } from "../../approvalPage/pageAddress.js";
import { ConfigurationWriter } from "../../config/configurationWriter.js";
import type { ToolApprovalPageConfiguration } from "../../config/generated/connectorConfiguration.js";
import { ConfigurationError } from "../../config/loadConfiguration.js";
import { parseServerOrigin } from "../../config/serverOrigin.js";
import { serverDataDirectory } from "../../config/paths.js";
import { writeActiveServer } from "../../identity/pairingRecord.js";
import { DeviceAuthorizationClient } from "../../pairing/deviceAuthorizationClient.js";
import { pairDevice, type ConnectorLockAttempt } from "../../pairing/pairDevice.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { ConnectorAlreadyRunningError, ProcessLock } from "../../runtime/processLock.js";
import { createCommandContext, UsageError, type CommonFlags } from "../commandContext.js";
import { printLine, readPipedLine } from "../terminal.js";

const usage = "Usage: dmw-connector pair <server-url> [--label <name>] [--no-browser] [--program <agent>=bundled|own]... [--ticket-stdin [--look-up]] [--if-not-paired] [--no-run-hint]";

/** EX_TEMPFAIL (sysexits.h): the connector for the server runs; pairing works once it stopped. */
const pairBusyExitCode = 75;

/**
 * `dmw-connector pair <server-url>` (connector.md CN-2). With `--program <agent>=bundled|own`,
 * the setup's answers (the tray asks them): written once the PC is paired, so a chosen
 * bundled program downloads when the connector runs. With `--ticket-stdin`, the "Connect
 * this PC" link's ticket comes on the first line of input (F122): `--look-up` prints the
 * account it pairs with as JSON, for the tray to show before the person connects; without
 * it, the ticket approves the pairing. With `--if-not-paired`, a pairing that still counts
 * (`readLocalPairing`) stays as it is and exits 0: the install script runs again to upgrade
 * (docs/connector-release.md RE-7); a revoked or refused one, or one whose key isn't the
 * record's, pairs again. While the connector for the server runs, a pairing that would change
 * exits 75 and changes nothing. With `--no-run-hint`, it doesn't say how to start the
 * connector: its caller starts it, as the install script's service does.
 */
export async function pairCommand(
  serverUrl: string | undefined,
  flags: CommonFlags & {
    label?: string | undefined;
    noBrowser?: boolean | undefined;
    programs?: readonly string[] | undefined;
    ticketStdin?: boolean | undefined;
    lookUp?: boolean | undefined;
    ifNotPaired?: boolean | undefined;
    noRunHint?: boolean | undefined;
  },
): Promise<number> {
  if (serverUrl === undefined || (flags.lookUp === true && flags.ticketStdin !== true)) throw new UsageError(usage);
  const context = createCommandContext(flags);
  const origin = parseServerOrigin(serverUrl);
  const client = new DeviceAuthorizationClient(origin, context.configuration.limits.http_request_timeout_seconds * 1000);
  const pairingTicket = flags.ticketStdin === true ? await readPipedLine() : undefined;
  if (pairingTicket === "") throw new UsageError("--ticket-stdin reads the pairing ticket from the first line of input; it was empty.");
  if (flags.lookUp === true && pairingTicket !== undefined) {
    printLine(JSON.stringify({ account: await client.lookUpTicket(pairingTicket) }));
    return 0;
  }
  const programs = setupChoicesOf(context.configuration, flags.programs ?? []);
  const serverDirectory = serverDataDirectory(context.paths.dataDirectory, origin);
  const outcome = await pairDevice({
    origin,
    client,
    deviceKeys: context.deviceKeys,
    serverDirectory,
    keepCurrentPairing: flags.ifNotPaired === true,
    takeConnectorLock: () => connectorLockOf(serverDirectory),
    connectorVersion,
    // A PC is named after its computer (F78); the person may rename it with --label.
    label: flags.label ?? os.hostname().slice(0, 80),
    pairingTicket,
    interaction: {
      ticketRefused: () => { printLine("The link to connect this PC is no longer valid. Approve this PC in the browser instead."); },
      showUserCode: (authorization, keyFingerprint) => {
        printLine(`Approve this PC in the browser where you are logged in to ${origin}.`);
        printLine(`Code: ${authorization.user_code}`);
        printLine(`Key fingerprint: ${keyFingerprint} (the page shows the same)`);
        printLine(`Page: ${authorization.verification_uri_complete}`);
        printLine("Approve only a code you started yourself.");
        const page = pairingPageToOpen(authorization.verification_uri_complete, origin, {
          noBrowser: flags.noBrowser === true,
          openBrowser: context.configuration.tool_consent.page.open_browser,
        });
        if (page !== null) void openInBrowser(page);
      },
    },
  });
  switch (outcome.kind) {
    case "already_paired":
      printLine(`Already paired with ${origin} as ${outcome.record.connector_id}.`);
      return 0;
    case "busy":
      printLine(`The connector for ${origin} is running${outcome.processId === null ? "" : ` (process ${String(outcome.processId)})`}. Stop it, then pair again.`);
      return pairBusyExitCode;
    case "paired":
      context.logger.log("info", "paired", { server: origin, connector_id: outcome.record.connector_id });
      printLine(`Paired. Connector ID ${outcome.record.connector_id}.`);
      // The connector records its own server (F57): nothing to add by hand.
      if (new ConfigurationWriter(context.paths.configurationFile).addServer(origin) === "changed") {
        printLine(`Saved ${origin} in ${context.paths.configurationFile}.`);
      }
      // The server just paired is the one commands serve from now on (F118).
      writeActiveServer(context.paths.dataDirectory, origin);
      try {
        applySetupChoices(context.paths.configurationFile, programs);
      } catch (error) {
        // The PC is paired either way; the programs can still be chosen on its page.
        if (!(error instanceof ConfigurationError)) throw error;
        printLine(`The agent programs were not saved: ${error.message}. Choose them on this PC's page.`);
      }
      if (flags.noRunHint !== true) printLine(`Start it with: dmw-connector run --server ${origin}`);
      return 0;
    case "denied":
      printLine("The pairing was denied in the browser.");
      return 1;
    case "expired":
      printLine("The code expired before it was approved. Run pair again.");
      return 1;
  }
}

/** The running connector's lock for its server folder, as pairing takes it. */
function connectorLockOf(serverDirectory: string): ConnectorLockAttempt {
  try {
    const lock = ProcessLock.acquire(serverDirectory);
    return { kind: "taken", release: () => { lock.release(); } };
  } catch (error) {
    if (error instanceof ConnectorAlreadyRunningError) return { kind: "busy", processId: error.processId };
    throw error;
  }
}

/**
 * The consent page `pair` opens in the default browser, or `null` to only print it: with
 * `--no-browser`, with `[tool_consent.page] open_browser = "never"`, and for a page of any
 * other server than the one being paired. The page it opens carries `on_this_pc=1`: that
 * browser is on this PC, so approving there marks it so (W-06). The printed link doesn't, as
 * it may be opened anywhere.
 */
export function pairingPageToOpen(
  page: string,
  origin: string,
  options: { readonly noBrowser: boolean; readonly openBrowser: ToolApprovalPageConfiguration["open_browser"] },
): string | null {
  if (options.noBrowser || options.openBrowser === "never" || !sameOrigin(page, origin)) return null;
  const opened = new URL(page);
  opened.searchParams.set("on_this_pc", "1");
  return opened.toString();
}

function sameOrigin(url: string, origin: string): boolean {
  return URL.canParse(url) && new URL(url).origin.toLowerCase() === origin;
}
