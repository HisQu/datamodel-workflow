import { parseArgs } from "node:util";

import { SetupChoiceError } from "../agentPrograms/programSetup.js";
import { connectorVersion } from "../config/connectorVersion.js";
import { ConfigurationError } from "../config/loadConfiguration.js";
import { ServerOriginError } from "../config/serverOrigin.js";
import { runStdioBridge } from "../mcp/stdioBridge.js";
import { PairingRequestError } from "../pairing/deviceAuthorizationClient.js";
import { NoDeviceKeyError } from "../runtime/connectorRuntime.js";
import { ConnectorAlreadyRunningError } from "../runtime/processLock.js";
import { SecretStoreUnavailableError } from "../secrets/secretStore.js";
import { UsageError } from "./commandContext.js";
import { agentsCommand } from "./commands/agentsCommand.js";
import { capabilitiesCommand } from "./commands/capabilitiesCommand.js";
import { forgetCommand } from "./commands/forgetCommand.js";
import { keysCommand } from "./commands/keysCommand.js";
import { pairCommand } from "./commands/pairCommand.js";
import { runCommand } from "./commands/runCommand.js";
import { statusCommand } from "./commands/statusCommand.js";
import { toolsCommand } from "./commands/toolsCommand.js";
import { NoTerminalError, printError, printLine } from "./terminal.js";

const help = `dmw-connector: runs DMW turns on this PC through your agents or API keys.

  dmw-connector pair <server-url> [--label <name>] [--no-browser] [--program <agent>=bundled|own]... [--if-not-paired] [--no-run-hint]
                                                      pair this PC with a DMW server; --no-browser
                                                      only prints the consent page's link; --program
                                                      records the setup's choice of program;
                                                      --if-not-paired keeps a pairing that counts;
                                                      --no-run-hint: the caller starts it
  dmw-connector pair <server-url> --ticket-stdin [--look-up]
                                                      the DMW Connector app's: pair with its link's
                                                      ticket, read from input; --look-up prints the
                                                      account it pairs with
  dmw-connector run [--server <url>] [--tray]         serve turns until Ctrl+C; --tray: started by the
                                                      DMW Connector app, status on stdout, requests on stdin
  dmw-connector status                                pairings, agents, routes, journal
  dmw-connector status --wait-connected <seconds> [--server <url>]
                                                      wait until this PC's running connector says it is
                                                      connected: exit 0, 1 pair again, 3 not in time
  dmw-connector --version                             print the connector version
  dmw-connector keys set <name> | list | remove <name>
  dmw-connector agents list | enable <agent> | disable <agent>
                                                      the agents this PC offers; Claude Code, Codex
                                                      and OpenCode are on unless turned off
  dmw-connector agents login <agent> [--dmw-only]     the agent's own login, in the browser; --dmw-only
                                                      signs a user-profile agent in to DMW's own folder
  dmw-connector agents logout|status <agent> [--dmw-only]
                                                      sign it out, or show whether it is signed in
  dmw-connector agents offer                          the bundled programs the setup offers, as JSON
  dmw-connector agents setup                          the setup's questions about them, in a terminal
  dmw-connector tools list | approve | page | forget <ref>
                                                      approve each tool version before it first runs here
  dmw-connector capabilities [list]                   what each route and model can do, with sources
  dmw-connector capabilities probe <route> [model]    test one route; an API model costs one small request
  dmw-connector forget [--server <url>]               delete this PC's key, pairing and [[servers]] entry
                                                      for a server
  dmw-connector forget --installation | --all [--yes] [--even-if-signed-in] [--json]
                                                      delete this installation's pairings and keys, its
                                                      agents' sign-ins for DMW, configuration and data;
                                                      --all deletes the API keys too; --even-if-signed-in
                                                      deletes a DMW sign-in that can't be signed out;
                                                      --json prints the outcome; exit 3: some things stay

  --config <file>   another connector.toml`;

