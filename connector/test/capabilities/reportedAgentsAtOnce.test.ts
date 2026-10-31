import { describe, expect, it } from "vitest";

import { listed, reporterFor } from "../support/reporterFixtures.js";

// Spec: connector.md CN-14. The report carries the PC owner's agents at once, `null` for no limit; the server's wait words and batches read it.
describe("the agents at once a report carries", () => {
  it("is the setting, 5 unless the owner chose, and null where they set no limit", () => {
    expect(reporterFor("", listed, {}).reporter.buildReport("0192f0d0-0000-7000-8000-000000000011").maximum_concurrent_turns).toBe(5);
    expect(reporterFor("agents_at_once = 3", listed, {}).reporter.buildReport("0192f0d0-0000-7000-8000-000000000012").maximum_concurrent_turns).toBe(3);
    expect(reporterFor('agents_at_once = "unlimited"', listed, {}).reporter.buildReport("0192f0d0-0000-7000-8000-000000000013").maximum_concurrent_turns).toBeNull();
  });
});
