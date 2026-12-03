import fs from "node:fs";

import { expect, it } from "vitest";

import { problemCodeSpecifications } from "../../src/protocol/generated/problemSpecifications.js";
import { createProblem } from "../../src/protocol/problems.js";

it("uses the server-exported error metadata without generated-table drift", () => {
  const schema = JSON.parse(fs.readFileSync(new URL("../../../schema/error-codes.schema.json", import.meta.url), "utf8")) as {
    properties: Record<string, { const: { status: number; title: string } }>;
  };
  const expected = Object.fromEntries(Object.entries(schema.properties).map(([code, definition]) => [code, definition.const]));
  expect(problemCodeSpecifications).toEqual(expected);
  // A problem carries its code's status and title; whether trying again helps stays in the table.
  const { status, title } = problemCodeSpecifications.provider_rate_limited;
  expect(createProblem("provider_rate_limited", "Fictional test", "message")).toMatchObject({ status, title });
});
