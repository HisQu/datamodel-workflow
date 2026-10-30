// Builds an unsigned release of the connector on this PC into a release folder that a DMW
// server offers (docs/connector-release.md RE-6): the connector-release job's steps for this
// system, without its updater key.
// - Windows: the tray and its installer. The tray checks no updates (updates.rs: no
//   DMW_UPDATER_PUBLIC_KEY), and the installer is not code-signed, so Windows warns (RE-4).
// - Linux and macOS: the connector's package and the install script (RE-7).
// The manifests offer the release for download only (write-release-manifest.mjs --unsigned).
// Runs on several systems add to one version folder: copy each one's files together, and the
// last run's manifests name them all.
//
// Usage: node build-unsigned-release.mjs <release folder>
// It writes <release folder>/<version>/ and <release folder>/current. CARGO_BUILD_JOBS caps the
// tray's build.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [releaseFolder] = process.argv.slice(2);
if (releaseFolder === undefined) throw new Error("Usage: node build-unsigned-release.mjs <release folder>");
// An interrupted build exits through its exit handlers, so its temporary folder goes too.
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => process.exit(130));

const tray = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const connector = path.resolve(tray, "..", "..");
const version = JSON.parse(fs.readFileSync(path.join(connector, "package.json"), "utf8")).version;
const out = path.resolve(releaseFolder, version);
const environment = { ...process.env };
delete environment.DMW_UPDATER_PUBLIC_KEY;
delete environment.TAURI_SIGNING_PRIVATE_KEY;

/** npm and npx are .cmd files on Windows, which only a shell runs. */
function run(directory, command) {
  console.log(`> ${command}   (in ${path.relative(process.cwd(), directory) || "."})`);
  execFileSync(command, { cwd: directory, env: environment, shell: true, stdio: "inherit" });
}

run(connector, "npm ci --no-audit --no-fund");
run(connector, "npm run package");
fs.mkdirSync(out, { recursive: true });
if (process.platform === "win32") {
  const target = "x86_64-pc-windows-msvc";
  const binaries = path.join(tray, "src-tauri", "binaries");
  fs.mkdirSync(binaries, { recursive: true });
  fs.copyFileSync(path.join(connector, "dist-sea", "dmw-connector.exe"), path.join(binaries, `dmw-connector-${target}.exe`));
  run(tray, "npm ci --no-audit --no-fund");
  // Cargo builds the tray in a temporary folder that goes on every exit (BV-12): no 1.5-4 GB stays
  // in the checkout, and no two release builds share Tauri's bundle step, which runs after cargo
  // releases its lock on a shared target folder.
  const cargoTarget = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-tray-target-"));
  process.on("exit", () => fs.rmSync(cargoTarget, { recursive: true, force: true }));
  environment.CARGO_TARGET_DIR = cargoTarget;
  run(tray, `npx tauri build --target ${target} --bundles nsis --config "{\\"version\\":\\"${version}\\"}"`);
  const nsis = path.join(cargoTarget, target, "release", "bundle", "nsis");
  const installers = fs.readdirSync(nsis).filter((name) => name.endsWith("-setup.exe"));
  if (installers.length !== 1) throw new Error(`Expected one installer in ${nsis}, found ${installers.length}.`);
  fs.copyFileSync(path.join(nsis, installers[0]), path.join(out, `dmw-connector-${version}-windows-x86_64-setup.exe`));
} else {
  execFileSync(process.execPath, [path.join(connector, "packaging", "unix", "pack-unix-package.mjs"), path.join(connector, "dist-sea", "dmw-connector"), out], { stdio: "inherit" });
}
execFileSync(process.execPath, [path.join(tray, "scripts", "write-release-manifest.mjs"), "--unsigned", out, version,
  `DMW Connector ${version} (unsigned local build)`], { stdio: "inherit" });
fs.writeFileSync(path.resolve(releaseFolder, "current"), `${version}\n`);
console.log(`Release ${version} is in ${path.resolve(releaseFolder)}: copy ${version}/ and current into the server's connector-releases/.`);
