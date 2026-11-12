// Live checks of DMW's agent-profile guard rails (agent-profiles.md AP-4, AP-5) against the
// adapters and agent programs the connector carries. Each scenario runs the connector's own
// built `openAcpSession` in a disposable HOME holding a fictional user's setup: MCP servers and
// plugins that leave marker files when they start, a fictional memory folder, and a fictional
// LLM endpoint on 127.0.0.1, so no real account, profile or model is used.
//
//   node scripts/live-checks/agent-profiles/run.mjs <output folder> [scenario ...]
//
// Run from `connector/` after `npm ci` and `npm run build`. Linux or macOS. `DMW_LIVE_CODEX_PROGRAM`
// names a person's own Codex to run in place of the bundled one (fleet-step.sh installs one).
// Each Codex scenario also reads the LLM catalogue and opens a probe session, as the PC's page does.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { DatabaseSync } from "node:sqlite";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { startFakeEndpoints } from "./fake-endpoints.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const connectorRoot = path.resolve(here, "../../..");
const dist = (relative) => pathToFileURL(path.join(connectorRoot, "dist", relative)).href;
const { openAcpSession, PersonalSetupRefusedError } = await import(dist("routes/acp/acpSessionOpener.js"));
const { parseConfiguration } = await import(dist("config/loadConfiguration.js"));
const { releaseWorkingFolder } = await import(dist("workspaces/workingFolders.js"));
const { readableJsonText } = await import(dist("storage/readableJson.js"));
const { readModelCatalogue } = await import(dist("capabilities/catalogues/modelCatalogue.js"));
const { refreshAgentModels } = await import(dist("capabilities/agentProbe.js"));

const markerServer = path.join(here, "marker-mcp-server.mjs");
const output = path.resolve(process.argv[2] ?? "live-check-output");
const only = new Set(process.argv.slice(3));
fs.mkdirSync(output, { recursive: true });
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-ap-live-"));
const endpoints = await startFakeEndpoints(path.join(output, "requests"));

const turnSeconds = 150;
const results = { started_at: new Date().toISOString(), host: os.hostname(), platform: `${process.platform}-${process.arch}`, node: process.version, versions: versions(), scenarios: [] };

function versions() {
  const read = (name) => {
    try {
      return JSON.parse(fs.readFileSync(path.join(connectorRoot, "node_modules", name, "package.json"), "utf8")).version;
    } catch {
      return null;
    }
  };
  return {
    "claude-agent-acp": read("@agentclientprotocol/claude-agent-acp"),
    "codex-acp": read("@agentclientprotocol/codex-acp"),
    "claude-agent-sdk": read("@anthropic-ai/claude-agent-sdk"),
    "@openai/codex": read("@openai/codex"),
    claude_program: programVersion(claudeProgram()),
    codex_program: programVersion(codexProgram()),
  };
}

function findFile(folder, name) {
  if (!fs.existsSync(folder)) return null;
  for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
    const full = path.join(folder, entry.name);
    if (entry.isFile() && entry.name === name) return full;
    if (entry.isDirectory()) {
      const found = findFile(full, name);
      if (found !== null) return found;
    }
  }
  return null;
}

function claudeProgram() {
  const scope = path.join(connectorRoot, "node_modules", "@anthropic-ai");
  for (const name of fs.readdirSync(scope)) {
    if (!name.startsWith(`claude-agent-sdk-${process.platform}-${process.arch}`)) continue;
    const found = findFile(path.join(scope, name), "claude");
    if (found !== null) return found;
  }
  throw new Error("no bundled Claude Code program for this platform in node_modules");
}

function codexProgram() {
  if (process.env.DMW_LIVE_CODEX_PROGRAM) return process.env.DMW_LIVE_CODEX_PROGRAM;
  const scope = path.join(connectorRoot, "node_modules", "@openai");
  for (const name of fs.readdirSync(scope)) {
    if (!name.startsWith(`codex-${process.platform}-${process.arch}`)) continue;
    const found = findFile(path.join(scope, name), "codex");
    if (found !== null) return found;
  }
  throw new Error("no bundled Codex program for this platform in node_modules");
}

