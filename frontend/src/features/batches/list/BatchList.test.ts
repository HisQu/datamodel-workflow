// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { batchLine, batchListing, heldListingReads } from "../../../api/threads/batchListingFixture";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import BatchList from "./BatchList";

/**
 * Spec: `docs/components/workflows.md`, As built: batch runs: one list of a project's batches, in the Runs sidebar and
 * on the Documents page, from one read, never more than 30 seconds old in a window nobody touches, or it says so.
 * Through the real client, decoder and translations. Fictional data only.
 */
/** Whether the window has learned that the person can't open the project. */
const project = vi.hoisted(() => ({ refused: false }));
vi.mock("../../../projects/useOpenableProject", () => ({
  useOpenableProject: (projectId: string) => (project.refused ? null : projectId),
}));

type Place = readonly ["runs" | "documents", string?];
const BOTH: readonly Place[] = [["runs"], ["documents"]];

let reads: ReturnType<typeof heldListingReads>;
let root: Root;
/** Renders the places shown once more, as when the window learned something. */
let render: () => void;

/** Shows the list in `places`, with the batch `open` open in this tab. */
function show(places: readonly Place[], open = "none"): HTMLElement {
  const host = document.createElement("div");
  root = createRoot(host);
  render = () => {
    const lists = places.map(([place, projectId = "chronicle"], key) => {
      const shown = { projectId, place, currentUserId: "bea", nameOf: (id: string) => `Fictional ${id}` };
      return createElement("section", { key }, createElement(BatchList, shown));
    });
    act(() => {
      root.render(withWorkspace(createElement(MemoryRouter, { initialEntries: [`/batches/${open}`] }, lists)));
    });
  };
  render();
  return host;
}
const leave = () => {
  act(() => {
    root.unmount();
  });
};
const pass = (milliseconds: number) => act(() => vi.advanceTimersByTimeAsync(milliseconds));
const list = (host: HTMLElement, index = 0) => host.children[index] as HTMLElement;
const button = (within: HTMLElement, text: string) =>
  [...within.querySelectorAll("button")].find((each) => each.textContent.includes(text));
const press = (within: HTMLElement, text: string) => {
  act(() => {
    button(within, text)?.click();
  });
};
/** What stands in the list, top down: a batch by its ID, marked if it is the open one, or a line's text. */
const entries = (within: HTMLElement) =>
  [...within.querySelectorAll("li")].map((entry) => {
    const href = entry.querySelector("a")?.getAttribute("href");
    const marked = entry.querySelector("[aria-current=page]") === null ? "" : "*";
    return href == null ? entry.textContent : `${href.replace("/batches/", "")}${marked}`;
  });
