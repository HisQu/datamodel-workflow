import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { beforeAll, describe, expect, it } from "vitest";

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
