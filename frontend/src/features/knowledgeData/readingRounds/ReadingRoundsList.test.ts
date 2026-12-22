// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listReadingRounds, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import i18n from "../../../i18n";
import ReadingRoundsList from "./ReadingRoundsList";

vi.mock("../../../api/knowledgeData/readingRoundsApi", async (original) => ({
  ...(await original()),
  listReadingRounds: vi.fn(),
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));

const round = (title: string, open: boolean): ReadingRound => ({
  roundId: title,
  projectId: "p",
  title,
  leads: [],
  annotators: [],
  documents: [],
  errorTypes: "e@v1",
  commentRequiredFor: [],
  slotTypes: "s@v1",
  open,
  blind: true,
  sees: "own",
  judged: [],
  units: [],
  parts: [],
  erased: [],
  mayDelete: false,
  holdsRight: false,
});

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});

async function listed(...rounds: ReadingRound[]): Promise<void> {
  vi.mocked(listReadingRounds).mockResolvedValue({ rounds, mayOpen: false, statementClass: "c" });
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ReadingRoundsList, { projectId: "p" })));
    await Promise.resolve();
  });
}

const links = () => [...container.querySelectorAll("a")].map((link) => link.textContent);

// The owner, 22 Dec, on the closed rounds: "hidden in a dropdown archigved rounds or sth".
describe("the project's reading rounds", () => {
  it("lists the open rounds and folds the closed ones away until the person opens them", async () => {
    await listed(round("Pilot", true), round("Spring", false), round("Second", true), round("Winter", false));
    expect(links()).toEqual(["Pilot", "Second"]);
    const fold = [...container.querySelectorAll("button")].find((button) => button.textContent === "2 closed rounds");
    expect(fold).toBeDefined();
    await act(async () => {
      fold?.click();
      await Promise.resolve();
    });
    expect(links()).toEqual(["Pilot", "Second", "Spring", "Winter"]);
  });

  it("has no fold while no round is closed", async () => {
    await listed(round("Pilot", true));
    expect(links()).toEqual(["Pilot"]);
    expect(container.querySelector("button")).toBeNull();
  });
});
