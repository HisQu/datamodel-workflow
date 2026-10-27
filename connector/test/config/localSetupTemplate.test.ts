import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";

const defaults = parseConfiguration("", "defaults.toml");

const templateFile = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../scripts/templates/connector.local.toml");

describe("the connector settings `just configure-local` writes", () => {
  it("are valid connector.toml with every agent and API route in scope", () => {
    const configuration = parseConfiguration(templateText(), templateFile);
    expect(Object.keys(configuration.agents).sort()).toEqual(["claude-code", "codex", "gemini-cli", "opencode"]);
    expect(Object.keys(configuration.api_routes).sort()).toEqual(["anthropic", "gemini", "kisski", "openai"]);
    // One API kind per provider; GTA picks its newest native API (ADR-0020).
    const apis = Object.fromEntries(Object.entries(configuration.api_routes).map(([routeId, route]) => [routeId, route?.api]));
    expect(apis).toEqual({ openai: "openai", anthropic: "anthropic", gemini: "gemini", kisski: "openai_compatible" });
    expect(configuration.api_routes["kisski"]?.base_url).toBe("https://chat-ai.academiccloud.de/v1");
    expect(configuration.gta.requirement).toBe(defaults.gta.requirement);
    expect(configuration.agents["gemini-cli"]?.command).toEqual(["gemini", "--experimental-acp"]);
    expect(configuration.api_routes["kisski"]?.key_hint).toBe("just connector-key kisski");
  });

  it("open the MVP 2 workspace to reviewed tools only, and name the converter's wheel folder", () => {
    const configuration = parseConfiguration(templateText(), templateFile);
    const profile = configuration.permission_profiles["annual-reports"];
    expect(profile).toMatchObject({ workspace: "annual-reports", read: "deny", write: "deny", execute: "deny", fetch: "deny", item_tools: "allow", item_tools_workspace: "read", skill_servers: [] });
    expect(configuration.workspaces["annual-reports"]?.path).toBe("C:/dmw/.local/dmw/workspace");
    expect(configuration.tool_runtimes.python.find_links).toEqual(["C:/dmw/.local/dmw/wheels"]);
  });
});

/** The template as `scripts/local_setup.py` fills it, with fictional folders. */
function templateText(): string {
  return fs
    .readFileSync(templateFile, "utf8")
    .replace("{origin}", "http://127.0.0.1:5173")
    .replace("{gta_requirement}", defaults.gta.requirement)
    .replace("{workspace_directory}", "C:/dmw/.local/dmw/workspace")
    .replace("{wheels_directory}", "C:/dmw/.local/dmw/wheels");
}
