// Packs the connector executable built on this Linux or macOS system (`npm run package`,
// scripts/package-sea.mjs) as its release package, and puts the install script beside it
// (docs/connector-release.md RE-7). The release job runs it on each Linux and macOS runner; the
// unsigned local build runs it here (build-unsigned-release.mjs).
//
// Usage: node pack-unix-package.mjs <executable> <release version folder>
// It writes into the folder:
//   dmw-connector-<version>-<os>-<arch>.tar.gz   the executable alone, as `dmw-connector`
//   dmw-connector-<version>-install.sh           install.sh, which the server serves at /connector/install.sh
// The version is connector/package.json's; os and arch name this system as the release does.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [executable, releaseFolder] = process.argv.slice(2);
if (executable === undefined || releaseFolder === undefined) throw new Error("Usage: node pack-unix-package.mjs <executable> <release version folder>");
const systems = { linux: "linux", darwin: "darwin" };
const cpus = { x64: "x86_64", arm64: "aarch64" };
const system = systems[process.platform];
const cpu = cpus[process.arch];
if (system === undefined || cpu === undefined) throw new Error(`No release package for ${process.platform}-${process.arch}: it packs the executable built on Linux or macOS.`);

const here = path.dirname(fileURLToPath(import.meta.url));
const version = JSON.parse(fs.readFileSync(path.resolve(here, "..", "..", "package.json"), "utf8")).version;
const out = path.resolve(releaseFolder);
fs.mkdirSync(out, { recursive: true });

const staging = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-connector-package-"));
try {
  fs.copyFileSync(executable, path.join(staging, "dmw-connector"));
  fs.chmodSync(path.join(staging, "dmw-connector"), 0o755);
  const packageFile = path.join(out, `dmw-connector-${version}-${system}-${cpu}.tar.gz`);
  // No macOS metadata files (._*) in the archive.
  execFileSync("tar", ["-czf", packageFile, "-C", staging, "dmw-connector"], { stdio: "inherit", env: { ...process.env, COPYFILE_DISABLE: "1" } });
  fs.copyFileSync(path.join(here, "install.sh"), path.join(out, `dmw-connector-${version}-install.sh`));
  console.log(`packed ${packageFile} (${String(Math.round(fs.statSync(packageFile).size / 1e6))} MB) and the install script`);
} finally {
  fs.rmSync(staging, { recursive: true, force: true });
}
