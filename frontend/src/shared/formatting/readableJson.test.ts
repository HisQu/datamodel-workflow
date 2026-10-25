import fs from "node:fs";
import { describe, expect, it } from "vitest";
import { readableJsonText } from "./readableJson";

interface GoldenCase {
  readonly name: string;
  readonly input: string;
  readonly sort_keys: boolean;
  readonly expected: string;
}

const goldenFile = new URL("../../../../schema/readable-json/golden.json", import.meta.url);
const golden = JSON.parse(fs.readFileSync(goldenFile, "utf8")) as { readonly cases: readonly GoldenCase[] };

describe("the readable JSON layout (schema/readable-json/golden.json)", () => {
  it.each(golden.cases.map((testCase) => [testCase.name, testCase] as const))("%s", (_name, testCase) => {
    expect(readableJsonText(JSON.parse(testCase.input), { sortKeys: testCase.sort_keys })).toBe(testCase.expected);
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
