import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { silentLogger } from "../../src/logging/logger.js";
import { childEnvironment } from "../../src/childProcess/environment.js";
import { PythonEnvironments, wheelOnlyRefusal } from "../../src/tools/python/pythonEnvironments.js";
import { PythonToolRuntime } from "../../src/tools/python/pythonToolRuntime.js";
import { systemUv, temporaryDirectory, uvIsInstalled } from "../support/fixtures.js";

const fakePythonToolSource = fs.readFileSync(fileURLToPath(new URL("../fakes/fakePythonTool.py", import.meta.url)), "utf8");

describe("tool environments install without credentials and from wheels only (security review H-2)", () => {
  const connector = { PATH: "/usr/bin", HOME: "/home/fictional", SSH_AUTH_SOCK: "/tmp/agent.sock", GIT_SSH_COMMAND: "ssh -i key", GIT_SSH: "ssh", OPENAI_API_KEY: "sk-fictional-0000", GITHUB_TOKEN: "ghp_fictional" };

  it("gives uv for tools no SSH agent or Git variables, and the connector's own Git installs only the SSH ones", () => {
    expect(childEnvironment({ kind: "uv", gitOverSsh: false }, {}, connector)).toEqual({ PATH: "/usr/bin", HOME: "/home/fictional" });
    expect(childEnvironment({ kind: "uv", gitOverSsh: true }, {}, connector)).toEqual({ PATH: "/usr/bin", HOME: "/home/fictional", SSH_AUTH_SOCK: "/tmp/agent.sock", GIT_SSH_COMMAND: "ssh -i key", GIT_SSH: "ssh" });
  });

  it("turns uv's resolver messages into problems that name the package and no path", () => {
    const sourceOnly = wheelOnlyRefusal(
      "  × No solution found when resolving dependencies:\n  ╰─▶ Because docopt==0.6.2 has no usable\n      wheels and you require docopt==0.6.2, we can conclude …\n  C:\\Users\\fictional\\AppData\\uv",
    );
    expect(sourceOnly?.message).toMatch(/^The tool pins docopt==0\.6\.2, which has no wheel for this PC\..*just tool-wheels/);
    const unknown = wheelOnlyRefusal("╰─▶ Because embedding was not found in the package registry and you require embedding==0.5.0");
    expect(unknown?.message).toMatch(/^The tool pins embedding, which is neither on the package index nor among this PC's first-party wheels/);
    expect(wheelOnlyRefusal("error: Failed to fetch: connection refused")).toBeNull();
    expect(`${sourceOnly?.message ?? ""} ${unknown?.message ?? ""}`).not.toMatch(/[A-Z]:\\|\/tmp\//);
  });

  it.skipIf(!uvIsInstalled())(
    "refuses a tool that pins a package published only as source, with a problem for the server",
    async () => {
      const wheels = temporaryDirectory("source-only-links");
      fs.writeFileSync(path.join(wheels, "dmw_fictional_source_only-1.0.0.tar.gz"), gzipSync(Buffer.alloc(1024)));
      const uv = await systemUv();
      const environments = new PythonEnvironments({
        purpose: "tools",
        uv,
        pythonPreference: "managed",
        findLinks: [wheels],
        installTimeoutMilliseconds: 300_000,
        uvCacheDirectory: null,
        directory: temporaryDirectory("source-only-environments"),
        logger: silentLogger,
      });
      const runtime = PythonToolRuntime.offer(uv, environments);
      if (runtime === null) throw new Error("uv was found but did not start.");
      const source = fakePythonToolSource.replace("dependencies = []", 'dependencies = ["dmw-fictional-source-only==1.0.0"]');
      const preparation = await runtime.prepare(source, new AbortController().signal);
      expect(preparation).toMatchObject({ kind: "failed", problem: expect.stringMatching(/^The tool pins dmw-fictional-source-only==1\.0\.0, which has no wheel/) as unknown });
    },
    300_000,
  );
});
