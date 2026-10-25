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
});
