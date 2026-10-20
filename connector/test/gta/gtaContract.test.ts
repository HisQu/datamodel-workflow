import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { gtaResponseSchemas, gtaEventSchema, gtaErrorSchema } from "../../src/gta/generated/runtimeSchemas.js";
import { gtaContractVersion } from "../../src/gta/gtaContract.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { installTestGta, uvIsInstalled } from "../support/gtaTestInstallation.js";

const committedSchemas = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../schema/gta");

describe.skipIf(!uvIsInstalled())("GTA's stdio contract (ADR-0020)", () => {
  it("is exactly what the pinned GTA exports, so the generated types match it", async () => {
    const installation = await installTestGta();
    const exported = temporaryDirectory("gta-schema");
    execFileSync(installation.interpreter, ["-I", "-m", "gta", "schema", "export", exported], { windowsHide: true });
    const names = fs.readdirSync(exported).sort();
    // On a difference: `npm run gta:generate`, then review the changed types.
    expect(fs.readdirSync(committedSchemas).sort()).toEqual(names);
    for (const name of names) {
      expect(fs.readFileSync(path.join(committedSchemas, name), "utf8"), name).toBe(fs.readFileSync(path.join(exported, name), "utf8"));
    }
    const contract = JSON.parse(fs.readFileSync(path.join(committedSchemas, "contract.json"), "utf8")) as { contract_version: string };
    expect(contract.contract_version).toBe(gtaContractVersion);
  });
});

it("keeps runtime validation schemas aligned with GTA's committed export", () => {
  const read = (name: string): unknown => JSON.parse(fs.readFileSync(path.join(committedSchemas, name), "utf8"));
  const contract = read("contract.json") as { methods: Record<string, { result: string | null }>; notifications: Record<string, string>; error_data: string };
  const expected = Object.fromEntries(Object.entries(contract.methods)
    .filter((entry): entry is [string, { result: string }] => entry[1].result !== null)
    .map(([method, entry]) => [method, read(entry.result)]));
  expect(gtaResponseSchemas).toEqual(expected);
  expect(gtaEventSchema).toEqual(read(contract.notifications["completion.event"] ?? ""));
  expect(gtaErrorSchema).toEqual(read(contract.error_data));
});
