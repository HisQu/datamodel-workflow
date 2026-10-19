import { createCommandContext, UsageError, type CommonFlags } from "../commandContext.js";
import { printLine, promptHidden } from "../terminal.js";

const keyNamePattern = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
const usage = "Usage: dmw-connector keys set <name> | keys list | keys remove <name>";

/** `dmw-connector keys …` (connector.md CN-9): keys go into the OS keychain only. */
export async function keysCommand(action: string | undefined, name: string | undefined, flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  switch (action) {
    case "set":
    case "add": {
      const keyName = requireName(name);
      const key = await promptHidden(`Key for ${keyName} (hidden): `);
      if (key.trim() === "") throw new UsageError("An empty key was not stored.");
      context.apiKeys.write(keyName, key.trim());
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

function requireName(name: string | undefined): string {
  if (name === undefined || !keyNamePattern.test(name)) throw new UsageError(`${usage}\nNames use letters, digits, '_', '.', '-'.`);
  return name;
}