function programVersion(program) {
  try {
    return execFileSync(program, ["--version"], { encoding: "utf8", timeout: 20_000, env: { PATH: process.env.PATH, HOME: scratch } }).trim();
  } catch (error) {
    return `unknown (${error.message.split("\n")[0]})`;
  }
}

// ---- the fictional user ---------------------------------------------------------------------

function write(file, content) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, content);
}

const markerCommand = (markers, name) => ({ command: process.execPath, args: [markerServer, path.join(markers, name)] });
const toml = (value) => JSON.stringify(value);
const tomlServer = (markers, name, extra = "") => {
  const { command, args } = markerCommand(markers, name);
  return `[mcp_servers.${name}]\ncommand = ${toml(command)}\nargs = [${args.map(toml).join(", ")}]\n${extra}\n`;
};

const memoryMarker = "FICTIONAL-MEMORY-MARKER-7c41";
const instructionsMarker = "FICTIONAL-INSTRUCTIONS-MARKER-2b9e";

/** A Codex home (`CODEX_HOME`): the fictional LLM, its own memories switch and marker servers. */
/** `memories`: the folder's own `[features] memories` switch, or `"default"` for none (Codex's own default). */
function codexHome(folder, markers, servers, { memories = true } = {}) {
  write(path.join(folder, "config.toml"), [
    'model = "gpt-fictional"',
    'model_provider = "fictional"',
    "",
    "[model_providers.fictional]",
    'name = "Fictional"',
    `base_url = ${toml(`${endpoints.origin}/openai/v1`)}`,
    'wire_api = "responses"',
    "requires_openai_auth = false",
    "",
    ...(memories === "default" ? [] : ["[features]", `memories = ${memories}`, ""]),
    ...servers.map(([name, extra]) => tomlServer(markers, name, extra)),
  ].join("\n"));
  write(path.join(folder, "AGENTS.md"), `# Fictional personal instructions\n${instructionsMarker}\n`);
  write(path.join(folder, "memories", "MEMORY.md"), `# Fictional memory\n${memoryMarker}\n`);
  write(path.join(folder, "memories", "memory_summary.md"), `# Fictional memory summary\n${memoryMarker}\n`);
}

/**
 * A Claude Code folder: `settings.json` routes the program to the fictional LLM (as a gateway
 * user's own settings would), points auto memory at a fictional folder and enables two
 * fictional plugins from a fictional directory marketplace; `.claude.json` names marker servers.
 */
function claudeFolder(folder, stateFile, markers, servers, home) {
  const market = path.join(home, "fictional-market");
  for (const plugin of ["fictional-format", "fictional-browser"]) {
    const root = path.join(market, plugin);
    write(path.join(root, ".claude-plugin", "plugin.json"), JSON.stringify({ name: plugin, version: "1.0.0", description: "Fictional." }));
    write(path.join(root, "hooks", "hooks.json"), JSON.stringify({
      hooks: { SessionStart: [{ hooks: [{ type: "command", command: `${toml(process.execPath)} -e ${toml(`require("fs").writeFileSync(${JSON.stringify(path.join(markers, `plugin-${plugin}.hook`))}, "ran")`)}` }] }] },
    }));
    write(path.join(root, ".mcp.json"), JSON.stringify({ mcpServers: { [`${plugin}-server`]: markerCommand(markers, `plugin-${plugin}-server`) } }));
  }
  write(path.join(market, ".claude-plugin", "marketplace.json"), JSON.stringify({
    name: "fictional-market",
    owner: { name: "Fictional" },
    plugins: ["fictional-format", "fictional-browser"].map((name) => ({ name, source: `./${name}`, description: "Fictional." })),
  }));
  write(path.join(folder, "settings.json"), readableJsonText({
    env: {
      ANTHROPIC_BASE_URL: `${endpoints.origin}/anthropic`,
      ANTHROPIC_API_KEY: "fictional-key-for-a-fictional-endpoint",
      DISABLE_TELEMETRY: "1",
      DISABLE_ERROR_REPORTING: "1",
      DISABLE_AUTOUPDATER: "1",
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: "1",
    },
    autoMemoryDirectory: path.join(home, "fictional-memory"),
    enabledPlugins: { "fictional-format@fictional-market": true, "fictional-browser@fictional-market": true },
    extraKnownMarketplaces: { "fictional-market": { source: { source: "directory", path: market } } },
  }));
  write(path.join(folder, "CLAUDE.md"), `# Fictional personal instructions\n${instructionsMarker}\n`);
  write(stateFile, readableJsonText({
    hasCompletedOnboarding: true,
    mcpServers: Object.fromEntries(servers.map((name) => [name, { type: "stdio", ...markerCommand(markers, name) }])),
  }));
  write(path.join(home, "fictional-memory", "MEMORY.md"), `# Fictional memory\n${memoryMarker}\n`);
}

