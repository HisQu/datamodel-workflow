// Builds the connector as one executable: a Node 24 single executable application (SEA),
// F47 and docs/plans/connector-installer.md CI-3. Node 24's SEA runs one CommonJS script and
// its `require` sees only Node's built-ins, so:
// - the connector and its pure-JS dependencies become one CommonJS bundle (esbuild);
// - the files it carries (tool SDKs, the keyring add-on, the ACP adapters, versions.toml and the
//   reviewed first-party wheels) are embedded as assets, which src/packaged/bundledFiles.ts
//   writes out once when they are used;
// - each ACP adapter (top-level await, so it can't join a CommonJS bundle) becomes its own ESM
//   bundle, imported from its asset file in its own process (`__adapter`, internalCommands.ts).
//
// Usage: node scripts/package-sea.mjs --out <folder> [--node <node binary>] [--keyring <add-on>]
//                                     [--carry-wheels <folder> | --without-git-wheels]
//   --node and --keyring cross-build for another system of the same kind; by default the
//   running Node and this system's keyring add-on are used. uv builds the wheels (scripts/tool_wheels.py).
//   --carry-wheels: a folder of the reviewed wheels of packages from other Git repositories, such
//   as `embedding`, which the executable then carries too, each only with the digest the manifest
//   pins (docs/connector-release.md RE-2). The build stops unless it carries a wheel of every
//   package the manifest pins (carried-wheels.mjs); --without-git-wheels lets a build no tester
//   gets, such as the packaged install test, lack the Git packages' wheels.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import * as esbuild from "esbuild";

import { missingToolWheels } from "./carried-wheels.mjs";

const connectorFolder = path.resolve(fileURLToPath(new URL("..", import.meta.url)));
const repositoryFolder = path.dirname(connectorFolder);
const { values } = parseArgs({ options: { out: { type: "string" }, node: { type: "string" }, keyring: { type: "string" }, "carry-wheels": { type: "string" }, "without-git-wheels": { type: "boolean" } } });
if (values.out === undefined) throw new Error("Usage: node scripts/package-sea.mjs --out <folder> [--node <binary>] [--keyring <add-on>]");
const outFolder = path.resolve(values.out);
fs.mkdirSync(outFolder, { recursive: true });
// The bundles, wheels and blob are built in a temporary folder that goes on every exit, a failed
// build's too, so only the executable stays in the output folder (BV-12).
const workFolder = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-connector-sea-"));
process.on("exit", () => fs.rmSync(workFolder, { recursive: true, force: true }));
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => process.exit(130));

const requireFromConnector = createRequire(path.join(connectorFolder, "package.json"));
const manifest = JSON.parse(fs.readFileSync(path.join(connectorFolder, "package.json"), "utf8"));
const keyringPackage = {
  win32: `@napi-rs/keyring-win32-${process.arch}-msvc`,
  darwin: `@napi-rs/keyring-darwin-${process.arch}`,
  linux: `@napi-rs/keyring-linux-${process.arch}-gnu`,
}[process.platform];
const keyringAddon = values.keyring === undefined ? requireFromConnector.resolve(keyringPackage) : path.resolve(values.keyring);
const baseNode = values.node === undefined ? process.execPath : path.resolve(values.node);
const isWindows = path.extname(baseNode).toLowerCase() === ".exe";
const isMac = values.node === undefined ? process.platform === "darwin" : false;

/** The adapters the connector carries, as internalCommands.ts imports them, and their asset names. */
const adapters = {
  "@agentclientprotocol/claude-agent-acp/dist/index.js": "adapters/claude-agent-acp.mjs",
  "@agentclientprotocol/codex-acp/dist/index.js": "adapters/codex-acp.mjs",
};
/**
 * The files bundledFiles.ts names, with where each comes from: the lockfile names the bundled
 * agent programs (bundledPrograms.ts), versions.toml the uv a PC without one downloads (uvProgram.ts).
 */
const carriedFiles = {
  ...Object.fromEntries(["tool-launchers/node/dmw_node_launcher.mjs", "tool-launchers/python/dmw_tool_launcher.py", "package-lock.json"].map((name) => [name, path.join(connectorFolder, name)])),
  "versions.toml": path.join(repositoryFolder, "versions.toml"),
};

const packagedOnly = {
  name: "packaged-only",
  setup(build) {
    // The version is fixed at build time: no package.json travels with the executable.
    build.onLoad({ filter: /[\\/]config[\\/]connectorVersion\.ts$/ }, () => ({
      contents: `export const connectorVersion: string = ${JSON.stringify(manifest.version)};`,
      loader: "ts",
    }));
    build.onResolve({ filter: /^@napi-rs\/keyring$/ }, () => ({ path: "keyring", namespace: "packaged" }));
    for (const specifier of Object.keys(adapters)) {
      build.onResolve({ filter: new RegExp(`^${specifier.replace(/[/.]/g, "\\$&")}$`) }, () => ({ path: specifier, namespace: "packaged" }));
    }
    build.onLoad({ filter: /.*/, namespace: "packaged" }, (args) => {
      const loadBundled = `const { bundledFilePath } = require("./packaged/bundledFiles.ts");`;
      const resolveDir = path.join(connectorFolder, "src");
      if (args.path === "keyring") {
        return { contents: `${loadBundled} const addon = { exports: {} }; process.dlopen(addon, bundledFilePath("keyring.node")); module.exports = addon.exports;`, loader: "js", resolveDir };
      }
      const asset = adapters[args.path];
      return { contents: `${loadBundled} const { pathToFileURL } = require("node:url"); module.exports = import(pathToFileURL(bundledFilePath(${JSON.stringify(asset)})).href);`, loader: "js", resolveDir };
    });
  },
};

