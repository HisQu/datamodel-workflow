#!/usr/bin/env node
// Fails when a second LLM provider layer creeps into the connector (ADR-0020): a provider
// SDK among the direct dependencies, or a provider host or wire-format field in `src/`
// outside the GTA layer. The lists are in scripts/provider-boundary.mjs.
//   node scripts/check-provider-boundary.mjs [connector folder]
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  allowedPackages,
  allowedSourceFolders,
  forbiddenPackages,
  forbiddenPackageScopes,
  providerHosts,
  providerRequestFields,
} from "./provider-boundary.mjs";

const connectorDirectory = path.resolve(process.argv[2] ?? path.join(path.dirname(fileURLToPath(import.meta.url)), ".."));

function isAllowedPackage(name) {
  return allowedPackages.some((allowed) => (allowed.endsWith("/*") ? name.startsWith(allowed.slice(0, -1)) : name === allowed));
}

function isForbiddenPackage(name) {
  if (isAllowedPackage(name)) return false;
  return forbiddenPackages.includes(name) || forbiddenPackageScopes.some((scope) => name.startsWith(scope));
}

function readJson(file) {
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, "utf8")) : null;
}

/** Direct dependencies of the manifest and of the lockfile's root package. */
function dependencyViolations() {
  const sections = ["dependencies", "devDependencies", "optionalDependencies", "peerDependencies"];
  const sources = [
    ["package.json", readJson(path.join(connectorDirectory, "package.json"))],
    ["package-lock.json", readJson(path.join(connectorDirectory, "package-lock.json"))?.packages?.[""]],
  ];
  return sources.flatMap(([file, manifest]) =>
    manifest == null
      ? []
      : sections.flatMap((section) =>
          Object.keys(manifest[section] ?? {})
            .filter(isForbiddenPackage)
            .map((name) => `${file}: ${section} has the provider SDK ${name}`),
        ),
  );
}

function isAllowedSource(relativePath) {
  return allowedSourceFolders.some((folder) =>
    folder.startsWith("**/") ? relativePath.includes(`/${folder.slice(3)}`) || relativePath.startsWith(folder.slice(3)) : relativePath.startsWith(folder),
  );
}

function sourceFiles(directory) {
  if (!fs.existsSync(directory)) return [];
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(directory, entry.name);
    return entry.isDirectory() ? sourceFiles(full) : [full];
  });
}

/** Provider hosts and wire-format fields in `src/`, outside the GTA layer and generated types. */
function sourceViolations() {
  const sourceDirectory = path.join(connectorDirectory, "src");
  const terms = [...providerHosts.map((term) => ["provider host", term]), ...providerRequestFields.map((term) => ["provider request field", term])];
  return sourceFiles(sourceDirectory).flatMap((file) => {
    const relativePath = path.relative(sourceDirectory, file).split(path.sep).join("/");
    if (isAllowedSource(relativePath)) return [];
    return fs
      .readFileSync(file, "utf8")
      .split("\n")
      .flatMap((line, index) =>
        terms.filter(([, term]) => line.includes(term)).map(([kind, term]) => `src/${relativePath}:${index + 1}: ${kind} ${term}`),
      );
  });
}

const violations = [...dependencyViolations(), ...sourceViolations()];
if (violations.length > 0) {
  console.error("Provider boundary (ADR-0020): only GTA calls LLM provider APIs; keep provider code in src/gta/ or in GTA itself.");
  for (const violation of violations) console.error(`  ${violation}`);
  process.exit(1);
}
console.log(`Provider boundary (ADR-0020): no provider SDK or wire format outside src/gta/ in ${path.basename(connectorDirectory)}.`);
