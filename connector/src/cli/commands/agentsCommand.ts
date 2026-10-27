import { spawn } from "node:child_process";
import os from "node:os";

import { setEnvironmentValue } from "../../childProcess/environment.js";
import { AcpAgentConnection } from "../../routes/acp/acpAgentConnection.js";
import { adapterEnvironment, adapterLaunch, effectiveAgentSetup, resolveAdapter } from "../../routes/acp/adapterLaunch.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { createCommandContext, UsageError, type CommonFlags } from "../commandContext.js";
import { printLine } from "../terminal.js";

/**
 * `dmw-connector agents login <agent> [--dmw-only]` (CN-3): starts the agent's own login
 * in the folder its turns use, through the terminal login the adapter announces in
 * `initialize`. `--dmw-only` signs an agent with the user's profile in to DMW's own folder,
 * which its DMW-only turns use (agent-profiles.md AP-1). The connector never logs in by itself.
 */
export async function agentsCommand(action: string | undefined, agentId: string | undefined, flags: CommonFlags & { readonly dmwOnly?: boolean }): Promise<number> {
  if (action !== "login" || agentId === undefined) throw new UsageError("Usage: dmw-connector agents login <agent> [--dmw-only]");
  const context = createCommandContext(flags);
  const agent = context.configuration.agents[agentId];
  if (agent === undefined) throw new UsageError(`No agent named ${agentId} in ${context.paths.configurationFile}.`);
  const adapter = resolveAdapter(agent);
  if (adapter.kind === "not_installed") throw new UsageError(adapter.reason);
  const setup = effectiveAgentSetup(agent, flags.dmwOnly === true ? "dmw_only" : "extend");
  const environment = adapterEnvironment(agentId, agent, context.paths.dataDirectory, setup);

  const connection = await AcpAgentConnection.start(
    adapterLaunch(adapter.launchCommand, os.homedir(), environment),
    context.configuration.limits.agent_initialize_timeout_seconds * 1000,
    connectorVersion,
  );
  const methods = connection.initializeResponse.authMethods ?? [];
  await connection.terminate();
  const terminalLogin = methods.find((method): method is Extract<typeof method, { type: "terminal" }> => "type" in method);
  if (terminalLogin === undefined) {
    printLine(`${agentId} announces no terminal login. Its login methods: ${methods.map((method) => method.name).join(", ") || "none"}.`);
    return 1;
  }
  const loginEnvironment = { ...environment };
  for (const [name, value] of Object.entries(terminalLogin.env ?? {})) setEnvironmentValue(loginEnvironment, name, value);
  const launch = adapterLaunch([...adapter.launchCommand, ...(terminalLogin.args ?? [])], os.homedir(), loginEnvironment);
  printLine(`Starting the login of ${agentId} (${setup === "extend" ? "your own setup" : "DMW's own folder"}).`);
  const login = spawn(launch.command, [...launch.args], {
    stdio: "inherit",
    env: loginEnvironment,
    windowsVerbatimArguments: launch.windowsVerbatimArguments === true,
  });
  return await new Promise<number>((resolve) => {
    login.once("exit", (code) => { resolve(code ?? 1); });
    login.once("error", () => { resolve(1); });
  });
}
