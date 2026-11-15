import { expect, it } from "vitest";

import { releaseVersionOf } from "../../src/protocol/identifiers.js";

// Spec: D-4 of the connector-setup draft (15 Nov 09:41), scope as the orchestrator set it on 15 Nov (provisional,
// awaiting Johannes): a version leaves the PC only as a release version, the numeric core with at most a short
// pre-release or build part of the forms real programs print, so no long token rides along after "-" or "+".
it.each([
  "0.9.17", // uv
  "0.9.17+12", // a uv build past its tag
  "2.0.37", // Claude Code
  "0.59.0-alpha.3", // a Codex pre-release
  "1.0.0-rc.1",
  "0.10.0-nightly.20251115",
  "3.14.0rc1", // a Python pre-release
  "v24.3.0", // Node
])("passes the release version %j", (version) => {
  expect(releaseVersionOf(version)).toBe(version);
});

it.each([
  "1.0.0+dmwmfictionaltoken0123456789",
  "1.0.0-abc123def456ghi789",
  "1.0.0-alpha.3.beta.4.gamma.5",
  "see /home/fictional/agent.log",
])("refuses %j", (text) => {
  expect(releaseVersionOf(text)).toBeNull();
});
