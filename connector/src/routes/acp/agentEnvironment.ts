/**
 * What an agent process gets from the connector's environment (security review M-6): an
 * allow-list, never the whole environment. Other Thread participants steer the agent, so
 * a `*_API_KEY`, `GITHUB_TOKEN`, `AWS_*` or SSH agent in the user's shell must not reach it.
 * Agents log in with their own login (`dmw-connector agents login`), kept in their
 * configuration folder, which DMW sets for a dedicated profile (CN-3).
 */

/** What every agent, and the Node or native program behind it, needs to start and reach its provider. */
const passedToEveryAgent = [
  // The operating system and finding programs.
  "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "SYSTEMDRIVE", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
  "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS", "OSTYPE", "SHELL", "TERM",
  // Home and user, where the agent's login and settings live (the macOS keychain needs USER).
  "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "USER", "USERNAME", "LOGNAME",
  "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
  // Locale and temporary files.
  "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "LC_MESSAGES", "TZ", "TEMP", "TMP", "TMPDIR",
  // Proxies and certificate authorities, for the provider connection.
  "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS",
  // Whether a browser can open for a login (the adapters ask; no credential).
  "NO_BROWSER", "SSH_TTY", "SSH_CONNECTION", "SSH_CLIENT",
] as const;

/**
 * Each pinned adapter's own variables: its configuration folder and where its program is.
 * claude-agent-acp runs the Claude Agent SDK's `claude`, which keeps its login in
 * `CLAUDE_CONFIG_DIR` (on macOS in the keychain) and needs Git Bash on Windows;
 * codex-acp runs `codex`, which keeps its login in `CODEX_HOME`.
 */
const passedToAdapter: Readonly<Record<string, readonly string[]>> = {
  "@agentclientprotocol/claude-agent-acp": ["CLAUDE_CONFIG_DIR", "CLAUDE_CODE_EXECUTABLE", "CLAUDE_CODE_GIT_BASH_PATH"],
  "@agentclientprotocol/codex-acp": ["CODEX_HOME", "CODEX_PATH", "CODEX_CA_CERTIFICATE"],
};

/** A variable's value, its name compared without case as Windows does; empty counts as unset. */
export function environmentValue(environment: NodeJS.ProcessEnv, name: string): string | undefined {
  const key = Object.keys(environment).find((candidate) => candidate.toUpperCase() === name.toUpperCase());
  const value = key === undefined ? undefined : environment[key];
  return value === undefined || value === "" ? undefined : value;
}

/**
 * The connector's environment reduced to what this agent needs: `passedToEveryAgent`, the
 * adapter's own variables and the agent's configured `profile_environment_variable`.
 * Names compare without case, as Windows does. DMW's own values are added by the caller.
 */
export function agentBaseEnvironment(adapter: string | undefined, profileVariable: string | undefined, connectorEnvironment: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const allowed = new Set<string>([...passedToEveryAgent, ...(passedToAdapter[adapter ?? ""] ?? []), ...(profileVariable === undefined ? [] : [profileVariable])].map((name) => name.toUpperCase()));
  const environment: NodeJS.ProcessEnv = {};
  for (const [name, value] of Object.entries(connectorEnvironment)) {
    if (value !== undefined && allowed.has(name.toUpperCase())) environment[name] = value;
  }
  return environment;
}
