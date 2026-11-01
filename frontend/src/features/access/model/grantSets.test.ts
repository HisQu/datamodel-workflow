import { describe, expect, it } from "vitest";
import type { Grant } from "../../../api/access/accessModel";
import { curatedKinds, switchesOnServerKeys, withInclusionChoice, withPermission } from "./grantSets";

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
  });
});

describe("what an included installation group does in one project", () => {
  const installation: readonly Grant[] = [VIEW, { permission: "curate", itemKind: "artifact" }];

  it("switches off only what the installation gives, and Curate's kinds together", () => {
    expect(withInclusionChoice([], "curate", "off", installation, KINDS)).toEqual([{ permission: "curate", itemKind: "artifact", override: "off" }]);
  });

  it("switches on Curate for every kind, and goes back to the installation's choice", () => {
    const on = withInclusionChoice([], "curate", "on", [], KINDS);
    expect(on.map((override) => override.itemKind)).toEqual(KINDS);
    expect(withInclusionChoice(on, "curate", "inherit", [], KINDS)).toEqual([]);
  });
});
