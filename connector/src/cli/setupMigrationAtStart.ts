import { migrateAgentSetups, type DedicatedProfile } from "../config/agentSetupMigration.js";
import { connectorVersion } from "../config/connectorVersion.js";
import { loadConfiguration, type ConnectorConfiguration } from "../config/loadConfiguration.js";
import { readAccountStatus } from "../routes/acp/agentAccount/accountStatusRead.js";
import { dedicatedProfileUsed } from "../routes/acp/adapterLaunch.js";
import type { CommandContext } from "./commandContext.js";

/**
 * `run`'s one-time move of the built-in agents to their accepted setup (agentSetupMigration.ts), before the
 * runtime starts any agent: the configuration the runtime then runs with, loaded again after it, since another
 * connector process may have written the file too. DMW's own profile comes from routes/acp: whether its folder was used, and the agent's own
 * status there (C1-P1's read, holding the login's lock, so a change of account in progress answers unknown).
 */
export async function migrateAgentSetupsAtStart(context: CommandContext): Promise<ConnectorConfiguration> {
  const { configurationFile, dataDirectory } = context.paths;
  await migrateAgentSetups({ configurationFile, logger: context.logger, dedicatedProfile: dedicatedProfileOf(context) });
  // The file as it is now: this process's write, or another connector process's since this one loaded it (I-2, A15).
  return loadConfiguration(configurationFile);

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
