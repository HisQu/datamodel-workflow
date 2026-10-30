import fs from "node:fs";
import path from "node:path";

import { expect, it, vi } from "vitest";

import { readJsonFile } from "../../src/storage/atomicJsonFile.js";
import { temporaryDirectory } from "../support/fixtures.js";

// Spec: R4-S2: disappearance during a read is absence; other filesystem errors still propagate.
it("returns absence when a file vanishes at read time, while preserving permission errors", () => {
  const file = path.join(temporaryDirectory("json-read-race"), "fact.json");
  fs.writeFileSync(file, "{}");
  const read = fs.readFileSync.bind(fs);
  const spy = vi.spyOn(fs, "readFileSync");
  spy.mockImplementationOnce(() => {
    fs.rmSync(file);
    return read(file, "utf8");
  });
  expect(readJsonFile(file)).toBeUndefined();
  const denied = Object.assign(new Error("Fictional permission refusal"), { code: "EACCES" });
  spy.mockImplementationOnce(() => { throw denied; });
  expect(() => readJsonFile(file)).toThrow(denied);
});
