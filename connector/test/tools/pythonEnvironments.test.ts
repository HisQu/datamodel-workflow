import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { ConfigurationError, parseConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger } from "../../src/logging/logger.js";
import { childEnvironment } from "../../src/childProcess/environment.js";
import { lockCommands, PythonEnvironments, pythonVersionOf, setupFailureOf, ToolSetupFailure, unrecognisedSetupFailure } from "../../src/tools/python/pythonEnvironments.js";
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
    const sourceOnly = setupFailureOf(
      "  × No solution found when resolving dependencies:\n  ╰─▶ Because docopt==0.6.2 has no usable\n      wheels and you require docopt==0.6.2, we can conclude …\n  C:\\Users\\fictional\\AppData\\uv",
      ["docopt==0.6.2"],
    );
    expect(sourceOnly?.message).toMatch(/^The tool pins docopt==0\.6\.2, which has no wheel for this PC\..*just tool-wheels/);
    const unknown = setupFailureOf("╰─▶ Because embedding was not found in the package registry and you require embedding==0.5.0", ["embedding==0.5.0"]);
    expect(unknown?.message).toMatch(/^The tool pins embedding, which is neither on the package index nor among this PC's first-party wheels/);
    expect([sourceOnly?.setupCause, unknown?.setupCause]).toEqual(["tool_pin", "tool_pin"]);
    expect(setupFailureOf("error: No interpreter found for Python ==3.12.* in managed installations", [])).toBeNull();
    expect(`${sourceOnly?.message ?? ""} ${unknown?.message ?? ""}`).not.toMatch(/[A-Z]:\\|\/tmp\//);
  });

  // Spec: D-4 of the connector-setup draft: a Run names a package only as a checked field, as the tool
  // declares it (or as one of DMW's own); a name only uv's text gives stays in the PC's log.
  it("names no package the tool does not declare", () => {
    const pins = ["requests==2.32.0"];
    const fromUvOnly = [
      setupFailureOf("╰─▶ Because sk-fictional0123456789abcdef was not found in the package registry and you require requests==2.32.0", pins),
      setupFailureOf("╰─▶ Because sk-fictional0123456789abcdef==1.0 has no usable wheels and you require requests==2.32.0", pins),
      setupFailureOf("╰─▶ you require sk-fictional0123456789abcdef ∅", pins),
    ];
    expect(fromUvOnly.map((failure) => failure?.setupCause)).toEqual(["tool_pin", "tool_pin", "package_not_carried"]);
    for (const failure of fromUvOnly) expect(failure?.message).not.toContain("sk-fictional");
  });

  // Spec: #206: a first-party package this connector carries no wheel of is reserved from the index
  // (`name>=0,<0`, localWheelConstraints); the Run names the package and its version, not the internet.
  // uv 0.9.17 writes the empty set; the 0.1.10 connector on a tester's Linux PC logged both bounds.
  it("names a first-party package this connector does not carry, with the version the tool pins", () => {
    const pins = ["embedding[encode,faiss]==0.5.1", "numpy==2.3.1"];
    for (const uvMessage of [
      "  × No solution found when resolving dependencies:\n  ╰─▶ you require embedding ∅",
      "  ╰─▶ Because you require embedding<0 and embedding>=0, we can conclude that your requirements are unsatisfiable.",
    ]) {
      const failure = setupFailureOf(uvMessage, pins);
      expect(failure?.setupCause).toBe("package_not_carried");
      expect(failure?.message).toMatch(/^This DMW Connector does not carry embedding 0\.5\.1, which the tool pins\./);
    }
    // A first-party package the tool needs through another one: named, as DMW's own, without a version.
    expect(setupFailureOf("╰─▶ you require dmw-text-corpus ∅", pins)?.message).toMatch(/^This DMW Connector does not carry dmw-text-corpus, which the tool needs\./);
  });

  // Spec: #206, #214: "Check that PC's internet connection" only where uv could not reach the network.
  it("tells a network failure from every other", () => {
    const offline = "error: Failed to fetch: `https://pypi.org/simple/numpy/`\n  Caused by: Request failed after 3 retries\n  Caused by: error sending request for url (https://pypi.org/simple/numpy/)\n  Caused by: client error (Connect)\n  Caused by: dns error";
    expect(setupFailureOf(offline, [])?.setupCause).toBe("network");
    expect(setupFailureOf("error: Failed to fetch: `http://127.0.0.1:9/simple/other/`\n  Caused by: tcp connect error", [])?.setupCause).toBe("network");
    expect(setupFailureOf("error: Failed to read `C:\\Users\\fictional\\wheel.whl`: Access is denied.", [])).toBeNull();
  });

  // Spec: #214: uv 0.12 writes `version_info = 3.13`, uv 0.9 `3.13.15`, Python's venv `version = …`
  // and virtualenv `3.12.1.final.0`; an installed environment never counts as missing for its form.
  it("reads the environment's Python version in every form pyvenv.cfg gives it", () => {
    const venv = temporaryDirectory("pyvenv-forms");
    const versionOf = (configuration: string): string => {
      fs.writeFileSync(path.join(venv, "pyvenv.cfg"), configuration, "utf8");
      return pythonVersionOf(venv);
    };
    expect(versionOf("implementation = CPython\nuv = 0.12.9\nversion_info = 3.13\ninclude-system-site-packages = false\n")).toBe("3.13");
    expect(versionOf("implementation = CPython\nuv = 0.9.17\nversion_info = 3.13.15\n")).toBe("3.13.15");
    expect(versionOf("home = /usr/bin\ninclude-system-site-packages = false\nversion = 3.12.1\n")).toBe("3.12.1");
    expect(versionOf("home = /usr/bin\nversion_info = 3.12.1.final.0\n")).toBe("3.12.1");
    expect(() => versionOf("implementation = CPython\nuv = 0.12.9\n")).toThrow(/names no Python version/);
  });

  // Spec: #207 first box, #214, and D-4 of the connector-setup draft (15 Nov 09:41): a step whose
  // environment can't be set up tells the Run the cause in DMW's own words, never a program's; the
  // PC's log keeps the program's text.
  it("gives the Run DMW's words for a failed setup, and the PC's log the program's", async () => {
    const failingUv = { ensure: () => Promise.reject(new ToolSetupFailure("uv does not start on this PC, and DMW pins no uv for this system.", null, "uv (C:\\Users\\fictional\\bin\\uv.exe) does not start")) };
    const environments = new PythonEnvironments({ purpose: "tools", uv: failingUv, pythonPreference: "managed", findLinks: [], torchBackend: "cpu", installTimeoutMilliseconds: 1000, uvCacheDirectory: null, directory: temporaryDirectory("setup-cause"), logger: silentLogger });
    const runtime = PythonToolRuntime.offer({ runtimeVersion: "uv 0.9.17" }, environments);
    const preparation = await runtime?.prepare(fakePythonToolSource, new AbortController().signal);
    expect(preparation).toEqual({ kind: "failed", problem: "uv does not start on this PC, and DMW pins no uv for this system.", detail: expect.stringContaining("C:\\Users\\fictional") as string });
    const unpinned = await runtime?.prepare(fakePythonToolSource.replace("dependencies = []", 'dependencies = ["requests>=2"]'), new AbortController().signal);
    expect(unpinned).toMatchObject({ kind: "failed", problem: "Dependency 'requests' is not pinned as 'name==version'." });
    // The Run names the package only: an entry may hold a URL with a password, which only the PC's log keeps.
    const withUrl = await runtime?.prepare(fakePythonToolSource.replace("dependencies = []", 'dependencies = ["https://faye:fictional@index.example/simple"]'), new AbortController().signal);
    expect(withUrl).toMatchObject({ kind: "failed", problem: "A dependency is not pinned as 'name==version'." });
    expect(withUrl?.kind === "failed" ? withUrl.detail : "").toContain("faye:fictional@");
    // A TOML parser's message quotes the tool's text; the Run gets DMW's sentence, the log the parser's.
    const notToml = await runtime?.prepare(fakePythonToolSource.replace("dependencies = []", "dependencies = [\"x==1\""), new AbortController().signal);
    expect(notToml).toMatchObject({ kind: "failed", problem: "The script block is not TOML." });
    expect(notToml?.kind === "failed" ? notToml.detail.length : 0).toBeGreaterThan("The script block is not TOML.".length);
  });

  // Spec: #207 first box under D-4: a setup failure uv's words don't name a cause of still tells the
  // Run which step failed, in DMW's words, instead of only pointing to the PC's log.
  it("names the setup step that failed when uv's message names no known cause", async () => {
    // Node in uv's place fails at the first step with its own message, which quotes a path.
    const nodeAsUv = { ensure: () => Promise.resolve(process.execPath) };
    const environments = new PythonEnvironments({ purpose: "tools", uv: nodeAsUv, pythonPreference: "managed", findLinks: [], torchBackend: "cpu", installTimeoutMilliseconds: 20_000, uvCacheDirectory: null, directory: temporaryDirectory("setup-step"), logger: silentLogger });
    const preparation = await PythonToolRuntime.offer({ runtimeVersion: "uv 0.9.17" }, environments)?.prepare(fakePythonToolSource, new AbortController().signal);
    expect(preparation).toMatchObject({ kind: "failed", problem: "uv could not make the tool's Python environment on this PC." });
    expect(preparation?.kind === "failed" ? preparation.problem : "").not.toMatch(/[A-Z]:\\|\/tmp\/|node/i);
    expect(unrecognisedSetupFailure(["pip", "compile", "requirements.in"], null, "").message).toBe("uv could not resolve the packages the tool pins.");
    expect(unrecognisedSetupFailure(["pip", "sync", "requirements.lock"], null, "").message).toBe("uv could not install the packages the tool pins.");
    expect(unrecognisedSetupFailure(["pip", "sync", "requirements.lock"], 600, "").message).toBe(
      "uv did not finish installing the tool's packages within 600 s, this PC's limit (`[tool_runtimes.python] install_timeout_seconds`).",
    );
  });

  it("tells the Run only DMW's sentence for an error it does not know, so a program's words stay on the PC", async () => {
    const failingUv = { ensure: () => Promise.reject(new Error("uv pip failed: cannot read C:\\Users\\Faye O'Vale\\pip.conf")) };
    const environments = new PythonEnvironments({ purpose: "tools", uv: failingUv, pythonPreference: "managed", findLinks: [], torchBackend: "cpu", installTimeoutMilliseconds: 1000, uvCacheDirectory: null, directory: temporaryDirectory("setup-unknown"), logger: silentLogger });
    const preparation = await PythonToolRuntime.offer({ runtimeVersion: "uv 0.9.17" }, environments)?.prepare(fakePythonToolSource, new AbortController().signal);
    expect(preparation).toEqual({ kind: "failed", detail: "uv pip failed: cannot read C:\\Users\\Faye O'Vale\\pip.conf" });
  });

  // Spec: the orchestrator, 3 Nov 18:32, GPU-1: a tool environment takes PyTorch's build for
  // this PC's graphics card (uv's --torch-backend, `[tool_runtimes.python] torch_backend`,
  // default auto; cpu opts out), with wheels only and every hash checked as before. The
  // connector's own GTA environment is not a tool environment and gets no backend.
  it("resolves and installs a tool's PyTorch packages for the PC's card, keeping wheels only and hashes", () => {
    const files = { requirements: "requirements.in", lock: "requirements.lock", interpreter: "python", constraints: ["local-wheels.txt"] };
    const metadata = { requiresPython: ">=3.12", dependencies: ["embedding[encode]==0.5.1"], excludeNewer: "2026-10-20T00:00:00Z" };
    const tools = lockCommands({ purpose: "tools", findLinks: [], torchBackend: "auto" }, metadata, files);
    for (const command of [tools.compile, tools.sync]) {
      expect(command.join(" ")).toContain("--torch-backend auto");
      expect(command.join(" ")).toContain("--only-binary :all:");
    }
    expect(tools.compile).toContain("--generate-hashes");
    expect(tools.sync).toContain("--require-hashes");
    expect(lockCommands({ purpose: "tools", findLinks: [], torchBackend: "cpu" }, metadata, files).sync.join(" ")).toContain("--torch-backend cpu");
    const connector = lockCommands({ purpose: "connector", findLinks: [], torchBackend: "auto" }, { ...metadata, hashCheck: "verify" }, files);
    expect([...connector.compile, ...connector.sync]).not.toContain("--torch-backend");
  });

  // Spec: GPU-1's setting is auto (the default) or cpu (the opt-out); Sol G1, 3 Nov: a name uv
  // does not know, such as cu127, must fail when the file is read, not at the first install.
  it("takes auto or cpu as the PyTorch backend, auto by default, and refuses any other name when it reads the file", () => {
    expect(parseConfiguration("", "connector.toml").tool_runtimes.python.torch_backend).toBe("auto");
    expect(parseConfiguration('[tool_runtimes.python]\ntorch_backend = "cpu"\n', "connector.toml").tool_runtimes.python.torch_backend).toBe("cpu");
    for (const name of ["cu127", "cu128", "rocm6.4", "AUTO", ""]) {
      expect(() => parseConfiguration(`[tool_runtimes.python]\ntorch_backend = "${name}"\n`, "connector.toml")).toThrow(ConfigurationError);
    }
  });

  it("keys a tool environment by its backend, so one made for the CPU is not reused for the card", () => {
    const directory = temporaryDirectory("torch-backend-keys");
    const environments = (torchBackend: "auto" | "cpu") => new PythonEnvironments({ purpose: "tools", uv: { ensure: () => Promise.reject(new Error("not installed here")) }, pythonPreference: "managed", findLinks: [], torchBackend, installTimeoutMilliseconds: 1000, uvCacheDirectory: null, directory, logger: silentLogger });
    const metadata = { requiresPython: ">=3.12", dependencies: ["embedding[encode]==0.5.1"], excludeNewer: "2026-10-20T00:00:00Z" };
    expect(environments("auto").folderOf(metadata)).not.toBe(environments("cpu").folderOf(metadata));
    expect(environments("auto").folderOf(metadata)).toBe(environments("auto").folderOf(metadata));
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
        torchBackend: "cpu",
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

  // Spec: Johannes, 30 Nov 13:14: a space in a person's user name "should not be an issue".
  // A colleague's profile folder held one; uv split the first-party constraint file's path at
  // it, and every tool with dependencies failed to set up.
  it.skipIf(!uvIsInstalled())(
    "sets up a tool's environment where the connector's data folder holds a space",
    async () => {
      const wheels = temporaryDirectory("spaced-links");
      fs.writeFileSync(path.join(wheels, "dmw_fictional_source_only-1.0.0.tar.gz"), gzipSync(Buffer.alloc(1024)));
      const spaced = path.join(temporaryDirectory("spaced-profile"), "Faye O Vale", "environments");
      fs.mkdirSync(spaced, { recursive: true });
      const uv = await systemUv();
      const environments = new PythonEnvironments({ purpose: "tools", uv, pythonPreference: "managed", findLinks: [wheels], torchBackend: "cpu", installTimeoutMilliseconds: 300_000, uvCacheDirectory: null, directory: spaced, logger: silentLogger });
      const runtime = PythonToolRuntime.offer(uv, environments);
      if (runtime === null) throw new Error("uv was found but did not start.");
      const source = fakePythonToolSource.replace("dependencies = []", 'dependencies = ["dmw-fictional-source-only==1.0.0"]');
      // uv reads every file and reaches the resolver, which refuses the source-only pin as it does
      // without a space; a split path fails before that with a file uv cannot find.
      const preparation = await runtime.prepare(source, new AbortController().signal);
      expect(preparation).toMatchObject({ kind: "failed", problem: expect.stringMatching(/^The tool pins dmw-fictional-source-only==1\.0\.0, which has no wheel/) as unknown });
    },
    300_000,
  );
});