const lines = (row: Element | undefined) =>
  [...(row?.querySelectorAll("a > span") ?? [])].map((line) => line.textContent);

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  localStorage.clear();
  await i18n.changeLanguage("en");
  project.refused = false;
  reads = heldListingReads();
});
afterEach(() => {
  leave();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it.each([
  [{ waiting_for_human: 1, paused: 1, running: 1 }, "1 of yours needs input", "1 eigene wartet auf Eingabe"],
  [{ waiting_for_human: 2, paused: 0, running: 0 }, "2 of yours need input", "2 eigene warten auf Eingabe"],
  [{ waiting_for_human: 0, paused: 1, running: 2 }, "1 of yours is paused", "1 eigene ist pausiert"],
  [{ waiting_for_human: 0, paused: 2, running: 0 }, "2 of yours are paused", "2 eigene sind pausiert"],
  [{ waiting_for_human: 0, paused: 0, running: 1 }, "1 of yours is running", "1 eigene läuft"],
  [{ waiting_for_human: 0, paused: 0, running: 2 }, "2 of yours are running", "2 eigene laufen"],
  [{ waiting_for_human: 0, paused: 0, running: 0 }, "", ""],
])(
  "says under the total what the person's own batches need first, as the server counts them: %o",
  async (own, en, de) => {
    // The one batch listed is a colleague's, with two Runs waiting: neither line is counted from rows.
    const host = show([["runs"]]);
    await reads[0]?.answer(
      batchListing([batchLine("paused", { state: "paused" }, { waiting_for_human: 2 })], [], { own, total: 12 }),
    );
    expect(host.querySelector("button")?.textContent).toBe(`Batches (12)${en}`);
    await act(() => i18n.changeLanguage("de"));
    expect(host.querySelector("button")?.textContent).toBe(`Stapelverarbeitungen (12)${de}`);
  },
);

it("shows a read that takes 10 seconds as failed in both places, and lists again on Try again", async () => {
  const host = show(BOTH, "older");
  await reads[0]?.answer(batchListing([batchLine("older")]));
  await pass(29_999);
  expect([entries(list(host)), entries(list(host, 1))]).toEqual([["older*"], ["older*"]]);
  await pass(1);
  for (const place of [list(host), list(host, 1)]) {
    expect(entries(place)).toEqual([]);
    expect(button(place, "Batches")?.textContent).toBe("Batches");
    expect(place.querySelectorAll("[role=alert]")).toHaveLength(1);
  }
  press(host, i18n.t("errors.retry"));
  await reads[2]?.answer(null);
  expect(host.querySelectorAll("[role=alert]")).toHaveLength(2);
  press(list(host, 1), i18n.t("errors.retry"));
  await reads[3]?.answer(batchListing([batchLine("newer")]));
  await reads[1]?.answer(batchListing([batchLine("late")]));
  expect(entries(list(host, 1))).toEqual(["newer"]);
  expect([host.querySelectorAll("[role=alert]").length, reads.length]).toEqual([0, 4]);
});

it("reads once for every place of a project, and anew, showing nothing old, once all had closed", async () => {
  const host = show([["runs"], ["runs"], ["documents"], ["documents", "workshop"]]);
  expect(reads.map(({ projectId }) => projectId)).toEqual(["chronicle", "workshop"]);
  await reads[0]?.answer(batchListing([batchLine("first")]));
  await reads[1]?.answer(batchListing([batchLine("other"), batchLine("another")]));
  await pass(20_000);
  expect(reads.map(({ projectId }) => projectId)).toEqual(["chronicle", "workshop", "chronicle", "workshop"]);
  await reads[2]?.answer(batchListing([batchLine("first"), batchLine("second"), batchLine("third")]));
  const counts = [...host.querySelectorAll("button")].map(({ textContent }) => textContent);
  expect(counts).toEqual(["Batches (3)", "Batches (3)", "Batches (3)", "Batches (2)"]);

  leave();
  await pass(60_000);
  expect(reads).toHaveLength(4);
  expect(show(BOTH).textContent).toBe("");
  expect(reads).toHaveLength(5);
});

it("keeps nothing of a colleague's batch once an answer no longer holds it, or the project is refused", async () => {
  const beas = batchLine("beas", { created_by: "bea" });
  const host = show(BOTH, "adas");
  await reads[0]?.answer(batchListing([batchLine("adas"), beas]));
  expect(host.textContent).toContain("Fictional ada");
  const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  await pass(60_000);
  expect(reads).toHaveLength(1);
  visibility.mockRestore();
  window.dispatchEvent(new Event("focus"));
  await reads[1]?.answer(batchListing([beas]));
  expect([entries(list(host)), entries(list(host, 1))]).toEqual([[], ["beas"]]);
  expect(host.textContent).not.toMatch(/adas|Fictional ada|\(2\)/);

  project.refused = true;
  render();
  expect(host.textContent).toBe("");
  project.refused = false;
  render();
  expect([host.textContent, reads.length]).toEqual(["", 3]);
});

it("shows five rows and the open batch, then twenty more, and says at a group's end what is missing", async () => {
  const unfinished = Array.from({ length: 6 }, (_, index) => batchLine(`u${String(index + 1)}`));
  const finished = Array.from({ length: 21 }, (_, index) => batchLine(`f${String(index + 1)}`, { state: "completed" }));
  const ids = (from: readonly { batch_id: string }[]) => from.map(({ batch_id: id }) => (id === "f1" ? "f1*" : id));
  const answer = batchListing(unfinished, finished, { older: { unfinished: true, finished: true } });
  const [noOpen, noFinished] = ["Some unfinished batches are not listed.", "Older finished batches are not listed."];
  const host = show(BOTH, "f1");
  const [runs, documents] = [list(host), list(host, 1)];
  await reads[0]?.answer(answer);
  expect(entries(runs)).toEqual(["f1*"]);
  expect(entries(documents)).toEqual([...ids(unfinished), noOpen, ...ids(finished), noFinished]);
  expect(documents.querySelector("h3")?.textContent).toBe("Batches");

  press(runs, "Batches");
  expect(entries(runs)).toEqual([...ids(unfinished.slice(0, 5)), "f1*"]);
  press(runs, "Show more");
  const further = [...ids(unfinished), noOpen, ...ids(finished.slice(0, 19))];
  expect(entries(runs)).toEqual(further);
  await pass(20_000);
  await reads[1]?.answer(answer);
  expect(entries(runs)).toEqual(further);
  press(runs, "Show more");
  expect(entries(runs)).toEqual(entries(documents));
  expect(button(host, "Show more")).toBeUndefined();

  // Folded apart from each other; an open batch that is not listed marks nothing.
  press(documents, "Batches");
  expect([entries(documents), entries(runs).length]).toEqual([["f1*"], 29]);
  await pass(20_000);
  await reads[2]?.answer(batchListing(unfinished));
  expect([entries(documents), entries(runs)]).toEqual([[], ids(unfinished)]);
  expect(button(host, "Show more")).toBeUndefined();
});

it("offers no more rows when the open batch is the only one past the limit", async () => {
  const host = show([["runs"]], "b6");
  await reads[0]?.answer(batchListing([1, 2, 3, 4, 5, 6].map((index) => batchLine(`b${String(index)}`))));
  press(host, "Batches");
  expect(entries(host)).toEqual(["b1", "b2", "b3", "b4", "b5", "b6*"]);
  expect(button(host, "Show more")).toBeUndefined();
});

it("says in a row how far the batch has come, whose it is, and what in it needs someone", async () => {
  const mine = { created_by: "bea" };
  const at = (created_at: string) => ({ ...mine, title: "Fictional twin", created_at });
  const [early, late] = ["2026-12-01T09:00:00Z", "2026-12-02T09:00:00Z"];
  const host = show([["runs"]]);
  const unfinished = [
    batchLine("running", {}, { waiting_for_human: 3, failed: 2 }),
    batchLine("paused", { ...mine, state: "paused" }, { waiting_for_human: 1 }),
    batchLine("planned", { ...at(early), state: "planned" }),
  ];
  const finished = [
    batchLine("completed", { ...at(late), state: "completed" }),
    batchLine("failed", { ...mine, state: "failed", title: "Fictional cut-off twin" }, { failed: 1 }),
    batchLine("cancelled", { ...mine, state: "cancelled", title: "Fictional cut-off twin" }),
  ];
  await reads[0]?.answer(batchListing(unfinished, finished));
  press(host, "Batches");
  const time = (value: string) => formatDateTime(value, "en");
  const row = (index: number) => host.querySelectorAll("li")[index];
  expect(row(0)?.querySelector("[title]")?.getAttribute("title")).toBe("Fictional running");
  expect([0, 1, 2, 3, 4].map((index) => lines(row(index)).slice(1))).toEqual([
    ["Running · 12 of 40 done · Fictional ada", "3 need input · 2 failed"],
    ["Paused · 12 of 40 done", "1 needs input"],
    [`Planned · 12 of 40 done · ${time(early)}`],
    [`12 of 40 done · ${time(late)}`],
    // Its twin is beyond the fifth row, so nothing shown needs telling apart yet.
    ["12 of 40 done", "1 failed"],
  ]);
  press(host, "Show more");
  expect(lines(row(5))).toEqual(["Fictional cut-off twin", `Cancelled · 12 of 40 done · ${time(early)}`]);
  expect(lines(row(4))[1]).toBe(`12 of 40 done · ${time(early)}`);
  await act(() => i18n.changeLanguage("de"));
  expect(lines(row(0)).slice(1)).toEqual([
    "Läuft · 12 von 40 fertig · Fictional ada",
    "3 warten auf Eingabe · 2 fehlgeschlagen",
  ]);
});
