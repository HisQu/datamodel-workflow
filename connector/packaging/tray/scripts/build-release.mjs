// Builds a release of the connector on this PC, usually as a fleet job, into a release folder
// that a DMW server offers (docs/connector-release.md RE-2): the connector-release job's steps
// for this system. It needs no secret: the tray it builds trusts DMW's updater public key from
// tauri.conf.json, and the update files are signed afterwards on the PC that holds the private
// key (`just connector-release-sign`). Until then the release is offered for download only.
// - Windows: the tray and its installer, which is also the update. The installer is not
//   code-signed, so Windows warns at the first install (RE-4).
// - Linux and macOS: the connector's package and the install script (RE-7).
// The manifests offer the release for download only (write-release-manifest.mjs --unsigned).
// Runs on several systems add to one version folder: copy each one's files together, and the
// last run's manifests name them all.
//
// Usage: node build-release.mjs <release folder> [--tauri-config <file>] [--carry-wheels <folder> | --without-git-wheels]
// It writes <release folder>/<version>/ and <release folder>/current. CARGO_BUILD_JOBS caps the
// tray's build. --tauri-config merges a test identity's configuration (plan CI-7.1: its own name,
// identifier, link scheme and updater key) over the product's. --carry-wheels names the folder of
// the reviewed wheels from other Git repositories, such as `embedding`, that the connector then
// carries, each refused unless it has the digest scripts/tool_wheels.toml pins (RE-2); without
// it the build stops, unless --without-git-wheels says no tester gets it (package-sea.mjs).
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const { values: options, positionals } = parseArgs({ allowPositionals: true, options: { "tauri-config": { type: "string" }, "carry-wheels": { type: "string" }, "without-git-wheels": { type: "boolean" } } });
const [releaseFolder] = positionals;
if (releaseFolder === undefined) throw new Error("Usage: node build-release.mjs <release folder> [--tauri-config <file>] [--carry-wheels <folder> | --without-git-wheels]");
// An interrupted build exits through its exit handlers, so its temporary folder goes too.
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => process.exit(130));

const tray = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const connector = path.resolve(tray, "..", "..");
const version = JSON.parse(fs.readFileSync(path.join(connector, "package.json"), "utf8")).version;
const out = path.resolve(releaseFolder, version);
const environment = { ...process.env };
// The build never signs: no private key reaches it, even one a caller's environment holds.
for (const name of ["TAURI_SIGNING_PRIVATE_KEY", "TAURI_SIGNING_PRIVATE_KEY_PATH", "TAURI_SIGNING_PRIVATE_KEY_PASSWORD"]) delete environment[name];
const tauriConfigFile = options["tauri-config"] === undefined ? null : path.resolve(options["tauri-config"]);
if (tauriConfigFile?.includes('"')) throw new Error("The --tauri-config path may not hold a double quote.");
if (tauriConfigFile !== null) refuseInsecureProductUpdates(JSON.parse(fs.readFileSync(tauriConfigFile, "utf8")));
const tauriConfig = tauriConfigFile === null ? "" : ` --config "${tauriConfigFile}"`;
const reviewedWheels = options["carry-wheels"] === undefined ? null : path.resolve(options["carry-wheels"]);
if (reviewedWheels?.includes('"')) throw new Error("The --carry-wheels path may not hold a double quote.");
const carryWheels = reviewedWheels !== null ? ` -- --carry-wheels "${reviewedWheels}"` : options["without-git-wheels"] === true ? " -- --without-git-wheels" : "";

/**
 * A test identity's proof may fetch its updates from a disposable server over plain HTTP; the
 * product never does: an overlay that allows it must give its own identifier too, so such a build
 * can't be the product's release (F159).
 */
function refuseInsecureProductUpdates(overlay) {
  const insecure = overlay?.plugins?.updater?.dangerousInsecureTransportProtocol === true;
  const product = JSON.parse(fs.readFileSync(path.join(tray, "src-tauri", "tauri.conf.json"), "utf8")).identifier;
  if (insecure && (typeof overlay.identifier !== "string" || overlay.identifier === product)) {
    throw new Error(`--tauri-config allows plain-HTTP updates: only a test identity may, never ${product}.`);
  }
}

/** npm and npx are .cmd files on Windows, which only a shell runs. */
function run(directory, command) {
  console.log(`> ${command}   (in ${path.relative(process.cwd(), directory) || "."})`);
  execFileSync(command, { cwd: directory, env: environment, shell: true, stdio: "inherit" });
}

run(connector, "npm ci --no-audit --no-fund");
run(connector, `npm run package${carryWheels}`);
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
  run(tray, `npx tauri build --target ${target} --bundles nsis --config "{\\"version\\":\\"${version}\\"}"${tauriConfig}`);
  const nsis = path.join(cargoTarget, target, "release", "bundle", "nsis");
  const installers = fs.readdirSync(nsis).filter((name) => name.endsWith("-setup.exe"));
  if (installers.length !== 1) throw new Error(`Expected one installer in ${nsis}, found ${installers.length}.`);
  fs.copyFileSync(path.join(nsis, installers[0]), path.join(out, `dmw-connector-${version}-windows-x86_64-setup.exe`));
} else {
  execFileSync(process.execPath, [path.join(connector, "packaging", "unix", "pack-unix-package.mjs"), path.join(connector, "dist-sea", "dmw-connector"), out], { stdio: "inherit" });
}
execFileSync(process.execPath, [path.join(tray, "scripts", "write-release-manifest.mjs"), "--unsigned", out, version,
  `DMW Connector ${version}`], { stdio: "inherit" });
fs.writeFileSync(path.resolve(releaseFolder, "current"), `${version}\n`);
console.log(`Release ${version} is in ${path.resolve(releaseFolder)}: copy ${version}/ and current into the server's connector-releases/.`);
