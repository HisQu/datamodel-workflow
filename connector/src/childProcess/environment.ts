/**
 * The one place that builds a child process's environment (security review M-6, processes.md
 * P-6): an allow-list of the connector's environment for each kind of child, never the whole
 * of it, so a provider key, `DMW_MCP_TOKEN`, a `GITHUB_TOKEN` or an SSH agent in the user's
 * shell reaches no child that does not name it. Names compare without case, as Windows
 * does: a copied variable keeps the connector's spelling, a value DMW sets replaces every
 * spelling of its name, and on Windows a child never gets two spellings of one name.
 */

/** Each kind of child the connector starts, and what its caller adds to the allow-list. */
export type ChildEnvironmentPolicy =
  /** An ACP adapter; `alsoPassed` names its adapter's, profile's and configured variables. */
  | { readonly kind: "agent"; readonly alsoPassed: readonly string[] }
  /** A tool run: nothing of the connector's (P-6, invariant 3). */
  | { readonly kind: "tool" }
  /** uv installing an environment; `gitOverSsh` for the connector's own Git-pinned packages. */
  | { readonly kind: "uv"; readonly gitOverSsh: boolean }
  /** The GTA sidecar (`gta serve --stdio`). */
  | { readonly kind: "gta_sidecar" }
  /** Fetching a local model a tool names into the PC's model folder, from its public host: no token. */
  | { readonly kind: "model_fetch" }
  /** The user's Git, for hosted workspaces; it talks HTTP to DMW, with a token DMW adds. */
  | { readonly kind: "git" };

const operatingSystem = ["PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC"];
const temporaryFiles = ["TEMP", "TMP", "TMPDIR"];
const proxiesAndCertificates = ["HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR"];
/** What uv and Python need: paths, home, caches, proxies. No keys, no credentials. */
const passedToPython = [...operatingSystem, ...temporaryFiles, ...proxiesAndCertificates, "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CACHE_HOME", "XDG_DATA_HOME"];

/** What every agent, and the Node or native program behind it, needs to start and reach its provider. */
const passedToEveryAgent = [
  ...operatingSystem, ...temporaryFiles, ...proxiesAndCertificates,
  "SYSTEMDRIVE", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432",
  "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS", "OSTYPE", "SHELL", "TERM",
  // Home and user, where the agent's login and settings live (the macOS keychain needs USER).
  "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "USER", "USERNAME", "LOGNAME",
  "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
  "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "LC_MESSAGES", "TZ", "NODE_EXTRA_CA_CERTS",
  // Whether a browser can open for a login (the adapters ask; no credential).
  "NO_BROWSER", "SSH_TTY", "SSH_CONNECTION", "SSH_CLIENT",
];

/** Git finds its own and the user's configuration from home, and DMW's server through proxies and certificate authorities. */
const passedToGit = [...operatingSystem, ...temporaryFiles, ...proxiesAndCertificates, "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "XDG_CONFIG_HOME", "GIT_SSL_CAINFO", "GIT_SSL_CAPATH"];

/**
 * On Windows libuv copies these from the connector into a child's environment whenever they
 * are missing from it, so a tool's environment names them, blank. `SYSTEMROOT` keeps its
 * value: runtimes do not start without it (their random number source needs it).
 */
const windowsVariablesLibuvAdds = ["HOMEDRIVE", "HOMEPATH", "LOGONSERVER", "PATH", "SYSTEMDRIVE", "TEMP", "USERDOMAIN", "USERNAME", "USERPROFILE", "WINDIR"];

/** The connector's variables a policy passes. */
function passedBy(policy: ChildEnvironmentPolicy, platform: NodeJS.Platform): readonly string[] {
  switch (policy.kind) {
    case "agent":
      return [...passedToEveryAgent, ...policy.alsoPassed];
    case "tool":
      return platform === "win32" ? ["SYSTEMROOT"] : [];
    case "uv":
      return policy.gitOverSsh ? [...passedToPython, "SSH_AUTH_SOCK", "GIT_SSH", "GIT_SSH_COMMAND"] : passedToPython;
    case "gta_sidecar":
    case "model_fetch":
      return passedToPython;
    case "git":
      return passedToGit;
  }
}

/**
 * A child's whole environment: the connector's variables its policy allows, then `added`
 * (DMW's own values, which replace any spelling of their names).
 */
export function childEnvironment(
  policy: ChildEnvironmentPolicy,
  added: Readonly<Record<string, string>> = {},
  connectorEnvironment: NodeJS.ProcessEnv = process.env,
  platform: NodeJS.Platform = process.platform,
): NodeJS.ProcessEnv {
  const allowed = new Set(passedBy(policy, platform).map((name) => name.toUpperCase()));
  const environment: NodeJS.ProcessEnv = {};
  if (policy.kind === "tool" && platform === "win32") {
    for (const name of windowsVariablesLibuvAdds) environment[name] = "";
  }
  for (const [name, value] of Object.entries(connectorEnvironment)) {
    if (value === undefined || !allowed.has(name.toUpperCase())) continue;
    if (platform === "win32") setEnvironmentValue(environment, name, value);
    else environment[name] = value;
  }
  for (const [name, value] of Object.entries(added)) setEnvironmentValue(environment, name, value);
  return environment;
}

/** A variable's value, its name compared without case; empty counts as unset. */
export function environmentValue(environment: NodeJS.ProcessEnv, name: string): string | undefined {
  const key = Object.keys(environment).find((candidate) => candidate.toUpperCase() === name.toUpperCase());
  const value = key === undefined ? undefined : environment[key];
  return value === undefined || value === "" ? undefined : value;
}

/** Set a variable, removing its other spellings first: Windows treats them as one variable. */
export function setEnvironmentValue(environment: NodeJS.ProcessEnv, name: string, value: string): void {
  removeEnvironmentValue(environment, name);
  environment[name] = value;
}

/** Remove a variable in every spelling: Windows treats them as one variable. */
export function removeEnvironmentValue(environment: NodeJS.ProcessEnv, name: string): void {
  for (const existing of Object.keys(environment)) {
    if (existing.toUpperCase() === name.toUpperCase()) Reflect.deleteProperty(environment, existing);
  }
}
