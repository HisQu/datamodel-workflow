import { describe, expect, it } from "vitest";
import { testedProgramAgent } from "./recordedProblems";

const failure = (details: Record<string, unknown>) => ({
  code: "agent_failed",
  title: "Agent failed",
  status: 502,
  detail: "",
  details,
});

// ADR-0046 D-5 (#203): a step that failed for the agent's program offers the tested one beside the failure.
describe("a failed session's program, as a Run offers the tested one", () => {
  it("names the agent where the person's own install ran; which version to offer is the PC's now", () => {
    expect(
      testedProgramAgent(
        failure({
          stage: "session_new",
          agent_id: "codex",
          program_choice: "own",
          program_version: "0.167.2",
          tested_version: "0.160.1",
        }),
      ),
    ).toBe("codex");
    // names none where the tested program ran, or the connector predates the agent's ID.
    expect(
      testedProgramAgent(failure({ agent_id: "codex", program_choice: "bundled", tested_version: "0.160.1" })),
    ).toBeNull();
    expect(testedProgramAgent(failure({ agent_id: "codex", program_choice: "own", tested_version: null }))).toBe(
      "codex",
    );
    expect(testedProgramAgent(failure({ program_choice: "own", tested_version: "0.160.1" }))).toBeNull();
    expect(testedProgramAgent(failure({}))).toBeNull();
  });
});
