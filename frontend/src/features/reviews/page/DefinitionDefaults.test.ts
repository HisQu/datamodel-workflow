// @vitest-environment happy-dom
// Spec: docs/components/reviews.md, "Defaults of a process schema": the review of a new process schema or a next
// version shows every default the change adds, changes or removes, by its input's label, with whole values.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { ItemNameContext, type ItemNameCache } from "../../items";
import DefinitionDiff from "./DefinitionDiff";

const SCHEMA = "0192f0c6-0000-7000-8000-0000000000e1";
const OLD = `${SCHEMA}@${"1".repeat(40)}`;
const NEW = `${SCHEMA}@${"2".repeat(40)}`;
const LIST = `0192f0c6-0000-7000-8000-0000000000e2@${"3".repeat(40)}`;
const UNREADABLE = `0192f0c6-0000-7000-8000-0000000000e3@${"4".repeat(40)}`;
const LONG = "A remark on Sonstwo.".repeat(10); // 200 characters

/** An input of the step "weigh", asked at the start unless it has a default. */
const input = (name: string, label: string, value?: unknown, step = "weigh") => ({
  ...{ description: "", accepts: [], required: false },
  name: step === "weigh" ? name : `${step}_${name}`,
  label,
  destination: `${step}.${name}`,
  ...(value === undefined ? {} : { default: value }),
});

/** A process schema as the server serves it at one version. */
const served = (reference: string, inputs: readonly unknown[]) => ({
  reference,
  kind: "workflow",
  name: "Weigh a remark",
  definition: {
    kind: "workflow",
    name: "Weigh a remark",
    description: "",
    steps: [],
    exports: {},
    declared_inputs: inputs,
    translations: { de: { name: "Wiegen", description: "", input_labels: { remark: "Bemerkung" } } },
  },
});

afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

/** The rows under "Default values" in the review of a change from `before` (`null`: a new schema) to `after`. */
async function defaultRows(before: readonly unknown[] | null, after: readonly unknown[], title = "Default values") {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const versions = [served(NEW, after), ...(before === null ? [] : [served(OLD, before)])];
  vi.stubGlobal("fetch", (address: string) =>
    Promise.resolve(Response.json(versions.find((version) => decodeURIComponent(address).includes(version.reference)))),
  );
  const item: ItemChange = {
    kind: "workflow",
    itemId: SCHEMA,
    name: "Weigh a remark",
    ...(before === null ? { change: "added", oldReference: null } : { change: "modified", oldReference: OLD }),
    newReference: NEW,
    ...{ triples: null, changedFields: null, librarySource: null },
  };
  const names = {
    nameOf: (reference: string) => Promise.resolve(reference === LIST ? "Harbour words" : null),
  } as unknown as ItemNameCache;
  const page = createElement(ItemNameContext.Provider, { value: names }, createElement(DefinitionDiff, { item }));
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(withWorkspace(page));
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  const headings = [...host.querySelectorAll("h4")];
  expect(headings.map((heading) => heading.textContent)).toContain(i18n.t("reviews.item.fieldDiff"));
  const block = headings.find((heading) => heading.textContent === title)?.parentElement;
  const rows = block && [...block.querySelectorAll("li")].map((row) => row.textContent);
  act(() => {
    root.unmount();
  });
  return rows ?? null;
}

it("shows both defaults of a new process schema whole", async () => {
  expect(await defaultRows(null, [input("remark", "Remark", LONG), input("focus", "Focus", "North")])).toEqual([
    `+ Added: Remark: “${LONG}”`,
    "+ Added: Focus: “North”",
  ]);
});

it("shows a next version's changed, added and removed defaults, false and 0 among them", async () => {
  const before = [input("remark", "Remark", "Old"), input("strict", "Strict", true), input("focus", "Focus", LONG)];
  const after = [
    input("remark", "Remark", LONG),
    input("strict", "Strict", false),
    input("focus", "Focus"),
    input("least", "At least", 0),
  ];
  expect(await defaultRows(before, after)).toEqual([
    `~ Changed: Remark: “Old” → “${LONG}”`,
    "~ Changed: Strict: yes → no",
    "+ Added: At least: 0",
    `− Removed: Focus: “${LONG}”`,
  ]);
});

it("shows nothing where no default changed", async () => {
  const kept = input("remark", "Remark", "Kept");
  expect(await defaultRows([kept], [kept, input("focus", "Focus")])).toBeNull();
  expect(await defaultRows(null, [input("focus", "Focus")])).toBeNull();
});

it("names an item, alone or in a list, and never shows an ID alone", async () => {
  const rows = await defaultRows(null, [input("words", "Words", LIST), input("more", "More", [LIST, UNREADABLE])]);
  expect(rows).toEqual([
    "+ Added: Words: Harbour words @333333",
    "+ Added: More: Harbour words @333333, an item @444444",
  ]);
});

it("tells inputs with the same label apart by the step input they fill", async () => {
  const rows = await defaultRows(null, [input("remark", "Remark", "One"), input("remark", "Remark", "Two", "again")]);
  expect(rows).toEqual(["+ Added: Remark (weigh.remark): “One”", "+ Added: Remark (again.remark): “Two”"]);
});

it("reads in German, by the input's German label", async () => {
  await i18n.changeLanguage("de");
  const rows = await defaultRows(
    [input("remark", "Remark", true)],
    [input("remark", "Remark", false)],
    "Standardwerte",
  );
  expect(rows).toEqual(["~ Geändert: Bemerkung: ja → nein"]);
});
