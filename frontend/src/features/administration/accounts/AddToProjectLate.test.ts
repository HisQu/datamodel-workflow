// @vitest-environment happy-dom
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import { readProject } from "../../../api/projectsApi";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import type { AccessList } from "../../../api/access/accessModel";
import {
  CHRONICLE,
  LEDGER,
  DMW,
  CORE,
  world,
  list,
  startWorld,
  endWorld,
  settle,
  open,
  dialog,
  fields,
  optionsOf,
  choose,
  button,
  press,
  pageText,
  reachOnly,
} from "./addToProjectTestFixture";

// Spec: accounts.md GS-8 and F127: what the dialog offers and names holds for the moment it was asked at. While
// the next answer is awaited nothing older is offered, and once a project is out of reach nothing names it.

vi.mock("../../../api/access/accessApi", async (original) => ({
  ...(await original()),
  readAccessList: vi.fn(),
  readPersonPanel: vi.fn(),
}));
vi.mock("../../../api/settingsApi", async (original) => ({ ...(await original()), readProjectSettings: vi.fn() }));
vi.mock("../../../api/projectsApi", async (original) => ({
  ...(await original()),
  listProjects: vi.fn(),
  readProject: vi.fn(),
}));
vi.mock("../../../api/groupsApi", async (original) => ({ ...(await original()), listGivers: vi.fn() }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
vi.mock("../../../session/sessionMachine", () => ({ sessionDecision: vi.fn() }));
beforeEach(startWorld);
afterEach(endWorld);

/** A refusal that names whom the server let this viewer know of. */
const NAMING_REFUSAL = {
  action: "manage_members",
  refusal: "missing_permission",
  concern: "viewer",
  remedy: {
    needs: "manage_people",
    holders: ["Fictional keepers"],
    holder_groups: [{ name: "Fictional keepers", system: null }],
    deciders: ["Rita Lesefeld"],
    can_request: false,
  },
};

describe("AddToProject, when answers come late", () => {
  it("keeps the dialog with the refusal of a late Add, and shows the project as it is now", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    world.refusesWrite = true;
    world.addable = ["contributors"];
    await press("Add");
    expect(dialog()?.querySelector("[role=alert]")).not.toBeNull();
    expect(optionsOf(fields()[1])).toEqual(["Contributors"]);
    expect(pageText()).not.toContain("Undo");
    // Even the right to manage people there may be gone.
    world.decision = CORE;
    await press("Add");
    expect(dialog()?.textContent).toContain("DMW's own project is read-only.");
    expect(fields()).toHaveLength(1);
  });

  it("drops an answer about a project no longer chosen", async () => {
    let answerChronicle: (value: AccessList) => void = () => undefined;
    vi.mocked(readAccessList).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          answerChronicle = resolve;
        }),
    );
    await open();
    await choose(fields()[0], "chronicle");
    world.decision = CORE;
    await choose(fields()[0], "dmw");
    await act(async () => {
      answerChronicle(list());
      await Promise.resolve();
    });
    await settle();
    expect(fields()).toHaveLength(1);
    expect(dialog()?.textContent).toContain("DMW's own project is read-only.");
  });

  it("lets go of a project that went out of reach while the dialog is open, with its groups' names", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    expect(button("Add")?.disabled).toBe(false);
    await reachOnly(LEDGER, DMW);
    expect(dialog()?.textContent).toContain("You can't open this project");
    expect(optionsOf(fields()[0])).toEqual(["Choose a project", "Fictional ledger", "DMW"]);
    expect(fields()).toHaveLength(1);
    expect(dialog()?.textContent).not.toContain("Readers");
    expect(button("Add")?.disabled).toBe(true);
  });

  it("asks again who may manage a project the window has read before", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    expect(fields()).toHaveLength(2);
    await choose(fields()[0], "ledger");
    world.decision = refused({ needs: "manage_people", holders: [], deciders: ["Rita Lesefeld"], canRequest: false });
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain("You need “Manage people and groups below your highest group”");
    expect(fields()).toHaveLength(1);
  });

  // An answer counts only for the moment it was asked at: while the next is awaited, nothing older is offered or said.
  it("offers nothing and names nobody from an older answer while a project is asked again", async () => {
    world.decision = refused({
      needs: "manage_people",
      holders: [{ name: "Fictional keepers", system: null }],
      deciders: ["Rita Lesefeld"],
      canRequest: false,
    });
    await open();
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain("Rita Lesefeld");
    world.decision = ALLOWED;
    await choose(fields()[0], "ledger");
    vi.mocked(readProject).mockImplementation(() => new Promise(() => undefined));
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).not.toMatch(/Rita Lesefeld|Fictional keepers/);
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
  });

  it("doesn't offer the group just refused until the server has answered anew", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    world.refusesWrite = true;
    vi.mocked(readPersonPanel).mockImplementation(() => new Promise(() => undefined));
    await press("Add");
    expect(dialog()?.querySelector("[role=alert]")).not.toBeNull();
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
  });

  it.each([
    [
      "goes out of reach",
      async () => {
        await reachOnly(LEDGER, DMW);
      },
    ],
    ["is left for another", () => choose(fields()[0], "ledger")],
  ])("lets go of a refusal, and whom it names, once its project %s", async (_, leave) => {
    await open();
    await choose(fields()[0], "chronicle");
    world.refusesWrite = true;
    world.refusalDetails = NAMING_REFUSAL;
    await press("Add");
    expect(dialog()?.textContent).toContain("Rita Lesefeld");
    await leave();
    expect(dialog()?.textContent).not.toMatch(/Rita Lesefeld|Fictional keepers/);
  });

  it("can't be closed while the addition is written", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    vi.mocked(fetch).mockImplementation(() => new Promise(() => undefined));
    await press("Add");
    expect(button("Cancel")?.disabled).toBe(true);
    await act(async () => {
      dialog()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await Promise.resolve();
    });
    expect(dialog()).not.toBeNull();
  });

  it("offers nothing after a refused Add until it is known anew who may manage the project's people", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    world.refusesWrite = true;
    vi.mocked(readProject).mockImplementation(() => new Promise(() => undefined));
    await press("Add");
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
    await press("Add");
    expect(world.writes).toHaveLength(1);
  });

  it("says an account was added, without naming the project, when it went out of reach meanwhile", async () => {
    let written: (answer: Response) => void = () => undefined;
    await open();
    await choose(fields()[0], "chronicle");
    vi.mocked(fetch).mockImplementation(() => new Promise((resolve) => (written = resolve)));
    await press("Add");
    await reachOnly(LEDGER, DMW);
    await act(async () => {
      written(new Response(null, { status: 204 }));
      await Promise.resolve();
    });
    await settle();
    expect(dialog()).toBeNull();
    expect(pageText()).toBe("Bruno Beispiel was added. You can no longer open the project.");
  });

  it.each([
    ["an Undo offered", () => Promise.resolve(), "Undo"],
    [
      "a refused Undo",
      async () => {
        world.refusesWrite = true;
        world.refusalDetails = NAMING_REFUSAL;
        await press("Undo");
      },
      "Rita Lesefeld",
    ],
  ])("lets go of %s once the project is out of reach, for good", async (_, arrange, shown) => {
    await open();
    await choose(fields()[0], "chronicle");
    await press("Add");
    await arrange();
    expect(pageText()).toContain(shown);
    await reachOnly(LEDGER, DMW);
    expect(pageText()).toBe("");
    await reachOnly(CHRONICLE, LEDGER, DMW);
    expect(pageText()).toBe("");
  });

  it("doesn't bring back an old refusal when the project is in reach again", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    world.refusesWrite = true;
    world.refusalDetails = NAMING_REFUSAL;
    await press("Add");
    await reachOnly(LEDGER, DMW);
    await reachOnly(CHRONICLE, LEDGER, DMW);
    expect(fields()).toHaveLength(2);
    expect(dialog()?.querySelector("[role=alert]")).toBeNull();
  });
});
