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

  // The words go through the connector's one cleaner of failure texts (logging/redaction.ts safeOneLine, whose own
  // tests hold the cases of paths and user names).
  const reported = (words: string) => describeAgentFailure(agentError(-32603, "Internal error", words), false).details["agent_message"];

  it("quotes the agent's words without keys, tokens, local paths or line breaks", () => {
    expect(reported("failed:\n Bearer abcdefghijklmnop at /home/someone/.codex/auth.json and D:\\work\\secret.txt")).toBe("Internal error: failed: [redacted:bearer] at [path] and [path]");
  });

  // Spec: package codex-session-open (#203): no part of a user name, also where the profile folder holds a space.
  it("leaves no part of a Windows profile folder's name", () => {
    expect(reported("Invalid cwd C:\\Users\\Alice O'Brien\\dmw-fictional-workspace")).toBe("Internal error: Invalid cwd [path]");
  });

  it("keeps a long message short", () => {
    expect(reported("x".repeat(500))).toHaveLength(200);
  });
});

// Spec: package codex-session-open step 3: a failed session open names the program that ran and leads to the tested one.
describe("why an agent's session did not open", () => {
  const refused = agentError(-32603, "Internal error", "thread/start failed");

  it("leads a person's own install to the tested program on the PC's page", () => {
    const failure = describeSessionOpenFailure("session_new", refused, { name: "Codex", choice: "own", version: "0.167.2", testedVersion: "0.160.1" });
    expect(failure.details).toMatchObject({ stage: "session_new", reason: "error", agent_error_code: -32603, program_choice: "own", program_version: "0.167.2", tested_version: "0.160.1" });
    expect(failure.detail).toContain("It ran Codex 0.167.2, the PC owner's own install");
    expect(failure.detail).toContain("choose the tested Codex 0.160.1 on the PC's page");
  });

  it("says the tested program ran when it was the bundled one", () => {
    const failure = describeSessionOpenFailure("session_new", refused, { name: "Codex", choice: "bundled", version: "0.160.1", testedVersion: "0.160.1" });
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
