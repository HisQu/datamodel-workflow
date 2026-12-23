// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { ANY_ATTACHED, readAttachedChoices, type AttachedChoices } from "../../../api/content/searchApi";
import i18n from "../../../i18n";
import { NO_SEARCH_FILTERS, type SearchFilters } from "./searchFilters";
import SearchFilterControls from "./SearchFilterControls";

vi.mock("../../../api/content/searchApi", async (original) => ({
  ...(await original()),
  readAttachedChoices: vi.fn(),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: vi.fn() }));

const ANNOTATION = "https://w3id.org/hisqu/dmw/process#Annotation";
const LIST = `labels@${"1".repeat(40)}`;
const label = (key: string, documents: number, segments: Record<string, number>) => ({
  label: `labels#${key}`,
  labelList: LIST,
  key,
  documents,
  segments,
});
const CHOICES: AttachedChoices = {
  kinds: [{ kind: ANNOTATION, documents: 3 }],
  labels: [label("person", 3, { head: 2, subentry: 1 }), label("place", 1, { subentry: 1 })],
  statedDocuments: 0,
  terms: [{ term: "https://dmw.example.org/model#issuer", documents: 1 }],
  termsNamedAt: null,
};
let host: HTMLDivElement;
let root: Root;
let shown: SearchFilters = NO_SEARCH_FILTERS;
const onFiltersChange = vi.fn((next: SearchFilters) => {
  shown = next;
});

const NO_NAMES = [{ segmentTypes: ["head", "subentry"], unitTypes: ["subentry"], segmentLabels: {} }];
async function render(filters: SearchFilters, corpora = NO_NAMES) {
  shown = filters;
  await act(async () => {
    root.render(createElement(SearchFilterControls, { projectId: "project", filters, corpora, onFiltersChange }));
    await Promise.resolve();
  });
}
async function openPanel() {
  const button = [...host.querySelectorAll("button")].find((each) => each.textContent.startsWith("Filter"));
  await act(async () => {
    button?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
}
const finder = () => {
  const field = host.querySelector<HTMLInputElement>("input[role=combobox]");
  if (field === null) throw new Error("Missing the label and term chooser");
  return field;
};
const offered = () => [...host.querySelectorAll("[role=listbox] [role=option]")].map((option) => option.textContent);

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readAuthoredItem).mockRejectedValue(new Error("no label names here"));
  vi.mocked(readAttachedChoices).mockResolvedValue(CHOICES);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  onFiltersChange.mockClear();
});

// Spec: Johannes, 26 Nov 13:28 ("head in german kopf and subentry being regest"): the kinds show as the corpora
// searched name them in the reader's language; the choice still sends the kind. What a hit is (#218)
// names its kinds the same way.
it("names the kinds of segment as the corpora searched name them", async () => {
  await render(NO_SEARCH_FILTERS, [
    { segmentTypes: ["head", "subentry"], unitTypes: ["subentry"], segmentLabels: { subentry: { en: "Regest" } } },
  ]);
  await openPanel();
  const named = (filter: string) =>
    [...(host.querySelector<HTMLSelectElement>(`select[data-filter=${filter}]`)?.options ?? [])].map((option) => [
      option.value,
      option.textContent,
    ]);
  expect(named("segment")).toEqual([
    ["", "Whole document"],
    ["head", "Head"],
    ["subentry", "Regest"],
  ]);
  expect(named("unit").slice(1)).toEqual([["subentry", "Regest"]]);
});

