// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import SimilarItemsPanel from "./SimilarItemsPanel";
import type { ProcessSearchItem } from "./processSearchApi";
import type * as SimilarSearch from "./similarSearch";

type Receive = (state: SimilarSearch.SimilarSearchState) => void;
/** The searches the panel subscribes to, in order, and whether it stopped each; their debounce and cancellation are `similarSearch`'s own test. */
const searches = vi.hoisted(
  () => [] as { query: string; kinds: readonly string[]; receive: Receive; stopped: boolean }[],
);
vi.mock("./similarSearch", async (original) => ({
  ...(await original<typeof SimilarSearch>()),
  watchSimilarItems: (_project: string, query: string, kinds: readonly string[], receive: Receive) => {
    const search = { query, kinds, receive, stopped: false };
    searches.push(search);
    return () => {
      search.stopped = true;
    };
  },
}));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
const A = "a".repeat(40);
const item = (kind: ProcessSearchItem["kind"], itemId: string = kind): ProcessSearchItem => ({
  kind,
  itemId,
  name: `Fictional ${kind}`,
  description: "A reusable definition",
  version: A,
  reference: `${itemId}@${A}`,
  details: {},
  score: 1,
});

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  searches.length = 0;
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

/** The panel beside a step form whose name reads `name`; `excludeItemId`: the item being edited. */
const render = (name: string, excludeItemId?: string) => {
  act(() => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          {},
          createElement(SimilarItemsPanel, { projectId: "project", kind: "step", name, excludeItemId }),
        ),
      ),
    );
  });
};
const answer = (state: SimilarSearch.SimilarSearchState) => {
  act(() => {
    searches.at(-1)?.receive(state);
  });
};
const asked = () => searches.map((search) => [search.query, search.stopped]);

describe("similar items panel", () => {
  it("shows what its search answers: loading, a failure that a retry searches again, then nothing found", () => {
    render("letters");
    expect(searches.map((search) => search.kinds)).toEqual([["step", "workflow"]]);
    expect(container.textContent).toContain("authoring.similar.loading");
    answer({ status: "failed", error: { kind: "serverUnreachable" } });
    expect(container.querySelector('[role="alert"]')).not.toBeNull();
    act(() => {
      [...container.querySelectorAll("button")].find((button) => button.textContent === "errors.retry")?.click();
    });
    expect(container.textContent).toContain("authoring.similar.loading");
    expect(asked()).toEqual([
      ["letters", true],
      ["letters", false],
    ]);
    answer({ status: "loaded", value: [] });
    expect(container.textContent).toContain("authoring.similar.empty");
  });

  it("opens exact versions, offers workflow reuse only for steps/workflows and omits the edited item", () => {
    render("letters", "edited");
    answer({
      status: "loaded",
      value: [
        item("step"),
        item("workflow"),
        item("artifact"),
        item("skill"),
        item("label_list"),
        item("skill", "edited"),
      ],
    });
    const rows = [...container.querySelectorAll("li")].map((row) => [
      row.querySelector("a")?.getAttribute("href"),
      row.textContent.includes("authoring.similar.use"),
    ]);
    expect(rows).toEqual([
      [`/items/step@${A}`, true],
      [`/workflows/workflow@${A}`, true],
      [`/items/artifact@${A}`, false],
      [`/items/skill@${A}`, false],
      [`/items/label_list@${A}`, false],
    ]);
    expect(container.textContent).toContain("A reusable definition");
  });

  it("drops the answer shown and stops its search when the text changes, and stays absent without text", () => {
    render("letters");
    answer({ status: "loaded", value: [item("step")] });
    render("letters people");
    expect(container.textContent).not.toContain("Fictional step");
    expect(asked()).toEqual([
      ["letters", true],
      ["letters people", false],
    ]);
    render(" ");
    expect(container.innerHTML).toBe("");
    expect(asked()).toEqual([
      ["letters", true],
      ["letters people", true],
    ]);
  });
});
