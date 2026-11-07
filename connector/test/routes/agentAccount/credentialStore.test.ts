import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseConfiguration } from "../../../src/config/loadConfiguration.js";
import { credentialDecision, credentialStoreOf, type CredentialStore } from "../../../src/routes/acp/agentAccount/credentialStore.js";
import { required, temporaryDirectory } from "../../support/fixtures.js";

const agents = parseConfiguration(`[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"

[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "user"

[agents.other]
command = ["example"]
profile = "user"
`, "test.toml").agents;

function codexFolder(store: string | null): string {
  const folder = temporaryDirectory("codex-store");
  if (store !== null) fs.writeFileSync(path.join(folder, "config.toml"), `cli_auth_credentials_store = "${store}"\n`);
  return folder;
}

describe("where an agent keeps a login (C1-D1, qualification F16-F27)", () => {
  it("names each carried agent's own store, as the agent keeps it", () => {
    const claude = required(agents["claude"]);
    const folder = temporaryDirectory("claude-store");
    expect(credentialStoreOf(claude, folder, folder, "darwin")).toEqual({ kind: "os_vault" });
    expect(credentialStoreOf(claude, folder, folder, "win32")).toEqual({ kind: "folder_files" });
    expect(credentialStoreOf(claude, folder, folder, "linux")).toEqual({ kind: "folder_files" });
    // A login kept outside the settings folder (CLAUDE_SECURESTORAGE_CONFIG_DIR) is not that folder's files.
    expect(credentialStoreOf(claude, folder, path.join(folder, "elsewhere"), "linux")).toEqual({ kind: "unknown" });

    const codex = required(agents["codex"]);
    const stores = [null, "file", "keyring", "auto", "ephemeral", "something-new"].map((store) => {
      const at = codexFolder(store);
      return credentialStoreOf(codex, at, at, "linux").kind;
    });
    expect(stores).toEqual(["folder_files", "folder_files", "os_vault", "vault_or_files", "process_memory", "unknown"]);
    expect(credentialStoreOf(required(agents["other"]), folder, folder, "linux")).toEqual({ kind: "unknown" });
  });

  // Spec (orchestrator 7 Nov 09:18, from Johannes's 7 Nov point 4): the policy is a setting. Default
  // `keyring_or_file`: an agent's own file where it has no OS vault, as today. `keyring_only`: only
  // logins kept in an OS vault are offered. A login kept only in memory is refused under both.
  it("allows each store as the setting says", () => {
    const kinds: readonly CredentialStore["kind"][] = ["os_vault", "folder_files", "vault_or_files", "process_memory", "unknown"];
    const allowed = (policy: "keyring_or_file" | "keyring_only") => kinds.filter((kind) => credentialDecision({ kind }, policy).allowed);
    expect(allowed("keyring_or_file")).toEqual(["os_vault", "folder_files", "vault_or_files", "unknown"]);
    expect(allowed("keyring_only")).toEqual(["os_vault"]);
    const refusal = credentialDecision({ kind: "folder_files" }, "keyring_only");
    expect(refusal.allowed ? null : refusal.reason).toMatch(/credential store/);
  });
});
