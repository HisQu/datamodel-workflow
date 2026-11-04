import type { AgentConfiguration } from "./generated/connectorConfiguration.js";

export const claudeAdapter = "@agentclientprotocol/claude-agent-acp";
export const codexAdapter = "@agentclientprotocol/codex-acp";

/** A built-in agent as `connector.toml` would write it, before the schema's defaults. */
type BuiltInAgent = Pick<AgentConfiguration, "adapter" | "command" | "profile" | "profile_environment_variable" | "env" | "install_hint" | "login_hint">;

/**
 * The agents DMW knows and starts without any configuration (F49): each is on unless the
 * PC owner turns it off (`[agents.<id>] enabled = false`). All use the dedicated profile, so
 * none runs a DMW turn on the person's own login until they sign it in for DMW. What an agent
 * can do, its models and whether it is signed in come from the agent at run time (CN-4).
 *
 * - Claude Code and Codex run through the ACP adapters the connector carries, with the program
 *   each adapter was released with or the person's own install, as the PC owner chooses
 *   (`program`, Johannes 27 Oct; `agentPrograms` below).
 * - OpenCode is the user's install, through its own ACP mode (`opencode acp`). Its login and
 *   sessions live under XDG_DATA_HOME, which the dedicated profile points at DMW's folder;
 *   the switches keep its Claude Code compatibility, external skills, project configuration
 *   and self-update out of DMW turns. Its global configuration still loads (open point).
 */
export const builtInAgents: Readonly<Record<string, BuiltInAgent>> = {
  "claude-code": { adapter: claudeAdapter, profile: "dedicated", profile_environment_variable: "CLAUDE_CONFIG_DIR" },
  codex: { adapter: codexAdapter, profile: "dedicated", profile_environment_variable: "CODEX_HOME" },
  opencode: {
    command: ["opencode", "acp"],
    profile: "dedicated",
    profile_environment_variable: "XDG_DATA_HOME",
    env: {
      OPENCODE_DISABLE_CLAUDE_CODE: "1",
      OPENCODE_DISABLE_EXTERNAL_SKILLS: "1",
      OPENCODE_DISABLE_PROJECT_CONFIG: "1",
      OPENCODE_DISABLE_AUTOUPDATE: "1",
    },
    login_hint: "OpenCode runs its free models without an account; sign in with `opencode auth login` for more.",
  },
};

/**
 * The one mode of each carried adapter in which the agent never asks before acting (connector.md
 * TA-3): Claude Code's `bypassPermissions` ("Accepts all permissions") and Codex's
 * `agent-full-access` (approval policy `never`), per code.claude.com/docs/en/permission-modes
 * and Codex's "Agent approvals & security". The modes themselves, their names and the one a
 * session is in come from the agent; ACP does not say which of them asks, so this is the one
 * place that knows. A mode the agent no longer offers under that value simply never matches,
 * and the run is asked.
 *
 * An accepted exception to discovering provider facts (28 Oct), until the pull requests to
 * claude-agent-acp and codex-acp land that have each mode report its kind to every client
 * (connector.md TA-3): then read that kind from the session and remove this table.
 */
const neverAskingModes: Readonly<Record<string, string>> = { [claudeAdapter]: "bypassPermissions", [codexAdapter]: "agent-full-access" };

/** The agent's mode that never asks; `null` for any agent DMW doesn't carry an adapter for. */
export function neverAskingModeOf(agent: Pick<AgentConfiguration, "adapter" | "command">): string | null {
  return agent.command === undefined && agent.adapter !== undefined ? (neverAskingModes[agent.adapter] ?? null) : null;
}

export function isBuiltInAgent(agentId: string): boolean {
  return Object.hasOwn(builtInAgents, agentId);
}

/**
 * The `agents` table with the built-in agents added, before validation. A table that names
 * its own `adapter` or `command` replaces the built-in agent of that name; any other table
 * changes only the keys it sets (such as `profile` or `enabled`).
 */
export function withBuiltInAgents(configured: unknown): Record<string, unknown> {
  const own = configured !== null && typeof configured === "object" && !Array.isArray(configured) ? (configured as Record<string, unknown>) : {};
  const agents: Record<string, unknown> = {};
  for (const [agentId, builtIn] of Object.entries(builtInAgents)) agents[agentId] = { ...builtIn };
  for (const [agentId, table] of Object.entries(own)) {
    const builtIn = builtInAgents[agentId];
    const replaces = builtIn === undefined || table === null || typeof table !== "object" || "adapter" in table || "command" in table;
    agents[agentId] = replaces ? table : { ...builtIn, ...(table as Record<string, unknown>) };
  }
  return agents;
}

/**
 * An agent's program. For Claude Code and Codex the PC owner chooses (Johannes, 27 Oct, "We
 * should give the option for choice"): the bundled one, the version the carried adapter was
 * released with, which a packaged connector downloads once, offered at its setup; or their
 * own install, which the connector finds and reads the version of. OpenCode is always the
 * person's own (O-3). A missing one shows one line with the official install page. A newer
 * version is never blocked or flagged: what it can do is discovered at run time, and only a
 * missing capability is reported (Johannes, 27 Oct: providers move quickly).
 */
