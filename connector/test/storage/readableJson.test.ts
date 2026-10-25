import fs from "node:fs";
import { describe, expect, it } from "vitest";
import { readableJsonText } from "../../src/storage/readableJson.js";

interface GoldenCase {
  readonly name: string;
  readonly input: string;
  readonly sort_keys: boolean;
  readonly expected: string;
}

const goldenFile = new URL("../../../schema/readable-json/golden.json", import.meta.url);
const golden = JSON.parse(fs.readFileSync(goldenFile, "utf8")) as { readonly cases: readonly GoldenCase[] };

describe("the readable JSON layout (schema/readable-json/golden.json)", () => {
  it.each(golden.cases.map((testCase) => [testCase.name, testCase] as const))("%s", (_name, testCase) => {
    expect(readableJsonText(JSON.parse(testCase.input), { sortKeys: testCase.sort_keys })).toBe(testCase.expected);
  });

  it("writes the golden file itself as it is stored", () => {
    expect(`${readableJsonText(JSON.parse(fs.readFileSync(goldenFile, "utf8")))}\n`).toBe(fs.readFileSync(goldenFile, "utf8"));
  });

  it("leaves out what JSON.stringify leaves out, and refuses NaN", () => {
    expect(readableJsonText({ b: undefined, a: [undefined, () => 1] })).toBe('{\n  "a": [null, null]\n}');
    expect(readableJsonText({ at: new Date(0) })).toBe('{"at": "1970-01-01T00:00:00.000Z"}');
    expect(() => readableJsonText([Number.NaN])).toThrow(RangeError);
  });

  it("is the same file as the web app's copy", () => {
    const frontendCopy = new URL("../../../frontend/src/shared/formatting/readableJson.ts", import.meta.url);
    expect(fs.readFileSync(frontendCopy, "utf8")).toBe(fs.readFileSync(new URL("../../src/storage/readableJson.ts", import.meta.url), "utf8"));
  });

  // Spec: finding 4 matches JSON.stringify: every sparse-array hole is null.
  it("writes sparse arrays as null members, including nested arrays", () => {
    const sparse = new Array<unknown>(2);
    expect(readableJsonText(sparse)).toBe("[null, null]");
    expect(readableJsonText({ a: sparse })).toBe('{\n  "a": [null, null]\n}');
    sparse[1] = 1;
    expect(JSON.parse(readableJsonText(sparse))).toEqual([null, 1]);
  });

});
