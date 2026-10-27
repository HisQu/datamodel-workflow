import { execFile } from "node:child_process";

import { childEnvironment } from "../../childProcess/environment.js";

export interface GitResult {
  readonly code: number;
  readonly stdout: string;
  readonly stderr: string;
}

/** A Git command that failed; the message holds Git's own words, never the token. */
export class GitFailedError extends Error {
  constructor(
    readonly args: readonly string[],
    readonly result: GitResult,
  ) {
    super(`git ${args.slice(0, 2).join(" ")} failed (${String(result.code)}): ${result.stderr.trim().split("\n").slice(-3).join(" | ")}`);
    this.name = "GitFailedError";
  }
}

/**
 * The user's own Git, run as a child process. The one place that knows Git's command
 * line (ADR-0022: the workspace sync port has one Git adapter; a pure-JS client or another
 * backend replaces this file only). The token goes in the environment as a request
 * header, never on a command line.
 */
export class GitCli {
  constructor(private readonly executable: string = "git") {}

  async run(
    cwd: string,
    args: readonly string[],
    options: { readonly token?: string; readonly allowFailure?: boolean } = {},
  ): Promise<GitResult> {
    const environment = gitEnvironment(options.token);
    const fullArgs = [
      "-c", "credential.helper=",
      "-c", "core.longpaths=true",
      "-c", "user.name=DMW connector",
      "-c", "user.email=connector@dmw.invalid",
      "-c", "commit.gpgsign=false",
      // Exact bytes in and out, and none of the user's own hooks on DMW's saves.
      "-c", "core.autocrlf=false",
      "-c", "core.hooksPath=/dev/null",
      ...args,
    ];
    const result = await new Promise<GitResult>((resolve) => {
      execFile(
        this.executable,
        fullArgs,
        { cwd, env: environment, maxBuffer: 64 * 1024 * 1024, windowsHide: true },
        (error, stdout, stderr) => {
          const code = error === null ? 0 : typeof error.code === "number" ? error.code : 1;
          resolve({ code, stdout, stderr });
        },
      );
    });
    if (result.code !== 0 && options.allowFailure !== true) throw new GitFailedError(args, result);
    return result;
  }
}

/**
 * Git's environment: the `git` allow-list of the connector's, never a prompt, and the token,
 * if any, as an HTTP header for DMW's server alone.
 */
export function gitEnvironment(token: string | undefined, connectorEnvironment?: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const credentials = token === undefined ? undefined : Buffer.from(`connector:${token}`, "utf8").toString("base64");
  return childEnvironment(
    { kind: "git" },
    {
      GIT_TERMINAL_PROMPT: "0",
      GIT_ASKPASS: "echo",
      GCM_INTERACTIVE: "never",
      ...(credentials === undefined
        ? {}
        : { GIT_CONFIG_COUNT: "1", GIT_CONFIG_KEY_0: "http.extraHeader", GIT_CONFIG_VALUE_0: `Authorization: Basic ${credentials}` }),
    },
    connectorEnvironment,
  );
}
