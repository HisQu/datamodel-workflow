import { spawn } from "node:child_process";
import type * as Crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { accountScopesFolder, enterScopeTurn } from "../../../src/routes/acp/agentAccount/accountScopes.js";
import { temporaryDirectory } from "../../support/fixtures.js";

const turnLockId = "00000000-0000-4000-8000-0000000c1d58";

// The turn's lock file gets a name known here, so another process can look at it first.
vi.mock("node:crypto", async (importOriginal) => ({ ...(await importOriginal<typeof Crypto>()), randomUUID: () => turnLockId }));

/** Another process in the middle of looking at `file` (`ExclusiveLock.isHeld`'s read), until it is killed. */
async function lookingAt(file: string): Promise<{ kill(): Promise<void> }> {
  const reader = spawn(process.execPath, ["-e", `
    const reader = new (require("node:sqlite").DatabaseSync)(${JSON.stringify(file)}, { readOnly: true, timeout: 0 });
    reader.exec("BEGIN");
    reader.prepare("SELECT count(*) FROM sqlite_master").get();
    console.log("reading");
    setInterval(() => {}, 60_000);
  `]);
  const ended = new Promise<void>((resolve) => { reader.once("exit", () => { resolve(); }); });
  await new Promise<void>((resolve, reject) => {
    reader.stdout.once("data", () => { resolve(); });
    void ended.then(() => { reject(new Error("The reader ended before it read.")); });
  });
  return { kill: () => { reader.kill("SIGKILL"); return ended; } };
}

describe("a turn that meets an account operation looking at its new lock (Sol round 2, S8)", () => {
  // Spec (design note I-1; acpTurnRoute's explicit outcome): an account operation in another
  // process may be looking at a turn's lock file in the moment before the turn takes it; the turn
  // then gives way as busy, the same answer as when the operation holds the login, never an error.
  it("gives way as busy, not with an error", async () => {
    const dataDirectory = temporaryDirectory("account-scope-probe");
    const scopeKey = "a".repeat(32);
    const turns = path.join(accountScopesFolder(dataDirectory), scopeKey, "turns");
    fs.mkdirSync(turns, { recursive: true });
    const file = path.join(turns, `${turnLockId}.lock`);
    fs.writeFileSync(file, "");
    const reader = await lookingAt(file);
    try {
      expect(enterScopeTurn(dataDirectory, scopeKey)).toEqual({ kind: "busy" });
    } finally {
      await reader.kill();
    }
    const turn = enterScopeTurn(dataDirectory, scopeKey);
    expect(turn.kind).toBe("entered");
    if (turn.kind === "entered") turn.turn.leave();
  });
});
