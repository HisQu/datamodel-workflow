import { describe, expect, it } from "vitest";

import { AgentAnswerTimeoutError, AgentProgramNotStartedError } from "../../src/routes/acp/acpAgentConnection.js";
import { describeAgentFailure, describeSessionOpenFailure } from "../../src/routes/acp/agentFailure.js";

const agentError = (code: number, message: string, details?: string) => ({ code, message, data: details === undefined ? undefined : { details } });

describe("an agent's failure reason (F-2)", () => {
  it.each([
    [agentError(-32603, "Internal error", "Rate limit reached for requests"), "usage_limit"],
    [agentError(-32603, "Internal error", "unexpected status 401 Unauthorized"), "not_logged_in"],
    [agentError(-32603, "Internal error", "The model `fictional-9` does not exist or you do not have access to it."), "model_unavailable"],
    [agentError(-32603, "Internal error", "This model's maximum context length is 8192 tokens"), "context_too_long"],
    [agentError(-32603, "Internal error", "stream disconnected before completion"), "network"],
    [agentError(-32603, "Internal error", "something new"), "error"],
  ])("names the reason of %j", (error, reason) => {
    expect(describeAgentFailure(error, false).reason).toBe(reason);
  });

  it("calls a closed connection without a JSON-RPC code an exit", () => {
    expect(describeAgentFailure(new Error("connection closed"), false)).toMatchObject({ reason: "exited", agentErrorCode: null });
  });

  // Spec: D-4 of the connector-setup draft (Johannes, 15 Nov 09:41): a Run is told DMW's own words for the
  // reason, never the agent's; the agent's words are kept for the PC's log only.
  const words = "failed:\n Bearer abcdefghijklmnop at /home/someone/.codex/auth.json and C:\\Users\\Faye O'Vale\\work";
  const failure = describeAgentFailure(agentError(-32603, "Internal error", words), false);

  it("tells the Run DMW's sentence for the reason and checked fields only", () => {
    expect(failure.detail).toBe("The agent returned an error.");
    expect(failure.details).toEqual({ reason: "error", agent_error_code: -32603 });
  });

  it("keeps the agent's own words for the PC's log", () => {
    expect(failure.agentMessage).toBe(`Internal error: ${words}`);
  });

  it("keeps no words for the log where the connection closed without a code", () => {
    expect(describeAgentFailure(new Error("ACP connection closed"), false).agentMessage).toBeNull();
  });
});

// Spec: package codex-session-open step 3: a failed session open names the program that ran and leads to the tested one.
describe("why an agent's session did not open", () => {
  const refused = agentError(-32603, "Internal error", "thread/start failed");

  it("leads a person's own install to the tested program on the PC's page", () => {
    const failure = describeSessionOpenFailure("session_new", refused, { agentId: "codex", name: "Codex", choice: "own", version: "0.167.2", testedVersion: "0.160.1" });
    // The agent's ID on the PC lets the app offer the tested program beside the failure (ADR-0046 D-5).
    expect(failure.details).toMatchObject({ stage: "session_new", reason: "error", agent_error_code: -32603, agent_id: "codex", program_choice: "own", program_version: "0.167.2", tested_version: "0.160.1" });
    expect(failure.detail).toContain("It ran Codex 0.167.2, the PC owner's own install");
    expect(failure.detail).toContain("choose the tested Codex 0.160.1 on the PC's page");
    expect(failure.detail).not.toContain("thread/start");
    expect(JSON.stringify(failure.details)).not.toContain("thread/start");
  });

  it("says the tested program ran when it was the bundled one", () => {
    const failure = describeSessionOpenFailure("session_new", refused, { agentId: "codex", name: "Codex", choice: "bundled", version: "0.160.1", testedVersion: "0.160.1" });
    expect(failure.detail).toContain("It ran the tested Codex 0.160.1");
    expect(failure.detail).not.toContain("own install");
  });

  it("says the program exited when it ends while it opens a session", () => {
    const failure = describeSessionOpenFailure("session_new", new Error("The agent adapter exited."), null);
    expect(failure.details).toMatchObject({ stage: "session_new", reason: "exited" });
    expect(failure.detail).toContain("exited while it opened a session");
  });

  it("still names the stage for an agent without a known program", () => {
    expect(describeSessionOpenFailure("initialize", new Error("connection closed"), null)).toMatchObject({ reason: "exited", details: { stage: "initialize", reason: "exited" } });
  });

  it("tells a program that did not answer in time from one that exited", () => {
    const failure = describeSessionOpenFailure("initialize", new AgentAnswerTimeoutError("The agent did not answer initialize in time."), null);
    expect(failure.details).toMatchObject({ stage: "initialize", reason: "timed_out" });
    expect(failure.detail).toContain("did not answer in time");
  });

  it("names a program the system would not start by the system's reason, never its path", () => {
    const failure = describeSessionOpenFailure("program_start", new AgentProgramNotStartedError("EACCES"), null);
    expect(failure.details).toEqual({ stage: "program_start", reason: "not_started", system_error: "EACCES" });
    expect(failure.detail).toContain("could not start the agent's program (EACCES)");
  });
});
