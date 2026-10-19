#!/usr/bin/env node
// Exports the pinned GTA's stdio contract into schema/gta/ (ADR-0020), with the requirement
// and resolution time from the connector configuration's defaults, its one place. Run
// `npm run gta:generate` after changing the pin; the contract test fails until then.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const projectDirectory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const configurationSchema = JSON.parse(fs.readFileSync(path.join(projectDirectory, "schema/connector-config.schema.json"), "utf8"));
const gta = configurationSchema.$defs.GtaConfiguration.properties;
const outputDirectory = path.join(projectDirectory, "schema/gta");

fs.rmSync(outputDirectory, { recursive: true, force: true });
execFileSync(
  "uv",
  ["tool", "run", "--isolated", "--python", gta.requires_python.default, "--exclude-newer", gta.exclude_newer.default,
    "--from", gta.requirement.default, "gta", "schema", "export", outputDirectory],
  { stdio: "inherit" },
);
console.log(`exported GTA's contract to ${path.relative(projectDirectory, outputDirectory)}`);
