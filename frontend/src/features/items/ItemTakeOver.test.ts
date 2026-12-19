// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readItemTakeOver } from "../../api/content/authoring/itemUsageApi";
import { useNewThread, useShippedWorkflow } from "../threads";
import ItemTakeOver from "./ItemTakeOver";

/** His 19 Dec 12:20 word, "runs also started on the items we want to take over": an item whose pins, or the pins to
 * it, are behind offers the take-over Run with the item filled in, and says nothing otherwise. Fictional data only. */

const prepare = vi.fn();
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: { names?: string }) => `${key}${values?.names === undefined ? "" : ` ${values.names}`}`, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../api/content/authoring/itemUsageApi", () => ({ readItemTakeOver: vi.fn() }));
vi.mock("../threads", () => ({
  useHerePath: () => "/items/step@new",
  useNewThread: vi.fn(),
  useShippedWorkflow: vi.fn(),
  useThreadPreparation: () => ({ prepare }),
}));

const MAY = { refusal: null };

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

async function show(names: readonly string[], { workflow = "take-over@v1", status = "may" }: { workflow?: string | null; status?: string } = {}) {
  vi.mocked(readItemTakeOver).mockResolvedValue(names);
  vi.mocked(useShippedWorkflow).mockReturnValue({ state: { status: "loaded", value: { workflow: workflow === null ? null : { reference: workflow }, contentVersion: "content@head" } }, reload: vi.fn() } as never);
  vi.mocked(useNewThread).mockReturnValue({ status, decision: MAY } as never);
  await act(async () => {
    root.render(createElement(ItemTakeOver, { projectId: "project", itemId: "step", reference: "step@new" }));
    await Promise.resolve();
  });
}

it("names what would move and prepares the take-over Run with the item filled in", async () => {
  await show(["Check a fictional draft"]);

  expect(host.textContent).toContain("authoring.item.takeOverHint Check a fictional draft");
  const button = [...host.querySelectorAll("button")].find((element) => element.textContent === "authoring.item.takeOver");
  act(() => { button?.click(); });

  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ kind: "run", projectId: "project", workflow: "take-over@v1", inputValues: { item: "step@new" } }), { placement: "newTab" });
});

// Spec: F145 ("Empty sections go"): nothing to take over says nothing.
it("says nothing when the item and what pins it already use the project's versions", async () => {
  await show([]);

  expect(host.textContent).toBe("");
});

it("offers nothing where the project's library has no take-over process schema, or in DMW's own read-only project", async () => {
  await show(["Check a fictional draft"], { workflow: null });
  expect(host.textContent).toBe("");

  await show(["Check a fictional draft"], { status: "coreReadOnly" });
  expect(host.textContent).toBe("");
});
