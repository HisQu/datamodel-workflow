import os from "node:os";

import { applySetupChoices, setupChoicesOf } from "../../agentPrograms/programSetup.js";
import { openInBrowser } from "../../approvalPage/pageAddress.js";
import { ConfigurationWriter } from "../../config/configurationWriter.js";
import type { ToolApprovalPageConfiguration } from "../../config/generated/connectorConfiguration.js";
import { ConfigurationError } from "../../config/loadConfiguration.js";
import { parseServerOrigin } from "../../config/serverOrigin.js";
import { serverDataDirectory } from "../../config/paths.js";
import { readPairingEndReason, readPairingRecord, writeActiveServer } from "../../identity/pairingRecord.js";
import { DeviceAuthorizationClient } from "../../pairing/deviceAuthorizationClient.js";
import { pairDevice } from "../../pairing/pairDevice.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { createCommandContext, UsageError, type CommonFlags } from "../commandContext.js";
import { printLine, readPipedLine } from "../terminal.js";

const usage = "Usage: dmw-connector pair <server-url> [--label <name>] [--no-browser] [--program <agent>=bundled|own]... [--ticket-stdin [--look-up]] [--if-not-paired] [--no-run-hint]";

/**
 * `dmw-connector pair <server-url>` (connector.md CN-2). With `--program <agent>=bundled|own`,
 * the setup's answers (the tray asks them): written once the PC is paired, so a chosen
 * bundled program downloads when the connector runs. With `--ticket-stdin`, the "Connect
 * this PC" link's ticket comes on the first line of input (F122): `--look-up` prints the
 * account it pairs with as JSON, for the tray to show before the person connects; without
 * it, the ticket approves the pairing. With `--if-not-paired`, a PC that holds a pairing and
 * its key for that server already stays as it is, unless the server ended it (#233): the install script runs again to upgrade
 * (docs/connector-release.md RE-7). With `--no-run-hint`, it doesn't say how to start the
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
  // The keychain is read before a code is shown: a PC without one can't keep the key (Q-48),
  // so it stops here, not after the person approved it.
  const heldKey = context.deviceKeys.read(origin) !== null;
  const serverDirectory = serverDataDirectory(context.paths.dataDirectory, origin);
  const pairing = readPairingRecord(serverDirectory);
  // A pairing the server ended (as `run` recorded it) is no pairing: this PC pairs again (#233).
  const ended = readPairingEndReason(serverDirectory, pairing?.connector_id ?? null);
  if (flags.ifNotPaired === true && heldKey && pairing?.server_origin === origin && ended === null) {
    printLine(`Already paired with ${origin} as ${pairing.connector_id}.`);
    // As a new pairing does (F118): the service's `run`, started next without --server, serves
    // this server, so a refusal it meets is this pairing's, and pairing again recovers it (#233).
    writeActiveServer(context.paths.dataDirectory, origin);
    return 0;
  }
  if (flags.ifNotPaired === true && ended !== null) printLine(`The server ended this PC's pairing (${ended === "revoked" ? "revoked in the web app" : "it no longer knows this PC"}); pairing again.`);
  const programs = setupChoicesOf(context.configuration, flags.programs ?? []);
  const outcome = await pairDevice({
    origin,
    client,
    deviceKeys: context.deviceKeys,
    serverDirectory,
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