// Spec: F141 (Johannes, 2 Nov: "an option for segements to be searched for, so if we for example wnat
// to search in head"): the filter offers the kinds of segment the corpora shown declare, the whole
// document first; choosing one limits the search to it and counts as a filter on the button.
it("limits the search to a kind of segment the corpora declare, and counts it", async () => {
  await render(NO_SEARCH_FILTERS);
  await openPanel();
  const scope = host.querySelector<HTMLSelectElement>("select[data-filter=segment]");
  expect([...(scope?.options ?? [])].map((option) => option.textContent)).toEqual([
    "Whole document",
    "Head",
    "Subentry",
  ]);
  await act(async () => {
    if (scope !== null) {
      scope.value = "head";
      scope.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect(shown).toEqual({
    attached: ANY_ATTACHED,
    searchIn: { kind: "text", segmentType: "head" },
    scoring: "bm25",
    unit: null,
  });
  await render(shown);
  expect([...host.querySelectorAll("button")].find((each) => each.textContent.startsWith("Filter"))?.textContent).toBe(
    "Filters1",
  );
});

// Spec: Simeon's scoring choice (v1's expert search, `/scoring:constant`), named as an order with both
// of its orders in plain words (Johannes, 16 Nov: the checkbox "jedes wort zählt gleich" was ambiguous):
// best match first by default; choosing unweighted is constant scoring and counts as a filter.
it("offers the order of the results by name, best match first by default, and counts unweighted", async () => {
  await render(NO_SEARCH_FILTERS);
  await openPanel();
  const order = host.querySelector("[role=group][aria-label='Order']");
  const options = [...(order?.querySelectorAll("button") ?? [])];
  expect(options.map((option) => [option.textContent, option.getAttribute("aria-pressed")])).toEqual([
    ["Best first", "true"],
    ["Unweighted", "false"],
  ]);
  await act(async () => {
    options[1]?.click();
    await Promise.resolve();
  });
  expect(shown).toEqual({ ...NO_SEARCH_FILTERS, scoring: "constant" });
  await render(shown);
  expect([...host.querySelectorAll("button")].find((each) => each.textContent.startsWith("Filter"))?.textContent).toBe(
    "Filters1",
  );
});

// Spec: F141 (Johannes, 2 Nov: "Compared to what simeon has in the branch we are far behind") with
// Simeon's "Search T-/A-boxes" (CO-12, amended 2 Nov): where documents have attached statements, the
// same field offers to search in what they say, last; choosing it counts as a filter, and the labels
// offered are then counted over the whole document.
it("offers a search in attached statements where the project has them, and counts it", async () => {
  vi.mocked(readAttachedChoices).mockResolvedValue({ ...CHOICES, statedDocuments: 2 });
  await render(NO_SEARCH_FILTERS);
  await openPanel();
  const scope = host.querySelector<HTMLSelectElement>("select[data-filter=segment]");
  expect([...(scope?.options ?? [])].map((option) => option.textContent)).toEqual([
    "Whole document",
    "Head",
    "Subentry",
    "Attached statements",
  ]);
  await act(async () => {
    const statements = [...(scope?.options ?? [])].find((option) => option.textContent === "Attached statements");
    if (scope !== null && statements !== undefined) {
      scope.value = statements.value;
      scope.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect(shown).toEqual({ attached: ANY_ATTACHED, searchIn: { kind: "statements" }, scoring: "bm25", unit: null });
  await render(shown);
  expect([...host.querySelectorAll("button")].find((each) => each.textContent.startsWith("Filter"))?.textContent).toBe(
    "Filters1",
  );
  await act(async () => {
    finder().dispatchEvent(new FocusEvent("focus"));
    finder().dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    await Promise.resolve();
  });
  expect(offered()).toEqual(["personlabel3", "placelabel1", "issuerterm1"]);
});

// Spec: F141 (Johannes: "why is there another searc bar, inside the filter ... we would probably have a
// combiend search/dropdown, so if we don'T type anything would also put a dropdown already not only when
// typing the first character then its clear what this is for"): the label and term chooser lists its
// options as soon as it has the focus, narrows them while typing, and takes the one chosen.
it("lists the labels and terms on focus, before anything is typed, and narrows them while typing", async () => {
  await render(NO_SEARCH_FILTERS);
  await openPanel();
  expect(host.querySelector("[role=listbox]")).toBeNull();
  await act(async () => {
    finder().dispatchEvent(new FocusEvent("focus"));
    finder().dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    await Promise.resolve();
  });
  expect(finder().getAttribute("aria-expanded")).toBe("true");
  expect(offered().map((text) => text.replace(/\d+$/, ""))).toEqual(["personlabel", "placelabel", "issuerterm"]);
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(finder(), "pl");
    finder().dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  expect(offered().map((text) => text.replace(/\d+$/, ""))).toEqual(["placelabel"]);
  await act(async () => {
    finder().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await Promise.resolve();
  });
  expect(shown.attached).toMatchObject({ kind: "with", labels: ["labels#place"] });
});

// Spec: F141 with Simeon's header and subentry labels (CO-12, amended 2 Nov): limited to a kind of
// segment, the chooser offers only the labels that lie in it, each with its documents there; terms stay.
it("offers, in a search limited to a kind of segment, the labels that lie in it with their count there", async () => {
  await render({
    attached: ANY_ATTACHED,
    searchIn: { kind: "text", segmentType: "head" },
    scoring: "bm25",
    unit: null,
  });
  await openPanel();
  await act(async () => {
    finder().dispatchEvent(new FocusEvent("focus"));
    finder().dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    await Promise.resolve();
  });
  expect(offered()).toEqual(["personlabel2", "issuerterm1"]);
});

// Spec: Sol r1 S3 (2 Nov): a label chosen before the search was limited to a kind of segment it
// doesn't lie in still filters, so it stays shown with its remove button; only the offer is limited.
it("keeps showing a chosen label the kind of segment searched doesn't hold, removable", async () => {
  await render({
    attached: { kind: "with", kinds: [], labels: ["labels#place"], terms: [], acceptedOnly: false },
    searchIn: { kind: "text", segmentType: "head" },
    scoring: "bm25",
    unit: null,
  });
  await openPanel();
  const chosen = host.querySelector("ul[aria-label='Chosen labels and terms']");
  expect(chosen?.querySelectorAll("li")).toHaveLength(1);
  expect(chosen?.textContent).toContain("place");
  await act(async () => {
    chosen?.querySelector<HTMLButtonElement>("button[aria-label='Remove place']")?.click();
    await Promise.resolve();
  });
  expect(shown.attached).toMatchObject({ labels: [] });
});

// Spec: Simeon's header labels and subentry labels side by side (v1's two lists, 15 Nov slice 3):
// each chosen label says which kind of segment it lies in, from those it lies in, with its count;
// the kinds named as the corpora searched name them (Johannes, 26 Nov 13:28; #222).
it("lets a chosen label lie in one kind of segment, whatever the search is limited to", async () => {
  const named = [
    { segmentTypes: ["head", "subentry"], unitTypes: ["subentry"], segmentLabels: { subentry: { en: "Regest" } } },
  ];
  await render(
    {
      attached: { kind: "with", kinds: [], labels: ["labels#person"], terms: [], acceptedOnly: false },
      searchIn: { kind: "text", segmentType: null },
      scoring: "bm25",
      unit: null,
    },
    named,
  );
  await openPanel();
  const place = host.querySelector<HTMLSelectElement>("select[aria-label='Where person lies']");
  expect([...(place?.options ?? [])].map((option) => [option.value, option.text])).toEqual([
    ["", "where searched"],
    ["head", "Head (2)"],
    ["subentry", "Regest (1)"],
  ]);
  await act(async () => {
    if (place !== null) {
      place.value = "subentry";
      place.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect(shown.attached).toMatchObject({ labels: ["subentry:labels#person"] });
});

// Spec: #218 and Johannes 13 Nov ("what a hit is can be set"): hits are whole documents by default;
// choosing a kind of segment that repeats makes each hit one such segment, searched over the whole
// text, and a search limited to a kind of segment, which finds documents, sets hits back to documents.
it("lets a hit be one segment of a kind that repeats, and a limit to one kind sets hits back to documents", async () => {
  await render({ ...NO_SEARCH_FILTERS, searchIn: { kind: "text", segmentType: "head" } });
  await openPanel();
  const hits = host.querySelector<HTMLSelectElement>("select[data-filter='unit']");
  expect([...(hits?.options ?? [])].map((option) => option.text)).toEqual(["Whole documents", "Subentry"]);
  await act(async () => {
    if (hits !== null) {
      hits.value = "subentry";
      hits.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect([shown.unit, shown.searchIn]).toEqual(["subentry", { kind: "text", segmentType: null }]);
  await render(shown);
  const searchIn = host.querySelector<HTMLSelectElement>("select[data-filter='segment']");
  await act(async () => {
    if (searchIn !== null) {
      searchIn.value = "head";
      searchIn.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
  expect([shown.unit, shown.searchIn]).toEqual([null, { kind: "text", segmentType: "head" }]);
});
