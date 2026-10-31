/**
 * Spec: a turn's usage total is known only when every record knows the value; unknown usage
 * is never 0 (threads.md T-12, Q-50). schema/usage-totals/golden.json holds module C's cases;
 * the server's adapter (server/tests/threads/server_keys/test_usage_totals_golden.py) and this
 * connector both reproduce them, so neither side can change the rule alone.
 */
import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import type { UsageRecord, UsageTotals } from "../../src/protocol/messages.js";
import { totalUsage } from "../../src/routes/turnResultBuilder.js";

interface Golden {
  readonly cases: readonly {
    readonly name: string;
    readonly records: readonly Partial<UsageRecord>[];
    readonly total: UsageTotals;
  }[];
}

const golden = JSON.parse(fs.readFileSync(fileURLToPath(new URL("../../../schema/usage-totals/golden.json", import.meta.url)), "utf8")) as Golden;

/** What the totals don't read, the same for every case. */
const recordTemplate: UsageRecord = {
  route_kind: "agent",
  agent_name: "fake",
  agent_version: null,
  provider: null,
  model_id: null,
  input_tokens: null,
  output_tokens: null,
  cached_input_tokens: null,
  reasoning_tokens: null,
  cost: null,
  source: "agent_reported",
};

describe("the usage totals of module C's golden cases (schema/usage-totals/golden.json)", () => {
  it.each(golden.cases.map((goldenCase) => [goldenCase.name, goldenCase] as const))("%s", (_name, goldenCase) => {
    expect(totalUsage(goldenCase.records.map((record) => ({ ...recordTemplate, ...record })))).toEqual(goldenCase.total);
  });
});
