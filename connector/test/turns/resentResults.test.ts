import { expect, it } from "vitest";

import type { ToolRunFinished } from "../../src/protocol/messages.js";
import { createProblem } from "../../src/protocol/problems.js";
import { totalUsage } from "../../src/routes/turnResultBuilder.js";
import { resentResultOf } from "../../src/turns/resentResults.js";

// Spec: D-4 of the connector-setup draft (15 Nov 09:41): a tool result an older connector journaled is resent
// without the tool's output names or uv's banner: the reason code and checked versions only.
it("resends an earlier run's tool failure with its reason code and a checked runtime version", () => {
  const messageId = "0192f0d0-5555-7000-8000-000000000001";
  const journaled: ToolRunFinished = {
    turn_id: "0192f0d0-5555-7000-8000-000000000002",
    attempt: 1,
    outcome: "failed",
    provider_contact: "none",
    problem: createProblem("tool_failed", "The tool returned outputs it does not declare: Bearer abc.", messageId, { reason: "outputs_not_declared", declared: ["expanded"], returned: ["expanded", "Bearer abc"] }),
    run_report: {
      run_digest: `sha256:${"0".repeat(64)}`,
      memoized: false,
      outputs: {},
      runtime: { runtime: "python", runtime_version: "uv 0.9.17 (b0b2e1a 2025-12-01)", sdk_version: "0.0.1" },
      usage: { records: [], total: totalUsage([]) },
    },
    started_at: "2026-11-15T21:00:00.000Z",
    finished_at: "2026-11-15T21:00:01.000Z",
  };
  const resent = resentResultOf(journaled);
  expect(resent.problem).toMatchObject({ code: "tool_failed", detail: journaled.problem?.title, details: { reason: "outputs_not_declared" } });
  expect("run_report" in resent ? resent.run_report.runtime.runtime_version : null).toBe("uv 0.9.17");
  expect(JSON.stringify(resent)).not.toContain("Bearer");
});
