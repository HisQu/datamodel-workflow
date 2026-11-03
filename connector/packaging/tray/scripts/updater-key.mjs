// DMW's connector updater key on the PC that signs releases (docs/connector-release.md RE-1;
// F159): the one key every tray trusts, made by us, no outside authority. Whoever holds it can
// ship code to every connector, so it never leaves the owner's machines: no fleet job, no CI, no
// log, no argument list but the one-second `generate` call on this PC, no repository.
//
//   node updater-key.mjs generate              makes the key once; refuses if one exists
//   node updater-key.mjs public-key            prints the public key (not secret) for tauri.conf.json
//   node updater-key.mjs backup --to <ssh host> [--dry-run]
//                                              copies the key and its password to another PC of the
//                                              owner's, into a user-only folder there
//
// The folder (DMW_UPDATER_KEY_FOLDER, default ~/.dmw-secrets/dmw-connector-updater) is readable by
// this user only and holds:
//   dmw-updater.key       the private key, encrypted by Tauri's signer with the password
//   dmw-updater.key.pub   the public key
//   password.dpapi        the password, a random one nobody saw, encrypted for this Windows user
//                         (DPAPI); `signingKey()` reads it for `sign-release.mjs`
// Windows only: DPAPI is Windows's. A release signed elsewhere uses the backup's key and password.
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import { keyIdText, verifyReleaseSignature } from "./release-signatures.mjs";

const tray = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const tauriCli = path.join(tray, "node_modules", "@tauri-apps", "cli", "tauri.js");
const KEY = "dmw-updater.key";
const PUBLIC_KEY = "dmw-updater.key.pub";
const PASSWORD = "password.dpapi";
/** The backup's folder on the other PC, under that user's profile. */
const BACKUP_FOLDER = ".dmw-secrets\\dmw-connector-updater-backup";
const SSH_DEADLINE_MS = 60_000;

export function keyFolder() {
  return process.env.DMW_UPDATER_KEY_FOLDER ?? path.join(os.homedir(), ".dmw-secrets", "dmw-connector-updater");
}

/**
 * Runs `command` and, if it fails, throws an error that names only `what` and the exit code. A
 * child's own error carries its arguments, its input and its output, any of which may hold the
 * key or its password, and Node prints all of them for an error nobody catches.
 */
function quietly(what, command) {
  try {
    return command();
  } catch (error) {
    throw new Error(`${what} failed (exit ${error?.status ?? "none"}${error?.signal ? `, ${error.signal}` : ""}).`);
  }
}

/** Runs a PowerShell script that holds no secret; the secret goes in on stdin and out on stdout. */
function powershell(what, script, input) {
  return quietly(what, () => execFileSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command", script], { input, encoding: "utf8", stdio: ["pipe", "pipe", "pipe"], windowsHide: true }).trim());
}

const PROTECT = "Add-Type -AssemblyName System.Security; $plain = [Console]::In.ReadToEnd(); "
  + "[Convert]::ToBase64String([Security.Cryptography.ProtectedData]::Protect([Text.Encoding]::UTF8.GetBytes($plain), $null, 'CurrentUser'))";
const UNPROTECT = "Add-Type -AssemblyName System.Security; $blob = [Convert]::FromBase64String([Console]::In.ReadToEnd().Trim()); "
  + "[Console]::Out.Write([Text.Encoding]::UTF8.GetString([Security.Cryptography.ProtectedData]::Unprotect($blob, $null, 'CurrentUser')))";

/** The key file and its password, for the signer's environment only. */
export function signingKey(folder = keyFolder()) {
  const keyFile = path.join(folder, KEY);
  const passwordFile = path.join(folder, PASSWORD);
  if (!fs.existsSync(keyFile) || !fs.existsSync(passwordFile)) {
    throw new Error(`No updater key in ${folder}: make it once with \`node connector/packaging/tray/scripts/updater-key.mjs generate\` (docs/connector-release.md RE-1).`);
  }
  return { keyFile, publicKeyFile: path.join(folder, PUBLIC_KEY), password: powershell("Reading the key's password", UNPROTECT, fs.readFileSync(passwordFile, "utf8")) };
}

/** Signs `file` for `version`: the password reaches Tauri's signer through its environment only. */
export function signFile(key, file, version) {
  quietly(`Signing ${path.basename(file)}`, () => execFileSync(process.execPath, [tauriCli, "signer", "sign", "--private-key-path", key.keyFile, "--app-version", version, file], {
    env: { ...process.env, TAURI_SIGNING_PRIVATE_KEY_PASSWORD: key.password },
    stdio: "ignore",
    windowsHide: true,
  }));
}

/**
 * PowerShell that leaves folder `$d` to this user alone (no inherited entries, full control for
 * the session's own identity, which an SSH session names too, unlike USERDOMAIN) and fails
 * unless that user's entry is the only one left.
 */
const RESTRICT_TO_THIS_USER = "$me = [Security.Principal.WindowsIdentity]::GetCurrent().Name; "
  + "icacls $d /inheritance:r /grant:r \"${me}:(OI)(CI)F\" | Out-Null; "
  + "$others = @((Get-Acl -LiteralPath $d).Access | Where-Object { $_.IdentityReference.Value -ne $me }); "
  + "if ($LASTEXITCODE -ne 0 -or $others.Count -ne 0) { throw 'The folder could not be made readable by this user alone.' }";

function restrictToThisUser(folder) {
  powershell("Making the key folder user-only", `$d = [Console]::In.ReadToEnd().Trim(); ${RESTRICT_TO_THIS_USER}`, folder);
}

function generate() {
  const folder = keyFolder();
  if (fs.existsSync(path.join(folder, KEY))) throw new Error(`${folder} already holds an updater key; a second one would cut off every tray built with the first.`);
  fs.mkdirSync(folder, { recursive: true });
  restrictToThisUser(folder);
  const password = randomBytes(32).toString("base64url");
  // The signer takes the password only as an argument here; no shell, so nothing records it.
  quietly("tauri signer generate", () => execFileSync(process.execPath, [tauriCli, "signer", "generate", "--ci", "--password", password, "--write-keys", path.join(folder, KEY)], { stdio: "ignore", windowsHide: true }));
  fs.writeFileSync(path.join(folder, PASSWORD), `${powershell("Storing the password", PROTECT, password)}\n`);
  // Proof that the stored key and password sign, and that the public key checks what they sign.
  const probeFolder = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-updater-key-probe-"));
  try {
    const probe = path.join(probeFolder, "probe.bin");
    fs.writeFileSync(probe, randomBytes(1024));
    signFile(signingKey(folder), probe, "0.0.1");
    verifyReleaseSignature({ bytes: fs.readFileSync(probe), signature: fs.readFileSync(`${probe}.sig`, "utf8"), publicKey: fs.readFileSync(path.join(folder, PUBLIC_KEY), "utf8"), version: "0.0.1" });
  } finally {
    fs.rmSync(probeFolder, { recursive: true, force: true });
  }
  console.log(`Made the updater key ${keyIdText(fs.readFileSync(path.join(folder, PUBLIC_KEY), "utf8"))} in ${folder}; a probe signed and verified.`);
  console.log("Next: put `node connector/packaging/tray/scripts/updater-key.mjs public-key` into tauri.conf.json's plugins.updater.pubkey, and make the backup.");
}

/** Runs a PowerShell script on `host`; it is encoded only so no shell on the way re-quotes it. */
function ssh(what, host, script, input) {
  const encoded = Buffer.from(script, "utf16le").toString("base64");
  return quietly(what, () => execFileSync("ssh", ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15", host, "powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded], { input, encoding: "utf8", timeout: SSH_DEADLINE_MS, killSignal: "SIGKILL", stdio: ["pipe", "pipe", "pipe"], windowsHide: true }).trim());
}

