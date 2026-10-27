import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import type { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger } from "../../src/logging/logger.js";
import { RuntimeAgentControl } from "../../src/runtime/runtimeAgentControl.js";
import { temporaryDirectory } from "../support/fixtures.js";

describe("the running connector's agents on the PC's own page (F49)", () => {
  it("turns an agent off and on at once: the file, the running configuration and the report follow", () => {
    const file = path.join(temporaryDirectory("agent-control"), "connector.toml");
    fs.writeFileSync(file, "# the owner's file\n", "utf8");
    const configuration = loadConfiguration(file);
    const rechecked: string[] = [];
    const reporter = {
      agentStatus: () => ({ status: "ready", detail: null, title: null }),
      agentProgram: () => null,
      agentCompatibility: () => ({ state: "compatible" }),
      agentAdapter: () => null,
      recheckAgent: (agentId: string) => { rechecked.push(agentId); return Promise.resolve(); },
    } as unknown as CapabilityReporter;
    const control = new RuntimeAgentControl({
      configuration,
      configurationFile: file,
      signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
      logger: silentLogger,
    });
    control.attach(reporter);

    expect(control.setEnabled("opencode", false)).toBe(true);
    expect(configuration.agents["opencode"]).toBeUndefined();
    expect(control.entries().find((entry) => entry.agent_id === "opencode")?.state).toBe("off");
    expect(loadConfiguration(file).agents["opencode"]).toBeUndefined();

    expect(control.setEnabled("opencode", true)).toBe(true);
    expect(configuration.agents["opencode"]?.command).toEqual(["opencode", "acp"]);
    expect(rechecked).toEqual(["opencode", "opencode"]);
    expect(fs.readFileSync(file, "utf8")).toContain("# the owner's file");

    expect(control.setEnabled("nobody", true)).toBe(false);

    // An agent of the owner's own stays listed while off, and can be turned on again.
    fs.appendFileSync(file, `\n[agents.mine]\ncommand = ["my-acp"]\nprofile = "user"\n`, "utf8");
    expect(control.setEnabled("mine", false)).toBe(true);
    expect(control.entries().find((entry) => entry.agent_id === "mine")?.state).toBe("off");
    expect(control.setEnabled("mine", true)).toBe(true);
    expect(configuration.agents["mine"]?.command).toEqual(["my-acp"]);
  });
});
