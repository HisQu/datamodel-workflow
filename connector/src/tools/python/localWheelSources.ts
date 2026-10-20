import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const firstPartyNames = ["embedding", "dmw-annual-reports", "dmw-text-corpus"];
const normalize = (name: string): string => name.toLowerCase().replaceAll(/[-_.]+/g, "-");

/** Direct wheel constraints exclude index candidates for direct and transitive uses.
 * Reserve known internal names even when their wheel folder is absent. */
export function localWheelConstraints(folders: readonly string[], dependencies: readonly string[]): string {
  const wheels = new Map<string, { version: string; file: string }[]>();
  for (const folder of folders) {
    if (!fs.existsSync(folder)) continue;
    for (const file of fs.readdirSync(folder)) {
      const match = /^([^-]+)-([^-]+)-.*\.whl$/.exec(file);
      if (match?.[1] === undefined || match[2] === undefined) continue;
      const name = normalize(match[1]);
      const entries = wheels.get(name) ?? [];
      entries.push({ version: match[2], file: path.resolve(folder, file) });
      wheels.set(name, entries);
    }
  }
  return [...new Set([...firstPartyNames, ...wheels.keys()])].sort().map((name) => {
    const declared = dependencies.find((dependency) => normalize(dependency.split(/[[=]/)[0] ?? "") === name);
    const version = declared?.split("==")[1];
    const candidates = (wheels.get(name) ?? []).filter((wheel) => version === undefined || wheel.version === version);
    // Fail closed for absent or ambiguous wheels, including transitive requirements.
    if (candidates.length !== 1) return `${name}>=0,<0`;
    const wheel = candidates[0];
    if (wheel === undefined) throw new Error("Missing local wheel candidate.");
    const hash = createHash("sha256").update(fs.readFileSync(wheel.file)).digest("hex");
    return `${name} @ ${pathToFileURL(wheel.file).href}#sha256=${hash}`;
  }).join("\n") + "\n";
}
