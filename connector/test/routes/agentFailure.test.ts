import { describe, expect, it } from "vitest";

import { describeAgentFailure, sanitizedAgentMessage } from "../../src/routes/acp/agentFailure.js";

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

  it("quotes the agent's words without keys, tokens, local paths or line breaks", () => {
    const message = sanitizedAgentMessage("failed:\n Bearer abcdefghijklmnop at /home/someone/.codex/auth.json and D:\\work\\secret.txt");
    expect(message).toBe("failed: [redacted:bearer] at [path] and [path]");
  });

  it("keeps a long message short", () => {
    expect(sanitizedAgentMessage("x".repeat(500))).toHaveLength(200);
  });
});