export interface AgentProgram {
  readonly name: string;
  /** What it is, for a person who doesn't know it, as the setup asks about it: "Claude Code is …". */
  readonly about: string;
  /** The command it installs on PATH. */
  readonly command: string;
  /** The adapter's variable that names the program; `null` when the command is the agent itself. */
  readonly pathVariable: string | null;
  readonly installUrl: string;
  /** The package the carried adapter takes its pinned program from; `null` when nothing is bundled. */
  readonly bundledPackage: string | null;
  /**
   * Folders the agent's own installers put its command in, as they document them or as their
   * apps keep it, in the order they are looked in. The connector looks there after the PATH an
   * agent gets, which a program started outside a shell may lack (F117: Claude Code's native
   * installer adds its folder only for shells), and which no app adds its own copy to (4 Nov).
   */
  readonly installPlaces: readonly InstallPlace[];
}

/** A folder under one of this PC's own folders, on the platforms an installer uses it. */
export interface InstallPlace {
  /** `home` is the user's folder; `appData` and `localAppData` Windows' roaming and local ones; `root` the file system's root. */
  readonly under: "home" | "appData" | "localAppData" | "root";
  /** The folders below it. A `*` in a name matches any folder, as an app's version folders: the one changed last first. */
  readonly path: readonly string[];
  readonly platforms: readonly NodeJS.Platform[];
}

const everyPlatform: readonly NodeJS.Platform[] = ["win32", "darwin", "linux"];
/** npm's global folder on Windows, `%APPDATA%\npm` (npm's default `prefix` there). */
const npmGlobalOnWindows: InstallPlace = { under: "appData", path: ["npm"], platforms: ["win32"] };
/** Homebrew's folders on Apple silicon and Intel Macs. */
const homebrew: readonly InstallPlace[] = [
  { under: "root", path: ["opt", "homebrew", "bin"], platforms: ["darwin"] },
  { under: "root", path: ["usr", "local", "bin"], platforms: ["darwin"] },
];

const claudeCode: AgentProgram = {
  name: "Claude Code",
  about: "Anthropic's AI agent",
  command: "claude",
  pathVariable: "CLAUDE_CODE_EXECUTABLE",
  installUrl: "https://code.claude.com/docs/en/setup",
  bundledPackage: "@anthropic-ai/claude-agent-sdk",
  installPlaces: [
    // The native installer's `~/.local/bin` (installUrl), then npm and Homebrew.
    { under: "home", path: [".local", "bin"], platforms: everyPlatform },
    npmGlobalOnWindows,
    ...homebrew,
    // The Claude app downloads Claude Code for its Code tab into its own folder, one per version
    // and build; the app's own Claude.exe is another program. From the Microsoft Store it writes
    // its package's copy of %APPDATA% (seen 4 Nov: claude-code\2.1.295\d2e29494ec83\claude.exe).
    { under: "appData", path: ["Claude", "claude-code", "*", "*"], platforms: ["win32"] },
    { under: "localAppData", path: ["Packages", "Claude_*", "LocalCache", "Roaming", "Claude", "claude-code", "*", "*"], platforms: ["win32"] },
  ],
};

const codex: AgentProgram = {
  name: "Codex",
  about: "OpenAI's AI agent",
  command: "codex",
  pathVariable: "CODEX_PATH",
  installUrl: "https://github.com/openai/codex#quickstart",
  bundledPackage: "@openai/codex",
  installPlaces: [
    // npm and Homebrew, the installs its quickstart names (installUrl).
    npmGlobalOnWindows,
    ...homebrew,
    // The ChatGPT app (the Store package OpenAI.Codex) keeps the codex.exe it carries there,
    // one folder per build (seen 4 Nov: OpenAI\Codex\bin\22cfb1d302613eae\codex.exe).
    { under: "localAppData", path: ["OpenAI", "Codex", "bin", "*"], platforms: ["win32"] },
  ],
};

const openCode: AgentProgram = {
  name: "OpenCode",
  about: "an open-source AI agent",
  command: "opencode",
  pathVariable: null,
  installUrl: "https://opencode.ai/download",
  bundledPackage: null,
  // None: its command itself runs, found on PATH; no variable could point it at another folder.
  installPlaces: [],
};

/**
 * The program behind an agent, or `null` for an agent the owner configured with a command
 * of their own: by the carried adapter it runs, or by its command.
 */
export function agentProgramOf(agent: Pick<AgentConfiguration, "adapter" | "command">): AgentProgram | null {
  if (agent.command !== undefined) return agent.command[0] === openCode.command ? openCode : null;
  if (agent.adapter === claudeAdapter) return claudeCode;
  if (agent.adapter === codexAdapter) return codex;
  return null;
}