function backup(host, dryRun) {
  const folder = keyFolder();
  const key = signingKey(folder);
  const target = `$d = Join-Path $env:USERPROFILE '${BACKUP_FOLDER}'`;
  const existing = ssh("Looking at the backup's place", host, `${target}; if (Test-Path $d) { 'exists ' + $d } else { 'free ' + $d }`, "");
  console.log(`Backup target on ${host}: ${existing}`);
  if (existing.startsWith("exists")) throw new Error("A backup is there already; nothing was changed. Compare its public key before replacing it.");
  if (dryRun) return;
  // The secrets travel on stdin, inside the SSH connection; the script itself holds none.
  // The folder is this user's alone before anything is written into it.
  const write = `${target}; $in = [Console]::In.ReadToEnd() | ConvertFrom-Json; `
    + "New-Item -ItemType Directory -Path $d -Force | Out-Null; "
    + `${RESTRICT_TO_THIS_USER}; `
    + `Set-Content -LiteralPath (Join-Path $d '${KEY}') -Value $in.key -NoNewline -Encoding ASCII; `
    + `Set-Content -LiteralPath (Join-Path $d '${PUBLIC_KEY}') -Value $in.publicKey -NoNewline -Encoding ASCII; `
    + "Set-Content -LiteralPath (Join-Path $d 'password.txt') -Value $in.password -NoNewline -Encoding ASCII; "
    + "Set-Content -LiteralPath (Join-Path $d 'README.txt') -Value $in.readme -Encoding UTF8; "
    + `(Get-FileHash -LiteralPath (Join-Path $d '${PUBLIC_KEY}') -Algorithm SHA256).Hash`;
  const publicKey = fs.readFileSync(key.publicKeyFile, "utf8");
  const readme = [
    `DMW connector updater key ${keyIdText(publicKey)}: the backup of ${folder} on ${os.hostname()} (docs/connector-release.md RE-1).`,
    "Whoever holds dmw-updater.key and password.txt can ship code to every DMW Connector. Never copy, print or commit them.",
    "To sign on another PC: TAURI_SIGNING_PRIVATE_KEY_PASSWORD from password.txt, `tauri signer sign --private-key-path dmw-updater.key --app-version <v> <file>`.",
  ].join("\r\n");
  const remoteHash = ssh("Writing the backup", host, write, JSON.stringify({ key: fs.readFileSync(key.keyFile, "utf8"), publicKey, password: key.password, readme }));
  const localHash = execFileSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command", `(Get-FileHash -LiteralPath '${key.publicKeyFile}' -Algorithm SHA256).Hash`], { encoding: "utf8" }).trim();
  if (remoteHash.toUpperCase() !== localHash.toUpperCase()) throw new Error("The backup's public key differs from this one; check the backup by hand.");
  console.log(`Backed up key ${keyIdText(publicKey)} to ${host}, folder %USERPROFILE%\\${BACKUP_FOLDER} (user-only).`);
}

if (process.argv[1] !== undefined && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: { to: { type: "string" }, "dry-run": { type: "boolean", default: false } } });
  const [command] = positionals;
  if (process.platform !== "win32") throw new Error("The updater key's store is Windows's DPAPI; run this on the PC that signs.");
  if (command === "generate") generate();
  else if (command === "public-key") console.log(fs.readFileSync(path.join(keyFolder(), PUBLIC_KEY), "utf8").trim());
  else if (command === "backup" && values.to !== undefined) backup(values.to, values["dry-run"]);
  else throw new Error("Usage: node updater-key.mjs generate | public-key | backup --to <ssh host> [--dry-run]");
}
