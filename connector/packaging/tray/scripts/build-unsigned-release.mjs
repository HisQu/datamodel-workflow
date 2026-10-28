// Builds an unsigned Windows release of the connector on this PC into a release folder that a
// DMW server offers (docs/connector-release.md RE-6), the steps of the connector-release job
// without its updater key. The tray it builds checks no updates (updates.rs: no
// DMW_UPDATER_PUBLIC_KEY), the installer is not code-signed, so Windows warns (RE-4), and the
// manifests offer it for download only (write-release-manifest.mjs --unsigned).
//
// Usage: node build-unsigned-release.mjs <release folder>
// It writes <release folder>/<version>/ and <release folder>/current. CARGO_BUILD_JOBS caps the
// tray's build.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [releaseFolder] = process.argv.slice(2);
if (releaseFolder === undefined) throw new Error("Usage: node build-unsigned-release.mjs <release folder>");
if (process.platform !== "win32") throw new Error("This builds the Windows installer; run it on Windows.");

const tray = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const connector = path.resolve(tray, "..", "..");
const target = "x86_64-pc-windows-msvc";
const version = JSON.parse(fs.readFileSync(path.join(connector, "package.json"), "utf8")).version;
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
const binaries = path.join(tray, "src-tauri", "binaries");
fs.mkdirSync(binaries, { recursive: true });
fs.copyFileSync(path.join(connector, "dist-sea", "dmw-connector.exe"), path.join(binaries, `dmw-connector-${target}.exe`));
run(tray, "npm ci --no-audit --no-fund");
run(tray, `npx tauri build --target ${target} --bundles nsis --config "{\\"version\\":\\"${version}\\"}"`);

const nsis = path.join(tray, "src-tauri", "target", target, "release", "bundle", "nsis");
const installers = fs.readdirSync(nsis).filter((name) => name.endsWith("-setup.exe"));
if (installers.length !== 1) throw new Error(`Expected one installer in ${nsis}, found ${installers.length}.`);
const out = path.resolve(releaseFolder, version);
fs.mkdirSync(out, { recursive: true });
fs.copyFileSync(path.join(nsis, installers[0]), path.join(out, `dmw-connector-${version}-windows-x86_64-setup.exe`));
execFileSync(process.execPath, [path.join(tray, "scripts", "write-release-manifest.mjs"), "--unsigned", out, version,
  `DMW Connector ${version} (unsigned local build)`], { stdio: "inherit" });
fs.writeFileSync(path.resolve(releaseFolder, "current"), `${version}\n`);
console.log(`Release ${version} is in ${path.resolve(releaseFolder)}: copy ${version}/ and current into the server's connector-releases/.`);
