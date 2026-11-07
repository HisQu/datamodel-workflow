import { describe, expect, it } from "vitest";

import { signInMethodOf } from "../../src/routes/acp/agentAccount/agentSignIn.js";

describe("how an agent signs in, as it announces in initialize (CN-3, F49)", () => {
  it("prefers the agent's own login program, in the order the agent lists them", () => {
    const method = signInMethodOf({
      authMethods: [
        { type: "terminal", id: "claude-ai-login", name: "Claude Subscription", args: ["--cli", "auth", "login", "--claudeai"] },
        { type: "terminal", id: "console-login", name: "Anthropic Console", args: ["--cli", "auth", "login", "--console"] },
      ],
    });
    expect(method).toEqual({ kind: "program", id: "claude-ai-login", name: "Claude Subscription", args: ["--cli", "auth", "login", "--claudeai"], env: {} });
  });

  it("otherwise lets the agent log in itself, never with a key", () => {
    const method = signInMethodOf({
      authMethods: [
        { id: "api-key", name: "API Key", _meta: { "api-key": { provider: "openai" } } },
        { id: "chat-gpt", name: "ChatGPT" },
      ],
    });
    expect(method).toEqual({ kind: "agent", id: "chat-gpt", name: "ChatGPT" });
    expect(signInMethodOf({ authMethods: [{ id: "api-key", name: "API Key" }] })).toBeNull();
    const keyProgramFirst = signInMethodOf({
      authMethods: [
        { type: "terminal", id: "api-key-login", name: "API key", args: ["--api-key"] },
        { type: "terminal", id: "browser-login", name: "Browser", args: ["login"] },
      ],
    });
    expect(keyProgramFirst).toMatchObject({ kind: "program", id: "browser-login" });
    expect(signInMethodOf({ authMethods: [] })).toBeNull();
  });
});
