import { randomUUID } from "node:crypto";

import { applySetupChoices, programSetupOffer, setupChoicesFromOffer } from "../../agentPrograms/programSetup.js";
import { builtInAgents } from "../../config/agentCatalogue.js";
import { ConfigurationWriter } from "../../config/configurationWriter.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { ConnectorPaths } from "../../config/paths.js";
import { silentLogger } from "../../logging/logger.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import { configuredSetupOf } from "../../routes/acp/adapterLaunch.js";
import type { AccountFailure, AccountOperationSnapshot } from "../../routes/acp/agentAccount/accountOperation.js";
import { AccountOperations } from "../../routes/acp/agentAccount/accountOperations.js";
import type { AccountLabel, AccountStatusAnswer } from "../../routes/acp/agentAccount/accountStatus.js";
import { readAccountStatus } from "../../routes/acp/agentAccount/accountStatusRead.js";
import { createCommandContext, UsageError, type CommandContext, type CommonFlags } from "../commandContext.js";
import { confirm, printLine } from "../terminal.js";

const usage = "Usage: dmw-connector agents list | enable <agent> | disable <agent> | login|logout|status <agent> [--dmw-only] | offer | setup";
/** How long `agents status` waits for the agent's own report. */
const statusDeadlineMilliseconds = 60_000;

/**
 * `dmw-connector agents` (CN-3, F49): which agents this PC offers, turning one on or off
 * (written to connector.toml by its one writer), and the agent's own login in the folder
 * its turns use: `login`, `logout` and `status`, the same account operation and status read as
 * the PC's page (C1-P1), with the agent's own login in this terminal. `--dmw-only` acts on DMW's
 * own folder of an agent with the user's profile, which its DMW-only turns use (agent-profiles.md
 * AP-1); signing the person's own login out asks first. A running connector applies a
 * change made here when it starts again; the PC's own page applies it at once. `offer`
 * prints, as one JSON line, the bundled programs the setup offers to download with the
 * connector; the tray asks the person about them before pairing (`programSetup`). `setup` asks
 * the same in a terminal.
 */
export async function agentsCommand(action: string | undefined, agentId: string | undefined, flags: CommonFlags & { readonly dmwOnly?: boolean }): Promise<number> {
  const context = createCommandContext(flags);
  switch (action) {
    case "list": {
      const ids = new Set([...Object.keys(builtInAgents), ...Object.keys(context.configuration.agents)]);
      for (const id of [...ids].sort()) printLine(`${id}: ${context.configuration.agents[id] === undefined ? "off" : "on"}`);
      return 0;
    }
    case "enable":
    case "disable": {
      if (agentId === undefined) throw new UsageError(usage);
      const change = new ConfigurationWriter(context.paths.configurationFile).setAgentEnabled(agentId, action === "enable");
      printLine(`${agentId} is ${action === "enable" ? "on" : "off"}${change === "unchanged" ? " already" : ""}. A running connector applies it when it starts again; its page applies it at once.`);
      return 0;
    }
    case "offer":
      printLine(JSON.stringify(await programSetupOffer(context.configuration, context.paths.dataDirectory)));
      return 0;
    case "setup":
      return await setUpAgents(context.configuration, context.paths);
    case "login":
    case "logout":
    case "status": {
      if (agentId === undefined) throw new UsageError(usage);
      const agent = context.configuration.agents[agentId];
      if (agent === undefined) throw new UsageError(`No agent named ${agentId} is on in ${context.paths.configurationFile}.`);
      // The setup its turns use, unless --dmw-only names DMW's own (AP-1).
      const setup = flags.dmwOnly === true ? "dmw_only" : configuredSetupOf(agent);
      if (action === "status") return await printStatus(context, agentId, agent, setup);
      return await changeLogin(context, agentId, agent, setup, action === "login" ? "sign_in" : "sign_out");
    }
    default:
      throw new UsageError(usage);
  }
}

/**
 * `agents setup`: the setup's look-up and questions in a terminal, as the tray asks them before
 * pairing; the install script for Linux and macOS runs it once the PC is paired. Without a
 * terminal, only the choices that need no question are made.
 */
