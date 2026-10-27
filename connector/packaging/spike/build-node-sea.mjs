// Spike only: builds the connector as a Node 24 single executable application (SEA).
// Node 24's SEA runs one CommonJS script and `require` sees only built-ins, so:
// - the connector and its pure-JS dependencies become one CommonJS bundle (esbuild);
// - the keyring add-on is embedded as an asset and loaded with `process.dlopen` from a cache file;
// - each ACP adapter (top-level await, so it can't join a CommonJS bundle) becomes its own ESM
//   bundle, embedded as an asset and imported from a cache file when its process starts.
// Usage: node build-node-sea.mjs <connector folder> <out folder> <esbuild module> <postject bin>
//          [<target node binary> <target keyring .node>]   (another system: the blob is the same)
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [connectorFolder, outFolder, esbuildModule, postjectBin, targetNode, targetAddon] = process.argv.slice(2).map((value) => path.resolve(value));
const esbuild = await import(pathToFileURL(esbuildModule).href);
fs.mkdirSync(outFolder, { recursive: true });
const requireFromConnector = createRequire(path.join(connectorFolder, "package.json"));
const addonPackage = `@napi-rs/keyring-${process.platform}-${process.arch}${process.platform === "win32" ? "-msvc" : process.platform === "linux" ? "-gnu" : ""}`;
const addonPath = targetAddon ?? requireFromConnector.resolve(addonPackage);
const baseNode = targetNode ?? process.execPath;
const adapterEntries = {
  "claude-code": "@agentclientprotocol/claude-agent-acp/dist/index.js",
  codex: "@agentclientprotocol/codex-acp/dist/index.js",
};

// The runtime half: writes an embedded asset once into a cache folder named by its hash.
const assetCache = `
const sea = require("node:sea"), fs = require("node:fs"), path = require("node:path"), os = require("node:os"), crypto = require("node:crypto");
function cachedAsset(name, fileName) {
  const bytes = Buffer.from(sea.getRawAsset(name));
  const hash = crypto.createHash("sha256").update(bytes).digest("hex").slice(0, 16);
  const base = process.env.DMW_CONNECTOR_DATA_DIRECTORY || path.join(os.tmpdir(), "dmw-connector");
  const file = path.join(base, "runtime", hash, fileName);
  if (!fs.existsSync(file)) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file + ".tmp", bytes); fs.renameSync(file + ".tmp", file); }
  return file;
}
module.exports = { cachedAsset };`;

const seaShims = {
  name: "sea-shims",
  setup(build) {
    build.onResolve({ filter: /^@napi-rs\/keyring$/ }, () => ({ path: "keyring", namespace: "sea" }));
    build.onResolve({ filter: /^dmw-sea-asset-cache$/ }, () => ({ path: "asset-cache", namespace: "sea" }));
    for (const [agentId, entry] of Object.entries(adapterEntries)) {
      build.onResolve({ filter: new RegExp(`^${entry.replace(/[/.]/g, "\\$&")}$`) }, () => ({ path: `adapter:${agentId}`, namespace: "sea" }));
    }
    build.onLoad({ filter: /.*/, namespace: "sea" }, (args) => {
      if (args.path === "asset-cache") return { contents: assetCache, loader: "js" };
      if (args.path === "keyring") {
        return { contents: `const { cachedAsset } = require("dmw-sea-asset-cache"); const m = { exports: {} }; process.dlopen(m, cachedAsset("keyring.node", "keyring.node")); module.exports = m.exports;`, loader: "js" };
      }
      const agentId = args.path.slice("adapter:".length);
      return { contents: `const { cachedAsset } = require("dmw-sea-asset-cache"); const { pathToFileURL } = require("node:url"); module.exports = import(pathToFileURL(cachedAsset("adapter-${agentId}.mjs", "adapter-${agentId}.mjs")).href);`, loader: "js" };
    });
  },
};

const started = Date.now();
await esbuild.build({
  entryPoints: [path.join(connectorFolder, "packaging", "spike", "entry.mjs")],
  bundle: true, platform: "node", target: "node24", format: "cjs", minify: true,
  outfile: path.join(outFolder, "bundle.cjs"), plugins: [seaShims], logLevel: "warning",
  // import.meta.url has no meaning in a CommonJS bundle; the executable's own path stands in.
  define: { "import.meta.url": "__dmwImportMetaUrl" },
  banner: { js: `const __dmwImportMetaUrl = require("node:url").pathToFileURL(process.execPath).href;` },
});
for (const [agentId, entry] of Object.entries(adapterEntries)) {
  await esbuild.build({
    entryPoints: [requireFromConnector.resolve(entry)],
    bundle: true, platform: "node", target: "node24", format: "esm", minify: true,
    outfile: path.join(outFolder, `adapter-${agentId}.mjs`), logLevel: "warning",
    // CommonJS dependencies inside an ESM bundle need require; native agent programs stay outside.
    banner: { js: `import { createRequire as __dmwCreateRequire } from "node:module"; const require = __dmwCreateRequire(import.meta.url);` },
    external: ["@anthropic-ai/claude-agent-sdk-*", "@openai/codex-*"],
  });
}

const seaConfig = {
  main: path.join(outFolder, "bundle.cjs"),
  output: path.join(outFolder, "sea-prep.blob"),
  disableExperimentalSEAWarning: true,
  useCodeCache: false,
  assets: {
    "keyring.node": addonPath,
    ...Object.fromEntries(Object.keys(adapterEntries).map((agentId) => [`adapter-${agentId}.mjs`, path.join(outFolder, `adapter-${agentId}.mjs`)])),
  },
};
fs.writeFileSync(path.join(outFolder, "sea-config.json"), JSON.stringify(seaConfig, null, 2));
execFileSync(process.execPath, ["--experimental-sea-config", path.join(outFolder, "sea-config.json")], { stdio: "inherit" });
const executable = path.join(outFolder, path.extname(baseNode) === ".exe" ? "dmw-connector.exe" : "dmw-connector");
fs.copyFileSync(baseNode, executable);
execFileSync(postjectBin, [executable, "NODE_SEA_BLOB", seaConfig.output, "--sentinel-fuse", "NODE_SEA_FUSE_fce680ab2cc467b6e072b8b5df1996b2", "--overwrite"], { stdio: "inherit", shell: process.platform === "win32" });
console.log(`built ${executable} in ${Date.now() - started} ms`);
