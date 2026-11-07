// The live modelling comparison (README, "Live"): one real agent turn per prompt through the
// connector's ACP route, as `.claude/skills/verify/live_acp_turn.mjs` runs one, with the user's
// own agent login and a fictional minimal connector configuration, never the user's DMW config.
// The `slice` arm may call three ontology tools, answered by `python -m dmw_slice_eval.live serve`.
// Usage: node live/modelling_turns.mjs <built connector folder> <claude-code|codex>
//          <prompts.json> <results.json> -- <command that starts the tool server…>
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import readline from "node:readline";
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { createRequire } from "node:module";
import { randomBytes } from "node:crypto";

const separator = process.argv.indexOf("--");
const [connectorArgument, agentId, promptsFile, resultsFile] = process.argv.slice(2, separator);
const serverCommand = process.argv.slice(separator + 1);
const connectorDirectory = path.resolve(connectorArgument);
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
const { newMessageId } = await import(dist("protocol/identifiers.js"));
const { OsKeychainSecretStore } = await import(dist("secrets/osKeychainSecretStore.js"));

// The tool server: one JSON request per line in, one answer per line out.
const toolServer = spawn(serverCommand[0], serverCommand.slice(1), { stdio: ["pipe", "pipe", "inherit"] });
const pending = new Map();
let nextId = 0;
readline.createInterface({ input: toolServer.stdout }).on("line", (line) => {
  const reply = JSON.parse(line);
  pending.get(reply.id)?.(reply.text);
  pending.delete(reply.id);
});
const askTool = (tool, args) => new Promise((resolve) => {
  const id = nextId++;
  pending.set(id, resolve);
  toolServer.stdin.write(JSON.stringify({ id, tool, arguments: args }) + "\n");
});

const token = `dmwm_${randomBytes(16).toString("hex")}`;
let toolCalls = [];
let toolsOffered = false; // only the `slice` arm's turns see the ontology tools
const tools = {
  select_ontology_slice: {
    description: "A first search through the ontology for a passage: the terms it names, their parents and the properties around them, each with why.",
    schema: { text: z.string().optional(), iris: z.array(z.string()).optional() },
  },
  read_ontology_slice: {
    description: "Read terms and what is around them: depth 1 adds parents, children and properties by domain or range. Name relations (subclass_of, domain, range, restricts, restricts_to, instance_of) and a direction (outgoing, incoming, both) to walk only those; connect adds the shortest paths between the terms.",
    schema: { iris: z.array(z.string()), depth: z.number().optional(), relations: z.array(z.string()).optional(), direction: z.string().optional(), connect: z.boolean().optional() },
  },
  search_ontology_terms: {
    description: "Find ontology terms whose label or IRI contains a word.",
    schema: { query: z.string() },
  },
};
const httpServer = http.createServer(async (request, response) => {
  if (request.headers.authorization !== `Bearer ${token}`) {
    response.writeHead(401).end();
    return;
  }
  const server = new McpServer({ name: "dmw", version: "0.0.0-evaluation" });
  for (const [name, tool] of toolsOffered ? Object.entries(tools) : []) {
    server.registerTool(name, { description: tool.description, inputSchema: tool.schema }, async (args) => {
      toolCalls.push({ tool: name, arguments: args });
      return { content: [{ type: "text", text: await askTool(name, args) }] };
    });
  }
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
  response.on("close", () => { void transport.close(); void server.close(); });
  await server.connect(transport);
  let body = "";
  request.on("data", (chunk) => { body += chunk; });
  request.on("end", () => { void transport.handleRequest(request, response, body === "" ? undefined : JSON.parse(body)); });
});