/** Errors a user can act on are shown plainly; anything else is a defect. */
const expectedErrors = [
  UsageError,
  ConfigurationError,
  ServerOriginError,
  PairingRequestError,
  ConnectorAlreadyRunningError,
  NoDeviceKeyError,
  SecretStoreUnavailableError,
  NoTerminalError,
  SetupChoiceError,
];

async function main(argv: readonly string[]): Promise<number> {
  const [command, ...rest] = argv;
  if (command === "mcp-bridge") return await mcpBridge();
  const { values, positionals } = parseArgs({
    args: [...rest],
    allowPositionals: true,
    options: {
      config: { type: "string" },
      server: { type: "string" },
      label: { type: "string" },
      "no-browser": { type: "boolean" },
      "dmw-only": { type: "boolean" },
      program: { type: "string", multiple: true },
      "ticket-stdin": { type: "boolean" },
      "look-up": { type: "boolean" },
      tray: { type: "boolean" },
      "if-not-paired": { type: "boolean" },
      "no-run-hint": { type: "boolean" },
      "wait-connected": { type: "string" },
      all: { type: "boolean" },
      installation: { type: "boolean" },
      "even-if-signed-in": { type: "boolean" },
      json: { type: "boolean" },
      yes: { type: "boolean" },
      help: { type: "boolean", short: "h" },
    },
  });
  const flags = { config: values.config, server: values.server };
  switch (command) {
    case "pair":
      return await pairCommand(positionals[0], {
        ...flags,
        label: values.label,
        noBrowser: values["no-browser"],
        programs: values.program,
        ticketStdin: values["ticket-stdin"],
        lookUp: values["look-up"],
        ifNotPaired: values["if-not-paired"],
        noRunHint: values["no-run-hint"],
      });
    case "run":
      return await runCommand({ ...flags, tray: values.tray });
    case "status":
      return await statusCommand({ ...flags, waitConnected: values["wait-connected"] });
    case "keys":
      return await keysCommand(positionals[0], positionals[1], flags);
    case "agents":
      return await agentsCommand(positionals[0], positionals[1], { ...flags, dmwOnly: values["dmw-only"] === true });
    case "tools":
      return await toolsCommand(positionals[0], positionals[1], flags);
    case "capabilities":
      return await capabilitiesCommand(positionals, flags);
    case "forget":
      return await forgetCommand({
        ...flags,
        all: values.all === true,
        installation: values.installation === true,
        yes: values.yes === true,
        evenIfSignedIn: values["even-if-signed-in"] === true,
        json: values.json === true,
      });
    case "--version":
    case "-v":
      printLine(`dmw-connector ${connectorVersion}`);
      return 0;
    case undefined:
    case "help":
      printLine(help);
      return 0;
    default:
      throw new UsageError(`Unknown command ${command}.\n\n${help}`);
  }
}

/** The stdio form of DMW's MCP server, started by an agent (CN-7). */
async function mcpBridge(): Promise<number> {
  const endpointUrl = process.env["DMW_MCP_URL"];
  const token = process.env["DMW_MCP_TOKEN"];
  if (endpointUrl === undefined || token === undefined) {
    printError("mcp-bridge needs DMW_MCP_URL and DMW_MCP_TOKEN.");
    return 2;
  }
  await runStdioBridge({ endpointUrl, token, input: process.stdin, output: process.stdout });
  return 0;
}

/** Runs one command line and sets the process's exit code; the entry is `main.ts`. */
export function runCommandLine(argv: readonly string[]): Promise<void> {
  return main(argv).then(
    (exitCode) => { process.exitCode = exitCode; },
    (error: unknown) => {
      if (expectedErrors.some((errorType) => error instanceof errorType)) {
        printError((error as Error).message);
        process.exitCode = 2;
        return;
      }
      printError(`Unexpected error: ${error instanceof Error ? error.name : "unknown"}. See the connector log.`);
      process.exitCode = 70;
    },
  );
}
