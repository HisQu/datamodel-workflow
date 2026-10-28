import { programSetupOffer } from "../../agentPrograms/programSetup.js";
import { builtInAgents } from "../../config/agentCatalogue.js";
import { ConfigurationWriter } from "../../config/configurationWriter.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { signInAgent } from "../../routes/acp/agentSignIn.js";
import { createCommandContext, UsageError, type CommonFlags } from "../commandContext.js";
import { printLine } from "../terminal.js";

const usage = "Usage: dmw-connector agents list | enable <agent> | disable <agent> | login <agent> [--dmw-only] | offer";
const loginTimeoutMilliseconds = 10 * 60 * 1000;

/**
 * `dmw-connector agents` (CN-3, F49): which agents this PC offers, turning one on or off
 * (written to connector.toml by its one writer), and the agent's own login in the folder
 * its turns use. `--dmw-only` signs an agent with the user's profile in to DMW's own folder,
 * which its DMW-only turns use (agent-profiles.md AP-1). A running connector applies a
 * change made here when it starts again; the PC's own page applies it at once. `offer`
 * prints, as one JSON line, the bundled programs the setup offers to download with the
 * connector; the tray asks the person about them before pairing (`programSetup`).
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
    case "login": {
      if (agentId === undefined) throw new UsageError(usage);
      const agent = context.configuration.agents[agentId];
      if (agent === undefined) throw new UsageError(`No agent named ${agentId} is on in ${context.paths.configurationFile}.`);
      printLine(`Starting the login of ${agentId}. Finish it in the browser that opens.`);
      const outcome = await signInAgent(agentId, agent, {
        dataDirectory: context.paths.dataDirectory,
        connectorVersion,
        initializeTimeoutMilliseconds: context.configuration.limits.agent_initialize_timeout_seconds * 1000,
        loginTimeoutMilliseconds,
        presentation: "terminal",
        setup: flags.dmwOnly === true ? "dmw_only" : "extend",
      });
      switch (outcome.kind) {
        case "finished":
          printLine(`Done (${outcome.method}).`);
          return 0;
        case "no_method":
          printLine(`${agentId} announces no login DMW can start. Its login methods: ${outcome.announced.join(", ") || "none"}.${agent.login_hint === undefined ? "" : ` ${agent.login_hint}`}`);
          return 1;
        case "failed":
          printLine(`The login did not finish: ${outcome.detail}.`);
          return 1;
      }
    }
    // eslint-disable-next-line no-fallthrough -- every outcome returns above
    default:
      throw new UsageError(usage);
  }
}