const results = [];
let dataDirectory;
try {
  await new Promise((resolve) => httpServer.listen(0, "127.0.0.1", resolve));
  const mcpUrl = `http://127.0.0.1:${httpServer.address().port}/mcp`;
  const configuration = parseConfiguration(`
  [agents.claude-code]
  adapter = "@agentclientprotocol/claude-agent-acp"
  profile = "user"
  permission_mode = "default"

  [agents.codex]
  adapter = "@agentclientprotocol/codex-acp"
  profile = "user"
  permission_mode = "read-only"
  `, "evaluation.toml");
  dataDirectory = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-slice-eval-"));
  const route = new AcpTurnRoute({
    configuration,
    dataDirectory,
    connectorVersion: "0.0.0-evaluation",
    mcpBridge: { command: process.execPath, args: [path.join(connectorDirectory, "dist", "cli", "main.js"), "mcp-bridge"] },
    skillServerKeys: new OsKeychainSecretStore("dmw-connector-live-check-unused"),
    registry: new AcpSessionRegistry(() => undefined, configuration.limits, () => false),
    agentObservations: { observeSession: () => undefined, observeStatus: () => undefined, observeAgentVersion: () => undefined },
    logger: silentLogger,
    // No server records the evaluation's turns, so Claude Code's own memory stays off (agent-profiles.md AP-4).
    recordsPersonalMemoryWrite: () => false,
  });
  const prompts = JSON.parse(fs.readFileSync(promptsFile, "utf8"));
  for (const [index, item] of prompts.entries()) {
    toolCalls = [];
    toolsOffered = item.arm === "slice";
    const input = [{ purpose: "step_prompt", text: item.prompt }];
    const suffix = String(index).padStart(4, "0");
    const payload = {
      turn_id: `0192f0d0-2222-7000-8000-0000000e${suffix}`,
      attempt: 1,
      thread_id: "0192f0d0-3333-7000-8000-000000000003",
      project_id: "0192f0d0-4444-7000-8000-000000000004",
      request_entry_number: 2,
      based_on_entry_number: 1,
      kind: "step",
      step_key: "plan",
      route: { kind: "agent", agent_id: agentId, model_id: null },
      permission_profile: "dmw_tools_only",
      agent_session: { mode: "isolated", key: `0192f0d0-5555-7000-8000-0000000e${suffix}` },
      input,
      input_digest: turnInputDigest(input),
      tools: { dmw: item.arm === "slice" ? Object.keys(tools) : [], skill_servers: [], agent_skills: [] },
      limits: { timeout_seconds: 600, maximum_tool_rounds: 12 },
      mcp: { url: mcpUrl, token, expires_at: new Date(Date.now() + 3600_000).toISOString() },
    };
    const result = new TurnResultBuilder(payload);
    const stop = new AbortController();
    const timer = setTimeout(() => stop.abort("timeout"), 600_000);
    const started = Date.now();
    try {
      await route.run({
        turn: payload,
        startMessageId: newMessageId(),
        result,
        stopSignal: stop.signal,
        events: { progress: () => undefined, beforeProviderContact: () => Promise.resolve(), providerOutputArrived: () => result.raiseProviderContact("confirmed") },
      });
    } finally {
      clearTimeout(timer);
    }
    const finished = result.build();
    results.push({
      entry: item.entry,
      arm: item.arm,
      outcome: finished.outcome,
      problem: finished.problem ? `${finished.problem.code}: ${finished.problem.message ?? ""} ${JSON.stringify(finished.problem.details ?? {})}` : null,
      agent: finished.agent.name,
      model: finished.agent.model_id,
      seconds: Math.round((Date.now() - started) / 1000),
      prompt_characters: item.prompt.length,
      usage: finished.usage.total,
      tool_calls: toolCalls,
      answer: finished.agent_messages.join("\n"),
    });
    console.error(`${item.entry} ${item.arm}: ${finished.outcome}, ${toolCalls.length} tool calls`);
    fs.writeFileSync(resultsFile, JSON.stringify(results, null, 1));
  }
} finally {
  toolServer.stdin.end();
  httpServer.close();
  httpServer.closeAllConnections();
  if (dataDirectory !== undefined) {
    await fs.promises.rm(dataDirectory, { recursive: true, force: true, maxRetries: 8, retryDelay: 100 });
  }
}
