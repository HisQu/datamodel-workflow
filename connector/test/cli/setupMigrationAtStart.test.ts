import fs from "node:fs";
import path from "node:path";

import { expect, it } from "vitest";

import type { CommandContext } from "../../src/cli/commandContext.js";
import { migrateAgentSetupsAtStart } from "../../src/cli/setupMigrationAtStart.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger, type LogFields, type Logger, type LogLevel } from "../../src/logging/logger.js";
import { agentProfileDirectory } from "../../src/routes/acp/adapterLaunch.js";
import { temporaryDirectory } from "../support/fixtures.js";

// Spec: C1-P9's design note I-2, A12b and A15 (Sol r1 S1, 7 Nov): `run` runs with the setup its file holds once the
// migration is done, whoever wrote it. Another connector process that wrote DMW's own profile after this one loaded
// the file is not undone by this one's earlier read, so no run moves a person off their dedicated login.
it("runs with the profile another connector process wrote after this one loaded the file", async () => {
  const root = temporaryDirectory("setup-migration-at-start");
  const file = path.join(root, "connector.toml");
  const servers = `[[servers]]\norigin = "https://dmw.example.invalid"\n`;
  fs.writeFileSync(file, servers, "utf8");
  const loaded = loadConfiguration(file);
  fs.writeFileSync(file, `${servers}\n[agents.claude-code]\nprofile = "dedicated"\n`, "utf8");
  const context = { configuration: loaded, paths: { configurationFile: file, dataDirectory: path.join(root, "data") }, logger: silentLogger } as unknown as CommandContext;

  const configuration = await migrateAgentSetupsAtStart(context);

  expect(loaded.agents["claude-code"]?.profile).toBe("user");
  expect(configuration.agents["claude-code"]?.profile).toBe("dedicated");
});

// Spec: the C1 lead (7 Nov 11:48) on C1-P1's N1 fix (f2e645509): a file where DMW's own profile folder belongs makes the
// agent's own status read (C1-P1's real readAccountStatus, no fake port) answer unknown. So `run` gets past the
// migration, writes nothing, logs that it decides again at the next start, and leaves the file alone.
it("gets past the migration when a file stands where DMW's own profile folder belongs, writing nothing and logging why", async () => {
  const root = temporaryDirectory("setup-migration-unusable-folder");
  const file = path.join(root, "connector.toml");
  const data = path.join(root, "data");
  const servers = `[[servers]]\norigin = "https://dmw.example.invalid"\n`;
  fs.writeFileSync(file, servers, "utf8");
  const folder = agentProfileDirectory(data, "claude-code");
  fs.mkdirSync(path.dirname(folder), { recursive: true });
  fs.writeFileSync(folder, "fictional, not a folder", "utf8");
  const lines: { level: LogLevel; event: string; fields: LogFields }[] = [];
  const logger: Logger = { log: (level, event, fields = {}) => lines.push({ level, event, fields }), child: () => logger };
  const context = { configuration: loadConfiguration(file), paths: { configurationFile: file, dataDirectory: data }, logger } as unknown as CommandContext;

  await migrateAgentSetupsAtStart(context);

  expect(fs.readFileSync(file, "utf8")).toBe(servers);
  expect(fs.readFileSync(folder, "utf8")).toBe("fictional, not a folder");
  expect(lines).toContainEqual({ level: "warn", event: "agent_setup_migration_deferred", fields: { agent: "claude-code", reason: "login_unknown" } });
});
