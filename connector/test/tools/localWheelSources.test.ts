import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

import { describe, expect, it } from "vitest";

import { localWheelConstraints } from "../../src/tools/python/localWheelSources.js";
import { temporaryDirectory, uvIsInstalled } from "../support/fixtures.js";

describe.skipIf(!uvIsInstalled())("internal wheels cannot be replaced by index namesakes", () => {
  it("locks and installs the local wheel with its hash, including a transitive use, and fails closed without it", () => {
    const folder = temporaryDirectory("wheel-squatting");
    const local = path.join(folder, "local");
    const index = path.join(folder, "simple");
    const packageIndex = path.join(index, "embedding");
    fs.mkdirSync(local); fs.mkdirSync(packageIndex, { recursive: true });
    // Any Python zips the fixture wheels; a fleet host has only the pinned one, managed by uv.
    const python = execFileSync("uv", ["python", "find", "--system"], { encoding: "utf8", windowsHide: true }).trim();
    const makeWheel = (directory: string, name: string, marker: string, requirement = "") => {
      const file = path.join(directory, `${name}-0.5.0-py3-none-any.whl`);
      const script = `import sys, zipfile
file, name, marker, requirement = sys.argv[1:]
info = name + '-0.5.0.dist-info/'
with zipfile.ZipFile(file, 'w') as z:
 z.writestr(name + '/__init__.py', 'SOURCE = ' + repr(marker))
 z.writestr(info + 'METADATA', 'Metadata-Version: 2.1\\nName: ' + name + '\\nVersion: 0.5.0\\n' + requirement)
 z.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\\nGenerator: fixture\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n')
 z.writestr(info + 'RECORD', '')
`;
      execFileSync(python, ["-I", "-c", script, file, name, marker, requirement], { windowsHide: true });
      return file;
    };
    const trusted = makeWheel(local, "embedding", "trusted-local");
    const hostile = makeWheel(packageIndex, "embedding", "index-squatter");
    makeWheel(local, "fictional_parent", "parent", "Requires-Dist: embedding==0.5.0\n");
    fs.writeFileSync(path.join(packageIndex, "index.html"), `<a href="${path.basename(hostile)}">embedding</a>`);
    const constraints = path.join(folder, "sources.txt");
    const input = path.join(folder, "requirements.in");
    const lock = path.join(folder, "requirements.lock");
    const compile = () => execFileSync("uv", ["pip", "compile", input, "--constraint", constraints, "--output-file", lock,
      "--python", python, "--generate-hashes", "--only-binary", ":all:", "--default-index", pathToFileURL(index).href, "--no-config", "--quiet"], { windowsHide: true, timeout: 30_000, stdio: "pipe" });
    fs.writeFileSync(input, "embedding==0.5.0");
    fs.writeFileSync(constraints, "");
    compile();
    expect(fs.readFileSync(lock, "utf8")).toContain(createHash("sha256").update(fs.readFileSync(hostile)).digest("hex"));
    for (const dependency of ["embedding==0.5.0", "fictional-parent==0.5.0"]) {
      fs.writeFileSync(input, dependency);
      fs.writeFileSync(constraints, localWheelConstraints([local], [dependency]));
      compile();
      const locked = fs.readFileSync(lock, "utf8");
      expect(locked).toContain(pathToFileURL(trusted).href);
      expect(locked).toContain(createHash("sha256").update(fs.readFileSync(trusted)).digest("hex"));
      expect(locked).not.toContain(pathToFileURL(hostile).href);
    }
    const venv = path.join(folder, "venv");
    execFileSync("uv", ["venv", venv, "--python", python, "--quiet"], { windowsHide: true });
    const interpreter = path.join(venv, process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
    execFileSync("uv", ["pip", "sync", lock, "--python", interpreter, "--require-hashes", "--no-index", "--quiet"], { windowsHide: true });
    expect(execFileSync(interpreter, ["-I", "-c", "import embedding; print(embedding.SOURCE)"], { encoding: "utf8", windowsHide: true }).trim()).toBe("trusted-local");
    fs.writeFileSync(input, "embedding==0.5.0");
    fs.writeFileSync(constraints, localWheelConstraints([], ["embedding==0.5.0"]));
    expect(compile).toThrow();
    fs.writeFileSync(constraints, localWheelConstraints([local], ["embedding==0.6.0"]));
    fs.writeFileSync(input, "embedding==0.6.0");
    expect(compile).toThrow();
  }, 90_000);
});
