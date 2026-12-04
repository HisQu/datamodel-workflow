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

  // Sol round 1 of package 15, P1-1: a join link's token was missed. One case per family Accounts issues
  // (`TokenPurpose`, whose spec over the server's default patterns is `server/tests/threads/test_agent_words.py`).
  it.each(["dmws_", "dmwi_", "dmwj_", "dmwd_", "dmwp_", "dmwm_", "dmwv_", "dmwr_"])("replaces a %s token", (prefix) => {
    expect(redactText(`joined with ${prefix}ZmljdGlvbmFsLXRva2Vu today`)).toBe("joined with [redacted:dmw_token] today");
  });
});

// Spec: D-4 of the connector-setup draft (agreed 15 Nov 09:41): a Run shows only DMW's words for a failure, so a
// program's own text goes to the PC's log alone, whose redaction must still hold a URL's password whatever it
// holds (F1) and a bearer token however short (F2).
describe("credentials in a program's own text, as the PC's log keeps it", () => {
  it("drops a URL's user and password, also where the password holds an @ (F1)", () => {
    expect(redactText("from https://faye:fictional@secret@index.example/simple")).toBe("from https://[redacted:url_credentials]@index.example/simple");
    expect(redactText("proxy http://ada:secret@proxy.example:3128 refused")).toBe("proxy http://[redacted:url_credentials]@proxy.example:3128 refused");
  });

  it("leaves a URL without credentials whole, an @ in its path or query included", () => {
    const text = "see https://index.example/a@b and https://index.example?user=ada@example.org, or ada@example.org";
    expect(redactText(text)).toBe(text);
  });

  it("drops a bearer token however short (F2)", () => {
    expect(redactText("Authorization: Bearer abc")).toBe("Authorization: [redacted:bearer]");
  });
});