async function setUpAgents(configuration: ConnectorConfiguration, paths: ConnectorPaths): Promise<number> {
  const offer = await programSetupOffer(configuration, paths.dataDirectory, { presentation: "terminal" });
  const interactive = process.stdin.isTTY && process.stdout.isTTY;
  const choices = await setupChoicesFromOffer(offer, interactive ? (question) => confirm(`\n${question}`, true) : null);
  applySetupChoices(paths.configurationFile, choices);
  if (offer.agents.length === 0) printLine("Agent programs: nothing to set up.");
  for (const agent of offer.agents) {
    const program = choices.find((choice) => choice.agentId === agent.agent_id)?.program;
    printLine(
      program === undefined ? `${agent.name}: not on this PC. Download it on this PC's page in DMW, or run dmw-connector agents setup in a terminal.`
      : program === "bundled" ? `${agent.name}: DMW downloads ${agent.name} ${agent.version} with the connector.`
      : agent.own_path === null ? `${agent.name}: not downloaded. Install your own, or download it on this PC's page in DMW.`
      : `${agent.name}: your own, ${agent.own_path}.`,
    );
  }
  return 0;
}

/**
 * `agents login` and `agents logout`: one account operation, with the agent's own login in this
 * terminal. Signing the person's own login out (`extend`) asks first, since it also signs out every
 * other program that uses that login. This process has no sessions of its own to close; a running
 * connector's sessions of that login are not continued afterwards (their scope's generation moved).
 */
async function changeLogin(context: CommandContext, agentId: string, agent: AgentConfiguration, setup: AgentSetupKind, action: "sign_in" | "sign_out"): Promise<number> {
  const shared = setup === "extend" && action === "sign_out";
  if (shared && !(await confirm(`This signs ${agentId} out of your own login, for every other program that uses it too. Sign out?`))) {
    printLine("Nothing changed.");
    return 1;
  }
  const operations = new AccountOperations({
    configuration: context.configuration,
    dataDirectory: context.paths.dataDirectory,
    connectorVersion,
    idleSessions: { closeIdle: () => Promise.resolve() },
    logger: silentLogger,
  });
  const started = operations.start({ operationId: randomUUID(), agentId, setup, action }, { kind: "terminal", confirmedSharedSignOut: shared });
  if (started.kind === "refused") {
    printLine(started.refusal === "busy" ? `${started.detail} Try again once it has ended.` : started.detail);
    return 1;
  }
  if (action === "sign_in") printLine(`Starting the login of ${agentId}. Finish it in the browser that opens.`);
  const end = await started.operation.ended;
  printLine(endLine(end, agent));
  return end.state === "succeeded" ? 0 : 1;
}

function endLine(end: AccountOperationSnapshot, agent: AgentConfiguration): string {
  switch (end.state) {
    case "succeeded":
      return end.action === "sign_out" ? "Signed out." : `Signed in${accountText(end.account)}.`;
    case "failed":
      return failureLines[end.failure] + (end.failure === "no_method" && agent.login_hint !== undefined ? ` ${agent.login_hint}` : "");
    case "expired":
      return "It was not finished in time.";
    default:
      return "It was cancelled.";
  }
}

const failureLines: Readonly<Record<AccountFailure, string>> = {
  no_method: "The agent offers no login or sign-out DMW can start.",
  login_failed: "The agent's own login or sign-out did not finish.",
  not_verified: "The agent did not confirm it.",
  still_signed_in: "The agent still reports a login, perhaps a key from its environment.",
  agent_failed: "The agent did not start.",
};

/** `agents status`: the agent's own report in that setup. */
async function printStatus(context: CommandContext, agentId: string, agent: AgentConfiguration, setup: AgentSetupKind): Promise<number> {
  const answer = await readAccountStatus({
    agentId,
    agent,
    setup,
    dataDirectory: context.paths.dataDirectory,
    connectorVersion,
    initializeTimeoutMilliseconds: context.configuration.limits.agent_initialize_timeout_seconds * 1000,
    deadlineMilliseconds: statusDeadlineMilliseconds,
  });
  printLine(`${agentId} (${setup === "extend" ? "your own setup" : "DMW only"}): ${statusText(answer)}`);
  return answer.kind === "unknown" ? 1 : 0;
}

function statusText(answer: AccountStatusAnswer): string {
  switch (answer.kind) {
    case "signed_in":
      return `signed in${accountText(answer.account)}${answer.method === "account" ? "" : ` (${answer.method.replace("_", " ")})`}.`;
    case "signed_out":
      return "signed out.";
    case "unknown":
      return {
        not_installed: "unknown, its program is not on this PC.",
        unsupported: "unknown, DMW can't run it in this setup.",
        agent_failed: "unknown, it did not start.",
        no_report: "unknown, it reports no login.",
        busy: "unknown, its login is in use.",
      }[answer.reason];
  }
}

function accountText(account: AccountLabel): string {
  if (account.kind === "unknown") return "";
  const name = account.email ?? account.organization;
  return name === null ? (account.plan === null ? "" : ` (${account.plan})`) : ` as ${name}${account.plan === null ? "" : ` (${account.plan})`}`;
}
