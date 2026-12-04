import { describe, expect, it } from "vitest";

import { AgentAnswerTimeoutError, AgentProgramNotStartedError } from "../../src/routes/acp/acpAgentConnection.js";
import { describeAgentFailure, describeSessionOpenFailure } from "../../src/routes/acp/agentFailure.js";
import { agentMessageMaximum } from "../../src/protocol/generated/problemSpecifications.js";
import { usageLimitOf } from "../../src/routes/acp/usageLimit.js";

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

  // Spec: IM-THREAD (Johannes, 30 Nov 11:29): a step stopped by the LLM account's limit says which limit and when it is
  // free again, as checked fields, from the error each adapter returns (fictional errors in the adapters' shapes).
  describe("a limit of the LLM account behind the agent", () => {
    const now = new Date("2026-11-30T10:40:00Z");
    const limitOf = (error: unknown) => {
      const { reason, details } = describeAgentFailure(error, false, now);
      return { reason, limit: details["limit"], resetsAt: details["resets_at"] };
    };
    // claude-agent-acp 0.93: Claude Code's own limit is a synthetic message passed on as the error's words, with no data.
    const claudeLimit = (words: string) => ({ code: -32603, message: `Internal error: ${words}` });

    it("names Claude Code's weekly limit and its reset in the zone the agent names", () => {
      expect(limitOf(claudeLimit("You've hit your weekly limit · resets Dec 1, 4pm (Europe/Berlin)"))).toEqual({ reason: "usage_limit", limit: "weekly", resetsAt: "2026-12-01T15:00:00.000Z" });
    });

    it("names Claude Code's 5-hour limit, whose reset at a time alone is the next such time", () => {
      expect(limitOf(claudeLimit("You've hit your session limit · resets 3pm (Europe/Berlin)"))).toEqual({ reason: "usage_limit", limit: "five_hour", resetsAt: "2026-11-30T14:00:00.000Z" });
      expect(limitOf(claudeLimit("You've hit your session limit · resets 9:30am (Europe/Berlin)"))).toEqual({ reason: "usage_limit", limit: "five_hour", resetsAt: "2026-12-01T08:30:00.000Z" });
    });

    it("takes a reset date already past as next year's, in that date's own daylight-saving offset", () => {
      expect(limitOf(claudeLimit("You've hit your Opus limit · resets Jul 3, 9am (Europe/Berlin)"))).toMatchObject({ limit: "weekly", resetsAt: "2027-07-03T07:00:00.000Z" });
    });

    it("gives no reset time where the words name no zone, or one the runtime doesn't know", () => {
      expect(limitOf(claudeLimit("You've hit your weekly limit · resets Dec 1, 4pm"))).toEqual({ reason: "usage_limit", limit: "weekly", resetsAt: null });
      expect(limitOf(claudeLimit("You've hit your weekly limit · resets Dec 1, 4pm (Mars/Olympus)"))).toMatchObject({ resetsAt: null });
    });

    it("gives no reset time for a date the calendar lacks or a time the zone's clocks skip", () => {
      expect(limitOf(claudeLimit("You've hit your weekly limit · resets Feb 30, 4pm (Europe/Berlin)"))).toEqual({ reason: "usage_limit", limit: "weekly", resetsAt: null });
      // Berlin's clocks go from 02:00 to 03:00 on 28 March 2027.
      expect(limitOf(claudeLimit("You've hit your weekly limit · resets Mar 28, 2:30am (Europe/Berlin)"))).toMatchObject({ resetsAt: null });
    });

    it("takes the upcoming one of an hour the zone's clocks repeat, not next year's", () => {
      // New York's clocks show 1:30am twice on 1 November 2026: 05:30 and 06:30 UTC; it is 05:40 UTC.
      const early = describeAgentFailure(claudeLimit("You've hit your weekly limit · resets Nov 1, 1:30am (America/New_York)"), false, new Date("2026-11-01T05:40:00Z"));
      expect(early.details["resets_at"]).toBe("2026-11-01T06:30:00.000Z");
    });

    it("reads Codex's reset in this PC's zone, where Codex writes it", () => {
      const codexLimit = (words: string) => ({ code: -32603, message: "Internal error", data: { message: words, codexErrorInfo: "usageLimitExceeded" } });
      const resetOf = (words: string) => usageLimitOf(codexLimit(words).data, `Internal error: ${words}`, now, "Europe/Berlin");
      expect(resetOf("You've hit your usage limit. Upgrade to Pro, or try again at Dec 1st, 2026 4:00 PM.")).toEqual({ limit: "usage", resetsAt: "2026-12-01T15:00:00.000Z" });
      expect(resetOf("You've hit your usage limit. Upgrade to Pro, or try again at 3:00 PM.")).toEqual({ limit: "usage", resetsAt: "2026-11-30T14:00:00.000Z" });
      expect(resetOf("You've hit your usage limit. Upgrade to Pro, or try again later.")).toEqual({ limit: "usage", resetsAt: null });
    });

    it("names a provider's rate limit and an account out of credit from claude-agent-acp's error kind", () => {
      expect(limitOf({ code: -32603, message: "Internal error", data: { errorKind: "rate_limit" } })).toEqual({ reason: "usage_limit", limit: "rate", resetsAt: null });
      expect(limitOf({ code: -32603, message: "Internal error", data: { errorKind: "billing_error" } })).toMatchObject({ reason: "usage_limit", limit: "usage" });
    });

    it("names Codex's usage and rate limits from codex-acp's error info", () => {
      expect(limitOf({ code: -32603, message: "Internal error", data: { message: "Upgrade or come back later.", codexErrorInfo: "usageLimitExceeded" } })).toEqual({ reason: "usage_limit", limit: "usage", resetsAt: null });
      expect(limitOf({ code: -32603, message: "Internal error", data: { codexErrorInfo: "rateLimitExceeded" } })).toMatchObject({ reason: "usage_limit", limit: "rate" });
    });

    it("leaves other error kinds to their own reasons", () => {
      expect(limitOf({ code: -32603, message: "Internal error", data: { errorKind: "server_error" } })).toEqual({ reason: "error", limit: undefined, resetsAt: undefined });
      expect(limitOf({ code: -32603, message: "Internal error", data: { codexErrorInfo: "contextWindowExceeded" } }).reason).toBe("error");
    });

    it("sends the limit's fields, and the agent's words only as its words", () => {
      const failure = describeAgentFailure(claudeLimit("You've hit your weekly limit · resets Dec 1, 4pm (Europe/Berlin)"), false, now);
      expect(failure.details).toMatchObject({ reason: "usage_limit", agent_error_code: -32603, limit: "weekly", resets_at: "2026-12-01T15:00:00.000Z" });
      expect(failure.details.agent_message).toContain("hit your weekly limit");
      expect(failure.detail).not.toContain("hit your");
    });
  });

  it("calls a closed connection without a JSON-RPC code an exit", () => {
    expect(describeAgentFailure(new Error("connection closed"), false)).toMatchObject({ reason: "exited", agentErrorCode: null });
  });

  // Spec: D-4 (Johannes, 2 Dec 17:22: "Redacted and bounded (Recommended)"): a Run is told DMW's own sentence for the reason and,
  // beside it, the agent's own words, redacted and bounded; the PC's log keeps them whole.
  const words = "failed:\n Bearer abcdefghijklmnop at /home/someone/.codex/auth.json and C:\\Users\\Faye O'Vale\\work";
  const failure = describeAgentFailure(agentError(-32603, "Internal error", words), false);

  it("tells the Run DMW's sentence for the reason, the checked fields and the agent's words redacted", () => {
    expect(failure.detail).toBe("The agent returned an error.");
    expect(failure.details).toEqual({ reason: "error", agent_error_code: -32603, agent_message: expect.stringContaining("[redacted:bearer]") as string });
    expect(failure.details.agent_message).not.toContain("abcdefghijklmnop");
  });

  it("keeps the PC owner's folder name out of the Run, on any system", () => {
    expect(failure.details.agent_message).toContain("/home/[user]/.codex/auth.json");
    expect(failure.details.agent_message).toContain("C:\\Users\\[user]\\work");
    expect(failure.details.agent_message).not.toContain("someone");
    expect(failure.details.agent_message).not.toContain("Faye");
  });

  it("cuts the agent's words to the bound the server's registry gives them", () => {
    const long = describeAgentFailure(agentError(-32603, "x".repeat(agentMessageMaximum * 2)), false);
    expect(Array.from(long.details.agent_message ?? "")).toHaveLength(agentMessageMaximum);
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
    expect(failure.details.agent_message).toContain("thread/start"); // the agent's words, as its words (D-4)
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
