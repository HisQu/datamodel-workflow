import path from "node:path";

import { claudeAdapter, codexAdapter } from "../../../config/agentCatalogue.js";
import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../../../config/loadConfiguration.js";
import { readTomlFile } from "../personalLayer/personalLayerFiles.js";

/**
 * Where an agent keeps a configuration folder's login (C1-D1), as the agent itself does it: DMW
 * never moves, copies or reads the credentials and changes no agent's storage setting.
 *
 * - `os_vault`: the operating system's credential store holds it, an entry named from the folder
 *   (Claude Code on macOS: Keychain `Claude Code-credentials-<hash>`; Codex with
 *   `cli_auth_credentials_store = "keyring"`: `Codex Auth` / `cli|<hash>`, on Windows the key of
 *   an encrypted file in the folder).
 * - `folder_files`: an access-controlled file inside the folder (Claude Code on Windows and Linux:
 *   `.credentials.json`; Codex's default `file`: `auth.json`). Removing the folder removes it.
 * - `vault_or_files`: Codex's `auto`, the vault when it is available, else the file.
 * - `process_memory`: Codex's `ephemeral`: the login lives only in the process that signed in, so
 *   no later turn could use it.
 * - `unknown`: an agent DMW doesn't carry.
 *
 * Sources: qualification facts F16, F17, F19, F25-F27 (`c1-p1-native-auth.scratch/qualification`).
 */
export type CredentialStore =
  | { readonly kind: "os_vault" }
  | { readonly kind: "folder_files" }
  | { readonly kind: "vault_or_files" }
  | { readonly kind: "process_memory" }
  | { readonly kind: "unknown" };

/**
 * C1-D1 as the PC owner's setting (orchestrator, 7 Nov 09:18, from Johannes's 7 Nov point 4: "it
 * depends" is a setting), `[agent_logins] storage`: `keyring_or_file`, the default and how the
 * connector behaved before, lets an agent keep its login in its own access-controlled file where it
 * has no OS vault; `keyring_only` offers only logins an agent keeps in an OS vault.
 */
export type CredentialPolicy = ConnectorConfiguration["agent_logins"]["storage"];

/** The one place that reads the setting. */
export function credentialPolicyOf(configuration: Pick<ConnectorConfiguration, "agent_logins">): CredentialPolicy {
  return configuration.agent_logins.storage;
}


export type CredentialDecision = { readonly allowed: true } | { readonly allowed: false; readonly reason: string };

/** Whether an account operation may run on a login kept in `store` under `policy`. */
export function credentialDecision(store: CredentialStore, policy: CredentialPolicy): CredentialDecision {
  if (store.kind === "process_memory") {
    return { allowed: false, reason: "The agent keeps its login only in the process that signs in (cli_auth_credentials_store = \"ephemeral\"), so no DMW turn could use it." };
  }
  if (policy === "keyring_or_file" || store.kind === "os_vault") return { allowed: true };
  return { allowed: false, reason: "This PC's policy keeps agent logins only in an OS credential store, and this agent would keep it in a file." };
}

/**
 * The store of the agent's login on `platform`: `configurationFolder` holds its settings,
 * `credentialFolder` the login. `folder_files` only when the login's files are inside the
 * configuration folder, so that removing that folder removes them.
 */
export function credentialStoreOf(agent: AgentConfiguration, configurationFolder: string | null, credentialFolder: string | null, platform: NodeJS.Platform = process.platform): CredentialStore {
  if (configurationFolder === null || credentialFolder === null || agent.command !== undefined) return { kind: "unknown" };
  const inFolder = path.resolve(credentialFolder) === path.resolve(configurationFolder);
  if (agent.adapter === claudeAdapter) {
    if (platform === "darwin") return { kind: "os_vault" };
    return inFolder ? { kind: "folder_files" } : { kind: "unknown" };
  }
  if (agent.adapter === codexAdapter) {
    // Codex's own default is `file` (0.160.1 and 0.167.0). A store an administrator enforces
    // through Codex's managed requirements is not read here.
    const store = readTomlFile(path.join(configurationFolder, "config.toml"))["cli_auth_credentials_store"];
    switch (store) {
      case undefined:
      case "file":
        return { kind: "folder_files" };
      case "keyring":
        return { kind: "os_vault" };
      case "auto":
        return { kind: "vault_or_files" };
      case "ephemeral":
        return { kind: "process_memory" };
      default:
        return { kind: "unknown" };
    }
  }
  return { kind: "unknown" };
}
