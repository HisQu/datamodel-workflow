import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { beforeAll, describe, expect, it } from "vitest";

import { pythonFailureMarkers } from "../../src/tools/python/pythonToolRuntime.js";
import { StderrWatch } from "../../src/tools/stderrWatch.js";
import { toolEnvironment } from "../../src/tools/toolEnvironment.js";
import { temporaryDirectory, uvIsInstalled } from "../support/fixtures.js";

const launcher = fileURLToPath(new URL("../../tool-launchers/python/dmw_tool_launcher.py", import.meta.url));
const probeTool = fileURLToPath(new URL("../fakes/guardProbeTool.py", import.meta.url));

/** A plain Python 3.13 interpreter from uv; the launcher needs no packages. */
function python(): string {
  return execFileSync("uv", ["python", "find", "--system", "3.13"], { encoding: "utf8", windowsHide: true }).trim();
}

/**
 * Runs the guard probe through the real launcher, as the Python runtime does: an empty
 * environment except the run's variables, reads granted to the run folder, writes to `out/`.
 */
async function runProbe(interpreter: string): Promise<{ results: Record<string, string>; outside: string }> {
  const runFolder = temporaryDirectory("guard-run");
  const output = path.join(runFolder, "out");
  fs.mkdirSync(output);
  for (const file of [launcher, probeTool]) fs.copyFileSync(file, path.join(runFolder, path.basename(file)));
  const outside = temporaryDirectory("guard-user-folder");
  const note = path.join(outside, "notes.txt");
  fs.writeFileSync(note, "A fictional private note.", "utf8");
  // stdin stays open while the tool runs: the launcher ends the tool when it closes.
  const child = spawn(interpreter, ["-I", "-B", "-X", "utf8", path.join(runFolder, "dmw_tool_launcher.py"), path.join(runFolder, "guardProbeTool.py")], {
    cwd: runFolder,
    env: toolEnvironment(runFolder, {
      DMW_MEMORY_LIMIT_MEGABYTES: "512",
      DMW_READ_PATHS: JSON.stringify([]),
      DMW_WRITE_PATHS: JSON.stringify([output]),
      DMW_TEST_OUTSIDE_FILE: note,
    }),
    windowsHide: true,
  });
  let stdout = "";
  let stderr = "";
  child.stdout.setEncoding("utf8").on("data", (chunk: string) => (stdout += chunk));
  child.stderr.setEncoding("utf8").on("data", (chunk: string) => (stderr += chunk));
  const status = await new Promise<number | null>((resolve) => child.on("close", resolve));
  if (status !== 0 || stdout === "") throw new Error(`The probe failed (${String(status)}): ${stderr}`);
  return { results: JSON.parse(stdout) as Record<string, string>, outside };
}

/**
 * What `_supervise` returns when this PC's process calls answer as given, with no luck in timing: `wait4(WNOHANG)`
 * reports `answers` in turn (`None` while the child runs, then its exit code; `None` once they run out), every reading
 * of the child's memory fails as it does on a child that is ending (`VmHWM` gone from its status), and the clock moves
 * a quarter second on each look. The reading of the supervisor's own memory works, as on Linux. A child the supervisor
 * kills is reaped as `reaped` reports: killed by its SIGKILL, unless the child had ended on its own just before.
 */
