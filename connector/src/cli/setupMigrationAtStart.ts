import { migrateAgentSetups, type DedicatedProfile } from "../config/agentSetupMigration.js";
import { connectorVersion } from "../config/connectorVersion.js";
import { loadConfiguration, type ConnectorConfiguration } from "../config/loadConfiguration.js";
import { readAccountStatus } from "../routes/acp/agentAccount/accountStatusRead.js";
import { dedicatedProfileUsed } from "../routes/acp/adapterLaunch.js";
import type { CommandContext } from "./commandContext.js";

/**
 * `run`'s one-time move of the built-in agents to their accepted setup (agentSetupMigration.ts), before the
 * runtime starts any agent: the configuration the runtime then runs with, loaded again when the migration
 * wrote the file. DMW's own profile comes from routes/acp: whether its folder was used, and the agent's own
 * status there (C1-P1's read, holding the login's lock, so a change of account in progress answers unknown).
 */
export async function migrateAgentSetupsAtStart(context: CommandContext): Promise<ConnectorConfiguration> {
  const { configurationFile, dataDirectory } = context.paths;
  const changed = await migrateAgentSetups({ configurationFile, logger: context.logger, dedicatedProfile: dedicatedProfileOf(context) });
  return changed === "changed" ? loadConfiguration(configurationFile) : context.configuration;

  function dedicatedProfileOf({ configuration }: CommandContext): DedicatedProfile {
    return {
      used: (agentId) => dedicatedProfileUsed(dataDirectory, agentId),
      login: async (agentId, deadlineMilliseconds) => {
        const agent = configuration.agents[agentId];
        if (agent === undefined) return "unknown";
        const answer = await readAccountStatus({
          agentId,
          agent,
          setup: "dmw_only",
          dataDirectory,
          connectorVersion,
          initializeTimeoutMilliseconds: configuration.limits.agent_initialize_timeout_seconds * 1000,
          deadlineMilliseconds,
          holdLogin: true,
        });
        return answer.kind;
      },
    };
  }
}
