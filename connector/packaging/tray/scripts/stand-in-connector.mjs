// Puts a stand-in connector executable where Tauri's build expects the real one
// (`src-tauri/binaries/dmw-connector-<target triple>[.exe]`), unless one is there. The tray's
// tests and lints compile the app, and Tauri's build step checks that this file exists; they
// never run it. A real build copies the connector there (`npm run package` in connector/).
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const host = /^host: (.+)$/m.exec(execFileSync("rustc", ["-vV"], { encoding: "utf8" }))?.[1]?.trim();
if (host === undefined) throw new Error("rustc did not name its host target.");
const binaries = path.resolve(fileURLToPath(new URL("../src-tauri/binaries", import.meta.url)));
const file = path.join(binaries, `dmw-connector-${host}${host.includes("windows") ? ".exe" : ""}`);
if (!fs.existsSync(file)) {
  fs.mkdirSync(binaries, { recursive: true });
  fs.writeFileSync(file, "stand-in for the connector executable; never run\n");
  console.log(`wrote a stand-in connector at ${file}`);
}
