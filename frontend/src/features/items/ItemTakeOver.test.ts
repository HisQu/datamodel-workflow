// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readItemTakeOver } from "../../api/content/authoring/itemUsageApi";
import { UiErrorException } from "../../errors/uiError";
import { useNewThread, useShippedWorkflow } from "../threads";
import ItemTakeOver from "./ItemTakeOver";

/** His 19 Dec 12:20 word, "runs also started on the items we want to take over": an item whose pins, or the pins to
 * it, are behind offers the take-over Run with the item filled in; an item whose file follows an upstream repository
 * offers that repository's import Run; otherwise the page says nothing. Fictional data only. */

const prepare = vi.fn();
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { name?: string; names?: string; repository?: string }) =>
      [key, values?.name, values?.names, values?.repository].filter((part) => part !== undefined).join(" "),
    i18n: { resolvedLanguage: "en" },
  }),
}));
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
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

async function show(
  names: readonly string[],
  {
    workflow = "shipped@v1",
    status = "may",
    upstream = null,
  }: { workflow?: string | null; status?: string; upstream?: string | null } = {},
) {
  vi.mocked(readItemTakeOver).mockResolvedValue({
    moves: names.map((name) => ({ itemId: name === "this step" ? "step" : `id of ${name}`, name })),
    upstream,
  });
  vi.mocked(useShippedWorkflow).mockReturnValue({
    state: {
      status: "loaded",
      value: { workflow: workflow === null ? null : { reference: workflow }, contentVersion: "content@head" },
    },
    reload: vi.fn(),
  } as never);
  vi.mocked(useNewThread).mockReturnValue({ status, decision: MAY } as never);
  await act(async () => {
    root.render(createElement(ItemTakeOver, { projectId: "project", itemId: "step", reference: "step@new" }));
    await Promise.resolve();
  });
}

it("names what would move and prepares the take-over Run with the item filled in", async () => {
  await show(["Check a fictional draft"]);

  expect(host.textContent).toContain("authoring.item.takeOverHint authoring.item.quotedName Check a fictional draft");
  const button = [...host.querySelectorAll("button")].find(
    (element) => element.textContent === "authoring.item.takeOver",
  );
  act(() => {
    button?.click();
  });

  expect(prepare).toHaveBeenCalledWith(
    expect.objectContaining({
      kind: "run",
      projectId: "project",
      workflow: "shipped@v1",
      inputValues: { item: "step@new" },
    }),
    { placement: "newTab" },
  );
  expect(useShippedWorkflow).toHaveBeenCalledWith("project", "take_over_versions");
});

it("offers the import Run, reading the branch the pins follow, where the item's file follows an upstream repository", async () => {
  await show([], { upstream: "https://github.com/fictional-team/register-ontology" });

  expect(host.textContent).toContain("authoring.item.importUpstreamHint");
  expect(host.textContent).not.toContain("authoring.item.takeOver");
  const button = [...host.querySelectorAll("button")].find(
    (element) => element.textContent === "ontologyViewer.upstream.check",
  );
  act(() => {
    button?.click();
  });

  expect(useShippedWorkflow).toHaveBeenCalledWith("project", "import_upstream");
  expect(prepare).toHaveBeenCalledWith(
    expect.objectContaining({ kind: "run", workflow: "shipped@v1", inputValues: {} }),
    { placement: "newTab" },
  );
});

it("calls the item itself this item, and the others by their names", async () => {
  await show(["this step", "Check a fictional draft"]);

  expect(host.textContent).toContain(
    "authoring.item.takeOverHint authoring.item.thisItem and authoring.item.quotedName Check a fictional draft",
  );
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

it("says why where the take-over cannot be read", async () => {
  vi.mocked(readItemTakeOver).mockRejectedValue(new Error("These items pin each other's versions in a cycle."));
  await act(async () => {
    root.render(createElement(ItemTakeOver, { projectId: "project", itemId: "step", reference: "step@new" }));
    await Promise.resolve();
  });

  expect(host.textContent).not.toBe("");
  expect(host.querySelector("button")).toBeNull();
});

it("says nothing on a pinned library item's page, which the project doesn't hold", async () => {
  vi.mocked(readItemTakeOver).mockRejectedValue(
    new UiErrorException({
      kind: "problem",
      problem: {
        type: "urn:dmw:error:resource_not_found",
        title: "",
        status: 404,
        detail: "",
        instance: "",
        code: "resource_not_found",
        requestId: "",
        details: {},
      },
    }),
  );
  await act(async () => {
    root.render(
      createElement(ItemTakeOver, { projectId: "project", itemId: "library-step", reference: "library-step@v1" }),
    );
    await Promise.resolve();
  });

  expect(host.textContent).toBe("");
});
