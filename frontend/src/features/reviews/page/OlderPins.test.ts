// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { commitItemEdits, readChangeSetDependents, type ItemEdit } from "../../../api/content/changeSetsApi";
import { fictionalReview, servedActions } from "../state/reviewFixtures";
import OlderPins from "./OlderPins";

/** #282: an open change lists the items that still run an older version of what it changes, and whoever may edit it
 * moves them on the head they read. Fictional data only. */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { names?: string }) => `${key}${values?.names === undefined ? "" : ` ${values.names}`}`,
  }),
}));
vi.mock("../../../api/content/changeSetsApi", () => ({ readChangeSetDependents: vi.fn(), commitItemEdits: vi.fn() }));

const EDIT: ItemEdit = {
  operation: "replace",
  item_id: "step",
  based_on: "old",
  content: { kind: "prompt", name: "Fictional", text: "Say it." },
};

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

async function show(names: readonly string[], mayEdit: boolean, onChanged = () => undefined) {
  vi.mocked(readChangeSetDependents).mockResolvedValue({ head: "head-read", names, edits: names.map(() => EDIT) });
  const review = fictionalReview({ actions: servedActions(mayEdit ? {} : { edit: "missing_permission" }) });
  await act(async () => {
    root.render(createElement(OlderPins, { review, onChanged }));
    await Promise.resolve();
  });
}

it("names the items that still run an older version and moves them on the head it read", async () => {
  const onChanged = vi.fn();
  vi.mocked(commitItemEdits).mockResolvedValue("head-moved");
  await show(["Extract the entry", "Extraction with the profile"], true, onChanged);

  expect(host.textContent).toContain(
    "reviews.firstLines.dependents.olderPins Extract the entry, Extraction with the profile",
  );
  const button = [...host.querySelectorAll("button")].find(
    (element) => element.textContent === "reviews.firstLines.dependents.moveOlderPins",
  );
  expect(button).toBeDefined();
  await act(async () => {
    button?.click();
    await Promise.resolve();
  });

  expect(commitItemEdits).toHaveBeenCalledWith(expect.any(String), "head-read", [EDIT, EDIT]);
  expect(onChanged).toHaveBeenCalled();
});

it("shows a reader who may not edit the change what still runs an older version, without the move", async () => {
  await show(["Extract the entry"], false);

  expect(host.textContent).toContain("reviews.firstLines.dependents.olderPins Extract the entry");
  expect(host.querySelector("button")).toBeNull();
});

// Spec: F145 ("Empty sections go"): nothing to move says nothing.
it("says nothing when nothing runs an older version", async () => {
  await show([], true);

  expect(host.textContent).toBe("");
});
