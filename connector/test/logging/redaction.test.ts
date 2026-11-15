import os from "node:os";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { StructuredLogger, type LogSink } from "../../src/logging/logger.js";
import { redactText, safeOneLine } from "../../src/logging/redaction.js";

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

// Spec: #207 first box: a cause the Run shows names no local path and no user name, also where the
// user name holds a space (Sol r1 S1), and no URL's password.
describe("a message the server may show", () => {
  it("drops quoted paths whole, the home folder, network shares and other local paths", () => {
    expect(safeOneLine("Failed to read `C:\\Users\\Ada Lovelace\\wheels\\x.whl`: denied", 200)).toBe("Failed to read [path]: denied");
    expect(safeOneLine(`EACCES: mkdir ${path.join(os.homedir(), "AppData", "Local", "DMW")}`, 200)).toBe("EACCES: mkdir [path]");
    expect(safeOneLine("\\\\fileserver\\ada\\wheels\\x.whl not found", 200)).toBe("[path] not found");
    // A data folder outside the home folder, unquoted, its user name holding a space (Sol r2 S1).
    expect(safeOneLine("uv 0.9.17 could not be downloaded: no uv.exe in D:\\Users\\Ada Lovelace\\DMW\\tool-programs\\uv-0.9.17 after unpacking", 200)).toBe("uv 0.9.17 could not be downloaded: no uv.exe in [path] after unpacking");
    expect(safeOneLine("\\\\fileserver\\Ada Lovelace\\profile\\DMW missing", 200)).toBe("[path] missing");
    expect(safeOneLine("from /home/ada/.cache/uv and https://ada:secret@index.example/simple", 200)).toBe("from [path] and https://index.example/simple");
    expect(safeOneLine("uv  failed:\n  key sk-fictional0123456789abcdef", 18)).toBe("uv failed: key [r…");
  });

  // Spec: package codex-session-open (#203): no part of another user's Windows profile folder name, also where it
  // holds a space or an apostrophe, which the words-go-on rule above stops at.
  it("drops a Windows profile folder whole, whatever its name holds", () => {
    expect(safeOneLine("Cannot read C:\\Users\\Alice Smith\\.codex\\config.toml: invalid", 200)).toBe("Cannot read [path]: invalid");
    expect(safeOneLine("Invalid cwd C:\\Users\\Alice O'Brien\\dmw-fictional-workspace", 200)).toBe("Invalid cwd [path]");
    // The name's apostrophe does not end a quoted path (Sol r1 S1): it goes to its last closing quote, quotes too.
    expect(safeOneLine("Invalid cwd 'C:\\Users\\Alice O'Brien\\dmw'", 200)).toBe("Invalid cwd [path]");
    // A closing quote a letter follows still ends a path outside a profile folder (Sol r2 S2).
    expect(safeOneLine("Cannot read '/work/fictional-project's metadata", 200)).toBe("Cannot read [path]s metadata");
  });

  // Spec: the orchestrator's review of 15 Nov (R1-R4): a quoted path whose end is ambiguous goes up to its last
  // possible closing quote; a user's folder name goes whole, on Windows and in /home; secrets go before paths.
  it("drops a quoted profile path whose name holds an apostrophe and a space", () => {
    expect(safeOneLine("Invalid cwd 'C:\\Users\\Faye O' Vale\\work'", 200)).toBe("Invalid cwd [path]");
  });

  it("drops a quoted home folder path whose name holds an apostrophe", () => {
    expect(safeOneLine("Invalid cwd '/home/Faye O'Vale/work'", 200)).toBe("Invalid cwd [path]");
  });

  it("redacts a secret whole before any path inside it is removed", () => {
    expect(safeOneLine("Bearer abc+/home/fictional", 200)).toBe("[redacted:bearer]");
  });

  it("ends a profile folder's name at a colon, which a Windows folder name cannot hold", () => {
    expect(safeOneLine("Cannot read C:\\Users\\Faye Vale: invalid", 200)).toBe("Cannot read [path]: invalid");
  });

  // Spec: Sol's review of 16a2623ed (F3): a POSIX folder name may hold a colon, so it does not end one there.
  it("drops a home folder whose name holds a colon whole", () => {
    expect(safeOneLine("Cannot read /home/Faye:Vale/work", 200)).toBe("Cannot read [path]");
  });
});
