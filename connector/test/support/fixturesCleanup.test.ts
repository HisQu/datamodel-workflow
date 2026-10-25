import fs from "node:fs";

import { describe, expect, it } from "vitest";

import { temporaryDirectory } from "./fixtures.js";

// Spec: the cleanup brief requires each test's temp folders to be gone after that test,
// including when the test body exits by throwing.
describe("test-owned temporary folders", () => {
  let previous: string;

  it("allocates a fictional folder before an exceptional exit", () => {
    expect(() => {
      previous = temporaryDirectory("cleanup-probe");
      fs.writeFileSync(`${previous}/fictional.txt`, "fictional");
      throw new Error("fictional failure");
    }).toThrow("fictional failure");
  });

  it("has removed the previous test's folder before the next test starts", () => {
    expect(fs.existsSync(previous)).toBe(false);
  });
});