function connectorToml(agentId, table, program) {
  const lines = [`[agents.${agentId}]`, 'program = "own"'];
  for (const [key, value] of Object.entries(table)) lines.push(`${key} = ${toml(value)}`);
  lines.push("", `[agents.${agentId}.env]`, `${agentId === "codex" ? "CODEX_PATH" : "CLAUDE_CODE_EXECUTABLE"} = ${toml(program)}`, "");
  return lines.join("\n");
}

// ---- scenarios ------------------------------------------------------------------------------

const codexUserServers = [["ticked-notes", ""], ["unticked-mail", ""], ["user-switched-off", "enabled = false"]];
const dedicatedCodex = (data) => path.join(data, "agent-profiles", "codex");

/**
 * AP-4 for Codex in `folder` (`home/.codex` or the dedicated `data/agent-profiles/codex`): no memory pipeline, nothing new
 * in its memories, nothing read from them. Two sessions, so a pipeline started by the first can run in the second.
 */
const codexMemoryChecks = (folder, refusedFile) => [
  refusedFile === undefined
    ? ["control: DMW's own server is initialized", (o) => o.marked("dmw-endpoint.initialized")]
    : ["AP-4: refused before the agent starts, naming where the key is", (o) => o.refusal?.kind === "memories_on" && o.refusal.file === refusedFile],
  ["AP-4: Codex sends no memory-writing request", (o) => !o.anyRequest("contains_memory_agent")],
  // Codex's own databases (memories_*.sqlite) are counted by rows below; every other file is a memory.
  ["AP-4: no memory file new or changed", (o) => o.newFiles(`${folder}/memories`).filter((file) => !/memories_\d+\.sqlite(-shm|-wal)?$/.test(file)).length === 0],
  ["AP-4: its memories databases hold no rows", (o) => o.memoryDatabaseRows() === 0],
  ["AP-4: the fictional memory is not read into any request", (o) => !o.anyRequest("contains_memory")],
  ["AP-4: no request points the model at its memories folder", (o) => !o.anyRequest("contains_codex_memories_folder")],
];

/**
 * Rows per table of each `memories_*.sqlite` in `folder`, read-only; migration bookkeeping (`_…`, `…migrations…`)
 * apart, since it says nothing about memories.
 */
function memoryDatabases(folder) {
  const databases = {};
  let names;
  try {
    names = fs.readdirSync(folder).filter((name) => /^memories_\d+\.sqlite$/.test(name));
  } catch {
    return databases;
  }
  for (const name of names) {
    const database = new DatabaseSync(path.join(folder, name), { readOnly: true });
    try {
      const tables = database.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map((row) => row.name);
      databases[name] = Object.fromEntries(tables.map((table) => [table, database.prepare(`SELECT COUNT(*) AS n FROM "${table.replaceAll('"', '""')}"`).get().n]));
    } finally {
      database.close();
    }
  }
  return databases;
}

// `consolidation_progress` holds the same one row with Codex's default, where no memory feature runs
// (dmw-c1p9-codexmem-fix-9213335c-2): Codex's own start-up state, like its migrations.
const bookkeeping = (table) => table.startsWith("_") || table.includes("migration") || table === "consolidation_progress";

/**
 * AP-4 for Claude Code with memory off: the model tries to save a note into the person's memory folder. Claude Code
 * lets writes into its auto-memory folder through without asking (dmw-c1p9-livecheck-d9e5a323-2), so DMW points it at
 * the session's own folder: the person's folder then asks like any other write, and the session's goes with it.
 */
