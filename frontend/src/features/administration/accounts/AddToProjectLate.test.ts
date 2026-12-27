// @vitest-environment happy-dom
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import { listProjects, readProject } from "../../../api/projectsApi";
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
  notReadable,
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

const refusedWith = (status: number) =>
  Response.json(
    {
      type: "about:blank",
      title: "Refused",
      status,
      detail: "Fictional.",
      instance: "",
      code: status === 403 ? "permission_denied" : "internal_error",
      request_id: "fictional-request",
      details: status === 403 ? NAMING_REFUSAL : {},
    },
    { status, headers: { "Content-Type": "application/problem+json" } },
  );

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

  // Every ending of a write that is answered only after its project went out of reach.
  describe.each([
    ["Add", () => Promise.resolve()],
    ["Undo", () => press("Add")],
  ])("%s, answered once the project is out of reach", (write, before) => {
    it.each([
      ["was done", () => new Response(null, { status: 204 }), "The change for Bruno Beispiel was saved."],
      ["was refused", () => refusedWith(403), "The change for Bruno Beispiel was refused, so nothing was changed."],
      [
        "failed in the server",
        () => refusedWith(500),
        "It isn't known whether the change for Bruno Beispiel was saved.",
      ],
      [
        "got no answer",
        () => Promise.reject(new TypeError("Fictional network failure")),
        "It isn't known whether the change for Bruno Beispiel was saved.",
      ],
    ])("is told when it %s, without naming the project", async (_, answer, told) => {
      let settleWrite: () => void = () => undefined;
      await open();
      await choose(fields()[0], "chronicle");
      await before();
      vi.mocked(fetch).mockImplementation(
        () =>
          new Promise(
            (resolve) =>
              (settleWrite = () => {
                resolve(answer());
              }),
          ),
      );
      await press(write);
      await reachOnly(LEDGER, DMW);
      expect(`${dialog()?.textContent ?? ""}${pageText()}`).not.toMatch(/saved|refused|isn't known/);
      await act(async () => {
        settleWrite();
        await Promise.resolve();
      });
      await settle();
      const said = `${dialog()?.textContent ?? ""}${pageText()}`;
      expect(said).toContain(told);
      expect(said).toContain("You can no longer open the project.");
      expect(said).not.toMatch(/chronicle|Readers|Rita Lesefeld/);
    });
  });

  it("keeps the ordinary Undo when the projects were only being read again as the addition was answered", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    let answerWrite: (answer: Response) => void = () => undefined;
    let answerList: () => void = () => undefined;
    vi.mocked(fetch).mockImplementation(() => new Promise((resolve) => (answerWrite = resolve)));
    await press("Add");
    vi.mocked(listProjects).mockImplementation(
      () =>
        new Promise(
          (resolve) =>
            (answerList = () => {
              resolve(world.served);
            }),
        ),
    );
    await act(async () => {
      world.window?.reloadProjects();
      await Promise.resolve();
    });
    answerWrite(new Response(null, { status: 204 }));
    await settle();
    expect(pageText()).toBe("");
    answerList();
    await settle();
    expect(pageText()).toBe("Bruno Beispiel is in Readers (Fictional chronicle).Undo");
  });

  it("names nothing of a project once reading its groups is refused, and asks again for its reach", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    // The addition is refused, naming who could help; then reading its groups is refused too.
    world.refusesWrite = true;
    world.refusalDetails = NAMING_REFUSAL;
    vi.mocked(readPersonPanel).mockImplementation(() => Promise.reject(notReadable()));
    let answerOverview: () => void = () => undefined;
    vi.mocked(readProject)
      .mockImplementationOnce(() =>
        Promise.resolve({ project: CHRONICLE, decisions: new Map([["manage_members", ALLOWED]]) }),
      )
      .mockImplementationOnce(
        () =>
          new Promise(
            (_, reject) =>
              (answerOverview = () => {
                reject(notReadable());
              }),
          ),
      );
    await press("Add");
    expect(dialog()?.textContent).not.toMatch(/Fictional chronicle|Fictional keepers|Rita Lesefeld/);
    expect(button("Add")?.disabled).toBe(true);
    world.served = [LEDGER, DMW];
    answerOverview();
    await settle();
    expect(dialog()?.textContent).toContain("You can no longer open the project.");
    expect(dialog()?.textContent).not.toMatch(/Fictional chronicle|Fictional keepers|Rita Lesefeld/);
  });

  it("asks once for each doubt, not for ever, where a read of the groups stays refused", async () => {
    const works = vi.mocked(readPersonPanel).getMockImplementation();
    const refuses = () => Promise.reject(notReadable());
    const asked = () => vi.mocked(readProject).mock.calls.length;
    vi.mocked(readPersonPanel).mockImplementation(refuses);
    await open();
    await choose(fields()[0], "chronicle");
    expect(asked()).toBe(2);
    expect(dialog()?.querySelector("[role=alert]")).not.toBeNull();
    expect(button("Add")?.disabled).toBe(true);
    // Read after all, then refused once more: a new doubt.
    if (works !== undefined) vi.mocked(readPersonPanel).mockImplementation(works);
    const again = async () => {
      await act(async () => {
        world.window?.decisionsChanged("chronicle");
        await Promise.resolve();
      });
      await settle();
    };
    await again();
    expect(fields()).toHaveLength(2);
    vi.mocked(readPersonPanel).mockImplementation(refuses);
    await again();
    expect(asked()).toBe(5);
  });

  it.each([
    ["an Undo offered", () => Promise.resolve(), "Undo", "saved"],
    [
      "a refused Undo",
      async () => {
        world.refusesWrite = true;
        world.refusalDetails = NAMING_REFUSAL;
        await press("Undo");
      },
      "Rita Lesefeld",
      "refused",
    ],
  ])(
    "lets go of %s once the project is out of reach, for good, and says how it ended",
    async (_, arrange, shown, ended) => {
      await open();
      await choose(fields()[0], "chronicle");
      await press("Add");
      await arrange();
      expect(pageText()).toContain(shown);
      await reachOnly(LEDGER, DMW);
      expect(pageText()).toContain(`The change for Bruno Beispiel was ${ended}`);
      expect(pageText()).not.toMatch(/chronicle|Readers|Fictional keepers|Rita Lesefeld|Undo/);
      await reachOnly(CHRONICLE, LEDGER, DMW);
      expect(pageText()).toBe("");
    },
  );

  it("says no more about a refused addition once the person has closed the dialog", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    world.refusesWrite = true;
    await press("Add");
    await press("Cancel");
    expect(pageText()).toBe("");
    await reachOnly(LEDGER, DMW);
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
