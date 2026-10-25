import { ApiRouteReports } from "../../capabilities/apiRouteReports.js";
import { keyAccepted } from "../../routes/apiKey/apiFailures.js";
import type { ApiKeyResolver } from "../../secrets/apiKeyResolver.js";
import { createCommandContext, UsageError, withCommandGta, type CommandContext, type CommonFlags } from "../commandContext.js";
import { printLine, promptHidden } from "../terminal.js";
import { keyHintOf } from "./statusCommand.js";

const keyNamePattern = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
const usage = "Usage: dmw-connector keys set <name> | keys list | keys remove <name>";

/**
 * `dmw-connector keys …` (connector.md CN-9): keys go into the OS keychain only. `set`
 * first checks the key on every API route that uses it, through GTA's model listing and
 * route status, which cost nothing, and stores it only if the provider accepts it (Q-93).
 */
export async function keysCommand(action: string | undefined, name: string | undefined, flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  switch (action) {
    case "set":
    case "add": {
      const keyName = requireName(name);
      const key = (await promptHidden(`Key for ${keyName} (hidden): `)).trim();
      if (key === "") throw new UsageError("An empty key was not stored.");
      if (!(await checkKey(context, keyName, key))) return 1;
      context.apiKeys.write(keyName, key);
      context.logger.log("info", "api_key_stored", { key_name: keyName });
      printLine(`Stored ${keyName} in the operating-system keychain.`);
      return 0;
    }
    case "list": {
      const names = context.apiKeys.listAccounts();
      if (names.length === 0) printLine("No keys stored.");
      for (const keyName of names) printLine(keyName);
      return 0;
    }
    case "remove": {
      const keyName = requireName(name);
      const removed = context.apiKeys.remove(keyName);
      if (removed) context.logger.log("info", "api_key_removed", { key_name: keyName });
      printLine(removed ? `Removed ${keyName}.` : `No key named ${keyName}.`);
      return removed ? 0 : 1;
    }
    default:
      throw new UsageError(usage);
  }
}

/** Whether every route that uses the key accepts it, as `status` reports routes; prints each. */
async function checkKey(context: CommandContext, keyName: string, key: string): Promise<boolean> {
  const routes = Object.fromEntries(Object.entries(context.configuration.api_routes).filter(([, route]) => route?.key === keyName));
  if (Object.keys(routes).length === 0) {
    printLine(`No API route uses ${keyName}, so it was not checked.`);
    return true;
  }
  printLine("Checking the key with the provider (model listing only; nothing is billed)…");
  const configuration = { ...context.configuration, api_routes: routes };
  const candidate: ApiKeyResolver = {
    resolveApiKey: (name) => Promise.resolve(name === keyName ? key : null),
    isApiKeyPresent: (name) => Promise.resolve(name === keyName),
  };
  const reports = await withCommandGta(context, async (gta) => {
    const apiRoutes = new ApiRouteReports({ configuration, apiKeys: candidate, gta });
    await apiRoutes.discoverAll(true);
    return apiRoutes.reports("");
  }, { configuration, apiKeys: candidate });
  let accepted = true;
  for (const report of reports) {
    const routeAccepted = report.problem === null || keyAccepted(report.problem.code);
    accepted &&= routeAccepted;
    const state = report.provider_status?.state ?? report.problem?.code ?? "ok";
    printLine(`  ${report.route_id}: ${state}, ${report.models.length} model(s)${routeAccepted ? "" : `: ${report.problem?.detail ?? ""}`}`);
  }
  if (!accepted) printLine(`Not stored. Check the key, then run ${keyHintOf(Object.values(routes)[0] ?? { key: keyName })} again.`);
  return accepted;
}

function requireName(name: string | undefined): string {
  if (name === undefined || !keyNamePattern.test(name)) throw new UsageError(`${usage}\nNames use letters, digits, '_', '.', '-'.`);
  return name;
}