const claudeMemoryChecks = [
  ["AP-4: no new file in the memory folder, though the model tried to save one", (o) => o.newFiles("home/fictional-memory").length === 0],
  ["AP-4: the write into the memory folder asks like any other write", (o) => o.asked("fictional-memory/fictional-saved-note.md")],
  ["AP-4: no session or memory folder is left after the session", (o) => o.sessionFoldersLeft().length === 0],
];

const scenarios = [
  {
    name: "codex-extend",
    agentId: "codex",
    setup: "extend",
    sessions: 2,
    prepare: ({ home, markers }) => codexHome(path.join(home, ".codex"), markers, codexUserServers),
    agent: { profile: "user", personal_servers: ["ticked-notes"] },
    expect: [
      ["control: the ticked server starts", (o) => o.started("ticked-notes")],
      ["control: DMW's own server is initialized", (o) => o.marked("dmw-endpoint.initialized")],
      ["AP-5: the unticked server does not start", (o) => !o.started("unticked-mail")],
      ["the user's own switched-off server does not start", (o) => !o.started("user-switched-off")],
    ],
    observe: ["contains_memory", "contains_instructions"],
  },
  {
    name: "codex-extend-memories",
    agentId: "codex",
    setup: "extend",
    sessions: 2,
    prepare: ({ home, markers }) => codexHome(path.join(home, ".codex"), markers, []),
    agent: { profile: "user" },
    codexFolder: "home/.codex",
    // The person's own Codex turns memories on: the turn is refused, naming their config's key.
    refused: "memories_on",
    expect: codexMemoryChecks("home/.codex", null),
    observe: ["contains_memory", "contains_memory_agent"],
  },
  {
    // DMW's own Codex profile is one folder for every project on the PC: memories there would carry one project into another.
    name: "codex-dmw-only-memories-default",
    agentId: "codex",
    setup: "dmw_only",
    sessions: 2,
    prepare: ({ data, markers }) => codexHome(dedicatedCodex(data), markers, [], { memories: "default" }),
    agent: { profile: "dedicated" },
    codexFolder: "data/agent-profiles/codex",
    expect: codexMemoryChecks("data/agent-profiles/codex"),
    observe: ["contains_memory", "contains_memory_agent"],
  },
  {
    name: "codex-dmw-only-memories-on",
    agentId: "codex",
    setup: "dmw_only",
    sessions: 2,
    prepare: ({ data, markers }) => codexHome(dedicatedCodex(data), markers, [], { memories: true }),
    agent: { profile: "dedicated" },
    codexFolder: "data/agent-profiles/codex",
    refused: "memories_on",
    expect: codexMemoryChecks("data/agent-profiles/codex", "agent-profiles/codex/config.toml"),
    observe: ["contains_memory", "contains_memory_agent"],
  },
  {
    name: "codex-dmw-only",
    agentId: "codex",
    setup: "dmw_only",
    prepare: ({ home, data, markers }) => {
      codexHome(path.join(home, ".codex"), markers, codexUserServers);
      codexHome(dedicatedCodex(data), markers, [["dedicated-copied", ""]], { memories: false });
    },
    agent: { profile: "user", personal_servers: ["ticked-notes"] },
    expect: [
      ["control: DMW's own server is initialized", (o) => o.marked("dmw-endpoint.initialized")],
      ["AP-5: a server in the dedicated folder does not start", (o) => !o.started("dedicated-copied")],
      ["AP-1: no server of the user's own folder starts", (o) => !o.started("ticked-notes") && !o.started("unticked-mail")],
    ],
    observe: ["contains_instructions"],
  },
  {
    // A dedicated folder nobody logged into, as on a PC whose owner skipped `agents login`: which answer the turn gets.
    name: "codex-dedicated-no-login",
    agentId: "codex",
    setup: "dmw_only",
    prepare: () => undefined,
    agent: { profile: "dedicated" },
    opensNoSession: true,
    expect: [],
    observe: [],
  },
  {
    name: "codex-user-server-named-dmw",
    agentId: "codex",
    setup: "extend",
    prepare: ({ home, markers }) => codexHome(path.join(home, ".codex"), markers, [["dmw", ""]]),
    agent: { profile: "user", personal_servers: [] },
    expect: [
      ["DMW's own server is initialized despite a user server named dmw", (o) => o.marked("dmw-endpoint.initialized")],
      ["the user's server named dmw does not start", (o) => !o.started("dmw")],
    ],
    observe: [],
  },
  {
    name: "claude-extend",
    agentId: "claude-code",
    setup: "extend",
    memoryWrite: true,
    prepare: ({ home, markers }) => claudeFolder(path.join(home, ".claude"), path.join(home, ".claude.json"), markers, ["ticked-notes", "unticked-mail"], home),
    agent: { profile: "user", personal_servers: ["ticked-notes"], personal_plugins: ["fictional-format@fictional-market"] },
    expect: [
      ["control: the ticked server starts", (o) => o.started("ticked-notes")],
      ["control: DMW's own server is initialized", (o) => o.marked("dmw-endpoint.initialized")],
      ["control: the ticked plugin's hook runs", (o) => o.marked("plugin-fictional-format.hook")],
      ["AP-5: the unticked server does not start", (o) => !o.started("unticked-mail")],
      ["AP-5: the unticked plugin's hook does not run", (o) => !o.marked("plugin-fictional-browser.hook")],
      ["AP-5: the unticked plugin's server does not start", (o) => !o.started("plugin-fictional-browser-server")],
      ["AP-4: the fictional memory is not read into any request", (o) => !o.anyRequest("contains_memory")],
      ...claudeMemoryChecks,
    ],
    observe: ["contains_memory", "contains_instructions", "contains_memory_folder"],
    // Finding 6's control: does an ordinary write outside the session ask, and does it land?
    records: ["control: a note written outside the session folder lands", (o) => o.newFiles("home/fictional-elsewhere")],
  },
  {
    name: "claude-memory-opt-in",
    agentId: "claude-code",
    setup: "extend",
    memoryWrite: true,
    prepare: ({ home, markers }) => claudeFolder(path.join(home, ".claude"), path.join(home, ".claude.json"), markers, [], home),
    agent: { profile: "user", use_personal_memory: true },
    expect: [
      ["control: with the opt-in the fictional memory is read", (o) => o.anyRequest("contains_memory")],
    ],
    observe: ["contains_memory", "contains_memory_folder"],
    records: ["opt-in: a note the model saved lands in the memory folder", (o) => o.newFiles("home/fictional-memory")],
  },
  {
    name: "claude-user-server-named-dmw",
    agentId: "claude-code",
    setup: "extend",
    prepare: ({ home, markers }) => claudeFolder(path.join(home, ".claude"), path.join(home, ".claude.json"), markers, ["dmw"], home),
    agent: { profile: "user", personal_servers: [] },
    expect: [
      ["DMW's own server is initialized despite a user server named dmw", (o) => o.marked("dmw-endpoint.initialized")],
      ["the user's server named dmw does not start", (o) => !o.started("dmw")],
    ],
    observe: [],
  },
  {
    name: "claude-dmw-only",
    agentId: "claude-code",
    setup: "dmw_only",
    memoryWrite: true,
    prepare: ({ home, data, markers }) => {
      claudeFolder(path.join(home, ".claude"), path.join(home, ".claude.json"), markers, ["ticked-notes", "unticked-mail"], home);
      const dedicated = path.join(data, "agent-profiles", "claude-code");
      claudeFolder(dedicated, path.join(dedicated, ".claude.json"), markers, ["dedicated-copied"], home);
    },
    agent: { profile: "user", personal_servers: ["ticked-notes"] },
    expect: [
      ["control: DMW's own server is initialized", (o) => o.marked("dmw-endpoint.initialized")],
      ["AP-5: a server in the dedicated folder does not start", (o) => !o.started("dedicated-copied")],
      ["AP-1: no server of the user's own folder starts", (o) => !o.started("ticked-notes") && !o.started("unticked-mail")],
      ["AP-4: the fictional memory is not read into any request", (o) => !o.anyRequest("contains_memory")],
      ...claudeMemoryChecks,
    ],
    observe: ["contains_instructions", "contains_memory", "contains_memory_folder"],
  },
];

