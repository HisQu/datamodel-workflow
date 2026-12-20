// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import RunGraphButton from "./RunGraphButton";

// Spec: F149 (Johannes, 2 Nov, 18:19: "i would like to see the instantiated graph view, where do i find that? … I am not
// seeing any button for that anywhere?") with F131: the Run's graph is found from the Run and named as the Run's, by the
// name the run graph has everywhere ("Run graph", in German "Graph des Durchlaufs"); it opens beside the Run.

const workspace = vi.hoisted(() => ({ open: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => workspace }));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

it.each([
  ["en", "Run graph"],
  ["de", "Graph des Durchlaufs"],
])("is named as the Run's graph (%s) and opens it beside the Run", async (language, name) => {
  await i18n.changeLanguage(language);
  act(() => {
    root.render(createElement(RunGraphButton, { threadId: "thread-1" }));
  });
  const button = container.querySelector("button");
  expect(button?.textContent).toBe(name);
  expect(button?.textContent).toBe(i18n.t("threads.runGraph.label"));

  act(() => {
    button?.click();
  });
  expect(workspace.open).toHaveBeenCalledExactlyOnceWith(appPaths.runGraph("thread-1"), { placement: "beside" });
});
