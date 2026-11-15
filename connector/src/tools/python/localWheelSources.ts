import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

import type { CarriedWheel } from "../../packaged/bundledFiles.js";

/** The packages of scripts/tool_wheels.toml, asserted equal to it by server/tests/setup/test_pins.py. */
const firstPartyNames = ["embedding", "dmw-text-corpus", "dmw-annual-reports", "dmw-rg"];
const normalize = (name: string): string => name.toLowerCase().replaceAll(/[-_.]+/g, "-");

/** Whether a package is one of DMW's own, which no public index has. */
export function isFirstPartyPackage(name: string): boolean {
  return firstPartyNames.includes(normalize(name));
}

interface LocalWheel {
  readonly version: string;
  readonly file: string;
  /** Carried by the release: the reviewed bytes, which win over a wheel folder's file of the same version. */
  readonly carried: boolean;
  /** Hashed only for a wheel the tool's pin selects. */
  readonly sha256: () => string;
}

/** Direct wheel constraints exclude index candidates for direct and transitive uses.
 * Reserve known internal names even when their wheel folder is absent. A carried wheel
 * is pinned to the digest of the bytes the release carries, so a changed file fails uv's
 * hash check; a wheel in a `find_links` folder to the digest of the file as it is. */
export function localWheelConstraints(folders: readonly string[], carried: readonly CarriedWheel[], dependencies: readonly string[]): string {
  const wheels = new Map<string, LocalWheel[]>();
  const add = (file: string, sha256: () => string, isCarried: boolean): void => {
    const match = /^([^-]+)-([^-]+)-.*\.whl$/.exec(path.basename(file));
    if (match?.[1] === undefined || match[2] === undefined) return;
    const name = normalize(match[1]);
    const entries = wheels.get(name) ?? [];
    entries.push({ version: match[2], file: path.resolve(file), carried: isCarried, sha256 });
    wheels.set(name, entries);
  };
  for (const wheel of carried) add(wheel.file, () => wheel.sha256, true);
  for (const folder of folders) {
    if (!fs.existsSync(folder)) continue;
    for (const file of fs.readdirSync(folder)) add(path.join(folder, file), () => createHash("sha256").update(fs.readFileSync(path.join(folder, file))).digest("hex"), false);
  }
  return [...new Set([...firstPartyNames, ...wheels.keys()])].sort().map((name) => {
    const declared = dependencies.find((dependency) => normalize(dependency.split(/[[=]/)[0] ?? "") === name);
    const version = declared?.split("==")[1];
    const matching = (wheels.get(name) ?? []).filter((wheel) => version === undefined || wheel.version === version);
    // A version the release carries comes from the release: its reviewed bytes, not another build
    // of that version in a wheel folder (those builds aren't reproducible, connector-release.md RE-2).
    const carriedVersions = new Set(matching.filter((wheel) => wheel.carried).map((wheel) => wheel.version));
    const preferred = matching.filter((wheel) => wheel.carried || !carriedVersions.has(wheel.version));
    // The same bytes carried and in a wheel folder are one candidate: the carried one, listed first.
    const byDigest = new Map<string, { readonly file: string; readonly sha256: string }>();
    for (const wheel of preferred) {
      const sha256 = wheel.sha256();
      if (!byDigest.has(sha256)) byDigest.set(sha256, { file: wheel.file, sha256 });
    }
    const candidates = [...byDigest.values()];
    // Fail closed for absent or ambiguous wheels, including transitive requirements.
    if (candidates.length !== 1) return `${name}>=0,<0`;
    const wheel = candidates[0];
    if (wheel === undefined) throw new Error("Missing local wheel candidate.");
    return `${name} @ ${pathToFileURL(wheel.file).href}#sha256=${wheel.sha256}`;
  }).join("\n") + "\n";
}
