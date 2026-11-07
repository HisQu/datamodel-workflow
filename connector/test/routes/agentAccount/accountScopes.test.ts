import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { accountScopesFolder, beginScopeChange, enterScopeTurn, holdAccountScopes } from "../../../src/routes/acp/agentAccount/accountScopes.js";
import { temporaryDirectory } from "../../support/fixtures.js";
import { holdLock } from "../../support/heldLock.js";

const first = "0".repeat(32);
const second = "1".repeat(32);

/** A data folder in which two logins were used: each scope has its folder. */
function usedDataFolder(name: string): string {
  const dataDirectory = temporaryDirectory(`account-scopes-${name}`);
  for (const scopeKey of [first, second]) {
    const change = beginScopeChange(dataDirectory, scopeKey);
    if (change.kind !== "held") throw new Error("a fresh scope should be free");
    change.change.release();
  }
  return dataDirectory;
}

describe("the account scopes stay under the data folder (P5's Sol round 3, S7)", () => {
  // Spec (lead, 7 Nov 09:48): a linked account-scopes folder, or a linked folder below it, is never
  // followed: nothing is written or removed through it, and nothing goes ahead on it.
  it("refuses a linked account-scopes folder and writes nothing through it", () => {
    const dataDirectory = temporaryDirectory("account-scopes-linked");
    const elsewhere = temporaryDirectory("account-scopes-elsewhere");
    fs.symlinkSync(elsewhere, accountScopesFolder(dataDirectory), "junction");
    expect(() => beginScopeChange(dataDirectory, first)).toThrow(/link/);
    expect(() => enterScopeTurn(dataDirectory, first)).toThrow(/link/);
    expect(fs.readdirSync(elsewhere)).toEqual([]);
  });

  it("refuses a scope whose turns folder is a link", () => {
    const dataDirectory = usedDataFolder("turns-linked");
    const elsewhere = temporaryDirectory("account-turns-elsewhere");
    const turns = path.join(accountScopesFolder(dataDirectory), first, "turns");
    fs.rmSync(turns, { recursive: true, force: true });
    fs.symlinkSync(elsewhere, turns, "junction");
    expect(() => enterScopeTurn(dataDirectory, first)).toThrow(/link/);
    expect(() => beginScopeChange(dataDirectory, first)).toThrow(/link/);
    expect(holdAccountScopes(dataDirectory)).toEqual({ kind: "busy", scopeKeys: [first] });
    expect(fs.readdirSync(elsewhere)).toEqual([]);
  });
});

describe("holding every login of a data folder, for the uninstall (P5's erasure)", () => {
  // Spec (P5, 7 Nov 09:43): the erasure holds every account scope as a change of its login
  // holds it, all or none, and refuses busy, naming the scope, while one is in use.
  it("holds every scope, so no turn starts on any, until released", () => {
    const dataDirectory = usedDataFolder("hold-all");
    const held = holdAccountScopes(dataDirectory);
    if (held.kind !== "held") throw new Error("nothing uses them");
    expect(enterScopeTurn(dataDirectory, first)).toEqual({ kind: "busy" });
    expect(enterScopeTurn(dataDirectory, second)).toEqual({ kind: "busy" });
    held.release();
    held.release();
    const turn = enterScopeTurn(dataDirectory, second);
    expect(turn.kind).toBe("entered");
    if (turn.kind === "entered") turn.turn.leave();
  });

  it("holds none and names the busy one while a DMW turn in another process uses a login", async () => {
    const dataDirectory = usedDataFolder("hold-busy");
    const otherProcessTurn = await holdLock(path.join(accountScopesFolder(dataDirectory), second, "turns", "another-process.lock"));
    try {
      expect(holdAccountScopes(dataDirectory)).toEqual({ kind: "busy", scopeKeys: [second] });
      // The other one was given back: a turn may start on it.
      const turn = enterScopeTurn(dataDirectory, first);
      expect(turn.kind).toBe("entered");
      if (turn.kind === "entered") turn.turn.leave();
    } finally {
      await otherProcessTurn.kill();
    }
    const held = holdAccountScopes(dataDirectory);
    expect(held.kind).toBe("held");
    if (held.kind === "held") held.release();
  });

  it("holds nothing in a data folder that has no account scopes", () => {
    const held = holdAccountScopes(temporaryDirectory("account-scopes-none"));
    expect(held.kind).toBe("held");
    if (held.kind === "held") held.release();
  });
});