const started = Date.now();
await esbuild.build({
  entryPoints: [path.join(connectorFolder, "src", "cli", "main.ts")],
  bundle: true, platform: "node", target: "node24", format: "cjs", minify: true,
  outfile: path.join(workFolder, "connector.cjs"), plugins: [packagedOnly], logLevel: "warning",
  // import.meta.url has no meaning in a CommonJS bundle; the executable's own path stands in.
  // Only development paths use it (packagedRuntime.ts, bundledFiles.ts).
  define: { "import.meta.url": "__dmwImportMetaUrl" },
  banner: { js: `const __dmwImportMetaUrl = require("node:url").pathToFileURL(process.execPath).href;` },
});
for (const [specifier, asset] of Object.entries(adapters)) {
  await esbuild.build({
    entryPoints: [requireFromConnector.resolve(specifier)],
    bundle: true, platform: "node", target: "node24", format: "esm", minify: true,
    outfile: path.join(workFolder, asset), logLevel: "warning",
    // CommonJS dependencies inside an ESM bundle need `require`.
    banner: { js: `import { createRequire as __dmwCreateRequire } from "node:module"; const require = __dmwCreateRequire(import.meta.url);` },
    // The programs stay out of the executable: a packaged connector downloads the bundled one the
    // lockfile pins once the PC owner confirms (bundledPrograms.ts), or runs their own install.
    external: ["@anthropic-ai/claude-agent-sdk-*", "@openai/codex-*"],
  });
}

// The reviewed first-party wheels tools pin, built from this checkout and refused unless each has
// its pinned digest (scripts/tool_wheels.toml), so an installed connector needs no wheel folder.
const wheelsFolder = path.join(workFolder, "tool-wheels");
const python = /^python = "([0-9.]+)"$/m.exec(fs.readFileSync(path.join(repositoryFolder, "versions.toml"), "utf8"))?.[1];
if (python === undefined) throw new Error("versions.toml names no python");
const reviewedWheels = values["carry-wheels"] === undefined ? [] : ["--wheels", path.resolve(values["carry-wheels"])];
execFileSync("uv", ["run", "--no-project", "--python", python, "--", "python", path.join(repositoryFolder, "scripts", "tool_wheels.py"), "--release", "--out", wheelsFolder, ...reviewedWheels], { stdio: "inherit" });
const carriedWheels = fs.readdirSync(wheelsFolder).filter((name) => name.endsWith(".whl"));
const missingWheels = missingToolWheels(fs.readFileSync(path.join(repositoryFolder, "scripts", "tool_wheels.toml"), "utf8"), carriedWheels, { withoutGitWheels: values["without-git-wheels"] === true });
if (missingWheels.length > 0) {
  throw new Error(`This build carries no wheel of ${missingWheels.join(", ")}, which the library's tools pin: pass --carry-wheels <folder> with the reviewed wheel (docs/connector-release.md RE-2), or --without-git-wheels for a build no tester gets.`);
}

const seaConfig = {
  main: path.join(workFolder, "connector.cjs"),
  output: path.join(workFolder, "sea-prep.blob"),
  disableExperimentalSEAWarning: true,
  useCodeCache: false,
  assets: {
    "keyring.node": keyringAddon,
    ...carriedFiles,
    ...Object.fromEntries(carriedWheels.map((name) => [`tool-wheels/${name}`, path.join(wheelsFolder, name)])),
    ...Object.fromEntries(Object.values(adapters).map((asset) => [asset, path.join(workFolder, asset)])),
  },
};
fs.writeFileSync(path.join(workFolder, "sea-config.json"), JSON.stringify(seaConfig));
execFileSync(process.execPath, ["--experimental-sea-config", path.join(workFolder, "sea-config.json")], { stdio: "inherit" });

const executable = path.join(outFolder, isWindows ? "dmw-connector.exe" : "dmw-connector");
fs.copyFileSync(baseNode, executable);
fs.chmodSync(executable, 0o755);
// macOS: Node's own signature must go before the blob is injected, and Apple Silicon runs no
// unsigned code, so the result gets an ad-hoc signature (Node 24 SEA docs). Developer ID
// signing and notarisation come later (O-4).
if (isMac) execFileSync("codesign", ["--remove-signature", executable], { stdio: "inherit" });
const postject = path.join(connectorFolder, "node_modules", "postject", "dist", "cli.js");
execFileSync(process.execPath, [
  postject, executable, "NODE_SEA_BLOB", seaConfig.output,
  "--sentinel-fuse", "NODE_SEA_FUSE_fce680ab2cc467b6e072b8b5df1996b2",
  ...(isMac ? ["--macho-segment-name", "NODE_SEA"] : []),
  "--overwrite",
], { stdio: "inherit" });
if (isMac) execFileSync("codesign", ["--sign", "-", executable], { stdio: "inherit" });
console.log(`built ${executable} (${String(Math.round(fs.statSync(executable).size / 1e6))} MB) in ${String(Date.now() - started)} ms`);