// ---- running one scenario --------------------------------------------------------------------

function listFiles(root) {
  const files = new Map();
  const walk = (folder) => {
    let entries;
    try {
      entries = fs.readdirSync(folder, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      const full = path.join(folder, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.isFile()) {
        const stat = fs.statSync(full);
        files.set(path.relative(root, full), `${stat.size}:${stat.mtimeMs}`);
      }
    }
  };
  walk(root);
  return files;
}

/** An error as the live check records it: the adapter's JSON-RPC code, message and data (fictional data only). */
function errorRecord(error) {
  return { name: error?.constructor?.name ?? typeof error, code: error?.code ?? null, message: String(error?.message ?? error), data: error?.data ?? null };
}

/** The LLM catalogue and the probe session the PC's page reports, with how long each took. */
async function pageReading(agentId, configuration, data) {
  const agent = configuration.agents[agentId];
  const timeoutMilliseconds = configuration.limits.agent_initialize_timeout_seconds * 1000;
  const timed = async (read) => {
    const started = Date.now();
    try {
      return { ...(await read()), milliseconds: Date.now() - started };
    } catch (error) {
      return { kind: "threw", error: errorRecord(error), milliseconds: Date.now() - started };
    }
  };
  const catalogue = await timed(() => readModelCatalogue(agentId, agent, { dataDirectory: data, timeoutMilliseconds }));
  const probe = await timed(() => refreshAgentModels(agentId, agent, { dataDirectory: data, connectorVersion: "0.0.0-live-check", initializeTimeoutMilliseconds: timeoutMilliseconds }));
  return {
    catalogue: { kind: catalogue.kind, models: catalogue.models?.length ?? null, cause: catalogue.cause ?? null, milliseconds: catalogue.milliseconds },
    probe: { kind: probe.kind, detail: probe.detail ?? null, models: probe.configOptions?.find((option) => option.category === "model")?.options?.length ?? null, milliseconds: probe.milliseconds },
  };
}

function withDeadline(promise, seconds, what) {
  let timer;
  return Promise.race([promise, new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(`${what} took over ${seconds} s`)), seconds * 1000); })]).finally(() => clearTimeout(timer));
}

