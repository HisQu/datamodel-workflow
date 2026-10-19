import { describe, expect, it } from "vitest";

import { StructuredLogger, type LogSink } from "../../src/logging/logger.js";
import { redactText } from "../../src/logging/redaction.js";

describe("log redaction (connector.md CN-13, second line of defence)", () => {
  it("replaces DMW tokens, bearer headers and provider-shaped keys", () => {
    const line = redactText("token dmwm_ZmljdGlvbmFsLXRva2Vu header Bearer abcdefghijklmnop key sk-fictional0123456789abcdef");
    expect(line).toBe("token [redacted:dmw_token] header [redacted:bearer] key [redacted:provider_key]");
  });

  it("runs on every line the logger writes, keys of fields included", () => {
    const lines: string[] = [];
    const sink: LogSink = { write: (line) => lines.push(line) };
    new StructuredLogger(sink).log("info", "turn_started", { detail: "dmwd_ZmljdGlvbmFsLWRldmljZS1jb2Rl" });
    expect(lines[0]).toContain("[redacted:dmw_token]");
    expect(lines[0]).not.toContain("dmwd_Zml");
  });
});
