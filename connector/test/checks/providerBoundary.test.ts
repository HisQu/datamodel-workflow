import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { temporaryDirectory } from "../support/fixtures.js";

const connectorDirectory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const checkScript = path.join(connectorDirectory, "scripts", "check-provider-boundary.mjs");

function check(directory: string): { readonly status: number | null; readonly output: string } {
  const run = spawnSync(process.execPath, [checkScript, directory], { encoding: "utf8", windowsHide: true });
  return { status: run.status, output: `${run.stdout}${run.stderr}` };
}

function write(root: string, relativePath: string, text: string): void {
  const file = path.join(root, relativePath);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text, "utf8");
}

describe("the provider boundary check (ADR-0020)", () => {
  it("fails on a provider SDK and on provider hosts and fields outside src/gta/", () => {
    const root = temporaryDirectory("provider-boundary");
    write(root, "package.json", JSON.stringify({ dependencies: { openai: "^7.0.0", "@agentclientprotocol/codex-acp": "^2.2.2" } }));
    write(root, "package-lock.json", JSON.stringify({ packages: { "": { devDependencies: { "@anthropic-ai/sdk": "^0.1.0" } } } }));
    write(root, "src/routes/api/sneakyClient.ts", 'const url = "https://api.openai.com/v1";\nconst body = { cache_control: { type: "ephemeral" } };\n');
    // Allowed: the GTA layer and generated types.
    write(root, "src/gta/gtaRoutes.ts", 'const host = "api.anthropic.com"; const key = { prompt_cache_key: "k" };\n');
    write(root, "src/gta/generated/types.ts", "export type Request = { prompt_cache_key?: string };\n");

    const { status, output } = check(root);
    expect(status).toBe(1);
    expect(output).toContain("package.json: dependencies has the provider SDK openai");
    expect(output).toContain("package-lock.json: devDependencies has the provider SDK @anthropic-ai/sdk");
    expect(output).toContain("src/routes/api/sneakyClient.ts:1: provider host api.openai.com");
    expect(output).toContain("src/routes/api/sneakyClient.ts:2: provider request field cache_control");
    expect(output).not.toContain("codex-acp");
    expect(output).not.toMatch(/^\s+src\/gta\//m);
  });

  it("passes on the connector itself", () => {
    const { status, output } = check(connectorDirectory);
    expect(output).toContain("no provider SDK or wire format outside src/gta/");
    expect(status).toBe(0);
  });
});
