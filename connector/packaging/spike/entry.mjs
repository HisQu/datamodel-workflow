// Spike only (docs/plans/connector-installer.md, CI-2): the entry point of a single-executable
// connector. In one executable `process.execPath` is the executable itself, so every child the
// connector starts with `process.execPath` comes back here and is dispatched by its first
// argument. This dispatch belongs in the connector's own CLI (`src/cli/main.ts`) once accepted;
// it sits here only so the spike changes no connector code. No top-level await: Node 24's
// single executables run CommonJS only.
const [internalCommand, ...internalArguments] = process.argv.slice(2);

/** Keeps the argv shape a script expects: [runtime, script, ...its own arguments]. */
function handOver(scriptArguments) {
  process.argv.splice(2, process.argv.length - 2, ...scriptArguments);
}

/** The ACP adapters run on import; each is imported only when its own process asks for it. */
const adapters = {
  "claude-code": () => import("@agentclientprotocol/claude-agent-acp/dist/index.js"),
  codex: () => import("@agentclientprotocol/codex-acp/dist/index.js"),
};

async function keyringRoundTrip() {
  // One dummy entry under the spike's own service name; nothing else is read or listed.
  const { Entry } = await import("@napi-rs/keyring");
  const entry = new Entry("dmw-packaging-spike", "roundtrip");
  const written = `spike-${process.pid}`;
  entry.setPassword(written);
  const readBack = entry.getPassword();
  const deleted = entry.deletePassword();
  const ok = readBack === written && deleted === true;
  process.stdout.write(`keyring round trip: ${ok ? "ok" : "FAILED"} (read back ${readBack === written ? "equal" : "different"}, delete ${deleted})\n`);
  process.exitCode = ok ? 0 : 1;
}

async function main() {
  switch (internalCommand) {
    case "__adapter": {
      const [agentId, ...adapterArguments] = internalArguments;
      const load = adapters[agentId];
      if (load === undefined) {
        process.stderr.write(`unknown adapter ${agentId}\n`);
        process.exit(2);
      }
      handOver(adapterArguments);
      await load();
      return;
    }
    case "__keyring-roundtrip":
      return await keyringRoundTrip();
    case "__node-tool": {
      // A Node item tool: the permission flags come in through NODE_OPTIONS, the tool file here.
      const { pathToFileURL } = await import("node:url");
      await import(pathToFileURL(internalArguments[0]).href);
      return;
    }
    case "__idle": {
      // Loads the whole connector program, then waits: idle memory without pairing or keyring.
      await import("../../dist/cli/commandContext.js");
      await import("../../dist/runtime/connectorRuntime.js");
      process.stdout.write("idle\n");
      setInterval(() => {}, 1 << 30);
      return;
    }
    default: {
      // `main.js mcp-bridge` arrives as [<main.js path>, "mcp-bridge"]: the path is dropped.
      if (internalCommand !== undefined && /main\.js$/.test(internalCommand)) handOver(internalArguments);
      await import("../../dist/cli/main.js");
    }
  }
}

main().catch((error) => {
  process.stderr.write(`${error instanceof Error ? error.stack : String(error)}\n`);
  process.exitCode = 70;
});