function superviseWithFakes(interpreter: string, answers: string, reaped = "-signal.SIGKILL"): string {
  const script = [
    "import os, signal, sys, time, types",
    `sys.path.insert(0, ${JSON.stringify(path.dirname(launcher))})`,
    "import dmw_tool_launcher as launcher",
    `answers, now, usage = iter(${answers}), [0.0], types.SimpleNamespace(ru_maxrss=1)`,
    "def wait4(child, options):",
    `    answer = next(answers, None) if options == os.WNOHANG else ${reaped}`,
    "    return (0, 0, usage) if answer is None else (child, signal.SIGKILL if answer < 0 else answer << 8, usage)",
    "def unreadable():",
    "    raise ValueError('no VmHWM in the status of a child that is ending')",
    "def monotonic():",
    "    now[0] += 0.25",
    "    return now[0]",
    "launcher._resident_bytes_reader = lambda process: (lambda: 1) if process == os.getpid() else unreadable",
    "os.posix_spawn, os.wait4, os.kill = (lambda *arguments: 4242), wait4, (lambda process, number: None)",
    "time.sleep, time.monotonic = (lambda seconds: None), monotonic",
    "print(launcher._supervise('fictional_tool.py', 512 << 20))",
  ].join("\n");
  return execFileSync(interpreter, ["-I", "-c", script], { encoding: "utf8", windowsHide: true, timeout: 10_000 }).trim();
}

// Spec: #208 and the orchestrator's contract of 15 Nov: past the check at the start, a child whose memory can no
// longer be read is ending; it gets a short bounded time to end, and only a child still alive after it is unchecked.
describe.skipIf(!uvIsInstalled() || process.platform === "win32")("the Python launcher's memory supervisor (#208)", () => {
  it("returns the tool's own exit code when its memory turns unreadable as it ends", () => {
    expect(superviseWithFakes(python(), "[None, None, 3]")).toBe("3");
  });

  it("stops a tool whose memory stays unreadable while it lives on, as unchecked", () => {
    expect(superviseWithFakes(python(), "[]")).toBe("72");
  });

  // Spec: Sol's review of 86bedec60 (R1): a child that ends on its own after the last look, just before the bound
  // runs out, keeps its own exit code although the supervisor signals it.
  it("returns the tool's own exit code when it ends just before the supervisor stops it", () => {
    expect(superviseWithFakes(python(), "[]", "3")).toBe("3");
  });
});

describe.skipIf(!uvIsInstalled())("the Python launcher's guard (security review H-1)", () => {
  let interpreter: string;
  beforeAll(() => {
    interpreter = python();
  });

  it("closes the bypasses the review found, and still lets the tool work in out/ and start threads", async () => {
    const { results, outside } = await runProbe(interpreter);
    expect(results).toEqual({
      // The standard devices, by exact path, and nothing else under /dev (POSIX only).
      ...(process.platform === "win32" ? {} : {
        read_urandom: "allowed",
        read_random: "allowed",
        read_zero: "allowed",
        write_null: "allowed",
        write_urandom: "denied",
        remove_null: "denied",
        read_tty: "denied",
        read_lookalike: "denied",
        list_dev_shm: "denied",
        write_null_through_a_link: "denied",
        read_urandom_as_bytes: "denied",
      }),
      random_bytes: "allowed",
      dns_lookup: "denied",
      reverse_lookup: "denied",
      sqlite_outside: "denied",
      sqlite_in_out: "allowed",
      sqlite_in_memory: "allowed",
      gc_walk: "denied",
      gc_referrers: "denied",
      swap_hook_code: "denied",
      trace_the_hook: "denied",
      patched_builtins: "denied",
      read_outside_after_all: "denied",
      threads: "allowed",
    });
    expect(fs.readdirSync(outside)).toEqual(["notes.txt"]);
  });

  it("keeps no state the tool can reach: the hook reads no global, builtin or closure cell", () => {
    const script = [
      "import dis, sys",
      `sys.path.insert(0, ${JSON.stringify(path.dirname(launcher))})`,
      "import dmw_tool_launcher as launcher",
      "for function in (launcher._check, launcher._location):",
      "    names = {i.opname for i in dis.get_instructions(function)}",
      "    assert not {n for n in names if 'GLOBAL' in n or 'DEREF' in n or n.endswith('_NAME')}, names",
      "    assert function.__code__.co_freevars == ()",
      "hook = launcher.guard(reads=['.'], writes=[])",
      "assert type(hook.__self__) is tuple",
      "print('ok')",
    ].join("\n");
    expect(execFileSync(interpreter, ["-I", "-c", script], { encoding: "utf8", windowsHide: true }).trim()).toBe("ok");
  });

  it("ends the tool when the connector closes stdin, including after draining a message", async () => {
    const folder = temporaryDirectory("guard-disconnect");
    const tool = path.join(folder, "wait.py");
    fs.writeFileSync(tool, "import time\nprint('ready', flush=True)\ntime.sleep(60)\n");
    const child = spawn(interpreter, ["-I", "-B", launcher, tool], {
      cwd: folder, windowsHide: true,
      env: toolEnvironment(folder, { DMW_MEMORY_LIMIT_MEGABYTES: "512", DMW_READ_PATHS: "[]", DMW_WRITE_PATHS: "[]" }),
    });
    const timeout = setTimeout(() => child.kill(), 5000);
    try {
      const closed = new Promise<number | null>((resolve) => { child.on("close", resolve); });
      await new Promise<void>((resolve, reject) => {
        child.stdout.once("data", () => { resolve(); });
        child.once("error", reject);
        child.once("exit", () => { reject(new Error("Tool exited before ready")); });
      });
      child.stdin.end("fictional connector heartbeat\n");
      expect(await closed).toBe(70);
    } finally {
      clearTimeout(timeout);
      if (child.exitCode === null) child.kill();
    }
  });
});

