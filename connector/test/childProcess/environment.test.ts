import { describe, expect, it } from "vitest";

import { childEnvironment, type ChildEnvironmentPolicy } from "../../src/childProcess/environment.js";
import { agentEnvironmentNameProblem } from "../../src/config/agentEnvironmentPolicy.js";
import { gitEnvironment } from "../../src/workspaces/hosted/gitCli.js";

/** A user's shell, fictional: what children need, and keys and tokens no child may see. */
const connector: NodeJS.ProcessEnv = {
  Path: "C:/Windows/system32",
  SystemRoot: "C:/Windows",
  HOME: "/home/fictional",
  USERNAME: "fictional",
  https_proxy: "http://proxy.example.invalid:3128",
  OPENAI_API_KEY: "sk-fictional-0000",
  anthropic_api_key: "sk-ant-fictional",
  CLAUDE_CODE_OAUTH_TOKEN: "fictional-oauth-token",
  DMW_MCP_TOKEN: "fictional-mcp-token",
  GITHUB_TOKEN: "ghp_fictional",
  GH_TOKEN: "gho_fictional",
  AWS_SECRET_ACCESS_KEY: "fictional",
  GIT_CONFIG_VALUE_0: "Authorization: Basic fictional",
  SSH_AUTH_SOCK: "/tmp/agent.sock",
  NODE_OPTIONS: "--require /tmp/hook.js",
};

const keyShapedNames = (environment: NodeJS.ProcessEnv): string[] => Object.keys(environment).filter((name) => agentEnvironmentNameProblem(name) !== undefined).sort();

/** Every kind of child, and the key-shaped names its policy itself names. */
const children: readonly { readonly policy: ChildEnvironmentPolicy; readonly named: readonly string[] }[] = [
  { policy: { kind: "agent", alsoPassed: ["CLAUDE_CONFIG_DIR"] }, named: [] },
  { policy: { kind: "tool" }, named: [] },
  { policy: { kind: "uv", gitOverSsh: false }, named: [] },
  { policy: { kind: "uv", gitOverSsh: true }, named: ["SSH_AUTH_SOCK"] },
  { policy: { kind: "gta_sidecar" }, named: [] },
  { policy: { kind: "git" }, named: [] },
];

describe("one owner builds every child's environment (one-owner audit F-2)", () => {
  for (const { policy, named } of children) {
    it.each(["win32", "linux"] as const)(`${JSON.stringify(policy)} on %s gets no key-shaped variable its policy does not name`, (platform) => {
      const environment = childEnvironment(policy, {}, connector, platform);
      expect(keyShapedNames(environment)).toEqual(named);
      expect(Object.values(environment)).not.toContain("sk-fictional-0000");
    });
  }

  it("gives Git its home, path and proxy, its own settings and the token as a header, never the connector's header", () => {
    const environment = gitEnvironment("fictional-git-token", connector);
    // GIT_CONFIG_KEY_0 is DMW's own setting name (http.extraHeader), not a secret.
    expect(keyShapedNames(environment)).toEqual(["GIT_CONFIG_KEY_0"]);
    expect(environment).toMatchObject({ HOME: "/home/fictional", https_proxy: "http://proxy.example.invalid:3128", GIT_TERMINAL_PROMPT: "0", GIT_CONFIG_KEY_0: "http.extraHeader" });
    expect(environment["GIT_CONFIG_VALUE_0"]).toBe(`Authorization: Basic ${Buffer.from("connector:fictional-git-token").toString("base64")}`);
    expect(gitEnvironment(undefined, connector)["GIT_CONFIG_VALUE_0"]).toBeUndefined();
  });

  // Spec: IM-CONNECTORS (30 Nov), Linux users sign agents in from the web page: an agent's own login opens the browser
  // with xdg-open (codex-acp) or its program (Claude Code), which needs the desktop's display and the chosen browser.
  it("lets an agent open the browser for its login on a Linux desktop", () => {
    const desktop = { ...connector, DISPLAY: ":0", WAYLAND_DISPLAY: "wayland-0", XAUTHORITY: "/run/user/1000/fictional-xauth", BROWSER: "firefox" };
    expect(childEnvironment({ kind: "agent", alsoPassed: [] }, {}, desktop, "linux")).toMatchObject({ DISPLAY: ":0", WAYLAND_DISPLAY: "wayland-0", XAUTHORITY: "/run/user/1000/fictional-xauth", BROWSER: "firefox" });
    expect(childEnvironment({ kind: "tool" }, {}, desktop, "linux")["DISPLAY"]).toBeUndefined();
  });

  it("keeps one spelling of a name on Windows, and lets DMW's value replace every spelling", () => {
    const twoSpellings = { Path: "C:/first", PATH: "C:/second", http_proxy: "http://lower.invalid", HTTP_PROXY: "http://upper.invalid" };
    const windows = childEnvironment({ kind: "gta_sidecar" }, {}, twoSpellings, "win32");
    expect(Object.keys(windows).filter((name) => name.toUpperCase() === "PATH")).toHaveLength(1);
    expect(Object.keys(windows).filter((name) => name.toUpperCase() === "HTTP_PROXY")).toHaveLength(1);
    expect(childEnvironment({ kind: "gta_sidecar" }, {}, twoSpellings, "linux")).toMatchObject({ http_proxy: "http://lower.invalid", HTTP_PROXY: "http://upper.invalid" });
    const replaced = childEnvironment({ kind: "git" }, { PATH: "C:/dmw" }, connector, "win32");
    expect(Object.entries(replaced).filter(([name]) => name.toUpperCase() === "PATH")).toEqual([["PATH", "C:/dmw"]]);
  });

  it("gives a tool nothing of the connector's, and on Windows names libuv's additions blank", () => {
    expect(childEnvironment({ kind: "tool" }, { DMW_RUN_FOLDER: "/run" }, connector, "linux")).toEqual({ DMW_RUN_FOLDER: "/run" });
    const windows = childEnvironment({ kind: "tool" }, { DMW_RUN_FOLDER: "/run", TEMP: "/run/tmp" }, connector, "win32");
    expect(windows).toMatchObject({ DMW_RUN_FOLDER: "/run", SystemRoot: "C:/Windows", PATH: "", USERNAME: "", TEMP: "/run/tmp" });
    expect(Object.values(windows).filter((value) => value !== "")).toEqual(expect.arrayContaining(["/run", "C:/Windows", "/run/tmp"]));
    expect(Object.values(windows).filter((value) => value !== "")).toHaveLength(3);
  });
});
