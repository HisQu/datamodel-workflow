// Live check (fictional data): one real turn per agent through the connector's ACP route,
// against a local fictional MCP server with one tool.
// Usage: node .claude/skills/verify/live_acp_turn.mjs connector <claude-code|codex> [connector.toml] [--ready]
// `--ready` only checks that the turn can run (its configuration, and a dedicated agent's login),
// so `just verify` fails before its long checks rather than after them.
// The logins come from DMW_CONNECTOR_DATA_DIRECTORY, else from the shared checkout's connector
// data: a package worktree has none of its own. They are linked, never copied or written.
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { pathToFileURL } from "node:url";
import { createRequire } from "node:module";
import { randomBytes } from "node:crypto";

const readyOnly = process.argv.includes("--ready");
const [connectorArgument, agentId, configurationFile] = process.argv.slice(2).filter((argument) => argument !== "--ready");
if (configurationFile !== undefined && !fs.existsSync(configurationFile)) {
  console.error(`No connector configuration at ${configurationFile}. Run \`just configure-local\` in this checkout first: it writes this local test configuration.`);
  process.exit(1);
}
// `createRequire` takes an absolute path only; the recipe passes `connector`.
const connectorDirectory = path.resolve(connectorArgument);
// The shared checkout is the one on this branch (AGENTS.md, rule:one-checkout); package
// worktrees under .local/wt/ are on wt/ branches.
const sharedCheckoutBranch = "refs/heads/v2";

/** The shared checkout's folder, as `git worktree list` names it. */
function sharedCheckout() {
  const listing = execFileSync("git", ["worktree", "list", "--porcelain"], { cwd: path.dirname(connectorDirectory), encoding: "utf8", timeout: 15_000 });
  const entry = listing.split(/\r?\n\r?\n/).map((block) => block.split(/\r?\n/)).find((lines) => lines.includes(`branch ${sharedCheckoutBranch}`));
  const folder = entry?.find((line) => line.startsWith("worktree "))?.slice("worktree ".length);
  if (folder === undefined) {
    console.error(`No checkout of ${sharedCheckoutBranch} in \`git worktree list\`, so no agent logins to use. Name the connector data folder that holds them: \`just verify "<tests>" <folder>\`.`);
    process.exit(1);
  }
  return path.resolve(folder);
}

const connectorDataDirectory = process.env.DMW_CONNECTOR_DATA_DIRECTORY || path.join(sharedCheckout(), ".local", "dmw", "connector-data");
const dist = (relative) => pathToFileURL(path.join(connectorDirectory, "dist", relative)).href;
const require = createRequire(path.join(connectorDirectory, "package.json"));
const { McpServer } = await import(pathToFileURL(require.resolve("@modelcontextprotocol/sdk/server/mcp.js")).href);
const { StreamableHTTPServerTransport } = await import(pathToFileURL(require.resolve("@modelcontextprotocol/sdk/server/streamableHttp.js")).href);
const { z } = await import(pathToFileURL(require.resolve("zod")).href);

const { parseConfiguration } = await import(dist("config/loadConfiguration.js"));
const { AcpSessionRegistry } = await import(dist("routes/acp/acpSessionRegistry.js"));
const { AcpTurnRoute } = await import(dist("routes/acp/acpTurnRoute.js"));
const { TurnResultBuilder } = await import(dist("routes/turnResultBuilder.js"));
const { turnInputDigest } = await import(dist("protocol/canonicalJson.js"));
const { silentLogger } = await import(dist("logging/logger.js"));
const { silentAgentObservations } = await import(dist("capabilities/agentObservations.js"));
const { newMessageId } = await import(dist("protocol/identifiers.js"));
const { OsKeychainSecretStore } = await import(dist("secrets/osKeychainSecretStore.js"));
const { agentProfileDirectory, effectiveAgentSetup } = await import(dist("routes/acp/adapterLaunch.js"));

const configuration = parseConfiguration(
  configurationFile ? fs.readFileSync(configurationFile, "utf8") : `
  [agents.claude-code]
  adapter = "@agentclientprotocol/claude-agent-acp"
  profile = "user"
  restrictive_mode = "default"

  [agents.codex]
  adapter = "@agentclientprotocol/codex-acp"
  profile = "user"
  restrictive_mode = "read-only"
  `,
  configurationFile ?? "live.toml",
);
const agent = configuration.agents[agentId];
if (agent === undefined) {
  console.error(`${configurationFile ?? "The built-in configuration"} has no [agents.${agentId}].`);
  process.exit(1);
}
// A dedicated profile keeps its agent's login in the connector's data folder
// (`agent-profiles/<agent>`). Without it the turn would end as agent_unavailable, and the
// connector would create the folder, empty, inside the data folder the logins live in.
const connectorProfiles = path.join(connectorDataDirectory, "agent-profiles");
if (effectiveAgentSetup(agent) === "dmw_only" && !fs.existsSync(agentProfileDirectory(connectorDataDirectory, agentId))) {
  console.error(`${agentId} has no dedicated login in ${connectorProfiles}. Log it in once there (\`just connector-login ${agentId}\` in the checkout that owns that folder), or name the connector data folder that has it: \`just verify "<tests>" <folder>\`.`);
  process.exit(1);
}
if (readyOnly) {
  console.log(`${agentId}: ready, ${effectiveAgentSetup(agent) === "dmw_only" ? `its login from ${connectorProfiles}` : "the user's own login"}.`);
  process.exit(0);
}

