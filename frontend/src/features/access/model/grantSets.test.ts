import { describe, expect, it } from "vitest";
import type { Grant } from "../../../api/access/accessModel";
import { curatedKinds, grantedHere, switchesOnServerKeys, withInclusionChoice, withPermission } from "./grantSets";

const KINDS = ["artifact", "capability_overrides", "competency_question"];
const VIEW: Grant = { permission: "view", itemKind: null };
const KEYS: Grant = { permission: "server_keys", itemKind: null };

// Spec: accounts.md GS-2 (Curate is granted per item kind), redesign R3-2 (Curate covers every
// kind by default), GS-4 (switching on the server's keys needs a reason) and PD-3 (b).
describe("changing a group's set", () => {
  it("gives every kind when Curate is switched on, and takes every kind when it is switched off", () => {
    const on = withPermission([VIEW], "curate", true, KINDS);
    expect(curatedKinds(on, KINDS)).toEqual(KINDS);
    expect(withPermission(on, "curate", false, KINDS)).toEqual([VIEW]);
  });

  it("asks for a reason only when the server's keys are switched on", () => {
    expect(switchesOnServerKeys([VIEW], [VIEW, KEYS])).toBe(true);
    expect(switchesOnServerKeys([VIEW, KEYS], [VIEW])).toBe(false);
    expect(switchesOnServerKeys([KEYS], [KEYS, VIEW])).toBe(false);
    // An included installation group switches the keys on when 'off here' goes back to 'as the installation'.
    const base: readonly Grant[] = [VIEW, KEYS];
    expect(switchesOnServerKeys(grantedHere(base, [{ ...KEYS, override: "off" }]), grantedHere(base, []))).toBe(true);
    expect(switchesOnServerKeys(grantedHere([VIEW], [{ ...KEYS, override: "off" }]), grantedHere([VIEW], []))).toBe(
      false,
    );
  });
});

// Spec: a reason is needed when the change switches the keys on in what the group gives here
// (the installation's set with the project's choices), not only when one choice says "on"
// (Sol round 4, R3).
describe("what an included installation group gives here", () => {
  it("is the installation's set less what is off here, plus what is on here", () => {
    const base: readonly Grant[] = [VIEW, KEYS];
    expect(grantedHere(base, [])).toEqual([VIEW, KEYS]);
    expect(grantedHere(base, [{ ...KEYS, override: "off" }])).toEqual([VIEW]);
    expect(grantedHere([VIEW], [{ ...KEYS, override: "on" }])).toEqual([VIEW, KEYS]);
  });
});

describe("what an included installation group does in one project", () => {
  const installation: readonly Grant[] = [VIEW, { permission: "curate", itemKind: "artifact" }];

  it("switches off only what the installation gives, and Curate's kinds together", () => {
    expect(withInclusionChoice([], "curate", "off", installation, KINDS)).toEqual([
      { permission: "curate", itemKind: "artifact", override: "off" },
    ]);
    // switches on Curate for every kind, and goes back to the installation's choice.
    {
      const on = withInclusionChoice([], "curate", "on", [], KINDS);
      expect(on.map((override) => override.itemKind)).toEqual(KINDS);
      expect(withInclusionChoice(on, "curate", "inherit", [], KINDS)).toEqual([]);
    }
  });
});
