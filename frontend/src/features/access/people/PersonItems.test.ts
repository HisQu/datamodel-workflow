// @vitest-environment happy-dom
import { act, createElement, Fragment, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList } from "../../../api/access/accessModel";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import type { Decision } from "../../../api/access/decisions";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import { getItemVersionById, type ItemVersion } from "../../../api/content/itemsApi";
import { searchLibrary } from "../../../api/content/searchApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { useAccessChanges } from "../changes/useAccessChanges";
import PersonItems from "./PersonItems";

// Spec: accounts.md, "Assign, list, remove item curators | user, one item", and FR-ACCESS-3: whoever
// may manage curators makes a person the curator of one item and takes that back; whoever only reads
// the project sees it, and what a change needs (GS-8). These tests stand on the server's routes.

vi.mock("../../../api/content/itemsApi", async (original) => ({ ...(await original()), getItemVersionById: vi.fn() }));
vi.mock("../../../api/content/corporaApi", async (original) => ({ ...(await original()), listCorpora: vi.fn() }));
vi.mock("../../../api/content/searchApi", async (original) => ({ ...(await original()), searchLibrary: vi.fn() }));

const PROJECT = "fictional-project";
const CLARA = { userId: "clara", name: "Clara Muster" };
const LETTERS = "11111111-1111-4111-8111-111111111111";
const GONE = "22222222-2222-4222-8222-222222222222";
const CORPUS = "33333333-3333-4333-8333-333333333333";
const NAMES = new Map([[LETTERS, "Fictional letters"]]);

interface Assignment {
  readonly id: string;
  readonly user_id: string;
  readonly item_kind: string;
  readonly item_id: string;
}
const notFound = () =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: "about:blank",
      title: "Not found",
      status: 404,
      detail: "The project holds no such item.",
      instance: "/api/content",
      code: "resource_not_found",
      requestId: "fictional-request",
      details: {},
    },
  });
let assignments: Assignment[];
let requests: string[];
/** The person lost View meanwhile: the server refuses to make them a curator. */
let lostView: boolean;
let container: HTMLDivElement;
let root: Root;

const stored = (id: string, userId: string, itemId: string, kind = "workflow"): Assignment => ({
  id,
  user_id: userId,
  item_kind: kind,
  item_id: itemId,
});
/** The project's list as the server serves it now. */
const servedList = (): AccessList => ({
  projectId: PROJECT,
  revision: 1,
  groups: [],
  people: [
    {
      userId: CLARA.userId,
      groupIds: [],
      paths: [],
      itemCurations: assignments
        .filter((assignment) => assignment.user_id === CLARA.userId)
        .map((assignment) => ({ itemKind: assignment.item_kind, itemId: assignment.item_id })),
    },
  ],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: ["workflow", "corpus"],
  namedGroups: new Map(),
  namedPeople: new Map(),
});

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  requests = [];
  assignments = [];
  lostView = false;
  vi.mocked(getItemVersionById).mockImplementation((_, itemId) => {
    const name = NAMES.get(itemId);
    return name === undefined
      ? Promise.reject(notFound())
      : Promise.resolve({ itemId, name, kind: "workflow" } as ItemVersion);
  });
  vi.mocked(listCorpora).mockResolvedValue([{ corpusId: CORPUS, name: "Fictional corpus" } as CorpusSummary]);
  vi.mocked(searchLibrary).mockResolvedValue([
    {
      kind: "workflow",
      reference: `${LETTERS}@${"b".repeat(40)}`,
      name: "Fictional letters",
      contentType: null,
      snippet: null,
    },
  ]);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      await Promise.resolve();
      const path = new URL(url, "https://dmw.example").pathname.replace(`/api/projects/${PROJECT}`, "");
      requests.push(`${init?.method ?? "GET"} ${path}`);
      if (init?.method === "POST" && lostView) {
        const problem = {
          type: "urn:dmw:error:resource_not_found",
          title: "Not found",
          status: 404,
          detail: "Only people who may view the project can curate.",
          instance: path,
          code: "resource_not_found",
          request_id: "fictional-request",
          details: { resource_kind: "membership" },
        };
        return Response.json(problem, { status: 404, headers: { "Content-Type": "application/problem+json" } });
      }
      if (init?.method === "POST") {
        const body = JSON.parse(typeof init.body === "string" ? init.body : "{}") as Omit<Assignment, "id">;
        const made = { ...body, id: `made-${String(requests.length)}` };
        assignments = [...assignments, made];
        return Response.json(made, { status: 201 });
      }
      if (init?.method === "DELETE") {
        assignments = assignments.filter((assignment) => path !== `/curators/${assignment.id}`);
        return new Response(null, { status: 204 });
      }
      return Response.json(assignments);
    }),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

/** The part as the Access page hosts it: each change reads the project's list again. */
function Host({ managingCurators, eligible }: { managingCurators: Decision; eligible: boolean }) {
  const [list, setList] = useState(servedList);
  const changes = useAccessChanges(() => {
    setList(servedList());
  }, list);
  return createElement(
    Fragment,
    null,
    createElement(PersonItems, { projectId: PROJECT, list, person: CLARA, eligible, managingCurators, changes }),
    changes.feedback,
  );
}
const settle = () =>
  act(async () => {
    for (let turn = 0; turn < 6; turn += 1) await Promise.resolve();
  });