/** Runs `source` as a tool through the real launcher and reads its stderr as the connector does. */
async function refusalOfTool(interpreter: string, source: string): Promise<{ status: number | null; refusal: string | null }> {
  const runFolder = temporaryDirectory("refusal-run");
  const output = path.join(runFolder, "out");
  fs.mkdirSync(output);
  fs.copyFileSync(launcher, path.join(runFolder, "dmw_tool_launcher.py"));
  fs.writeFileSync(path.join(runFolder, "tool.py"), source, "utf8");
  const child = spawn(interpreter, ["-I", "-B", "-X", "utf8", path.join(runFolder, "dmw_tool_launcher.py"), path.join(runFolder, "tool.py")], {
    cwd: runFolder,
    env: toolEnvironment(runFolder, { DMW_MEMORY_LIMIT_MEGABYTES: "512", DMW_READ_PATHS: JSON.stringify([]), DMW_WRITE_PATHS: JSON.stringify([output]) }),
    windowsHide: true,
  });
  const watch = new StderrWatch(pythonFailureMarkers, 16);
  child.stderr.on("data", (chunk: Buffer) => { watch.add(chunk); });
  const status = await new Promise<number | null>((resolve) => child.on("close", resolve));
  return { status, refusal: watch.findings.refusal };
}

// Spec: E13: a Python tool's `SystemExit(message)` is its refusal, and reaches the Run as one
// line whatever stderr held before; a tool that writes text and exits 1 hands on nothing.
describe.skipIf(!uvIsInstalled())("the Python launcher's refusals (E13)", () => {
  let interpreter = "";
  beforeAll(() => {
    interpreter = python();
  });

  it("marks a SystemExit message as the tool's refusal, on one line", async () => {
    const source = "import sys\nprint('x' * 5000, file=sys.stderr)\nraise SystemExit('The checkout is at a fictional commit,\\nnot at the pinned one.')\n";
    expect(await refusalOfTool(interpreter, source)).toEqual({ status: 1, refusal: "The checkout is at a fictional commit, not at the pinned one." });
  });

  it("hands on nothing of a tool that writes a file's text and exits 1, or that crashes", async () => {
    expect(await refusalOfTool(interpreter, "import sys\nprint('A fictional private note.', file=sys.stderr)\nsys.exit(1)\n")).toEqual({ status: 1, refusal: null });
    expect((await refusalOfTool(interpreter, "raise KeyError('A fictional private note.')\n")).refusal).toBeNull();
  });
});
