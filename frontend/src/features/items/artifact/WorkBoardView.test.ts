// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readItemUsage } from "../../../api/content/authoring/itemUsageApi";
import { readWorkBoard } from "../../../api/content/workItemsApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import ArtifactDetails from "./ArtifactDetails";
import WorkBoardView from "./WorkBoardView";

// A fictional board and issue. NEWER is the board's version after a merge the page has not seen yet.
const BOARD = `01a24e00-0000-7000-8000-00000000b0a1@${"a".repeat(40)}`;
const NEWER = `01a24e00-0000-7000-8000-00000000b0a1@${"b".repeat(40)}`;
const ISSUE = `01a24e00-0000-7000-8000-00000000155e@${"c".repeat(40)}`;
const declaration = { item_schema: "dmw-modelling-issue/1", columns: [{ status: "open", name: "Open" }] };

vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
vi.mock("../../../api/content/workItemsApi", async (actual) => ({
  ...(await actual<object>()),
  readWorkBoard: vi.fn(),
}));
vi.mock("../../../api/content/authoring/itemUsageApi", () => ({ readItemUsage: vi.fn() }));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () =>
    Promise.resolve({
      madeBy: null,
      content: {
        kind: "artifact",
        definition: {
          kind: "artifact",
          name: "Fictional issues",
          media_type: "application/json",
          schema: "dmw-work-board/1",
          derived_from: [],
          content: declaration,
        },
      },
    }),
  listProjectItems: () => Promise.resolve({ items: [] }),
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children, route }: { children: ReactNode; route: string }) =>
    createElement("a", { href: route }, children),
}));
vi.mock("../ProcessItemActions", () => ({
  default: ({ label }: { label?: string }) => createElement("button", null, label ?? "Edit"),
}));
vi.mock("../../../ui/content/source/monaco/MonacoSource", () => ({
  default: ({ value }: { value: string }) => createElement("pre", null, value),
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.clearAllMocks();
});

async function render(element: ReactNode) {
  await act(async () => {
    root.render(element);
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

const read = (board: string) => ({
  board,
  columns: [
    {
      status: "open",
      name: "Open",
      cards: [{ reference: ISSUE, name: "Witnesses without a role", description: null }],
    },
  ],
});

// Spec: J-XD4 A, round 3 R1-03: a board's cards are read with the board version they belong to.
describe("a work board", () => {
  it("shows its cards under the version they were read with, each Edit naming its issue", async () => {
    vi.mocked(readWorkBoard).mockResolvedValue(read(BOARD));
    await render(createElement(WorkBoardView, { reference: BOARD, stored: null }));
    expect(container.textContent).toContain("Witnesses without a role");
    expect([...container.querySelectorAll("button")].map((button) => button.textContent)).toEqual([
      i18n.t("authoring.artifact.board.editCard"),
    ]);
  });

  it("shows the stored declaration and opens the current version when main moved on meanwhile, not newer cards", async () => {
    vi.mocked(readWorkBoard).mockResolvedValue(read(NEWER));
    await render(
      createElement(WorkBoardView, { reference: BOARD, stored: createElement("pre", null, "the stored declaration") }),
    );
    expect(container.textContent).toContain("the stored declaration");
    const current = [...container.querySelectorAll("a")].find(
      (link) => link.textContent === i18n.t("authoring.artifactPage.openCurrent"),
    );
    expect(current?.getAttribute("href")).toBe(appPaths.item(NEWER));
    expect(container.textContent).not.toContain("Witnesses without a role");
  });

  it("still shows a board not merged yet, with its declaration and no cards", async () => {
    vi.mocked(readItemUsage).mockRejectedValue(
      new UiErrorException({
        kind: "problem",
        problem: { status: 404, code: "resource_not_found", title: "Not found", details: {} },
      } as never),
    );
    await render(
      createElement(ArtifactDetails, {
        projectId: "fictional-project",
        itemId: BOARD.split("@")[0] ?? "",
        reference: BOARD,
      }),
    );
    await vi.waitFor(() => {
      expect(container.textContent).toContain(i18n.t("authoring.artifactPage.content"));
    });
    expect(container.textContent).toContain('"item_schema": "dmw-modelling-issue/1"');
    expect(readWorkBoard).not.toHaveBeenCalled();
  });
});