const show = async (managingCurators: Decision, eligible = true) => {
  await act(async () => {
    root.render(createElement(Host, { managingCurators, eligible }));
    await Promise.resolve();
  });
  await settle();
};
const rows = () => [...container.querySelectorAll("ul.space-y-1 > li")].map((row) => row.textContent);
const press = async (find: (button: HTMLButtonElement) => boolean) => {
  const button = [...document.querySelectorAll("button")].find(find);
  expect(button).toBeDefined();
  await act(async () => {
    button?.click();
    await Promise.resolve();
  });
  await settle();
};

it("makes a person the curator of one item chosen from the library, with Undo", async () => {
  await show(ALLOWED);
  expect(rows()).toEqual([]);
  await press((button) => button.textContent === "Make curator of an item");
  expect(vi.mocked(searchLibrary).mock.calls[0]?.[1].kinds).toEqual(["workflow"]);
  const option = document.querySelector<HTMLElement>("[role=option]");
  await act(async () => {
    option?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    option?.click();
    await Promise.resolve();
  });
  await settle();

  expect(assignments).toEqual([
    expect.objectContaining({ user_id: CLARA.userId, item_kind: "workflow", item_id: LETTERS }),
  ]);
  expect(rows()).toEqual([expect.stringContaining("Fictional letters")]);
  expect(container.textContent).toContain("Clara Muster curates Fictional letters.");
  await press((button) => button.textContent === "Undo");
  expect(assignments).toEqual([]);
  expect(rows()).toEqual([]);
});

it("takes one item back and leaves the person's others and other people's alone", async () => {
  const others = [stored("other-item", CLARA.userId, GONE), stored("other-person", "dora", LETTERS)];
  assignments = [stored("letters", CLARA.userId, LETTERS), ...others];
  await show(ALLOWED);
  expect(rows()).toEqual([
    expect.stringContaining("Fictional letters"),
    expect.stringContaining("No longer in the project"),
  ]);
  await press((button) => button.getAttribute("aria-label") === "Take Fictional letters back from Clara Muster");
  expect(requests).toContain("DELETE /curators/letters");
  expect(assignments).toEqual(others);
  await press((button) => button.textContent === "Undo");
  expect(assignments.map((held) => [held.user_id, held.item_kind, held.item_id])).toEqual([
    [CLARA.userId, "workflow", GONE],
    ["dora", "workflow", LETTERS],
    [CLARA.userId, "workflow", LETTERS],
  ]);
  expect(rows()).toContainEqual(expect.stringContaining("Fictional letters"));
  await press((button) => button.getAttribute("aria-label") === "Take Fictional letters back from Clara Muster");
  expect(rows()).toEqual([expect.stringContaining("No longer in the project")]);
});

it("says what is missing when the person lost sight of the project before an Undo", async () => {
  assignments = [stored("letters", CLARA.userId, LETTERS)];
  await show(ALLOWED);
  await press((button) => button.getAttribute("aria-label") === "Take Fictional letters back from Clara Muster");
  lostView = true;
  await press((button) => button.textContent === "Undo");
  expect(container.textContent).toContain("This person isn't in a group here that lets them view the project");
  expect(container.textContent).not.toContain("Check the link");
});

/** Why a control does nothing, as a screen reader hears it. */
const describedBy = (button: Element | undefined) =>
  document.getElementById(button?.getAttribute("aria-describedby") ?? "")?.textContent;

it("says beforehand why someone who can't view the project can't curate, and still takes one back", async () => {
  assignments = [stored("letters", CLARA.userId, LETTERS)];
  await show(ALLOWED, false);
  const add = [...container.querySelectorAll("button")].find(
    (button) => button.textContent === "Make curator of an item",
  );
  expect(add?.getAttribute("aria-disabled")).toBe("true");
  expect(describedBy(add)).toContain("Clara Muster must be in a group here that lets them view the project");
  await press((button) => button.getAttribute("aria-label") === "Take Fictional letters back from Clara Muster");
  expect(assignments).toEqual([]);
  // Giving it again would be refused, so no Undo offers it.
  expect([...container.querySelectorAll("button")].map((button) => button.textContent)).not.toContain("Undo");
});

it("names a corpus by its name and the project's knowledge data by its kind", async () => {
  assignments = [
    stored("corpus", CLARA.userId, CORPUS, "corpus"),
    stored("data", CLARA.userId, PROJECT, "knowledge_data"),
  ];
  await show(ALLOWED);
  expect(rows()).toEqual(["Fictional corpusCorpus", "Knowledge data"]);
});

it("shows a reader the items and says what changing them needs", async () => {
  assignments = [stored("letters", CLARA.userId, LETTERS)];
  await show(refused({ needs: "manage_people", holders: [], deciders: [], canRequest: false }));
  expect(rows()).toEqual([expect.stringContaining("Fictional letters")]);
  const changes = [...container.querySelectorAll("button")];
  expect(changes.map((button) => button.getAttribute("aria-disabled"))).toEqual(["true", "true"]);
  for (const button of changes) {
    expect(describedBy(button)).toBe("You need “Manage people and groups below your highest group”");
    await act(async () => {
      button.click();
      await Promise.resolve();
    });
  }
  await settle();
  expect(document.querySelector("input[role=combobox]")).toBeNull();
  expect(requests).toEqual(["GET /curators"]);
});

it("asks the server for nothing where the person curates no single item", async () => {
  await show(ALLOWED);
  expect(container.textContent).toContain("No single item");
  expect(requests).toEqual([]);
});
