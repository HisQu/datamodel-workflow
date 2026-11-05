// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import SliceBar from "./SliceBar";

// Spec: provisional-choices proposal PC-7 (Johannes, 28 Oct night). The slice's second version is
// the data model as the run's change set proposes it, not a merge DMW didn't compute.

vi.mock("../../../shell/workspace", async (original) => ({ ...await original(), useWorkspace: () => ({ open: vi.fn() }) }));

let host: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

it("names the change set's version of the data model as proposed", async () => {
  const slice = {
    threadId: "0192f0e2-eeee-7000-8000-000000000001",
    entry: 10,
    title: "Fictional run",
    iris: new Set(["http://example.invalid/slice#Cleric"]),
    baseCommit: "c".repeat(40),
    proposed: { changeSetId: "cs-1", head: "d".repeat(40) },
  };
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(SliceBar, { slice, commit: "c".repeat(40) }))));
    await Promise.resolve();
  });
  const versions = [...host.querySelectorAll("button[aria-pressed]")].map((button) => button.textContent);
  expect(versions).toEqual(["Data model now", "As proposed"]);
});
