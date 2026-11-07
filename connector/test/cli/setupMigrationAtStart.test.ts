import fs from "node:fs";
import path from "node:path";

import { expect, it } from "vitest";

import type { CommandContext } from "../../src/cli/commandContext.js";
import { migrateAgentSetupsAtStart } from "../../src/cli/setupMigrationAtStart.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger } from "../../src/logging/logger.js";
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