// A fresh value per run: the protocol requires the MCP prefix, and no fixed token sits in the source.
const token = `dmwm_${randomBytes(16).toString("hex")}`;
const toolCalls = [];
const httpServer = http.createServer(async (request, response) => {
  if (request.headers.authorization !== `Bearer ${token}`) {
    response.writeHead(401).end();
    return;
  }
  const server = new McpServer({ name: "dmw", version: "0.0.0-fictional" });
  server.registerTool(
    "read_source_text",
    { description: "Read a document of the fictional corpus.", inputSchema: { reference: z.string() } },
    async ({ reference }) => {
      toolCalls.push(reference);
      return { content: [{ type: "text", text: "doc-1: Gerold Erdacht, a fictional monk, lived in Sonstwo in 1302." }] };
    },
  );
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
  response.on("close", () => { void transport.close(); void server.close(); });
  await server.connect(transport);
  let body = "";
  request.on("data", (chunk) => { body += chunk; });
  request.on("end", () => { void transport.handleRequest(request, response, body === "" ? undefined : JSON.parse(body)); });
});
let timer;
let dataDirectory;
try {
  await new Promise((resolve) => httpServer.listen(0, "127.0.0.1", resolve));
  const mcpUrl = `http://127.0.0.1:${httpServer.address().port}/mcp`;

  dataDirectory = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-live-acp-"));
  // Link the logins in, so the check runs the agent as the connector would.
  if (fs.existsSync(connectorProfiles)) {
    fs.symlinkSync(connectorProfiles, path.join(dataDirectory, "agent-profiles"), "junction");
  }
  const route = new AcpTurnRoute({
    configuration,
    dataDirectory,
    connectorVersion: "0.0.0-live",
    mcpBridge: { command: process.execPath, args: [path.join(connectorDirectory, "dist", "cli", "main.js"), "mcp-bridge"] },
    skillServerKeys: new OsKeychainSecretStore("dmw-connector-live-check-unused"),
    registry: new AcpSessionRegistry(() => undefined),
    agentObservations: silentAgentObservations,
    logger: silentLogger,
  });
  const input = [
    { purpose: "step_prompt", text: "Call the tool read_source_text once with reference \"doc-1\". Then answer in one short sentence: where did the person in doc-1 live?" },
  ];
  const payload = {
    turn_id: "0192f0d0-2222-7000-8000-00000000live",
    attempt: 1,
    thread_id: "0192f0d0-3333-7000-8000-000000000003",
    project_id: "0192f0d0-4444-7000-8000-000000000004",
    request_entry_number: 2,
    based_on_entry_number: 1,
    kind: "step",
    step_key: "annotate",
    route: { kind: "agent", agent_id: agentId, model_id: null },
    permission_profile: "dmw_tools_only",
    agent_session: { mode: "isolated", key: "0192f0d0-5555-7000-8000-00000000live" },
    input,
    input_digest: turnInputDigest(input),
    tools: { dmw: ["read_source_text"], skill_servers: [], agent_skills: [] },
    limits: { timeout_seconds: 240, maximum_tool_rounds: 5 },
    mcp: { url: mcpUrl, token, expires_at: new Date(Date.now() + 3600_000).toISOString() },
  };
  const result = new TurnResultBuilder(payload);
  const stop = new AbortController();
  timer = setTimeout(() => stop.abort("timeout"), 240_000);
  await route.run({
    turn: payload,
    startMessageId: newMessageId(),
    result,
    stopSignal: stop.signal,
    events: { progress: () => undefined, beforeProviderContact: () => Promise.resolve(), providerOutputArrived: () => result.raiseProviderContact("confirmed") },
  });
  clearTimeout(timer);
  const finished = result.build();
  console.log(JSON.stringify({
    agent: agentId,
    outcome: finished.outcome,
    stop_reason: finished.stop_reason,
    problem: finished.problem?.code ?? null,
    agent_ran: finished.agent,
    answer: finished.agent_messages.at(-1) ?? null,
    mcp_tool_calls: toolCalls,
    usage_records: finished.usage.records.length,
  }, null, 1));
  const passed = finished.outcome === "completed"
    && toolCalls.length === 1 && toolCalls[0] === "doc-1"
    && JSON.stringify(finished.agent_messages.at(-1) ?? null).includes("Sonstwo");
  process.exitCode = passed ? 0 : 1;
} finally {
  clearTimeout(timer);
  httpServer.close();
  httpServer.closeAllConnections();
  if (dataDirectory !== undefined) {
    try {
      // Asynchronous rm retries EPERM on Windows; unlinking a junction never follows it.
      await fs.promises.rm(dataDirectory, { recursive: true, force: true, maxRetries: 8, retryDelay: 100 });
    } catch (error) {
      console.error(`Could not remove live ACP data folder ${dataDirectory}: ${String(error)}`);
      process.exitCode = 1;
    }
  }
}