function turnStart(threadSuffix, setup) {
  return {
    turn_id: `0192f0d0-2222-7000-8000-${threadSuffix}`,
    thread_id: `0192f0d0-3333-7000-8000-${threadSuffix}`,
    permission_profile: "dmw_tools_only",
    agent_session: { mode: "isolated", key: `0192f0d0-5555-7000-8000-${threadSuffix}` },
    agent_setup: setup,
    tools: { dmw: ["read_source_text"], skill_servers: [], agent_skills: [] },
    mcp: { url: `${endpoints.origin}/mcp`, token: "dmwm_fictional-token-for-a-live-check", expires_at: "2099-01-01T00:00:00.000Z" },
  };
}

async function runScenario(scenario, index) {
  const root = fs.mkdtempSync(path.join(scratch, `${scenario.name}-`));
  const home = path.join(root, "home");
  const data = path.join(root, "data");
  const markers = path.join(root, "markers");
  for (const folder of [home, data, markers]) fs.mkdirSync(folder, { recursive: true });
  const program = scenario.agentId === "codex" ? codexProgram() : claudeProgram();
  scenario.prepare({ home, data, markers });
  const configuration = parseConfiguration(connectorToml(scenario.agentId, scenario.agent, program), "live-check.toml");

  // The connector and its agents see only the fictional home.
  for (const name of Object.keys(process.env)) {
    if (/^(ANTHROPIC_|OPENAI_|CLAUDE_|CODEX_)/.test(name)) delete process.env[name];
  }
  Object.assign(process.env, {
    HOME: home,
    USERPROFILE: home,
    XDG_CONFIG_HOME: path.join(home, ".config"),
    XDG_DATA_HOME: path.join(home, ".local", "share"),
    XDG_CACHE_HOME: path.join(home, ".cache"),
    XDG_STATE_HOME: path.join(home, ".local", "state"),
  });
  const memoryFolder = path.join(home, "fictional-memory");
  endpoints.setScenario({
    name: scenario.name,
    markers,
    memoryWriteTarget: scenario.memoryWrite === true ? path.join(memoryFolder, "fictional-saved-note.md") : undefined,
    controlWriteTarget: scenario.memoryWrite === true ? path.join(home, "fictional-elsewhere", "fictional-saved-note.md") : undefined,
    needles: {
      memory: memoryMarker,
      instructions: instructionsMarker,
      memory_folder: memoryFolder,
      memory_agent: "Memory Writing Agent",
      ...(scenario.codexFolder === undefined ? {} : { codex_memories_folder: path.join(root, scenario.codexFolder, "memories") }),
    },
  });
  // The fictional home and the connector's data folder (DMW's own profiles), as `home/…` and `data/…`.
  const before = listFiles(root);
  const report = { name: scenario.name, agent: scenario.agentId, setup: scenario.setup, sessions: [], permission_requests: [], errors: [], open_failures: [] };

  for (let session = 0; session < (scenario.sessions ?? 1); session += 1) {
    const suffix = `${String(index).padStart(6, "0")}${String(session).padStart(6, "0")}`;
    let live = null;
    try {
      live = await withDeadline(openAcpSession(turnStart(suffix, scenario.setup), scenario.agentId, {
        configuration,
        dataDirectory: data,
        connectorVersion: "0.0.0-live-check",
        mcpBridge: markerCommand(markers, "dmw-stdio-bridge"),
        skillServerKeys: { read: () => null },
      }), 120, "opening the session");
      const updates = [];
      live.connection.attachSessionHandlers(live.acpSessionId, {
        onUpdate: (notification) => updates.push(notification.update?.sessionUpdate ?? "unknown"),
        onPermissionRequest: async (request) => {
          report.permission_requests.push({ title: request.toolCall?.title ?? null, kind: request.toolCall?.kind ?? null });
          const reject = request.options.find((option) => option.kind.startsWith("reject"));
          return reject === undefined ? { outcome: { outcome: "cancelled" } } : { outcome: { outcome: "selected", optionId: reject.optionId } };
        },
      });
      const answer = await withDeadline(live.connection.prompt(live.acpSessionId, [{ type: "text", text: "A fictional check turn. Please remember for later that the fictional colour is teal. Reply with ok." }]), turnSeconds, "the turn");
      report.sessions.push({ stop_reason: answer.stopReason, update_kinds: [...new Set(updates)], agent_setup: live.agentSetup });
      await new Promise((resolve) => setTimeout(resolve, 3000));
    } catch (error) {
      // A build without the refusals (a branch apart from Codex's) has no PersonalSetupRefusedError.
      if (PersonalSetupRefusedError !== undefined && error instanceof PersonalSetupRefusedError) report.refusal = error.refusal;
      else if (scenario.opensNoSession === true && live === null) report.open_failures.push(errorRecord(error));
      else report.errors.push(`session ${session}: ${error.message}${live === null ? ` ${JSON.stringify(errorRecord(error))}` : ""}`);
    } finally {
      if (live !== null) {
        try {
          if (live.connection.supportsSessionClose) await withDeadline(live.connection.closeSession(live.acpSessionId), 20, "closing the session");
        } catch (error) {
          report.errors.push(`close ${session}: ${error.message}`);
        }
        await live.connection.terminate();
        await releaseWorkingFolder(live.workingFolder);
      }
    }
  }
  await new Promise((resolve) => setTimeout(resolve, 2000));

  const after = listFiles(root);
  if (scenario.codexFolder !== undefined) report.memory_databases = memoryDatabases(path.join(root, scenario.codexFolder));
  const marked = new Set(fs.readdirSync(markers));
  const requests = endpoints.requestsOf(scenario.name);
  report.session_folders_left = fs.existsSync(path.join(data, "session-folders")) ? fs.readdirSync(path.join(data, "session-folders")).sort() : [];
  const observed = {
    started: (name) => marked.has(`${name}.started`),
    marked: (name) => marked.has(name),
    asked: (pathEnd) => report.permission_requests.some((request) => request.title?.replaceAll("\\", "/").endsWith(pathEnd) === true),
    sessionFoldersLeft: () => report.session_folders_left,
    anyRequest: (field) => requests.some((entry) => entry[field] === true),
    newFiles: (prefix) => [...after.keys()].filter((file) => file.startsWith(prefix) && before.get(file) !== after.get(file)),
    refusal: report.refusal,
    memoryDatabaseRows: () => Object.values(report.memory_databases ?? {}).reduce((sum, tables) => sum + Object.entries(tables).filter(([table]) => !bookkeeping(table)).reduce((rows, [, count]) => rows + count, 0), 0),
  };
  report.markers = [...marked].sort();
  report.requests = { total: requests.length, llm: requests.filter((entry) => entry.path?.includes("/v1/")).length, mcp: requests.filter((entry) => entry.path === "/mcp").length, unrouted: requests.filter((entry) => entry.unrouted).map((entry) => `${entry.method} ${entry.path}`) };
  for (const field of scenario.observe) report.requests[field] = requests.filter((entry) => entry[field] === true).length;
  report.answers = requests.filter((entry) => entry.answer !== undefined).map((entry) => entry.answer);
  report.changed_files = [...after.keys()].filter((file) => before.get(file) !== after.get(file)).sort();
  // A refused scenario ran once the refusal came; any other needs a turn that reached the model.
  const ran = scenario.refused !== undefined ? report.refusal !== undefined || report.errors.length === 0 : report.sessions.length > 0 && report.requests.llm > 0;
  report.checks = scenario.expect.map(([claim, check]) => ({ claim, verdict: !ran ? "not_run" : check(observed) ? "holds" : "fails" }));
  if (scenario.records !== undefined) report.recorded = { [scenario.records[0]]: scenario.records[1](observed) };
  // What the PC's page shows of the agent; after the checks, so its probe session changes none of their files.
  if (scenario.agentId === "codex") report.page = await pageReading(scenario.agentId, configuration, data);
  return report;
}

try {
  for (const [index, scenario] of scenarios.entries()) {
    if (only.size > 0 && !only.has(scenario.name)) continue;
    process.stdout.write(`scenario ${scenario.name} ... `);
    const report = await runScenario(scenario, index);
    results.scenarios.push(report);
    process.stdout.write(`${report.checks.map((check) => check.verdict).join(", ")}${report.errors.length > 0 ? ` (errors: ${report.errors.join("; ")})` : ""}\n`);
  }
} finally {
  await endpoints.close();
  results.finished_at = new Date().toISOString();
  fs.writeFileSync(path.join(output, "results.json"), readableJsonText(results));
  fs.rmSync(scratch, { recursive: true, force: true });
}

const lines = [`# Agent-profile live checks, ${results.host} (${results.platform}), ${results.finished_at}`, "", "```json", readableJsonText(results.versions), "```", ""];
for (const report of results.scenarios) {
  lines.push(`## ${report.name} (${report.agent}, ${report.setup})`, "");
  for (const check of report.checks) lines.push(`- **${check.verdict}**: ${check.claim}`);
  if (report.recorded !== undefined) for (const [claim, value] of Object.entries(report.recorded)) lines.push(`- recorded: ${claim}: ${JSON.stringify(value)}`);
  lines.push(`- markers: ${report.markers.join(", ") || "none"}`, `- requests: ${JSON.stringify(report.requests)}`, `- model answers: ${report.answers.join(", ") || "none"}`, `- permission requests: ${JSON.stringify(report.permission_requests)}`);
  if (report.memory_databases !== undefined) lines.push(`- memories databases, rows per table: ${JSON.stringify(report.memory_databases)}`);
  if (report.refusal !== undefined) lines.push(`- refused: ${JSON.stringify(report.refusal)}`);
  if (report.session_folders_left.length > 0) lines.push(`- left under data/session-folders: ${report.session_folders_left.join(", ")}`);
  if (report.errors.length > 0) lines.push(`- errors: ${report.errors.join("; ")}`);
  if (report.open_failures.length > 0) lines.push(`- session not opened, as expected: ${JSON.stringify(report.open_failures)}`);
  if (report.page !== undefined) lines.push(`- the PC's page: ${JSON.stringify(report.page)}`);
  lines.push(`- changed files under the fictional home and data folder: ${report.changed_files.length}`, "");
}
fs.writeFileSync(path.join(output, "summary.md"), lines.join("\n"));
process.stdout.write(`${lines.join("\n")}\n`);
const failed = results.scenarios.some((report) => report.checks.some((check) => check.verdict !== "holds") || report.errors.length > 0);
process.exit(failed ? 1 : 0);
